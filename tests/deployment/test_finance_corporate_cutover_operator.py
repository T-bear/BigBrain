"""Only synthetic local files/SQLite and simulated host fences; never production."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_finance_govinfo_native_export as fixtures
from test_finance_corporate_cutover import authority, HASH, NEW_PATH
from test_finance_corporate_cutover_receipt import r

spec = importlib.util.spec_from_file_location('cutover_operator',
    Path(__file__).resolve().parents[2] / 'scripts/diagnostics/finance-corporate-cutover-operator.py')
o = importlib.util.module_from_spec(spec); spec.loader.exec_module(o)


class NativeScopeTests(unittest.TestCase):
    def setUp(self):
        self.fx = fixtures.NativeExportTests(); self.fx.setUp(); self.addCleanup(self.fx.tearDown)
        self.root = self.fx.root
        self.fx.writer.execute('CREATE TABLE acquisitions(id INTEGER PRIMARY KEY AUTOINCREMENT, reason TEXT)')
        self.fx.writer.execute('CREATE TABLE research_operational_incidents(id INTEGER PRIMARY KEY AUTOINCREMENT, reason TEXT)')
        self.fx.writer.execute("INSERT INTO acquisitions VALUES(1,'old')")
        self.fx.writer.execute("INSERT INTO research_operational_incidents VALUES(1,'old')")
        self.fx.writer.execute("UPDATE sqlite_sequence SET seq=24 WHERE name='research_operational_incidents'")
        self.fx.writer.execute('CREATE TABLE scoped_state(id INTEGER PRIMARY KEY, text_value TEXT, number REAL, payload BLOB, optional TEXT)')
        self.fx.writer.execute('INSERT INTO scoped_state VALUES(1,?,?,?,NULL)', ('native', 1.25, b'\x00\xff'))
        self.fx.writer.execute('CREATE TABLE finance_scientific_lease(singleton INTEGER PRIMARY KEY,owner TEXT)')
        self.fx.writer.execute('CREATE TABLE backtest_runs(run_id TEXT PRIMARY KEY,checksum TEXT,result_json TEXT)')
        self.fx.writer.execute('INSERT INTO backtest_runs VALUES(?,?,?)',('backtest-'+'a'*16,HASH,'{}'))
        self.fx.writer.execute('CREATE TABLE eodhd_action_revisions(revision_id TEXT PRIMARY KEY,body TEXT)')
        self.fx.writer.execute('CREATE TABLE eodhd_action_events(revision_id TEXT,event_id TEXT,body TEXT,PRIMARY KEY(revision_id,event_id))')
        self.fx.writer.commit()
        self.body = fixtures.exporter.export_bytes(self.fx.path)
        self.selected = self.root / Path(NEW_PATH).name
        target = sqlite3.connect(self.selected); self.fx.writer.backup(target); target.close()
        self.folder = self.root / ('run-' + 'a' * 32); self.folder.mkdir(mode=0o700)
        self.scope_file = self.root / 'scope.json'
        self.package_file = self.root / 'package.json'; self.package_file.write_bytes(self.body)
        self.old_proof = self.root / 'old-proof.json'; self.old_proof.write_bytes(b'{"status":"PASS","scope":"isolated"}')
        proof_sha = r.digest(self.old_proof.read_bytes())
        self.entry = dict(table='scoped_state', columns=['id','text_value','number','payload','optional'],
                          primaryKey=['id'], maximumRows=10, selector=None)
        self.scope = dict(version=1, coverage='owner-approved-qualified-scope', unresolvedExclusions=[],
            historicalProofs=[dict(path=str(self.old_proof), sha256=proof_sha, scope='historical native recovery')],
            isolatedRestoreProofSha256=proof_sha, currentBinaryRollbackProofSha256=proof_sha,
            tables=[self.entry,dict(table='backtest_runs',columns=['run_id','checksum','result_json'],
                primaryKey=['run_id'],maximumRows=10,selector={'keys':[['backtest-'+'a'*16]]})])
        self.scope_file.write_bytes(o.encoded(self.scope))
        self.a = authority(); self.a.update(qualifiedScopePath=str(self.scope_file),
            qualifiedScopeSha256=r.digest(self.scope_file.read_bytes()), nativeGovInfoPackagePath=str(self.package_file),
            sevenGovInfoNativeMetadataSha256=r.digest(self.body), isolatedRestoreProofSha256=proof_sha,
            currentBinaryRollbackProofSha256=proof_sha)
        self.request = dict(version=1, authority=self.a, volume={'Source': str(self.root)},
                            files=[], startBarrier={}, subjectDevice='8:2')
        self.context = dict(folder=self.folder, phase='prepared', request=self.request,
            requestSha256=HASH, native=fixtures.exporter)
        def write(path, body):
            with Path(path).open('xb') as stream: stream.write(body)
        self.reader = SimpleNamespace(decode=r.decode, digest=r.digest,
            read_owned=lambda path, *args: Path(path).read_bytes(), write_exclusive=write)
        self.context['receipts'] = self.reader
        self.host = dict(version=1, requestSha256=HASH, phase='prepared', coverageComplete=True,
            writerStopVerified=True, sourceFileIdentity=o.identity(self.fx.path),
            selectedFileIdentity=o.identity(self.selected), originalFilesSha256=HASH,
            subjectFileIdentities=self.subjects())
        self.host_path = self.folder / 'corporate-cutover-prepared-host-audit.json'
        self.host_path.write_bytes(o.encoded(self.host))
        self.patches = [
            patch.object(o, 'host_fences', return_value=(None,None)),
            patch.object(o, 'source_inventory', return_value=dict(writerStopVerified=True,bodyTablesRead=False,
                capturedSha256=HASH,stoppedSha256=HASH)),
            patch.object(o, 'paths', return_value=(self.fx.path, self.selected)),
            patch.object(o, 'subject_files', side_effect=lambda *a, **k: (self.subjects(), set())),
            patch.object(o, 'ALLOWED_INPUT_ROOT', self.root), patch.object(o, 'OPERATOR_UID', os.geteuid()),
        ]
        for item in self.patches: item.start(); self.addCleanup(item.stop)

    def subjects(self):
        result = {}
        for path in (self.fx.path, self.selected):
            for suffix in ('','-wal','-shm'):
                file = Path(str(path) + suffix)
                result[str(file)] = o.identity(file) if file.exists() else None
        return result

    def change_scope(self, mutator):
        mutator(self.scope); self.scope_file.write_bytes(o.encoded(self.scope))
        self.a['qualifiedScopeSha256'] = r.digest(self.scope_file.read_bytes())

    def test_native_scope_and_all_seven_metadata_reconcile_without_data_writes(self):
        before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                  (self.fx.path, Path(str(self.fx.path)+'-wal'), self.selected)}
        result = o.reconcile(self.context)
        self.assertTrue(result['finalProductionReconciliation'])
        self.assertEqual(result['sourceScopedResearchSha256'], result['qualifiedScopedResearchSha256'])
        self.assertEqual(result['currentNativeTables'][0]['sourceSha256'],
                         result['currentNativeTables'][0]['targetSha256'])
        gov = json.loads((self.folder / 'corporate-cutover-prepared-govinfo-comparison.json').read_bytes())
        self.assertEqual([7,7,1118], [row['actualRows'] for row in gov['tables']])
        self.assertEqual(0, sum(row['mismatchedFields'] for row in gov['tables']))
        after = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in
                 (self.fx.path, Path(str(self.fx.path)+'-wal'), self.selected)}
        self.assertEqual(before, after)
        self.assertFalse(Path(str(self.selected)+'-wal').exists())

    def test_current_source_metadata_difference_cannot_relabel_old_package_final(self):
        revision = fixtures.exporter.PACKS[2][1]
        self.fx.writer.execute("UPDATE macro_candidates SET acquired_utc='changed' WHERE canonical_revision_id=?", (revision,))
        self.fx.writer.commit()
        with self.assertRaises(RuntimeError): o.reconcile(self.context)
        self.assertFalse((self.folder / 'corporate-cutover-prepared-scoped-reconciliation.json').exists())

    def test_same_count_target_research_body_difference_is_detected(self):
        db = sqlite3.connect(self.selected); db.execute("UPDATE scoped_state SET payload=x'0102'"); db.commit(); db.close()
        self.host['selectedFileIdentity'] = o.identity(self.selected)
        self.host['subjectFileIdentities'] = self.subjects(); self.host_path.write_bytes(o.encoded(self.host))
        with self.assertRaisesRegex(RuntimeError, 'ScopedNativeFieldMismatch'): o.reconcile(self.context)

    def test_missing_legitimate_q1_rows_are_not_an_allowed_exclusion(self):
        db = sqlite3.connect(self.selected)
        db.execute('DELETE FROM macro_observations WHERE revision_id=?', (fixtures.exporter.PACKS[2][1],))
        db.commit(); db.close()
        self.host['selectedFileIdentity'] = o.identity(self.selected)
        self.host['subjectFileIdentities'] = self.subjects(); self.host_path.write_bytes(o.encoded(self.host))
        with self.assertRaisesRegex(RuntimeError, 'GovInfoFinalNativeMetadataMismatch'): o.reconcile(self.context)

    def test_missing_stop_unknown_exclusion_or_changed_scope_blocks(self):
        self.host['writerStopVerified'] = False; self.host_path.write_bytes(o.encoded(self.host))
        with self.assertRaisesRegex(RuntimeError, 'FreshHostAuditRequired'): o.reconcile(self.context)
        self.host['writerStopVerified'] = True; self.host_path.write_bytes(o.encoded(self.host))
        self.change_scope(lambda value: value.update(unresolvedExclusions=['UNKNOWN']))
        with self.assertRaisesRegex(RuntimeError, 'ApprovedScopeIncomplete'): o.reconcile(self.context)

    def test_actual_native_sequence_counter_cannot_be_replaced_by_max_id(self):
        target = sqlite3.connect(self.selected)
        target.execute("UPDATE sqlite_sequence SET seq=1 WHERE name='research_operational_incidents'")
        target.commit(); target.close()
        self.host['selectedFileIdentity'] = o.identity(self.selected)
        self.host['subjectFileIdentities'] = self.subjects(); self.host_path.write_bytes(o.encoded(self.host))
        with self.assertRaisesRegex(RuntimeError, 'NativeSequenceCounterMismatch'): o.reconcile(self.context)

    def test_explicit_readback_pair_does_not_require_large_backtest_result_body_rescan(self):
        self.change_scope(lambda value:value.update(tables=[self.entry],readback=dict(runId='backtest-'+'a'*16,checksum=HASH)))
        self.fx.writer.execute("UPDATE backtest_runs SET result_json=?",('body-not-read-'*200000,));self.fx.writer.commit()
        target=sqlite3.connect(self.selected);target.execute("UPDATE backtest_runs SET result_json=?",('body-not-read-'*200000,));target.commit();target.close()
        self.host.update(sourceFileIdentity=o.identity(self.fx.path),selectedFileIdentity=o.identity(self.selected),subjectFileIdentities=self.subjects())
        self.host_path.write_bytes(o.encoded(self.host))
        result=o.reconcile(self.context)
        self.assertEqual(result['readback'],dict(runId='backtest-'+'a'*16,checksum=HASH))
        self.assertEqual(['scoped_state'],[row['table'] for row in result['currentNativeTables']])

    def test_scoped_digest_changes_with_native_content_not_just_counts(self):
        entry = self.entry
        left = {b'key': [['integer','1'],['text','a'],['real','0x1.4000000000000p+0'],['blob','00ff'],['null']]}
        right = {b'key': [['integer','1'],['text','b'],['real','0x1.4000000000000p+0'],['blob','00ff'],['null']]}
        self.assertNotEqual(o.scoped_native_digest(entry,left,fixtures.exporter),
                            o.scoped_native_digest(entry,right,fixtures.exporter))

    def test_unapproved_or_oversized_scope_and_injected_identifier_are_rejected(self):
        self.change_scope(lambda value: value['tables'][0].update(maximumRows=0))
        with self.assertRaisesRegex(RuntimeError, 'ScopeReadBudgetExceeded'): o.reconcile(self.context)
        self.change_scope(lambda value: value['tables'][0].update(table='scoped_state; DROP TABLE macro_revisions'))
        with self.assertRaises((RuntimeError, sqlite3.DatabaseError)): o.reconcile(self.context)

    def test_closed_database_open_needs_stop_proof_and_retains_native_types(self):
        with self.assertRaisesRegex(RuntimeError, 'VerifiedClosedStopRequired'):
            o.open_readonly(self.selected, {'scoped_state'})
        connection = o.open_readonly(self.selected, {'scoped_state'}, closed_stop_verified=True)
        try:
            rows, _ = o.scope_table(connection, self.entry, fixtures.exporter)
            row = next(iter(rows.values()))
            self.assertEqual(row[0], ['integer','1'])
            self.assertEqual(row[2], ['real',float(1.25).hex()])
            self.assertEqual(row[3], ['blob','00ff']); self.assertEqual(row[4], ['null'])
            with self.assertRaises(sqlite3.DatabaseError): connection.execute("UPDATE scoped_state SET text_value='forbidden'")
            with self.assertRaises(sqlite3.DatabaseError): connection.execute('SELECT * FROM prohibited')
        finally: connection.close()

    def test_selected_file_or_wal_epoch_change_blocks_before_comparison(self):
        self.fx.writer.execute("UPDATE scoped_state SET text_value='later'"); self.fx.writer.commit()
        with self.assertRaisesRegex(RuntimeError, 'StoppedFilesChanged'): o.reconcile(self.context)


class ScopeProjectionTests(unittest.TestCase):
    def test_only_explicit_default_eod_projection_for_schema100(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fixture.db'
            writer = sqlite3.connect(path)
            writer.execute('CREATE TABLE acquisitions(id INTEGER PRIMARY KEY, reason TEXT)')
            writer.execute("INSERT INTO acquisitions VALUES(1,'old')")
            writer.execute("ALTER TABLE acquisitions ADD COLUMN endpoint TEXT NOT NULL DEFAULT 'eod'")
            writer.commit(); writer.close()
            entry = dict(table='acquisitions', columns=['id','reason'], primaryKey=['id'],
                         selector=None, maximumRows=10)
            connection = o.open_readonly(path, {'acquisitions'}, closed_stop_verified=True)
            try:
                with self.assertRaisesRegex(RuntimeError, 'ScopeLayoutChanged'):
                    o.scope_table(connection,entry,fixtures.exporter)
                entry['schema100EndpointDefaultEod'] = True
                rows,_ = o.scope_table(connection,entry,fixtures.exporter)
                self.assertEqual(next(iter(rows.values())), [['integer','1'],['text','old']])
            finally: connection.close()
            writer = sqlite3.connect(path); writer.execute("UPDATE acquisitions SET endpoint='splits'"); writer.commit(); writer.close()
            connection = o.open_readonly(path, {'acquisitions'}, closed_stop_verified=True)
            try:
                with self.assertRaisesRegex(RuntimeError, 'Schema100EndpointProjectionInvalid'):
                    o.scope_table(connection,entry,fixtures.exporter)
            finally: connection.close()

    def test_failure_retains_sanitized_stage_class_and_line_without_payload(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(o.os, 'fchown'):
            try:
                raise RuntimeError('secret token=must-never-appear')
            except RuntimeError as error:
                o.save_failure(Path(tmp),'prepared','audit',error)
            value = json.loads(next(Path(tmp).glob('*failure.json')).read_bytes())
            self.assertEqual(value['reason'],'RuntimeError')
            self.assertEqual(value['operation'],'audit')
            self.assertTrue(value['locations'])
            self.assertNotIn('secret',json.dumps(value))
            self.assertFalse(value['releaseReceiptCreated'])


class ProcessCoverageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.subject = self.root / 'subject'; self.subject.write_bytes(b'X' * 4096)
        info = self.subject.stat()
        self.subject_identity = (os.major(info.st_dev), os.minor(info.st_dev), info.st_ino)
        self.proc = self.root / 'proc'; self.leader = self.proc / '123'
        self.task = self.add_task(123)
        (self.leader / 'stat').symlink_to('task/123/stat')

    def add_task(self, tid, root_view='/'):
        task = self.proc / '123' / 'task' / str(tid)
        (task / 'fd').mkdir(parents=True)
        (task / 'ns').mkdir()
        (task / 'ns/mnt').symlink_to('mnt:[12345]')
        (task / 'stat').write_text(str(tid) + ' (name with ) parens) ' + ' '.join(
            ['S'] + ['0'] * 18 + [str(900 + tid)] + ['0'] * 5))
        (task / 'status').write_text('State:\tS (sleeping)\nThreads:\t1\n')
        (task / 'mountinfo').write_text('1 0 8:2 ' + root_view + ' / rw - ext4 /dev/fixture rw\n')
        (task / 'maps').write_text('')
        (task / 'root').symlink_to(self.root, target_is_directory=True)
        return task

    def scan(self):
        return o.scan_processes(self.proc, {self.subject_identity})

    def test_device_inode_fd_and_mmap_holders_both_detected(self):
        (self.task / 'fd/9').symlink_to(self.subject)
        major, minor, inode = self.subject_identity
        (self.task / 'maps').write_text(f'001000-002000 r--p 00000000 {major:02x}:{minor:02x} {inode} /renamed (deleted)\n')
        result = self.scan()
        self.assertTrue(result['coverageComplete'])
        self.assertEqual({'FD','mmap'}, {row['kind'] for row in result['holders']})
        self.assertFalse(result['noSubjectHoldersObserved'])

    def test_different_task_root_views_in_same_namespace_are_compared_per_task(self):
        self.add_task(124, '/different-root')
        result = self.scan()
        self.assertTrue(result['coverageComplete'],result)
        self.assertTrue(result['noSubjectHoldersObserved'])
        self.assertEqual(2,len(result['tasks']))

    def test_unreadable_maps_or_disappearing_fd_stays_unknown(self):
        original = o.bounded_text
        def unreadable(path, limit=8*1024*1024):
            if path.name == 'maps': raise PermissionError('synthetic')
            return original(path,limit)
        with patch.object(o,'bounded_text',side_effect=unreadable):
            result = self.scan()
        self.assertFalse(result['coverageComplete'])
        self.assertEqual(result['errors'][0]['kind'],'PermissionError')

    def test_observed_empty_zombie_resources_are_qualified_but_held_fd_is_not(self):
        raw = (self.task / 'stat').read_text().replace(' S ',' Z ')
        (self.task / 'stat').write_text(raw)
        (self.task / 'status').write_text('State:\tZ (zombie)\nThreads:\t1\n')
        result = self.scan()
        self.assertTrue(result['coverageComplete'],result)
        self.assertTrue(result['tasks'][0]['zombieFdAndMapEmptyVerified'])
        (self.task / 'fd/9').symlink_to(self.subject)
        result = self.scan()
        self.assertFalse(result['coverageComplete'])

    def test_malformed_namespace_or_maps_never_means_zero_writers(self):
        (self.task / 'maps').write_text('malformed')
        result = self.scan()
        self.assertFalse(result['coverageComplete'])
        self.assertEqual(result['errors'][0]['detail'],'ProcMapsParseGap')

    def test_own_real_uid_fd_and_mmap_on_tiny_fixture_only(self):
        import mmap
        with self.subject.open('rb') as file, mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ):
            result = o.scan_processes(Path('/proc'), {self.subject_identity}, selected_pids={os.getpid()})
        self.assertTrue(result['coverageComplete'],result)
        self.assertEqual({'FD','mmap'}, {row['kind'] for row in result['holders']})


class PublicationTests(unittest.TestCase):
    def publication(self,corrupt=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); volume = root / 'volume'; volume.mkdir()
            source = root / 'qualified99.db'; source.write_bytes(b'qualified-native-99')
            source.chmod(0o600)
            original = volume / 'eodhd-market-memory.db'; original.write_bytes(b'mixed-original')
            a = authority(); a.update(qualifiedInputPath=str(source),
                qualifiedInputBytes=source.stat().st_size, qualifiedInputSha256=r.digest(source.read_bytes()))
            req = dict(authority=a, volume={'Source':str(volume)}, qualifiedInputIdentity=o.identity(source))
            writes = []
            original_lstat = Path.lstat
            def fixture_custody(path):
                info = original_lstat(path)
                if path == source:
                    return SimpleNamespace(**{**{key:getattr(info,key) for key in o.FIELDS},'st_uid':1000,'st_gid':1000})
                return info
            def write(path,body):
                with path.open('xb') as stream: stream.write(body)
                writes.append(path.name)
            context = dict(request=req, requestSha256=HASH, folder=root,
                receipts=SimpleNamespace(write_exclusive=write,decode=r.decode,digest=r.digest,
                    read_owned=lambda path,*args:Path(path).read_bytes()))
            counter=dict(requestSha256=HASH,baseInputSha256=a['qualifiedInputSha256'],
                inputBeforeIdentity=o.identity(source),inputAfterIdentity=o.identity(source),
                changedRows=0,totalChanges=0,originalSqliteFilesUnchanged=True)
            (root/'corporate-cutover-counter-reconciliation.json').write_bytes(o.encoded(counter))
            names = [original.name,original.name+'-wal',original.name+'-shm']
            before = {name: None if name != original.name else {'identity':o.identity(original)} for name in names}
            after = {**before,Path(NEW_PATH).name:{'native':'copy'}}
            actual_verify=o.prepared_input_hash
            def verify(path,expected,size):
                if corrupt:
                    body=path.read_bytes();path.write_bytes(bytes([body[0]^1])+body[1:])
                return actual_verify(path,expected,size)
            with patch.object(o,'prepared_input_hash',side_effect=verify), \
                 patch.object(o,'host_fences'), patch.object(o,'holder_audit',return_value=(before,{})), \
                 patch.object(o,'subject_files',return_value=(after,set())), \
                 patch.object(o,'ALLOWED_INPUT_ROOT',root), \
                 patch.object(Path,'lstat',fixture_custody), patch.object(o.os,'fchown'), patch.object(o.shutil,'disk_usage',return_value=SimpleNamespace(free=10_000_000_000)):
                if corrupt:
                    with self.assertRaisesRegex(RuntimeError,'PreparedInputSha256Changed'):o.publish(context)
                    self.assertFalse((root/'corporate-cutover-publication.json').exists())
                    self.assertTrue((root/'corporate-cutover-publication-intent.json').exists())
                    self.assertEqual(source.read_bytes(),b'qualified-native-99')
                    self.assertEqual(original.read_bytes(),b'mixed-original')
                    return
                result = o.publish(context)
                self.assertTrue(result['targetReadbackVerified'])
                self.assertEqual(result['sha256'],r.digest(source.read_bytes()))
                target = volume / Path(NEW_PATH).name
                self.assertEqual(target.read_bytes(),source.read_bytes())
                self.assertNotEqual(o.identity(target)[:2],o.identity(source)[:2])
                self.assertEqual(source.read_bytes(),b'qualified-native-99')
                self.assertEqual(original.read_bytes(),b'mixed-original')
                with self.assertRaises(RuntimeError): o.publish(context)
            self.assertIn('corporate-cutover-publication-intent.json',writes)

    def test_publication_is_exclusive_hashed_and_retains_independent_99_input(self):
        self.publication()

    def test_same_size_corrupt_destination_fails_before_publication(self):
        self.publication(corrupt=True)

    def test_mount_overlay_and_host_alias_are_rejected(self):
        volume = dict(Type='volume',Name='finance',Source='/synthetic/finance',Destination='/finance-data',RW=True)
        for extra in (dict(Type='bind',Source='/other',Destination=NEW_PATH,RW=True),
                      dict(Type='bind',Source='/other',Destination=NEW_PATH+'-wal',RW=True),
                      dict(Type='bind',Source='/synthetic',Destination='/elsewhere',RW=True)):
            with self.subTest(extra=extra), self.assertRaises(RuntimeError):
                o.validate_mounts({'Mounts':[volume,extra]},volume)

    def test_incomplete_wal_pair_never_uses_immutable_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fixture.db'
            db = sqlite3.connect(path); db.execute('CREATE TABLE sample(id INTEGER PRIMARY KEY)'); db.commit(); db.close()
            Path(str(path)+'-wal').write_bytes(b'unknown committed recovery data')
            with self.assertRaisesRegex(RuntimeError,'IncompleteWalRecoveryFiles'):
                o.open_readonly(path,{'sample'},closed_stop_verified=True)
            self.assertEqual(Path(str(path)+'-wal').read_bytes(),b'unknown committed recovery data')


class ActiveDerivedCacheTests(unittest.TestCase):
    setUp = NativeScopeTests.setUp
    subjects = NativeScopeTests.subjects
    change_scope = NativeScopeTests.change_scope

    def test_only_declared_derived_cache_changes_are_accounted_after_migration(self):
        for db in (self.fx.writer,):
            db.execute('CREATE TABLE finance_retention_counts(table_name TEXT PRIMARY KEY,row_count INTEGER,delta INTEGER)')
            db.execute("INSERT INTO finance_retention_counts VALUES('protected',100,0)")
            db.commit()
        target = sqlite3.connect(self.selected)
        target.execute('CREATE TABLE finance_retention_counts(table_name TEXT PRIMARY KEY,row_count INTEGER,delta INTEGER)')
        target.execute("INSERT INTO finance_retention_counts VALUES('protected',200,0)")
        target.execute('INSERT INTO finance_schema_migrations VALUES(100)')
        target.commit(); target.close()
        entry = dict(table='finance_retention_counts',columns=['table_name','row_count','delta'],
                     primaryKey=['table_name'],maximumRows=10,selector=None)
        self.change_scope(lambda value: value.update(tables=[*self.scope['tables'],entry],
            postMigrationDerivedCaches=['finance_retention_counts']))
        self.context['phase']='migrated'; self.host['phase']='migrated'
        self.host.update(sourceFileIdentity=o.identity(self.fx.path),selectedFileIdentity=o.identity(self.selected),
                         subjectFileIdentities=self.subjects())
        (self.folder/'corporate-cutover-migrated-host-audit.json').write_bytes(o.encoded(self.host))
        result=o.reconcile(self.context)
        self.assertEqual(result['sourceScopedResearchSha256'],result['qualifiedScopedResearchSha256'])
        self.assertEqual(1,len(result['accountedDerivedCacheDifferences']))
        cache=result['accountedDerivedCacheDifferences'][0]
        self.assertEqual(1,cache['mismatchedRows'])
        self.assertNotEqual(cache['sourceSha256'],cache['targetSha256'])
        db=sqlite3.connect(self.selected)
        self.assertEqual(200,db.execute('SELECT row_count FROM finance_retention_counts').fetchone()[0]);db.close()

    def test_raw_history_table_cannot_be_exempted_as_a_cache(self):
        self.change_scope(lambda value: value.update(postMigrationDerivedCaches=['scoped_state']))
        with self.assertRaisesRegex(RuntimeError,'PostMigrationCachePolicyInvalid'):o.reconcile(self.context)


class CounterReconciliationTests(unittest.TestCase):
    setUp = NativeScopeTests.setUp
    subjects = NativeScopeTests.subjects
    change_scope = NativeScopeTests.change_scope

    def working_input(self, incident_counter):
        working=self.root/'qualified-working-99.db'
        working.write_bytes(self.selected.read_bytes());working.chmod(0o600)
        db=sqlite3.connect(working)
        db.execute("UPDATE sqlite_sequence SET seq=? WHERE name='research_operational_incidents'",(incident_counter,))
        db.commit();db.close()
        self.a.update(qualifiedInputPath=str(working),qualifiedInputSha256=r.digest(working.read_bytes()),
                      qualifiedInputBytes=working.stat().st_size)
        self.request['qualifiedInputIdentity']=o.identity(working)
        original_lstat=Path.lstat
        def custody(path):
            info=original_lstat(path)
            if path==working:
                return SimpleNamespace(**{**{key:getattr(info,key) for key in o.FIELDS},'st_uid':1000,'st_gid':1000})
            return info
        for item in (patch.object(Path,'lstat',custody),
                     patch.object(o,'paths',return_value=(self.fx.path,self.root/'future-active.db')),
                     patch.object(o,'holder_audit',return_value=(self.subjects(),{}))):
            item.start();self.addCleanup(item.stop)
        return working

    def test_only_actual_two_counters_change_and_max_id_is_not_used(self):
        working=self.working_input(1)
        before_original=[hashlib.sha256(p.read_bytes()).hexdigest() for p in
                         (self.fx.path,Path(str(self.fx.path)+'-wal'))]
        db=sqlite3.connect(working);before_rows=db.execute('SELECT * FROM scoped_state').fetchall();db.close()
        result=o.sync_counters(self.context)
        self.assertEqual(1,result['changedRows']);self.assertEqual(1,result['totalChanges'])
        db=sqlite3.connect(working)
        self.assertEqual(24,db.execute("SELECT seq FROM sqlite_sequence WHERE name='research_operational_incidents'").fetchone()[0])
        self.assertEqual(1,db.execute('SELECT MAX(id) FROM research_operational_incidents').fetchone()[0])
        self.assertEqual(before_rows,db.execute('SELECT * FROM scoped_state').fetchall());db.close()
        after_original=[hashlib.sha256(p.read_bytes()).hexdigest() for p in
                        (self.fx.path,Path(str(self.fx.path)+'-wal'))]
        self.assertEqual(before_original,after_original)
        self.assertEqual(result['inputAfterIdentity'],o.identity(working))
        self.assertTrue((self.folder/'corporate-cutover-counter-reconciliation.json').exists())

    def test_matching_counters_do_not_open_a_write_connection(self):
        working=self.working_input(24);before=working.read_bytes()
        original=sqlite3.connect;calls=[]
        def connect(database,*args,**kwargs):
            calls.append(str(database));return original(database,*args,**kwargs)
        with patch.object(o.sqlite3,'connect',side_effect=connect):
            result=o.sync_counters(self.context)
        self.assertEqual(0,result['changedRows'])
        self.assertFalse(any('?mode=rw' in uri for uri in calls))
        self.assertEqual(before,working.read_bytes())

    def test_authorizer_denies_any_unrelated_table_mutation_and_rolls_back(self):
        working=self.working_input(1);original=sqlite3.connect
        class Fault:
            def __init__(self,connection):self.connection=connection
            def __getattr__(self,key):return getattr(self.connection,key)
            def execute(self,sql,*args):
                result=self.connection.execute(sql,*args)
                if sql.startswith('UPDATE main.sqlite_sequence'):
                    self.connection.execute('DELETE FROM main.scoped_state')
                return result
        def connect(database,*args,**kwargs):
            connection=original(database,*args,**kwargs)
            return Fault(connection) if '?mode=rw' in str(database) else connection
        with patch.object(o.sqlite3,'connect',side_effect=connect),self.assertRaises(sqlite3.DatabaseError):
            o.sync_counters(self.context)
        db=sqlite3.connect(working)
        self.assertEqual(1,db.execute('SELECT COUNT(*) FROM scoped_state').fetchone()[0])
        self.assertEqual(1,db.execute("SELECT seq FROM sqlite_sequence WHERE name='research_operational_incidents'").fetchone()[0]);db.close()
        self.assertFalse((self.folder/'corporate-cutover-counter-reconciliation.json').exists())
        self.assertTrue((self.folder/'corporate-cutover-counter-intent.json').exists())

    def test_old_protected_5bf_input_can_never_be_synchronized(self):
        self.working_input(1)
        self.a['qualifiedInputSha256']='sha256:5bf19006fbb9bac3fc4432d61c4e2209898dca3671d03a82c4b814fc5d67f15b'
        with self.assertRaisesRegex(RuntimeError,'ProtectedHistoricalInputMustRemainUnchanged'):
            o.sync_counters(self.context)
        self.assertFalse((self.folder/'corporate-cutover-counter-intent.json').exists())


class CounterPublicationBridgeTests(unittest.TestCase):
    setUp = NativeScopeTests.setUp
    subjects = NativeScopeTests.subjects
    change_scope = NativeScopeTests.change_scope
    working_input = CounterReconciliationTests.working_input

    def test_request_bound_counter_refresh_keeps_a_separate_final_99_input_without_new_authority(self):
        from test_finance_corporate_cutover import receipt as release_receipt,d
        working=self.working_input(1);approved_sha=self.a['qualifiedInputSha256']
        future='/finance-data/eodhd-qualified-'+'c'*16+'.db'
        self.a['newDatabasePath']=future
        self.request['subjectDevice']=str(os.major(working.stat().st_dev))+':'+str(os.minor(working.stat().st_dev))
        old_name=Path(self.a['oldDatabasePath']).name
        before={old_name:{'identity':o.identity(self.fx.path)},old_name+'-wal':None,old_name+'-shm':None}
        with patch.object(o,'holder_audit',return_value=(before,{})), \
             patch.object(o,'subject_files',return_value=(before,set())), \
             patch.object(o.shutil,'disk_usage',return_value=SimpleNamespace(free=10_000_000_000)), \
             patch.object(o.os,'fchown'):
            counter=o.sync_counters(self.context)
            published=o.publish(self.context)
        self.assertEqual(1,counter['changedRows'])
        self.assertEqual(approved_sha,self.a['qualifiedInputSha256'])
        self.assertNotEqual(approved_sha,published['sha256'])
        self.assertEqual(approved_sha,published['preMigrationInput']['baseSha256'])
        active=self.root/Path(future).name
        self.assertEqual(working.read_bytes(),active.read_bytes())
        self.assertNotEqual(o.identity(working)[:2],o.identity(active)[:2])
        state=sqlite3.connect(working)
        self.assertEqual(99,state.execute('SELECT max(version) FROM finance_schema_migrations').fetchone()[0]);state.close()
        value=release_receipt(self.request)
        value.update(preMigrationInput=published['preMigrationInput'],
            selectedFile=dict(path=future,device=self.request['subjectDevice'],
                inode=active.stat().st_ino,bytes=active.stat().st_size,sha256=published['sha256']),
            sevenGovInfoNativeMetadataSha256=self.a['sevenGovInfoNativeMetadataSha256'],
            qualifiedScopeSha256=self.a['qualifiedScopeSha256'])
        d.validate_cutover_receipt(json.dumps(value).encode(),self.request,HASH,'prepared')


class PredecessorCommittedWriteTests(unittest.TestCase):
    setUp = NativeScopeTests.setUp
    subjects = NativeScopeTests.subjects
    change_scope = NativeScopeTests.change_scope

    def phase(self, phase):
        self.context['phase']=phase; self.host['phase']=phase
        self.host.update(sourceFileIdentity=o.identity(self.fx.path),selectedFileIdentity=o.identity(self.selected),
                         subjectFileIdentities=self.subjects())
        (self.folder/('corporate-cutover-'+phase+'-host-audit.json')).write_bytes(o.encoded(self.host))

    def committed_target(self):
        target=sqlite3.connect(self.selected)
        target.execute('INSERT INTO finance_schema_migrations VALUES(100)')
        target.execute("INSERT INTO eodhd_action_revisions VALUES('new','committed revision')")
        target.execute("INSERT INTO eodhd_action_events VALUES('new','event','committed body')")
        target.execute("UPDATE sqlite_sequence SET seq=25 WHERE name='research_operational_incidents'")
        target.commit(); target.close()

    def test_same_file_reopen_preserves_actual_committed_action_body_and_advanced_counter(self):
        self.committed_target(); self.phase('rollback')
        before=o.reconcile(self.context)
        self.assertEqual(before['activeNativeSequenceCounters'],[['acquisitions',1],['research_operational_incidents',25]])
        self.assertEqual([1,1],[row['rows'] for row in before['actionTables']])
        original=o.identity(self.selected)[:2]
        db=sqlite3.connect(self.selected);db.execute('SELECT body FROM eodhd_action_events').fetchall();db.close()
        self.phase('recovered'); after=o.reconcile(self.context)
        self.assertEqual(before['committedStateSha256'],after['committedStateSha256'])
        self.assertEqual(original,o.identity(self.selected)[:2])

    def test_same_count_changed_committed_action_body_is_not_accepted(self):
        self.committed_target(); self.phase('rollback');o.reconcile(self.context)
        db=sqlite3.connect(self.selected);db.execute("UPDATE eodhd_action_events SET body='different'");db.commit();db.close()
        self.phase('recovered')
        with self.assertRaisesRegex(RuntimeError,'PredecessorCommittedWritesChanged'):o.reconcile(self.context)
        self.assertFalse((self.folder/'corporate-cutover-recovered-scoped-reconciliation.json').exists())

    def test_native_counter_regression_is_not_accepted_after_migration(self):
        self.committed_target(); db=sqlite3.connect(self.selected)
        db.execute("UPDATE sqlite_sequence SET seq=1 WHERE name='research_operational_incidents'");db.commit();db.close()
        self.phase('rollback')
        with self.assertRaisesRegex(RuntimeError,'CounterRegressed'):o.reconcile(self.context)


class StoppedSourceInventoryTests(unittest.TestCase):
    def setUp(self):
        import test_finance_eodhd_delta_scope as inventory_fixture
        self.fx=inventory_fixture.EodhdScopeTests();self.fx.setUp();self.addCleanup(self.fx.tearDown)
        self.collector=inventory_fixture.scope
        self.root=self.fx.path.parent
        self.package=self.root/'source-result.json'
        self.value=dict(format='finance-eodhd-scope-source-v1',status='SCOPE_CAPTURED',result=dict(currentInventory=self.fx.baseline))
        self.package.write_bytes(json.dumps(self.value,separators=(',',':'),ensure_ascii=True).encode())
        code=(o.DIAGNOSTICS/'finance-eodhd-delta-scope.py').read_bytes()
        contract={'parentKeys':self.collector.PARENTS,'stateColumns':self.collector.STATES}
        self.proof=dict(collectorPath='scripts/diagnostics/finance-eodhd-delta-scope.py',
            collectorSha256=hashlib.sha256(code).hexdigest(),packagePath=str(self.package),
            packageSha256=hashlib.sha256(self.package.read_bytes()).hexdigest(),
            inventoryFieldPath=['result','currentInventory'],
            inventorySha256=hashlib.sha256(self.collector.encoded(self.fx.baseline)).hexdigest(),
            queryContract=contract,queryContractSha256=hashlib.sha256(json.dumps(contract,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest())
        self.scope={'sourceInventory':self.proof}
        self.context={'receipts':SimpleNamespace(read_owned=lambda path,*args:Path(path).read_bytes(),decode=r.decode)}
        p=patch.object(o,'ALLOWED_INPUT_ROOT',self.root);p.start();self.addCleanup(p.stop)
    def invoke(self):return o.source_inventory(self.context,self.scope,self.fx.path)
    def test_exact_captured_source_inventory_matches_with_wal_and_no_body_sql_or_writes(self):
        paths=[self.fx.path,Path(str(self.fx.path)+'-wal')]
        before=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
        result=self.invoke()
        self.assertEqual(result['capturedSha256'],result['stoppedSha256'])
        self.assertFalse(result['bodyTablesRead']);self.assertTrue(result['writerStopVerified'])
        self.assertEqual(before,[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths])
    def test_new_parent_after_capture_requires_manual_review(self):
        self.fx.writer.execute("INSERT INTO revisions(revision_id) VALUES('new-after-capture')");self.fx.writer.commit()
        with self.assertRaisesRegex(RuntimeError,'StoppedSourceInventoryChanged'):self.invoke()
    def test_changed_existing_state_header_requires_manual_review(self):
        self.fx.writer.execute("UPDATE research_runs SET state='Pending'");self.fx.writer.commit()
        with self.assertRaisesRegex(RuntimeError,'StoppedSourceInventoryChanged'):self.invoke()
    def test_missing_inventory_or_changed_collector_is_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'ProofRequired'):o.source_inventory(self.context,{},self.fx.path)
        self.proof['collectorSha256']='f'*64
        with self.assertRaisesRegex(RuntimeError,'CollectorChanged'):self.invoke()
    def test_unknown_capture_cannot_be_relabelled_as_pass(self):
        self.value['status']='UNKNOWN';self.package.write_bytes(json.dumps(self.value).encode())
        self.proof['packageSha256']=hashlib.sha256(self.package.read_bytes()).hexdigest()
        with self.assertRaisesRegex(RuntimeError,'CaptureIncomplete'):self.invoke()
    def test_changed_package_and_query_contract_are_rejected(self):
        original=self.proof['packageSha256'];self.proof['packageSha256']='f'*64
        with self.assertRaisesRegex(RuntimeError,'PackageChanged'):self.invoke()
        self.proof['packageSha256']=original;self.proof['queryContract']={'different':'contract'}
        with self.assertRaisesRegex(RuntimeError,'QueryContractChanged'):self.invoke()
    def test_capture_inventory_hash_and_tuple_json_roundtrip_are_checked(self):
        self.proof['inventorySha256']='f'*64
        with self.assertRaisesRegex(RuntimeError,'CapturedDigestChanged'):self.invoke()


class CounterSafetyTests(unittest.TestCase):
    setUp=NativeScopeTests.setUp
    subjects=NativeScopeTests.subjects
    change_scope=NativeScopeTests.change_scope
    working_input=CounterReconciliationTests.working_input
    def test_native_counter_regression_is_not_a_generic_repair(self):
        working=self.working_input(25)
        before=working.read_bytes()
        with self.assertRaisesRegex(RuntimeError,'NativeCounterRegressionRequiresReview'):o.sync_counters(self.context)
        self.assertEqual(before,working.read_bytes())
        self.assertFalse((self.folder/'corporate-cutover-counter-intent.json').exists())
    def test_unknown_incumbent_lease_prevents_working_input_write(self):
        working=self.working_input(1);before=working.read_bytes()
        self.fx.writer.execute("INSERT INTO finance_scientific_lease VALUES(1,'UNKNOWN')");self.fx.writer.commit()
        with self.assertRaisesRegex(RuntimeError,'IncumbentScientificLeaseOwnershipRequiresReview'):o.sync_counters(self.context)
        self.assertEqual(before,working.read_bytes())
        self.assertFalse((self.folder/'corporate-cutover-counter-intent.json').exists())


class ProducedInventoryContractTests(unittest.TestCase):
    def setUp(self):
        import test_finance_eodhd_scope_readonly_transport as actual
        self.fx=actual.EodhdScopeTransportTests();self.fx.setUp();self.addCleanup(self.fx.tearDown)
        self.receipt=self.fx.run_transport()
        self.assertTrue(Path(self.receipt['sourceInventory']['collectorPath']).is_absolute())
        self.scope={'sourceInventory':copy.deepcopy(self.receipt['sourceInventory'])}
        self.context={'receipts':SimpleNamespace(read_owned=lambda path,*args:Path(path).read_bytes(),decode=r.decode)}
        p=patch.object(o,'ALLOWED_INPUT_ROOT',self.fx.root);p.start();self.addCleanup(p.stop)
    def invoke(self):return o.source_inventory(self.context,self.scope,self.fx.fixture.path)
    def test_real_transport_receipt_is_consumed_without_path_normalization(self):
        result=self.invoke()
        self.assertEqual('sha256:'+self.receipt['sourceInventory']['inventorySha256'],result['stoppedSha256'])
        self.assertEqual(result['capturedSha256'],result['stoppedSha256'])
    def test_absolute_provenance_path_is_never_an_execution_path(self):
        path=self.fx.root/'finance-eodhd-delta-scope.py'
        path.write_text('raise RuntimeError("MUST_NOT_EXECUTE_PROVENANCE_PATH")')
        self.scope['sourceInventory']['collectorPath']=str(path)
        self.assertTrue(self.invoke()['writerStopVerified'])
    def test_wrong_local_code_sha_and_relative_path_injection_are_rejected(self):
        self.scope['sourceInventory']['collectorSha256']='f'*64
        with self.assertRaisesRegex(RuntimeError,'CollectorChanged'):self.invoke()
        self.scope['sourceInventory']=copy.deepcopy(self.receipt['sourceInventory'])
        self.scope['sourceInventory']['collectorPath']='../../scripts/diagnostics/finance-eodhd-delta-scope.py'
        with self.assertRaisesRegex(RuntimeError,'ContractInvalid'):self.invoke()
