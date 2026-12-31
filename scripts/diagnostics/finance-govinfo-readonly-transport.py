#!/usr/bin/env python3
"""One-shot reviewed GovInfo evidence transport; no service or database mutation.

Requires a new existing operator-owned 0700 evidence directory. Retains the
helper and intent on every outcome. No retry, removal, restart or release grant.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import posixpath
import re
import stat
import subprocess
import uuid

BACKUP_IMAGE = 'python@sha256:b658b05ce9c4eb97ec6fc19424818a1f31993659c2b505a532f470e83807815d'
API_REVISION = 'b7927246951b601221cdcc7b6fd98a7903f55ef7'
API_IMAGE = 'sha256:8c7cf40b28d1cc351e44b13d4a414e365fbb0ebe41cc4243d7725ebe07879d35'
API_NAME = 'bigbrain-sprint1-api-1'
VOLUME = 'bigbrain-sprint1_finance-market-data'
DATABASE = '/finance-data/eodhd-market-memory.db'
EXPORT_SHA = '65eb425295c9978b2ef6b93080c4d68b865db6cd5e9fd5b04ee38692bc61a1ee'
MAX_BYTES = 2_000_000
IMAGE = r'sha256:[a-f0-9]{64}'
CID = r'[a-f0-9]{64}'


class Blocked(RuntimeError):
    pass


class Uncertain(Blocked):
    pass


def need(value, reason):
    if not value:
        raise Blocked(reason)


def json_bytes(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':'), sort_keys=True).encode() + b'\n'


def save(path, body):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def private_directory(folder):
    folder = Path(folder)
    need(folder.is_absolute() and folder.resolve() == folder, 'EvidenceDirectoryInvalid')
    info = folder.stat(follow_symlinks=False)
    need(os.geteuid() == 1000 and stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
         and stat.S_IMODE(info.st_mode) == 0o700, 'EvidenceDirectoryInvalid')
    for name in ('intent.json', 'helper-identity.json', 'native-package.json', 'diagnostic-result.json', 'receipt.json'):
        path = folder / name
        need(not path.exists() and not path.is_symlink(), 'ExistingEvidenceRequiresManualReview')
    return folder


def docker(*args, mutation=False, timeout=30):
    # Fixed local rootful daemon; ignore caller-selected Docker/Compose contexts.
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith(('DOCKER_', 'COMPOSE_'))}
    try:
        result = subprocess.run(['docker', '--host', 'unix:///var/run/docker.sock', *args],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=timeout, check=False,
                                env=environment)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        raise Uncertain('TransportInterruptedManualReview') if mutation else Blocked('ReadInterrupted') from None
    need(result.returncode == 0, 'DockerCommandFailed')
    # Only the reviewed exporter is attached. Never expose raw daemon stderr.
    need(len(result.stdout) <= MAX_BYTES, 'DockerOutputBudgetExceeded')
    return result.stdout


def one_json(body):
    value = json.loads(body)
    need(type(value) is list and len(value) == 1 and type(value[0]) is dict, 'InspectShapeChanged')
    return value[0]


def volume_identity(value):
    need(value.get('Name') == VOLUME and value.get('Driver') == 'local'
         and value.get('Scope') == 'local' and not value.get('Options'), 'FinanceVolumeChanged')
    need(value.get('Mountpoint') == '/var/lib/docker/volumes/' + VOLUME + '/_data',
         'FinanceVolumeSourceChanged')
    need(type(value.get('CreatedAt')) is str and bool(value['CreatedAt']), 'FinanceVolumeCreationUnknown')
    return {key: value.get(key) for key in ('Name', 'Driver', 'Scope', 'Mountpoint', 'CreatedAt', 'Options')}


def mount_destination(value):
    # Docker targets are Linux paths. Treat repeated leading slashes as root,
    # normalize dot components, and reject unknown/relative destinations.
    need(type(value) is str and value.startswith('/') and '\x00' not in value,
         'ApiMountDestinationUnknown')
    return posixpath.normpath('/' + value.lstrip('/'))


def api_identity(value, volume):
    state = value['State']
    config = value['Config']
    environment = {}
    for item in config.get('Env', []):
        key, separator, content = item.partition('=')
        need(separator, 'ApiEnvironmentInvalid')
        normalized = key.replace('__', ':').lower()
        need(normalized not in environment, 'ApiEnvironmentAmbiguous')
        environment[normalized] = content
    need(value.get('Image') == API_IMAGE and config.get('Labels', {}).get('org.opencontainers.image.revision') == API_REVISION,
         'ApiBaselineChanged')
    need(config.get('User') in ('1654', '1654:1654') and state.get('Running') is True
         and state.get('Restarting') is False and state.get('Health', {}).get('Status') == 'healthy',
         'ApiNotHealthy')
    need(environment.get('finance:eodhd:databasepath') == DATABASE, 'ApiDatabasePathChanged')
    all_mounts = value.get('Mounts')
    need(type(all_mounts) is list and all(type(mount) is dict for mount in all_mounts), 'ApiMountsUnknown')
    normalized = [(mount, mount_destination(mount.get('Destination'))) for mount in all_mounts]
    mounts = [mount for mount, destination in normalized if destination == '/finance-data']
    need(len(mounts) == 1 and mounts[0].get('Type') == 'volume' and mounts[0].get('Name') == VOLUME
         and mounts[0].get('Source') == volume['Mountpoint'] and mounts[0].get('RW') is True, 'ApiFinanceMountChanged')
    subjects = (DATABASE, DATABASE + '-wal', DATABASE + '-shm')
    for mount, destination in normalized:
        if mount is mounts[0]:
            continue
        need(not any(subject == destination or subject.startswith(destination.rstrip('/') + '/')
                     for subject in subjects), 'ApiFinanceFilesShadowed')
    need(re.fullmatch(CID, value.get('Id', '')) is not None and type(state.get('StartedAt')) is str and bool(state['StartedAt']),
         'ApiIdentityInvalid')
    return {'containerId': value['Id'], 'image': value['Image'], 'revision': API_REVISION,
            'startedAt': state['StartedAt'], 'user': config['User'], 'database': DATABASE,
            'volume': volume, 'financeMount': mounts[0]}


def native_diagnostic_code(source, database=DATABASE):
    # The caller supplies only the already hash-verified reader. Exception text,
    # frame locals, filenames, SQL and native rows are never emitted.
    return ("import hashlib,json;scope={'__name__':'reviewed_export'}\n"
            "try:\n"
            " exec(compile(" + repr(source) + ",'reviewed-govinfo-export','exec'),scope)\n"
            " body=scope['export_bytes'](" + repr(database) + ")\n"
            " report={'format':'finance-govinfo-native-diagnostic-v1','status':'NO_NATIVE_FAILURE_OBSERVED',"
            "'bytes':len(body),'packageSha256':hashlib.sha256(body).hexdigest()}\n"
            "except BaseException as failure:\n"
            " frames=[];cursor=failure.__traceback__\n"
            " while cursor is not None:\n"
            "  if cursor.tb_frame.f_code.co_filename=='reviewed-govinfo-export':\n"
            "   frames.append({'function':cursor.tb_frame.f_code.co_name,'line':cursor.tb_lineno})\n"
            "  cursor=cursor.tb_next\n"
            " report={'format':'finance-govinfo-native-diagnostic-v1',"
            "'status':'NATIVE_CONTROL_FAILED' if frames else 'DIAGNOSTIC_WRAPPER_FAILED',"
            "'exceptionType':type(failure).__name__,'nativeFrames':frames}\n"
            "print(json.dumps(report,separators=(',',':'),ensure_ascii=True))\n")


def reviewed_exporter(diagnostic=False):
    path = Path(__file__).with_name('finance-govinfo-native-export.py')
    need(path.resolve() == path, 'ExporterPathInvalid')
    info = path.stat(follow_symlinks=False)
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size < 64_000,
         'ExporterFileInvalid')
    body = path.read_bytes()
    need(hashlib.sha256(body).hexdigest() == EXPORT_SHA, 'ExporterCodeChanged')
    namespace = {'__name__': 'reviewed_export'}
    exec(compile(body, 'reviewed-govinfo-export', 'exec'), namespace)
    code = ("import sys;sys.argv=['reviewed-export','--database'," + repr(DATABASE)
            + ",'--stdout'];exec(compile(" + repr(body.decode()) + ",'reviewed-govinfo-export','exec'))")
    if diagnostic:
        code = native_diagnostic_code(body.decode())
        namespace['_native_line_count'] = len(body.splitlines())
    return code, namespace


def isolation(value, image, volume, name, code, identifier, completed=False):
    host, config, state = value['HostConfig'], value['Config'], value['State']
    need(value.get('Id') == identifier and value.get('Image') == image['Id'] and value.get('Name') == '/' + name
         and config.get('User') == '1654:1654' and config.get('Entrypoint') == ['python3']
         and config.get('Cmd') == ['-I', '-B', '-c', code]
         and config.get('Env') == image['Config'].get('Env')
         and not config.get('Volumes') and not config.get('ExposedPorts')
         and not config.get('Tty') and not config.get('OpenStdin'), 'HelperConfigurationChanged')
    need(host.get('NetworkMode') == 'none' and host.get('ReadonlyRootfs') is True
         and host.get('Privileged') is False and not host.get('Binds') and not host.get('Devices')
         and not host.get('GroupAdd') and not host.get('CapAdd') and not host.get('PortBindings')
         and not host.get('Tmpfs') and not host.get('VolumesFrom') and not host.get('ExtraHosts')
         and host.get('CapDrop') == ['ALL'] and host.get('SecurityOpt') == ['no-new-privileges']
         and host.get('Memory') == host.get('MemorySwap') == 256 * 1024 * 1024
         and host.get('NanoCpus') == 1_000_000_000 and host.get('PidsLimit') == 32
         and host.get('RestartPolicy') == {'Name': 'no', 'MaximumRetryCount': 0}
         and host.get('AutoRemove') is False and host.get('LogConfig') == {'Type': 'none', 'Config': {}}
         and host.get('PidMode', '') == '' and host.get('IpcMode') == 'private'
         and host.get('UTSMode', '') == '' and host.get('UsernsMode', '') == '', 'HelperIsolationChanged')
    mounts = value.get('Mounts')
    need(type(mounts) is list and len(mounts) == 1, 'HelperMountsChanged')
    mount = mounts[0]
    need(mount.get('Type') == 'volume' and mount.get('Name') == VOLUME
         and mount.get('Source') == volume['Mountpoint'] and mount.get('Destination') == '/finance-data'
         and mount.get('RW') is False, 'HelperMountsChanged')
    need(state.get('Running') is False and state.get('Restarting') is False and state.get('Pid') == 0,
         'HelperUnexpectedProcessState')
    if completed:
        need(state.get('Status') == 'exited' and state.get('ExitCode') == 0
             and state.get('OOMKilled') is False and not state.get('Error'), 'HelperExportFailed')
    else:
        need(state.get('Status') == 'created', 'HelperAlreadyStarted')


def validate_package(body, namespace):
    need(0 < len(body) <= MAX_BYTES, 'NativePackageBudgetExceeded')
    package = json.loads(body)
    need(package.get('format') == 'finance-govinfo-native-export-v1' and package.get('complete') is True
         and package.get('schemaVersion') == 99 and package.get('writerStopVerified') is False
         and package.get('qualifiedCopyCompared') is False and package.get('releaseReceipt') is False,
         'NativePackageInvalid')
    expected_packs = [dict(zip(('pack', 'revision', 'observationCount', 'rawArtifactSha256'), pack))
                      for pack in namespace['PACKS']]
    need(package.get('packs') == expected_packs, 'NativePackageScopeChanged')
    tables = package.get('tables')
    need(type(tables) is list and [table.get('table') for table in tables] == list(namespace['COLUMNS']),
         'NativePackageTablesChanged')
    for table, count in zip(tables, (7, 7, 1118)):
        name = table['table']
        need(table.get('columns') == list(namespace['COLUMNS'][name])
             and table.get('primaryKey') == list(namespace['KEYS'][name])
             and table.get('rowCount') == count and len(table.get('rows', [])) == count,
             'NativePackageRowsChanged')
        header = {key: table[key] for key in ('format', 'table', 'columns', 'primaryKey')}
        need(header['format'] == 'finance-table-identity-v1', 'NativePackageEncodingChanged')
        digest = hashlib.sha256()
        for item in [header, *table['rows']]:
            encoded = namespace['encoded'](item)
            digest.update(len(encoded).to_bytes(8, 'big'))
            digest.update(encoded)
        need(digest.hexdigest() == table.get('sha256'), 'NativePackageHashChanged')
    return package


def validate_diagnostic(body, namespace):
    need(0 < len(body) <= 8192, 'NativeDiagnosticBudgetExceeded')
    report = json.loads(body)
    need(type(report) is dict and report.get('format') == 'finance-govinfo-native-diagnostic-v1',
         'NativeDiagnosticInvalid')
    if report.get('status') == 'NO_NATIVE_FAILURE_OBSERVED':
        need(set(report) == {'format', 'status', 'bytes', 'packageSha256'}
             and type(report.get('bytes')) is int and 0 < report['bytes'] <= MAX_BYTES
             and re.fullmatch(r'[a-f0-9]{64}', report.get('packageSha256', '')) is not None,
             'NativeDiagnosticInvalid')
    else:
        need(report.get('status') in ('NATIVE_CONTROL_FAILED', 'DIAGNOSTIC_WRAPPER_FAILED')
             and set(report) == {'format', 'status', 'exceptionType', 'nativeFrames'}
             and type(report.get('exceptionType')) is str
             and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,79}', report['exceptionType']) is not None,
             'NativeDiagnosticInvalid')
        frames = report.get('nativeFrames')
        need(type(frames) is list and len(frames) <= 16
             and bool(frames) == (report['status'] == 'NATIVE_CONTROL_FAILED'), 'NativeDiagnosticInvalid')
        for frame in frames:
            need(type(frame) is dict and set(frame) == {'function', 'line'}
                 and type(frame.get('function')) is str
                 and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,79}|<module>', frame['function']) is not None
                 and type(frame.get('line')) is int and 0 < frame['line'] <= namespace['_native_line_count'],
                 'NativeDiagnosticInvalid')
    return report


def run(folder, call=docker, diagnostic=False):
    need(type(diagnostic) is bool, 'DiagnosticPurposeInvalid')
    folder = private_directory(folder)
    code, namespace = reviewed_exporter(diagnostic=diagnostic)
    volume = volume_identity(one_json(call('volume', 'inspect', VOLUME)))
    before = api_identity(one_json(call('inspect', API_NAME)), volume)
    image = one_json(call('image', 'inspect', BACKUP_IMAGE))
    need(BACKUP_IMAGE in image.get('RepoDigests', []) and re.fullmatch(IMAGE, image.get('Id', '')) is not None
         and not image.get('Config', {}).get('Volumes'), 'HelperImageInvalid')
    name = 'bigbrain-finance-govinfo-readonly-' + uuid.uuid4().hex
    intent = {'format': 'finance-govinfo-readonly-intent-v1', 'name': name, 'api': before,
              'helperImage': BACKUP_IMAGE, 'helperImageId': image['Id'], 'exporterSha256': EXPORT_SHA,
              'writerStopVerified': False, 'releaseAuthority': False}
    if diagnostic:
        intent.update(purpose='native-control-failure-diagnosis',
                      diagnosticWrapperSha256=hashlib.sha256(code.encode()).hexdigest())
    save(folder / 'intent.json', json_bytes(intent))
    args = ['create', '--name', name, '--pull', 'never', '--user', '1654:1654',
            '--network', 'none', '--read-only', '--cap-drop', 'ALL',
            '--security-opt', 'no-new-privileges', '--restart', 'no', '--memory', '256m',
            '--memory-swap', '256m', '--cpus', '1', '--pids-limit', '32', '--log-driver', 'none',
            '--mount', 'type=volume,source=' + VOLUME + ',target=/finance-data,readonly,volume-nocopy',
            '--entrypoint', 'python3', BACKUP_IMAGE, '-I', '-B', '-c', code]
    identifier = call(*args, mutation=True).decode().strip()
    need(re.fullmatch(CID, identifier) is not None, 'HelperIdentityInvalid')
    save(folder / 'helper-identity.json', json_bytes({'containerId': identifier, 'imageId': image['Id']}))
    isolation(one_json(call('inspect', identifier)), image, volume, name, code, identifier)
    body = call('start', '--attach', identifier, mutation=True, timeout=30)
    isolation(one_json(call('inspect', identifier)), image, volume, name, code, identifier, completed=True)
    package = validate_diagnostic(body, namespace) if diagnostic else validate_package(body, namespace)
    after_volume = volume_identity(one_json(call('volume', 'inspect', VOLUME)))
    after = api_identity(one_json(call('inspect', API_NAME)), after_volume)
    need(after == before and after_volume == volume, 'ApiOrVolumeChangedDuringRead')
    if diagnostic:
        save(folder / 'diagnostic-result.json', body)
        receipt = {'format': 'finance-govinfo-diagnostic-receipt-v1', 'status': 'DIAGNOSTIC_SAVED',
                   'purpose': intent['purpose'], 'diagnosticStatus': package['status'],
                   'diagnosticSha256': hashlib.sha256(body).hexdigest(),
                   'diagnosticWrapperSha256': intent['diagnosticWrapperSha256'],
                   'intentSha256': hashlib.sha256(json_bytes(intent)).hexdigest(), 'api': before,
                   'helperContainerId': identifier, 'helperImageId': image['Id'], 'exporterSha256': EXPORT_SHA,
                   'qualifiedCopyCompared': False, 'writerStopVerified': False, 'releaseAuthority': False}
        save(folder / 'receipt.json', json_bytes(receipt))
        return receipt
    save(folder / 'native-package.json', body)
    receipt = {'format': 'finance-govinfo-readonly-receipt-v1', 'status': 'PASS',
               'intentSha256': hashlib.sha256(json_bytes(intent)).hexdigest(), 'api': before,
               'helperContainerId': identifier, 'helperImageId': image['Id'], 'exporterSha256': EXPORT_SHA,
               'packageSha256': hashlib.sha256(body).hexdigest(),
               'tables': [{key: table[key] for key in ('table', 'rowCount', 'sha256')} for table in package['tables']],
               'qualifiedCopyCompared': False, 'writerStopVerified': False, 'releaseAuthority': False}
    save(folder / 'receipt.json', json_bytes(receipt))
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-directory', required=True)
    parser.add_argument('--diagnose-native-control-failure', action='store_true',
                        help='new diagnostic intent; structured exception type/native frame lines only')
    args = parser.parse_args()
    try:
        receipt = run(args.evidence_directory, diagnostic=args.diagnose_native_control_failure)
    except Exception:
        raise SystemExit('READONLY_TRANSPORT_INCOMPLETE: retain intent/helper; manual review; no automatic retry')
    if args.diagnose_native_control_failure:
        print(json.dumps({key: receipt[key] for key in ('status', 'diagnosticStatus', 'diagnosticSha256', 'releaseAuthority')}))
        return
    print(json.dumps({'status': 'READONLY_EXPORT_SAVED', 'packageSha256': receipt['packageSha256'],
                      'counts': [table['rowCount'] for table in receipt['tables']],
                      'qualifiedCopyCompared': False, 'releaseAuthority': False}))


if __name__ == '__main__':
    main()
