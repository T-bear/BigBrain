#!/usr/bin/env python3
"""PR145 root receipt assembler. No SQL, copy, service control or start-barrier mutation.

Consumes a fresh request-bound root host audit and scoped final reconciliation.
It cannot turn a historical restore or an unstopped GovInfo comparison into a
release receipt. Production use requires the reviewed audit/reconciliation
producers and the owner's separate PR145 approval.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

FIELDS = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns',
          'st_uid', 'st_gid', 'st_mode', 'st_nlink')
CHECKS = {
    'newOwnerApproval', 'exclusiveOperatorWindow', 'allStartPathsBlocked',
    'exclusiveSelectedFilePublication', 'noPendingBackgroundResearchWork',
    'automaticSystemdStartBlocked', 'allAffectedWritersStopped',
    'completeProcessAndFileAudit', 'originalSqliteFilesPreserved',
    'qualifiedInputFullFieldReconciled', 'allSevenGovInfoImportsReconciled',
    'researchHistoryPreserved', 'sameFileRollbackQualified',
    'persistentReleaseAndRollbackMappingsVerified',
}
HOST_CHECKS = {'newOwnerApproval', 'exclusiveOperatorWindow', 'allStartPathsBlocked',
    'exclusiveSelectedFilePublication', 'noPendingBackgroundResearchWork',
    'automaticSystemdStartBlocked', 'allAffectedWritersStopped',
    'completeProcessAndFileAudit', 'originalSqliteFilesPreserved'}
COUNTS = {'macro_candidates': 7, 'macro_revisions': 7, 'macro_observations': 1118}


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, 'DuplicateJsonProperty')
        result[key] = value
    return result


def decode(body):
    return json.loads(body, object_pairs_hook=pairs)


def digest(body):
    return 'sha256:' + hashlib.sha256(body).hexdigest()


def read_owned(path, uid, gid, mode, limit=1_000_000):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == uid and before.st_gid == gid
                and stat.S_IMODE(before.st_mode) == mode
                and 0 < before.st_size <= limit, 'EvidenceCustodyInvalid')
        body = stream.read(limit + 1)
        after, named = os.fstat(stream.fileno()), path.lstat()
        require(len(body) == before.st_size
                and all(getattr(before, k) == getattr(after, k) == getattr(named, k)
                        for k in FIELDS), 'EvidenceChanged')
    return body


def sha(value):
    require(isinstance(value, str), 'DigestInvalid')
    if re.fullmatch('[0-9a-f]{64}', value):
        value = 'sha256:' + value
    require(re.fullmatch(r'sha256:[0-9a-f]{64}', value) is not None, 'DigestInvalid')
    return value


def assemble(request_body, authority_body, host, reconciliation, govinfo, phase):
    require(phase in ('prepared', 'migrated', 'rollback', 'recovered'), 'PhaseInvalid')
    request, authority = decode(request_body), decode(authority_body)
    request_hash = digest(request_body)
    require(request['version'] == 1 and request['authority'] == authority
            and request['authoritySha256'] == digest(authority_body), 'AuthorityBindingChanged')
    for report in (host, reconciliation):
        require(report['version'] == 1 and report['requestSha256'] == request_hash
                and report['phase'] == phase, 'ReportBindingChanged')
    require(host['coverageComplete'] is True and host['writerStopVerified'] is True
            and host['apiStopped'] is True and host['webStopped'] is True
            and host['holders'] == [] and host['auditErrors'] == []
            and host['leaseRows'] == 0 and type(host['leaseRows']) is int
            and host['startBarrier'] == request['startBarrier']
            and host['volume'] == request['volume']
            and host['files'] == request['files']
            and host['apiIdentityVerified'] is True
            and host['webIdentityVerified'] is True
            and host['mountOverlaysExcluded'] is True
            and host['selectedFile']['device'] == request['subjectDevice'],
            'HostAuditIncomplete')
    require(set(host['checks']) == HOST_CHECKS and all(v is True for v in host['checks'].values()),
            'HostChecksIncomplete')
    require(reconciliation['comparisonComplete'] is True
            and reconciliation['writerStopVerified'] is True
            and reconciliation['finalProductionReconciliation'] is True
            and reconciliation['allNativeFieldsCompared'] is True
            and reconciliation['qualifiedScopeSha256'] == authority['qualifiedScopeSha256']
            and reconciliation['sourceScopedResearchSha256'] == reconciliation['qualifiedScopedResearchSha256']
            and reconciliation['originalFilesSha256'] == host['originalFilesSha256']
            and reconciliation['qualifiedCopyIdentity'] == host['selectedFileIdentity']
            and reconciliation['sourceCopyIdentity'] == host['sourceFileIdentity']
            and reconciliation['isolatedRestoreProofSha256'] == authority['isolatedRestoreProofSha256']
            and reconciliation['currentBinaryRollbackProofSha256'] == authority['currentBinaryRollbackProofSha256'],
            'ScopedReconciliationIncomplete')
    for field in ('missingRows', 'unexpectedRows', 'mismatchedRows', 'unresolvedExclusions'):
        require(type(reconciliation[field]) is int and reconciliation[field] == 0,
                'ScopedReconciliationDifference')
    require(govinfo['comparisonComplete'] is True and govinfo['nativeMetadataMatch'] is True
            and govinfo['writerStopVerified'] is True and govinfo['finalProductionReconciliation'] is True
            and govinfo['releaseReceipt'] is False
            and sha(govinfo['packageSha256']) == authority['sevenGovInfoNativeMetadataSha256']
            and govinfo['qualifiedCopyIdentity'] == host['selectedFileIdentity'],
            'GovInfoFinalComparisonIncomplete')
    tables = govinfo['tables']
    require(isinstance(tables, list) and len(tables) == 3
            and {t['table'] for t in tables} == set(COUNTS), 'GovInfoTableCoverageInvalid')
    for table in tables:
        require(type(table['expectedRows']) is int and type(table['actualRows']) is int
                and table['expectedRows'] == table['actualRows'] == COUNTS[table['table']],
                'GovInfoCountMismatch')
        for field in ('missingRows', 'unexpectedRows', 'mismatchedRows'):
            require(type(table[field]) is int and table[field] == 0, 'GovInfoNativeMetadataMismatch')
        require(type(table['mismatchedFields']) is int and table['mismatchedFields'] == 0, 'GovInfoNativeMetadataMismatch')
    expected_schema = 99 if phase == 'prepared' else 100
    selected = host['selectedFile']
    identity = host['selectedFileIdentity']
    require(isinstance(identity, list) and len(identity) == 5
            and all(type(v) is int for v in identity)
            and selected['device'] == str(os.major(identity[0])) + ':' + str(os.minor(identity[0]))
            and identity[1:3] == [selected['inode'], selected['bytes']], 'SelectedFileIdentityChanged')
    require(type(host['schemaVersion']) is int and host['schemaVersion'] == expected_schema
            and selected['path'] == authority['newDatabasePath']
            and type(selected['inode']) is int and selected['inode'] > 0
            and type(selected['bytes']) is int and selected['bytes'] > 0, 'SelectedFileStateInvalid')
    if phase == 'prepared':
        require(selected['sha256'] == host['preMigrationInput']['sha256']
                and selected['bytes'] == host['preMigrationInput']['bytes'], 'QualifiedInputChanged')
    require(host['preMigrationInput']['path'] == authority['qualifiedInputPath']
            and host['preMigrationInput']['baseSha256'] == authority['qualifiedInputSha256'], 'PreMigrationInputBindingChanged')
    inventory=reconciliation['sourceInventory']
    require(inventory['writerStopVerified'] is True and inventory['bodyTablesRead'] is False
            and sha(inventory['capturedSha256'])==sha(inventory['stoppedSha256']), 'StoppedSourceInventoryIncomplete')
    readback = reconciliation['readback']
    require(isinstance(readback, dict) and set(readback) == {'runId', 'checksum'}
            and re.fullmatch(r'backtest-[0-9a-f]{16}', readback['runId'])
            and re.fullmatch(r'sha256:[0-9a-f]{64}', readback['checksum']), 'ReadbackNativeIdentityInvalid')
    result = dict(version=1, requestSha256=request_hash, phase=phase, checks=dict.fromkeys(CHECKS, True),
        readback=readback, committedStateSha256=sha(reconciliation['committedStateSha256']),
        sourceInventorySha256=sha(inventory['stoppedSha256']),
        originalFilesSha256=sha(host['originalFilesSha256']), selectedFile=selected,
        schemaVersion=expected_schema, leaseRows=0, holders=[], auditErrors=[],
        sourceScopedResearchSha256=sha(reconciliation['sourceScopedResearchSha256']),
        qualifiedScopedResearchSha256=sha(reconciliation['qualifiedScopedResearchSha256']),
        qualifiedScopeSha256=sha(authority['qualifiedScopeSha256']),
        reconciliationSha256=digest(json.dumps(reconciliation, sort_keys=True,
            separators=(',', ':')).encode()),
        sevenGovInfoNativeMetadataSha256=authority['sevenGovInfoNativeMetadataSha256'],
        persistentMappingSha256=sha(host['persistentMappingSha256']), preMigrationInput=host['preMigrationInput'])
    return result


def write_exclusive(path, body):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
    with os.fdopen(fd, 'wb') as stream:
        os.fchown(stream.fileno(), 0, 1000)
        os.fchmod(stream.fileno(), 0o640)
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--phase', choices=('prepared', 'migrated', 'rollback', 'recovered'), required=True)
    parser.add_argument('--authority', type=Path, required=True)
    args = parser.parse_args()
    require(os.getuid() == os.geteuid() == 0 and os.getgid() == os.getegid() == 0,
            'LocalRootOperatorRequired')
    require(os.isatty(0) and os.isatty(1), 'InteractiveOperatorRequired')
    require(re.fullmatch(r'run-[0-9a-f]{32}', args.run) is not None, 'RunInvalid')
    folder = Path('/home/enigma/.local/state/bigbrain-standard') / args.run
    require(folder.resolve(strict=True) == folder, 'RunPathInvalid')
    info = folder.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == info.st_gid == 1000
            and stat.S_IMODE(info.st_mode) == 0o700, 'RunCustodyInvalid')
    request = read_owned(folder / 'corporate-cutover-request.json', 1000, 1000, 0o600)
    authority = read_owned(args.authority, 0, 1000, 0o640)
    inputs = [(folder / 'corporate-cutover-request.json', 1000, 1000, 0o600, request),
              (args.authority, 0, 1000, 0o640, authority)]
    reports = []
    for name in ('host-audit', 'scoped-reconciliation', 'govinfo-comparison'):
        path = folder / ('corporate-cutover-' + args.phase + '-' + name + '.json')
        body = read_owned(path, 0, 1000, 0o640)
        reports.append(decode(body))
        inputs.append((path, 0, 1000, 0o640, body))
    result = assemble(request, authority, *reports, args.phase)
    require(all(read_owned(path, uid, gid, mode) == body for path, uid, gid, mode, body in inputs),
            'EvidenceChangedBeforePublication')
    output = folder / ('corporate-cutover-' + args.phase + '.json')
    body = (json.dumps(result, sort_keys=True, indent=2) + '\n').encode()
    write_exclusive(output, body)
    print('PR145_SCOPED_ROOT_RECEIPT_SAVED')
    print('Ingen SQL, filkopiering, filborttagning, barriärändring eller tjänstestart.')


if __name__ == '__main__':
    main()
