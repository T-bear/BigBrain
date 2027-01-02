"""Offline PR145 cutover integration: synthetic files/DBs, simulated Docker/root custody."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_standard_deployment as standard

d, REV, OLD, NEW = standard.d, standard.REV, standard.OLD, standard.NEW
NEW_PATH = '/finance-data/eodhd-qualified-' + 'a' * 16 + '.db'
HASH = 'sha256:' + 'b' * 64
READBACK = dict(runId='backtest-'+'a'*16,checksum=HASH)
# Boolean-only configuration observed by the parent; no runtime access in tests.
ACTUAL_ENV = {
    'Finance__ResearchScheduler__Enabled': 'true',
    'Finance__ResearchScheduler__WikiHistorical__Enabled': 'true',
    'Finance__ResearchScheduler__EtfHistorical__Enabled': 'true',
    'Finance__ResearchOperations__MaintenancePaused': 'false',
    'Finance__Eodhd__Enabled': 'true', 'Finance__Fred__Enabled': 'false',
    'Finance__ObservationRuntime__Enabled': 'true',
    'Finance__AlpacaDailyObservation__Enabled': 'true',
}
SCHEDULER_KEYS = ('Finance__ResearchScheduler__Enabled',
    'Finance__ResearchScheduler__WikiHistorical__Enabled',
    'Finance__ResearchScheduler__EtfHistorical__Enabled')



def authority():
    return dict(version=1, revision=REV, priorRevision=d.CORPORATE_ACTION_AUTHORITY_BASE,
        priorImage=d.CORPORATE_ACTION_PRIOR_IMAGE, operator='Synthetic operator',
        ownerApprovalSha256=HASH, oldDatabasePath=d.CORPORATE_ACTION_OLD_PATH,
        newDatabasePath=NEW_PATH, qualifiedInputSha256=HASH, qualifiedInputBytes=4096,
        isolatedRestoreProofSha256=HASH, currentBinaryRollbackProofSha256=HASH,
        sevenGovInfoNativeMetadataSha256=HASH, qualifiedScopeSha256=HASH,
        bootProjectDirectory='/home/enigma/BigBrain/apps/bigbrain', bootBaselineSha256=HASH,
        qualifiedInputPath='/home/enigma/.local/state/qualified/input.db',
        qualifiedScopePath='/home/enigma/.local/state/qualified/scope.json',
        nativeGovInfoPackagePath='/home/enigma/.local/state/qualified/govinfo.json',
        operatorCodeSha256=dict.fromkeys(('finance-corporate-cutover-operator.py',
            'finance-corporate-cutover-receipt.py', 'finance-govinfo-native-export.py'), HASH))


def recovery_input(value=None):
    value = value or authority()
    return dict(path=value['qualifiedInputPath'],identity=[d.os.makedev(8,2),501,4096,100,100],
                bytes=4096,sha256=HASH,baseSha256=value['qualifiedInputSha256'],sequenceReceiptSha256=HASH)


def receipt(request, phase='prepared'):
    value = dict(version=1, requestSha256=HASH, phase=phase,
        checks=dict.fromkeys(d.CORPORATE_ACTION_CUTOVER_CHECKS, True),
        originalFilesSha256=HASH, schemaVersion=99 if phase == 'prepared' else 100,
        leaseRows=0, holders=[], auditErrors=[], sourceScopedResearchSha256=HASH,
        qualifiedScopedResearchSha256=HASH, qualifiedScopeSha256=HASH,
        reconciliationSha256=HASH, sevenGovInfoNativeMetadataSha256=HASH,
        persistentMappingSha256=HASH,
        selectedFile=dict(path=NEW_PATH, device='8:2', inode=101, bytes=4096, sha256=HASH),
        preMigrationInput=recovery_input(request.get('authority') if isinstance(request,dict) else None),
        readback=READBACK,committedStateSha256=HASH,sourceInventorySha256=HASH)
    return value


class ContractTests(unittest.TestCase):
    def validate(self, value, phase='prepared', identity=None):
        request = dict(authority=authority(), subjectDevice='8:2')
        return d.validate_cutover_receipt(json.dumps(value).encode(), request, HASH, phase, identity)

    def test_exact_authority_and_complete_phase_receipts(self):
        value = authority()
        self.assertEqual(d.validate_cutover_authority(json.dumps(value).encode(), REV), value)
        self.validate(receipt({}))
        for phase in ('migrated', 'rollback', 'recovered'):
            value = receipt({}, phase)
            value['selectedFile']['sha256'] = 'sha256:' + 'c' * 64
            self.validate(value, phase, ('8:2', 101))

    def test_all_authority_fields_required_and_wrong_bindings_rejected(self):
        original = authority()
        for key in original:
            value = copy.deepcopy(original); del value[key]
            with self.subTest(key=key), self.assertRaises(d.Blocked):
                d.validate_cutover_authority(json.dumps(value).encode(), REV)
        for key, value in (('revision', 'f' * 40), ('priorRevision', 'f' * 40),
                           ('priorImage', 'sha256:' + 'f' * 64), ('newDatabasePath', d.CORPORATE_ACTION_OLD_PATH),
                           ('newDatabasePath', '/finance-data/../original.db'),
                           ('oldDatabasePath', '/somewhere.db'), ('qualifiedInputBytes', True),
                           ('qualifiedInputBytes', 0), ('ownerApprovalSha256', 'UNKNOWN'),
                           ('currentBinaryRollbackProofSha256', None), ('operator', ''),
                           ('bootProjectDirectory', '/other'), ('qualifiedScopeSha256', 'UNKNOWN')):
            changed = copy.deepcopy(original); changed[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(d.Blocked):
                d.validate_cutover_authority(json.dumps(changed).encode(), REV)

    def test_each_missing_false_or_truthy_check_rejected(self):
        for key in receipt({}):
            value = receipt({}); del value[key]
            with self.subTest(key=key), self.assertRaises(d.Blocked): self.validate(value)
        for key in d.CORPORATE_ACTION_CUTOVER_CHECKS:
            for replacement in (None, False, 1, 'true'):
                value = receipt({})
                if replacement is None: del value['checks'][key]
                else: value['checks'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(d.Blocked):
                    self.validate(value)

    def test_wrong_schema_holder_unknown_gap_scope_metadata_or_data_rejected(self):
        for key, replacement in (('schemaVersion', 100), ('schemaVersion', True),
                                 ('leaseRows', 1), ('holders', [44]), ('auditErrors', ['UNKNOWN']),
                                 ('requestSha256', 'sha256:' + 'f' * 64),
                                 ('sourceScopedResearchSha256', 'sha256:' + 'f' * 64),
                                 ('qualifiedScopeSha256', 'sha256:' + 'f' * 64),
                                 ('sevenGovInfoNativeMetadataSha256', 'sha256:' + 'f' * 64)):
            value = receipt({}); value[key] = replacement
            with self.subTest(key=key), self.assertRaises(d.Blocked): self.validate(value)
        for key, replacement in (('path', d.CORPORATE_ACTION_OLD_PATH), ('device', '0:84'),
                                  ('inode', True), ('bytes', 4097), ('sha256', 'sha256:' + 'f' * 64)):
            value = receipt({}); value['selectedFile'][key] = replacement
            with self.subTest(key=key), self.assertRaises(d.Blocked): self.validate(value)

    def test_migrated_and_rollback_preserve_inode_not_pre_migration_hash(self):
        for phase in ('migrated', 'rollback', 'recovered'):
            value = receipt({}, phase)
            value['selectedFile'].update(sha256='sha256:' + 'c' * 64, bytes=8192)
            self.validate(value, phase, ('8:2', 101))
            for identity in (None, ('8:2', 102), ('8:3', 101)):
                with self.subTest(phase=phase, identity=identity), self.assertRaises(d.Blocked):
                    self.validate(value, phase, identity)

    def test_duplicate_or_malformed_json_is_rejected(self):
        for body in (b'{"version":1,"version":1}', b'{', b'[]', b'null'):
            with self.subTest(body=body), self.assertRaises(d.Blocked):
                d.validate_cutover_authority(body, REV)

    def test_finance_volume_cannot_be_shadowed_or_aliased(self):
        volume = dict(Type='volume', Name=d.PROJECT + '_finance-market-data',
                      Destination='/finance-data', Source='/synthetic/finance', RW=True)
        self.assertEqual(d.cutover_finance_mount({'Mounts': [volume]}), volume)
        for destination, source in (('/finance-data/eodhd-market-memory.db', '/other'),
                                    (NEW_PATH, '/other'), (NEW_PATH + '-wal', '/other'),
                                    (NEW_PATH + '-shm', '/other'), ('/finance-data/nested', '/other'),
                                    ('/', '/other'), ('/elsewhere', '/synthetic/finance'),
                                    ('/elsewhere', '/synthetic'), ('/elsewhere', '/synthetic/finance/nested')):
            with self.subTest(destination=destination, source=source), self.assertRaises(d.Blocked):
                d.cutover_finance_mount({'Mounts': [volume, dict(Type='bind', Destination=destination, Source=source)]})

    def test_database_path_only_on_both_configs_and_ambiguous_alias_rejected(self):
        config = {'services': {'api': {'environment': {'Finance__Eodhd__DatabasePath': d.CORPORATE_ACTION_OLD_PATH,
                                                      'Unrelated': 'keep'}},
                                'web': {'image': OLD}}}
        changed = d.cutover_mapping(config, NEW_PATH)
        self.assertEqual(changed['services']['api']['environment'], {
            'Finance__Eodhd__DatabasePath': NEW_PATH, 'Unrelated': 'keep'})
        self.assertEqual(config['services']['api']['environment']['Finance__Eodhd__DatabasePath'],
                         d.CORPORATE_ACTION_OLD_PATH)
        self.assertEqual(changed['services']['web'], config['services']['web'])
        with self.assertRaises(d.Blocked):
            d.cutover_environment({'Finance__Eodhd__DatabasePath': 'a', 'Finance:Eodhd:DatabasePath': 'a'}, NEW_PATH)

    def test_temporary_start_disables_research_and_ingress_without_permanent_settings_change(self):
        original = {**ACTUAL_ENV, 'Finance__Eodhd__DatabasePath': NEW_PATH, 'Unrelated': 'keep'}
        paused = d.cutover_maintenance_environment(original)
        self.assertEqual(original['Finance__Eodhd__Enabled'], 'true')
        self.assertEqual(paused['Finance__Eodhd__Enabled'], 'false')
        for key in SCHEDULER_KEYS:
            self.assertEqual(original[key], 'true')
            self.assertEqual(paused[key], 'false')
        self.assertEqual(paused['Finance__ObservationRuntime__Enabled'], 'false')
        self.assertEqual(paused['Finance__AlpacaDailyObservation__Enabled'], 'true')
        self.assertEqual(paused['Finance__RecurringLocalReasoner__Enabled'], 'false')
        self.assertEqual(paused['Finance__ResearchOperations__MaintenancePaused'], 'true')
        self.assertEqual(paused['Finance__Datasets__OwnerDropDirectory'], '/proc/finance-pr145-owner-drop-disabled')
        self.assertEqual(paused['Finance__Eodhd__DatabasePath'], NEW_PATH)
        self.assertEqual(paused['Unrelated'], 'keep')

    def test_actual_default_boot_model_changes_api_only_and_cannot_rebuild(self):
        before = dict(name=d.PROJECT, services={'api': {'image': OLD, 'build': {}},
                                                'web': {'image': OLD}, 'other': {'image': OLD}})
        expected = dict(image=NEW, pull_policy='never', environment={'Finance__Eodhd__DatabasePath': NEW_PATH})
        after = copy.deepcopy(before); after['services']['api'] = expected
        d.validate_cutover_persistent_mapping(before, after, expected)
        for field in ('build', 'pull_policy', 'environment'):
            changed = copy.deepcopy(after)
            if field == 'build': changed['services']['api']['build'] = {}
            elif field == 'pull_policy': changed['services']['api'][field] = 'always'
            else: changed['services']['api'][field] = {}
            with self.subTest(field=field), self.assertRaises(d.Blocked):
                d.validate_cutover_persistent_mapping(before, changed, expected)
        changed = copy.deepcopy(after); changed['services']['other']['image'] = NEW
        with self.assertRaises(d.Blocked):
            d.validate_cutover_persistent_mapping(before, changed, expected)


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fx = standard.StandardTests(); self.fx.setUp(); self.addCleanup(self.fx.tearDown)
        self.dep = self.fx.dep
        self.dep.finance_latency_release = self.dep.finance_operational_release = True
        self.dep.release_roles = ('api',)
        self.dep.finance_corporate_actions_cutover = self.fx.state / 'authority.json'
        self.dep.overview_digest = 'sha256:' + 'd' * 64
        self.started_environments = []
        self.dep.images['web'] = OLD
        for table in (self.dep.originals,self.fx.runtime):
            for role in ('api','web'):table[role]['HostConfig']['RestartPolicy']={'Name':'unless-stopped','MaximumRetryCount':0}
        self.dep.other_snapshot['web'] = (OLD, d.fingerprint(self.fx.runtime['web']), True, 'original')
        for table in (self.dep.originals, self.fx.runtime):
            table['web']['State'].update(Pid=321, FinishedAt='not-finished')
        self.dep.release['services']['web']['image'] = OLD
        for table in (self.dep.originals, self.fx.runtime):
            api = table['api']
            api['Config']['Labels']['org.opencontainers.image.revision'] = d.CORPORATE_ACTION_AUTHORITY_BASE
            api['Config']['Env'] = [key+'='+value for key,value in {**ACTUAL_ENV,
                'Finance__Eodhd__DatabasePath':d.CORPORATE_ACTION_OLD_PATH}.items()]
            api['State'].update(Pid=123, FinishedAt='not-finished')
            api['Mounts'].append(dict(Type='volume', Destination='/finance-data',
                Name=d.PROJECT + '_finance-market-data', Source='/synthetic/finance', RW=True))
        self.fx.config['services']['api']['environment'] = {**ACTUAL_ENV,
            'Finance__Eodhd__DatabasePath': d.CORPORATE_ACTION_OLD_PATH}
        self.boot = copy.deepcopy(self.fx.config)
        self.dep.cutover_boot_baseline = self.boot
        value = authority(); value['priorImage'] = OLD
        value['bootBaselineSha256'] = d.cutover_digest(self.boot)
        self.dep.finance_corporate_actions_cutover.write_text(json.dumps(value))
        old_docker = self.fx.docker
        def docker(*args, **kwargs):
            if args[:2] == ('volume', 'inspect') and args[-1] == d.PROJECT + '_finance-market-data':
                return json.dumps([dict(Name=args[-1], Mountpoint='/synthetic/finance', Driver='local', Options=None)]).encode()
            if args[0] == 'start':
                self.fx.calls.append(('docker', args))
                current = next(c for c in self.fx.runtime.values() if c['Id'] == args[-1])
                current['State'].update(Pid=654, Running=True, Status='running', StartedAt='web-restarted')
                return b''
            result = old_docker(*args, **kwargs)
            if args[0] == 'stop':
                current = next(c for c in self.fx.runtime.values() if c['Id'] == args[-1])
                current['State'].update(Pid=0, FinishedAt='clean-stop-' + str(len(self.fx.calls)))
            return result
        old_compose = self.fx.compose
        def compose(path, *args, **kwargs):
            result = old_compose(path, *args, **kwargs)
            if args[0] == 'up':
                service = json.loads(path.read_text())['services']['api']
                self.started_environments.append(copy.deepcopy(service['environment']))
                api = self.fx.runtime['api']
                api['Image'] = service['image']
                api['Config']['Env'] = [k + '=' + v for k, v in service['environment'].items()]
                api['Config']['Labels'] = copy.deepcopy(service.get('labels', {}))
                api['Config']['Labels']['org.opencontainers.image.revision'] = (
                    d.CORPORATE_ACTION_AUTHORITY_BASE if 'rollback' in path.name else REV)
                api['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL] = self.dep.overview_digest
                api['State'].update(Pid=456, FinishedAt='not-finished')
            return result
        def build():
            self.dep.release = d.cutover_mapping(d.release_config(self.fx.config, {'api': NEW, 'web': OLD}), NEW_PATH)
            self.dep.rollback = d.cutover_mapping(d.release_config(self.fx.config, {'api': OLD, 'web': OLD}), NEW_PATH)
            self.dep.cutover_startup_release = copy.deepcopy(self.dep.release)
            self.dep.cutover_startup_release['services']['api']['environment'] = d.cutover_maintenance_environment(
                self.dep.cutover_startup_release['services']['api']['environment'])
            self.dep.cutover_startup_rollback = copy.deepcopy(self.dep.rollback)
            self.dep.cutover_startup_rollback['services']['api']['environment'] = d.cutover_maintenance_environment(
                self.dep.cutover_startup_rollback['services']['api']['environment'])
        self.patches = [
            patch.object(d.sys.stdin, 'isatty', return_value=True),
            patch.object(d.sys.stdout, 'isatty', return_value=True),
            patch.object(d, 'CORPORATE_ACTION_PRIOR_IMAGE', OLD),
            patch.object(d, 'scientific_block_identity', return_value={'device': 1, 'inode': 2, 'mtimeNs': 3}),
            patch.object(d, 'scientific_subject_device', return_value='8:2'),
            patch.object(d, 'root_scientific_receipt', side_effect=lambda path: path.read_bytes()),
            patch.object(self.dep, 'cutover_preserved_input'),
            patch.object(self.dep, 'cutover_readback', side_effect=self.readback),
            patch.object(self.dep, 'cutover_input_preflight', return_value=[1, 2, 4096, 3, 3]),
            patch.object(self.dep, 'cutover_compose_override_supported'),
            patch.object(self.dep, 'cutover_capacity', return_value=10_000_000_000),
            patch.object(self.dep, 'cutover_host_epoch', return_value={'bootId': 'synthetic', 'dockerPid': 1, 'dockerStartedMonotonic': 2}),
            patch.object(self.dep, 'cutover_boot_model', side_effect=lambda: copy.deepcopy(self.boot)),
            patch.object(self.dep, 'source_contract', return_value={
                'mode': 'finance-corporate-actions-source-only', 'priorRevision': d.CORPORATE_ACTION_AUTHORITY_BASE}),
            patch.object(self.dep, 'pending_runs'),
            patch.object(d, 'docker', side_effect=docker),
            patch.object(self.dep, 'compose', side_effect=compose),
            patch.object(self.dep, 'build_images', side_effect=build),
            patch('builtins.input', side_effect=self.operator),
        ]
        for item in self.patches: item.start(); self.addCleanup(item.stop)
        self.change = lambda value, phase: None
        self.missing = None
        self.disconnect = None

    def readback(self, recovery=False):
        environment=dict(x.split('=',1) for x in self.fx.runtime['api']['Config']['Env'])
        for key in SCHEDULER_KEYS:self.assertEqual(environment[key],'false')
        self.assertEqual(environment['Finance__ObservationRuntime__Enabled'],'false')
        # AlpacaDaily is a transport, not a second hosted worker. Runtime=false
        # returns before its worker loop; keep the original transport setting.
        self.assertEqual(environment['Finance__AlpacaDailyObservation__Enabled'],'true')
        self.assertTrue(self.dep.cutover_startup_paused)
        self.assertEqual(self.fx.runtime['api']['Image'], OLD if recovery else NEW)
        self.assertEqual(dict(x.split('=',1) for x in self.fx.runtime['api']['Config']['Env'])[
            'Finance__ResearchOperations__MaintenancePaused'],'true')

    def operator(self, prompt):
        self.assertFalse(self.fx.runtime['api']['State']['Running'])
        self.assertFalse(self.fx.runtime['web']['State']['Running'])
        self.assertEqual(self.fx.runtime['api']['State']['Pid'], 0)
        phase = self.fx.phases()[-1].removeprefix('AWAITING_CORPORATE_CUTOVER_').lower()
        if phase == self.disconnect: raise EOFError('disconnected')
        value = receipt(self.dep.cutover_request, phase)
        value['requestSha256'] = self.dep.cutover_request_hash
        expected = self.dep.rollback if phase in ('rollback','recovered') else self.dep.release
        self.boot['services']['api'] = copy.deepcopy(expected['services']['api'])
        value['persistentMappingSha256'] = d.cutover_digest(self.boot)
        self.change(value, phase)
        if phase != self.missing:
            (self.dep.folder / ('corporate-cutover-' + phase + '.json')).write_text(json.dumps(value))

    def ups(self):
        return [args[-1] for kind, args in self.fx.calls if kind == 'compose' and args[0] == 'up']

    def test_complete_metadata_runs_two_candidate_starts_after_verified_stops(self):
        self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'PASS')
        self.assertEqual(self.ups(), ['api', 'api'])
        self.assertEqual(self.started_environments[0]['Finance__ResearchOperations__MaintenancePaused'], 'true')
        self.assertEqual(self.started_environments[0]['Finance__Eodhd__Enabled'], 'false')
        expected={**ACTUAL_ENV,'Finance__Eodhd__DatabasePath':NEW_PATH}
        self.assertEqual(self.started_environments[1],expected)
        self.assertEqual(self.dep.release['services']['api']['environment'],expected)
        self.assertEqual(self.dep.rollback['services']['api']['environment'],expected)
        self.assertEqual(self.fx.runtime['api']['Image'], NEW)
        self.assertIn('Finance__Eodhd__DatabasePath=' + NEW_PATH, self.fx.runtime['api']['Config']['Env'])
        self.assertEqual(self.fx.runtime['web']['Id'], 'web')
        self.assertEqual(self.fx.runtime['web']['Image'], OLD)
        self.assertTrue(self.fx.runtime['web']['State']['Running'])
        self.assertEqual(self.fx.runtime['web']['State']['StartedAt'], 'web-restarted')
        self.assertEqual(self.dep.cutover_selected_identity, ('8:2', 101))

    def test_missing_terminal_from_start_keeps_original_running_without_mutation(self):
        with patch.object(d.sys.stdin, 'isatty', return_value=False), self.assertRaises(d.Blocked):
            self.dep.execute()
        self.assertIsNone(self.dep.folder)
        self.assertTrue(self.fx.runtime['api']['State']['Running'])
        self.assertFalse(self.fx.calls)

    def test_unclean_web_stop_does_not_stop_api_or_start_any_service(self):
        old_stop = self.dep.stop
        def stop(role, recovery=False):
            if role == 'web': raise d.Blocked('UncleanStop')
            return old_stop(role, recovery)
        with patch.object(self.dep, 'stop', side_effect=stop), self.assertRaises(d.Blocked):
            self.dep.execute()
        self.assertTrue(self.fx.runtime['api']['State']['Running'])
        self.assertTrue(self.fx.runtime['web']['State']['Running'])
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), [])

    def test_capacity_shortfall_is_detected_before_api_web_stop(self):
        with patch.object(self.dep, 'cutover_capacity', return_value=1024), self.assertRaises(d.Blocked):
            self.dep.execute()
        self.assertIsNone(self.dep.folder)
        self.assertTrue(self.fx.runtime['api']['State']['Running'])
        self.assertTrue(self.fx.runtime['web']['State']['Running'])
        self.assertFalse(any(args[0] in ('stop', 'up') for kind, args in self.fx.calls))

    def test_missing_stdout_terminal_from_start_keeps_original_running(self):
        with patch.object(d.sys.stdout, 'isatty', return_value=False), self.assertRaises(d.Blocked):
            self.dep.execute()
        self.assertTrue(self.fx.runtime['api']['State']['Running'])
        self.assertFalse(self.fx.calls)

    def test_missing_prepared_receipt_keeps_original_stopped_without_restart(self):
        self.missing = 'prepared'
        with self.assertRaises(OSError): self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertFalse(self.fx.runtime['api']['State']['Running'])
        self.assertEqual(self.ups(), [])

    def test_disconnect_after_original_stop_requires_manual_review_without_restart(self):
        self.disconnect = 'prepared'
        with self.assertRaises(EOFError): self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), [])
        self.assertFalse(self.fx.runtime['api']['State']['Running'])
        self.assertFalse(self.fx.runtime['web']['State']['Running'])
        self.assertFalse(any(args[0] == 'start' for kind, args in self.fx.calls if kind == 'docker'))

    def test_missing_migration_receipt_keeps_candidate_stopped_without_restart(self):
        self.missing = 'migrated'
        with self.assertRaises(OSError): self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), ['api'])
        self.assertFalse(self.fx.runtime['api']['State']['Running'])

    def test_same_file_binary_rollback_requires_new_root_receipt_and_keeps_writes(self):
        self.fx.fail = ('health', 'api')
        original_wait = self.dep.wait_healthy.side_effect
        def wait(role, image):
            if image == NEW:
                self.fx.databases[0].execute("UPDATE household SET value='committed-after-backup'")
                self.fx.databases[0].commit()
            return original_wait(role, image)
        self.dep.wait_healthy.side_effect = wait
        self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'ROLLED_BACK')
        self.assertEqual(self.ups(), ['api', 'api', 'api'])
        self.assertEqual(self.started_environments[1]['Finance__ResearchOperations__MaintenancePaused'],'true')
        expected={**ACTUAL_ENV,'Finance__Eodhd__DatabasePath':NEW_PATH}
        self.assertEqual(self.started_environments[2],expected)
        self.assertEqual(self.dep.rollback['services']['api']['environment'],expected)
        for paused in self.started_environments[:2]:
            for key in SCHEDULER_KEYS:self.assertEqual(paused[key],'false')
        self.assertEqual(self.fx.runtime['api']['Image'], OLD)
        self.assertIn('Finance__Eodhd__DatabasePath=' + NEW_PATH, self.fx.runtime['api']['Config']['Env'])
        self.assertEqual(self.fx.databases[0].execute('SELECT value FROM household').fetchone()[0],
                         'committed-after-backup')
        self.assertEqual(self.dep.cutover_selected_identity, ('8:2', 101))

    def test_missing_rollback_receipt_does_not_restart_old_api(self):
        self.fx.fail = ('health', 'api'); self.missing = 'rollback'
        with self.assertRaises(OSError): self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), ['api'])
        self.assertFalse(self.fx.runtime['api']['State']['Running'])

    def test_uncertain_candidate_start_never_automatically_restarts_either_api(self):
        self.fx.fail = ('timeout', 'api')
        with self.assertRaises(d.Uncertain): self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), ['api'])

    def test_incomplete_scope_or_govinfo_after_stop_prevents_first_start(self):
        for key in ('qualifiedScopeSha256', 'sevenGovInfoNativeMetadataSha256'):
            def change(value, phase, key=key): value[key] = 'sha256:' + 'f' * 64
            self.change = change
            with self.subTest(key=key), self.assertRaises(d.Blocked): self.dep.execute()
            self.assertEqual(self.ups(), [])
            self.assertFalse(self.fx.runtime['api']['State']['Running'])
            break  # Other mutation is independently covered in ContractTests.

    def test_tty_lost_at_actual_checkpoint_keeps_api_stopped(self):
        actual = self.dep.cutover_checkpoint
        def checkpoint(phase):
            with patch.object(d.sys.stdin, 'isatty', return_value=False):
                actual(phase)
        with patch.object(self.dep, 'cutover_checkpoint', side_effect=checkpoint), self.assertRaises(d.Blocked):
            self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), [])

    def test_missing_recovered_receipt_keeps_predecessor_and_web_stopped(self):
        self.fx.fail = ('health', 'api'); self.missing = 'recovered'
        with self.assertRaises(OSError): self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), ['api','api'])
        self.assertFalse(self.fx.runtime['api']['State']['Running'])
        self.assertFalse(self.fx.runtime['web']['State']['Running'])
        self.assertEqual(self.started_environments[-1]['Finance__ResearchOperations__MaintenancePaused'],'true')

    def test_disconnect_after_predecessor_stop_never_resumes_research(self):
        self.fx.fail = ('health', 'api'); self.disconnect = 'recovered'
        with self.assertRaises(EOFError): self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), ['api','api'])
        self.assertFalse(self.fx.runtime['api']['State']['Running'])
        self.assertFalse(self.fx.runtime['web']['State']['Running'])

    def test_changed_committed_state_after_predecessor_reopen_is_manual(self):
        self.fx.fail = ('health', 'api')
        def change(value, phase):
            if phase == 'recovered': value['committedStateSha256']='sha256:'+'f'*64
        self.change = change
        with self.assertRaisesRegex(d.Blocked,'CommittedWritesChanged'): self.dep.execute()
        self.assertEqual(self.ups(), ['api','api'])
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertFalse(self.fx.runtime['api']['State']['Running'])

    def test_authenticated_readback_failure_stops_paused_predecessor_without_resuming(self):
        self.fx.fail = ('health', 'api')
        with patch.object(self.dep,'cutover_readback',side_effect=d.ReadbackUnknown('ReadbackNativeIdentityMismatch')):
            with self.assertRaises(d.ReadbackUnknown): self.dep.execute()
        self.assertEqual(self.ups(), ['api','api'])
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertFalse(self.fx.runtime['api']['State']['Running'])
        self.assertFalse(self.fx.runtime['web']['State']['Running'])

    def test_automatic_restart_policy_is_rejected_before_service_stop(self):
        for table in (self.dep.originals,self.fx.runtime):
            table['api']['HostConfig']['RestartPolicy']['Name']='always'
        with self.assertRaisesRegex(d.Blocked,'AutomaticRestartPolicy'):self.dep.execute()
        self.assertIsNone(self.dep.folder)
        self.assertFalse(self.fx.calls)
        self.assertTrue(self.fx.runtime['api']['State']['Running'])
        self.assertTrue(self.fx.runtime['web']['State']['Running'])

    def test_all_scheduler_modes_are_off_until_the_migrated_owner_receipt(self):
        def boundary(value,phase):
            if phase=='prepared':self.assertEqual(self.started_environments,[])
            if phase=='migrated':
                self.assertEqual(len(self.started_environments),1)
                for key in SCHEDULER_KEYS:self.assertEqual(self.started_environments[0][key],'false')
                self.assertFalse(self.fx.runtime['api']['State']['Running'])
        self.change=boundary
        self.dep.execute()
        for key in SCHEDULER_KEYS:self.assertEqual(self.started_environments[-1][key],'true')
