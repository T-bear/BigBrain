#!/usr/bin/env python3
"""Trusted host only; explicit publication of a previously verified WIKI export.

No Docker, provider, scheduler, privilege escalation, deletion or overwrite path.
The expected manifest digest must come from the authorized export receipt, not the
untrusted export directory. OS/mount isolation (separately installed) owns H5.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import uuid


def digest(data):
    return 'sha256:' + hashlib.sha256(data).hexdigest()


def open_directory(path, protected=False):
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('Absolute canonical directory required')
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            if protected and (info.st_uid not in (0, os.getuid()) or
                              (info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX)):
                raise ValueError('Untrusted archive ancestor')
        info = os.fstat(fd)
        if protected and (info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700):
            raise ValueError('Archive must be pre-provisioned for publisher only (0700)')
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_regular(directory, name, limit):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
            raise ValueError('Expected bounded regular unaliased export')
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError('Export exceeds bound')
        return data


def publish(source, archive, backup_id, expected_manifest_sha256):
    if not re.fullmatch(r'finance-backup-[0-9a-f]{16}', backup_id):
        raise ValueError('Invalid backup ID')
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', expected_manifest_sha256):
        raise ValueError('Trusted manifest digest required')
    source_fd = open_directory(source)
    try:
        manifest_name, data_name = backup_id + '.manifest.json', backup_id + '.data.json'
        manifest_bytes = read_regular(source_fd, manifest_name, 4 * 1024 * 1024)
        if digest(manifest_bytes) != expected_manifest_sha256:
            raise ValueError('Manifest differs from trusted export receipt')
        manifest = json.loads(manifest_bytes)
        if (manifest['backupId'] != backup_id or manifest['status'] != 'Complete' or
                manifest['schemaVersion'] != 'finance-provider-backup-v1' or
                len(manifest['artifacts']) != 1 or not manifest['sources'] or not manifest['revisions']):
            raise ValueError('Incomplete or unsupported manifest')
        # This publisher does not acquire rights or enable restricted-copy workflows.
        for policy in manifest['sources']:
            if (policy['provider'] != 'NASDAQ-WIKI' or policy['rightsClass'] != 'PublicDomain' or
                    policy['backupEligibility'] != 0 or not policy['restoreEligible'] or
                    policy['retentionClass'] != 'Indefinite' or policy['deletionRequirement'] != 'None' or
                    policy.get('deletionDeadlineUtc') is not None):
                raise ValueError('Only explicitly verified public-domain WIKI exports supported')
        if any(r['provider'] != 'NASDAQ-WIKI' for r in manifest['revisions']):
            raise ValueError('Restricted or unknown revision')
        artifact = manifest['artifacts'][0]
        if artifact['path'] != data_name:
            raise ValueError('Artifact path mismatch')
        data = read_regular(source_fd, data_name, 256 * 1024 * 1024)
        if (len(data) != artifact['bytes'] or digest(data) != artifact['sha256'] or
                artifact['sha256'] != manifest['contentFingerprint']):
            raise ValueError('Artifact integrity mismatch')
        payload = json.loads(data)
        if (payload['schemaVersion'] != manifest['schemaVersion'] or
                payload['revisions'] != manifest['revisions'] or
                len(payload['observations']) != sum(r['observationCount'] for r in manifest['revisions'])):
            raise ValueError('Payload identity mismatch')
        archive_fd = open_directory(archive, protected=True)
        try:
            if (os.fstat(source_fd).st_dev, os.fstat(source_fd).st_ino) == (os.fstat(archive_fd).st_dev, os.fstat(archive_fd).st_ino):
                raise ValueError('Export and archive must be separate')
            # Existing copies, including partial publications, are never touched.
            for name in (data_name, manifest_name):
                try:
                    os.stat(name, dir_fd=archive_fd, follow_symlinks=False)
                except FileNotFoundError:
                    continue
                raise FileExistsError('Existing archive entry; operator reconciliation required')
            for name, content in ((data_name, data), (manifest_name, manifest_bytes)):
                staging = '.staging-' + uuid.uuid4().hex + '.tmp'
                fd = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o400, dir_fd=archive_fd)
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                # Atomic no-replace publication; readers never see a partial manifest.
                os.link(staging, name, src_dir_fd=archive_fd, dst_dir_fd=archive_fd,
                        follow_symlinks=False)
                os.fsync(archive_fd)
                os.unlink(staging, dir_fd=archive_fd)  # only this invocation's own scratch
                os.fsync(archive_fd)
            # On interruption, preserve partial files. No automatic cleanup/retry.
        finally:
            os.close(archive_fd)
    finally:
        os.close(source_fd)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export-directory', required=True)
    parser.add_argument('--archive-directory', required=True)
    parser.add_argument('--backup-id', required=True)
    parser.add_argument('--trusted-manifest-sha256', required=True)
    args = parser.parse_args()
    publish(args.export_directory, args.archive_directory, args.backup_id, args.trusted_manifest_sha256)
