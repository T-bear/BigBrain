"""Host publisher fixtures: temporary synthetic files only; never real archives."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('archive', ROOT / 'scripts/finance-archive-publish.py')
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


class ArchivePublishTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source, self.target = self.root / 'export', self.root / 'protected'
        self.source.mkdir(mode=0o700)
        self.target.mkdir(mode=0o700)
        # This sandbox maps root-owned ancestors to nobody. Model ONLY these two
        # ancestor owners as root; all mode/link/leaf checks and I/O stay real.
        # This is not runtime UID/mount isolation evidence.
        ancestor_ids = {(p.stat().st_dev, p.stat().st_ino) for p in (Path('/'), Path('/tmp'))}
        real_fstat = os.fstat

        def mapped_ancestor(fd):
            info = real_fstat(fd)
            if info.st_uid == 65534 and (info.st_dev, info.st_ino) in ancestor_ids:
                values = list(info); values[4] = 0
                return os.stat_result(values)
            return info

        patcher = mock.patch.object(archive.os, 'fstat', side_effect=mapped_ancestor)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.backup_id = 'finance-backup-' + 'a' * 16
        self.data_name, self.manifest_name = self.backup_id + '.data.json', self.backup_id + '.manifest.json'
        revision = {'revisionId': 'synthetic', 'provider': 'NASDAQ-WIKI', 'product': 'PRICES',
                    'policy': 'fixture', 'checksum': 'fixture', 'observationCount': 1,
                    'coverageFrom': '2016-01-01', 'coverageTo': '2016-01-01'}
        self.payload = {'schemaVersion': 'finance-provider-backup-v1', 'revisions': [revision],
                        'observations': [{'revision_id': 'synthetic'}], 'tables': [],
                        'featureRevisionIds': [], 'backtestRunIds': [], 'robustnessEvaluationIds': []}
        data = json.dumps(self.payload).encode()
        (self.source / self.data_name).write_bytes(data)
        self.manifest = {'backupId': self.backup_id, 'createdAtUtc': '2026-11-28T00:00:00Z',
                         'bigBrainVersion': 'synthetic', 'schemaVersion': 'finance-provider-backup-v1',
                         'status': 'Complete', 'revisions': [revision], 'sources': [{
                             'provider': 'NASDAQ-WIKI', 'product': 'PRICES', 'rightsClass': 'PublicDomain',
                             'retentionClass': 'Indefinite', 'deletionRequirement': 'None',
                             'deletionDeadlineUtc': None, 'backupEligibility': 0, 'restoreEligible': True}],
                         'artifacts': [{'path': self.data_name, 'bytes': len(data), 'sha256': archive.digest(data)}],
                         'contentFingerprint': archive.digest(data), 'featureRevisionIds': [],
                         'backtestRunIds': [], 'robustnessEvaluationIds': []}
        self.write_manifest()

    def write_manifest(self):
        content = json.dumps(self.manifest).encode()
        (self.source / self.manifest_name).write_bytes(content)
        self.receipt = archive.digest(content)

    def publish(self):
        archive.publish(self.source, self.target, self.backup_id, self.receipt)

    def test_exact_manifest_and_payload_preserved_and_repeat_cannot_overwrite(self):
        before = {p.name: p.read_bytes() for p in self.source.iterdir()}
        self.publish()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.target.iterdir()})
        for p in self.target.iterdir():
            self.assertEqual(0o400, p.stat().st_mode & 0o777)
            self.assertEqual(1, p.stat().st_nlink)
        with self.assertRaises(FileExistsError):
            self.publish()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.source.iterdir()})

    def test_tampering_and_missing_trusted_receipt_fail_before_archive_write(self):
        (self.source / self.data_name).write_bytes(b'corrupted')
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual([], list(self.target.iterdir()))
        self.receipt = ''
        with self.assertRaises(ValueError):
            self.publish()

    def test_restricted_unknown_incomplete_and_path_traversal_are_not_published(self):
        for change in (
            lambda: self.manifest.update(status='Staging'),
            lambda: self.manifest['sources'][0].update(provider='EODHD', backupEligibility=1),
            lambda: self.manifest['sources'][0].update(rightsClass='Unknown'),
            lambda: self.manifest['revisions'][0].update(provider='EODHD'),
            lambda: self.manifest['artifacts'][0].update(path='../outside'),
            lambda: self.manifest.update(schemaVersion='unknown'),
        ):
            original = json.loads(json.dumps(self.manifest))
            change(); self.write_manifest()
            with self.assertRaises(ValueError):
                self.publish()
            self.assertEqual([], list(self.target.iterdir()))
            self.manifest = original

    def test_links_and_public_archive_permissions_rejected(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.target, target_is_directory=True)
        with self.assertRaises(OSError):
            archive.publish(self.source, alias, self.backup_id, self.receipt)
        self.target.chmod(0o755)
        with self.assertRaises(ValueError):
            self.publish()
        self.target.chmod(0o700)
        data = self.source / self.data_name
        outside = self.root / 'outside'
        data.rename(outside); data.symlink_to(outside)
        with self.assertRaises(OSError):
            self.publish()
        data.unlink(); os.link(outside, data)
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual([], list(self.target.iterdir()))

    def test_failed_manifest_publication_keeps_data_and_partial_scratch_without_complete(self):
        real_link = os.link

        def fail_manifest(source, destination, **kwargs):
            if destination == self.manifest_name:
                raise OSError('synthetic interruption')
            return real_link(source, destination, **kwargs)

        with mock.patch.object(archive.os, 'link', side_effect=fail_manifest):
            with self.assertRaises(OSError):
                self.publish()
        self.assertTrue((self.target / self.data_name).exists())
        self.assertFalse((self.target / self.manifest_name).exists())
        self.assertEqual(1, len(list(self.target.glob('.staging-*'))))
        with self.assertRaises(FileExistsError):
            self.publish()


if __name__ == '__main__':
    unittest.main()
