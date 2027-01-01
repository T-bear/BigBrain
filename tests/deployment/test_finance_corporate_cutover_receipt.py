"""Offline root receipt assembly; no production files, services or SQL."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_finance_corporate_cutover import d, authority, recovery_input, HASH, NEW_PATH, REV

spec = importlib.util.spec_from_file_location('cutover_receipt',
    d.ROOT / 'scripts/diagnostics/finance-corporate-cutover-receipt.py')
r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)


class ReceiptAssemblyTests(unittest.TestCase):
    def setUp(self):
        self.authority = json.dumps(authority()).encode()
        self.request = dict(version=1, authority=json.loads(self.authority),
            authoritySha256=r.digest(self.authority), startBarrier={'device': 1, 'inode': 2, 'mtimeNs': 3},
            volume={'Name': 'synthetic'}, subjectDevice='8:2',
            files=[p + suffix for p in (d.CORPORATE_ACTION_OLD_PATH, NEW_PATH)
                   for suffix in ('', '-wal', '-shm')])
        self.request_body = json.dumps(self.request).encode()
        selected = dict(path=NEW_PATH, device='8:2', inode=101, bytes=4096, sha256=HASH)
        identity = [os.makedev(8, 2), 101, 4096, 100, 100]
        self.host = dict(version=1, requestSha256=r.digest(self.request_body), phase='prepared',
            coverageComplete=True, writerStopVerified=True, apiStopped=True, webStopped=True,
            holders=[], auditErrors=[], leaseRows=0, startBarrier=self.request['startBarrier'],
            volume=self.request['volume'], files=self.request['files'], apiIdentityVerified=True,
            webIdentityVerified=True, mountOverlaysExcluded=True, selectedFile=selected,
            selectedFileIdentity=identity, sourceFileIdentity=[os.makedev(8, 2), 100, 8192, 90, 90],
            checks=dict.fromkeys(r.HOST_CHECKS, True), originalFilesSha256=HASH,
            schemaVersion=99, persistentMappingSha256=HASH,preMigrationInput=recovery_input())
        self.reconciliation = dict(version=1, requestSha256=r.digest(self.request_body), phase='prepared',
            comparisonComplete=True, writerStopVerified=True, finalProductionReconciliation=True,
            allNativeFieldsCompared=True, qualifiedScopeSha256=HASH,
            sourceScopedResearchSha256=HASH, qualifiedScopedResearchSha256=HASH,
            originalFilesSha256=HASH, isolatedRestoreProofSha256=HASH,
            currentBinaryRollbackProofSha256=HASH, missingRows=0, unexpectedRows=0,
            mismatchedRows=0, unresolvedExclusions=0, qualifiedCopyIdentity=identity,
            sourceCopyIdentity=self.host['sourceFileIdentity'],
            readback=dict(runId='backtest-'+'a'*16,checksum=HASH),committedStateSha256=HASH,
            sourceInventory=dict(writerStopVerified=True,bodyTablesRead=False,capturedSha256=HASH,stoppedSha256=HASH))
        self.govinfo = dict(comparisonComplete=True, nativeMetadataMatch=True, writerStopVerified=True,
            finalProductionReconciliation=True, releaseReceipt=False, packageSha256=HASH,
            qualifiedCopyIdentity=identity,
            tables=[dict(table=name, expectedRows=count, actualRows=count, missingRows=0,
                         unexpectedRows=0, mismatchedRows=0, mismatchedFields=0)
                    for name, count in r.COUNTS.items()])

    def assemble(self):
        return r.assemble(self.request_body, self.authority, self.host, self.reconciliation, self.govinfo, 'prepared')

    def test_complete_scoped_evidence_is_consumable_by_standard_validator(self):
        result = self.assemble()
        d.validate_cutover_receipt(json.dumps(result).encode(), self.request,
                                  r.digest(self.request_body), 'prepared')
        self.assertEqual(result['qualifiedScopeSha256'], HASH)
        self.assertEqual(result['sourceScopedResearchSha256'], result['qualifiedScopedResearchSha256'])
        self.assertNotIn('fullGraphVerified', result)

    def test_existing_unstopped_comparison_cannot_create_a_release_receipt(self):
        self.govinfo.update(writerStopVerified=False, finalProductionReconciliation=False)
        with self.assertRaisesRegex(RuntimeError, 'GovInfoFinalComparisonIncomplete'): self.assemble()

    def test_unstopped_scoped_report_wrong_epoch_or_unresolved_exclusion_rejected(self):
        for key, value in (('writerStopVerified', False), ('finalProductionReconciliation', False),
                           ('allNativeFieldsCompared', False), ('phase', 'migrated'),
                           ('requestSha256', 'sha256:' + 'f' * 64), ('unresolvedExclusions', 1),
                           ('mismatchedRows', 1), ('qualifiedScopeSha256', 'sha256:' + 'f' * 64),
                           ('qualifiedScopedResearchSha256', 'sha256:' + 'f' * 64)):
            old = copy.deepcopy(self.reconciliation); self.reconciliation[key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError): self.assemble()
            self.reconciliation = old

    def test_wrong_govinfo_package_rows_metadata_and_copy_binding_rejected(self):
        for key, value in (('nativeMetadataMatch', False), ('packageSha256', 'sha256:' + 'f' * 64),
                           ('qualifiedCopyIdentity', [1, 2, 3, 4, 5])):
            old = copy.deepcopy(self.govinfo); self.govinfo[key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError): self.assemble()
            self.govinfo = old
        for key, value in (('actualRows', 6), ('missingRows', 1), ('mismatchedFields', ['acquired_at']),
                           ('expectedRows', True)):
            old = copy.deepcopy(self.govinfo); self.govinfo['tables'][0][key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError): self.assemble()
            self.govinfo = old

    def test_unqualified_host_or_incomplete_subject_mounts_rejected(self):
        for key, value in (('coverageComplete', False), ('webStopped', False), ('mountOverlaysExcluded', False),
                           ('holders', [33]), ('auditErrors', ['UNKNOWN']), ('leaseRows', 1),
                           ('files', [NEW_PATH]), ('volume', {'Name': 'other'}),
                           ('selectedFileIdentity', [1, 2, 3, 4, 5])):
            old = copy.deepcopy(self.host); self.host[key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError): self.assemble()
            self.host = old

    def test_authority_cannot_be_substituted_and_duplicate_keys_rejected(self):
        self.authority = json.dumps({**authority(), 'operator': 'someone else'}).encode()
        with self.assertRaises(RuntimeError): self.assemble()
        with self.assertRaises(RuntimeError): r.decode(b'{"version":1,"version":1}')

    def test_receipt_output_is_exclusive_and_never_overwrites_prior_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'receipt.json'
            with patch.object(r.os, 'fchown'):
                r.write_exclusive(output, b'first')
                with self.assertRaises(FileExistsError): r.write_exclusive(output, b'second')
            self.assertEqual(output.read_bytes(), b'first')
            self.assertEqual(output.stat().st_mode & 0o777, 0o640)
