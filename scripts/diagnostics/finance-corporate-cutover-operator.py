#!/usr/bin/env python3
"""Bounded PR145 local-root preparation. No service start, original SQL write or SQLite-file deletion.

Reuses the reviewed #180 /proc FD/mmap scanner, with explicit same-task root
views and observed empty zombie resources. Any unresolved coverage gap stays UNKNOWN.
Run only inside the separately owner-approved PR145 window, using reviewed bytes.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import time

FIELDS = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns',
          'st_uid', 'st_gid', 'st_mode', 'st_nlink')
CONFIG_FIELDS = ('User', 'Cmd', 'Entrypoint', 'WorkingDir', 'Healthcheck', 'StopTimeout', 'StopSignal')
DIAGNOSTICS = Path(__file__).parent
STATE = Path('/home/enigma/.local/state/bigbrain-standard')
ALLOWED_INPUT_ROOT = Path('/home/enigma/.local/state')
OPERATOR_UID = 1000
PROJECT = 'bigbrain-sprint1'
MARKER = Path('/run/bigbrain-finance-maintenance.block')
DROPIN = Path('/run/systemd/system/bigbrain.service.d/90-finance-maintenance.conf')
HOST_CHECKS = {'newOwnerApproval', 'exclusiveOperatorWindow', 'allStartPathsBlocked',
    'exclusiveSelectedFilePublication', 'noPendingBackgroundResearchWork',
    'automaticSystemdStartBlocked', 'allAffectedWritersStopped',
    'completeProcessAndFileAudit', 'originalSqliteFilesPreserved'}


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def stable(a, b):
    return all(getattr(a, k) == getattr(b, k) for k in FIELDS)

def bounded_text(path, limit=8 * 1024 * 1024):
    with open(path, 'rb') as f:
        raw = f.read(limit + 1)
    require(len(raw) <= limit, 'ProcReadLimit')
    return raw.decode('utf-8', errors='strict')

def start_ticks(directory):
    raw = bounded_text(directory / 'stat', 65536)
    tail = raw[raw.rindex(')') + 1:].split()
    require(len(tail) >= 20 and tail[19].isdigit(), 'ProcStatParseGap')
    return int(tail[19])

def mount_identity(directory, subject_devices):
    namespace = os.readlink(directory / 'ns/mnt')
    require(re.fullmatch(r'mnt:\[[0-9]+\]', namespace), 'MountNamespaceParseGap')
    text = bounded_text(directory / 'mountinfo')
    mounts = []
    for line in text.splitlines():
        fields = line.split()
        require(len(fields) >= 10 and '-' in fields, 'MountInfoParseGap')
        split = fields.index('-')
        require(split >= 6 and len(fields) >= split + 4
                and re.fullmatch(r'[0-9]+:[0-9]+', fields[2]), 'MountInfoParseGap')
        if tuple(map(int, fields[2].split(':'))) in subject_devices:
            mounts.append({'device': fields[2], 'root': fields[3], 'mountpoint': fields[4],
                           'filesystem': fields[split + 1]})
    return namespace, {'mountinfoSha256': hashlib.sha256(text.encode()).hexdigest(),
                       'subjectDeviceMounts': mounts}

def scan_processes(proc, subjects, selected_pids=None, budget_seconds=30):
    """Walk every /proc/PID/task/TID: threads may have private FDs/namespaces."""
    started = time.monotonic()
    pids = lambda: {int(p.name) for p in proc.iterdir() if p.name.isdigit()}
    def tids(pid):
        values = {int(p.name) for p in (proc / str(pid) / 'task').iterdir() if p.name.isdigit()}
        require(bool(values), 'ProcessTaskListEmpty')
        return values
    before = pids() if selected_pids is None else set(selected_pids)
    result = {'scope': 'ALL_HOST_PROCESSES_AND_TASKS' if selected_pids is None else 'SELECTED_PROCESS_TEST',
              'initialProcesses': len(before), 'initialTasks': 0, 'tasks': [], 'namespaces': {},
              'holders': [], 'goneProcesses': [], 'goneTasks': [], 'races': [], 'errors': [],
              'newTasksNotScanned': []}
    devices = {(major, minor) for major, minor, _ in subjects}
    initial_tasks, leader_starts, task_starts = {}, {}, {}
    def failed(pid, tid, error):
        directory = proc / str(pid)
        if isinstance(error, FileNotFoundError) and not directory.exists():
            if pid not in result['goneProcesses']:
                result['goneProcesses'].append(pid)
        elif (isinstance(error, FileNotFoundError) and tid is not None
              and not (directory / 'task' / str(tid)).exists()):
            result['goneTasks'].append({'pid': pid, 'tid': tid})
        else:
            result['errors'].append({'pid': pid, 'tid': tid, 'kind': type(error).__name__, 'detail': str(error)})
    for pid in sorted(before):
        try:
            require(time.monotonic() - started <= budget_seconds, 'ProcessAuditBudgetExceeded')
            leader_starts[pid] = start_ticks(proc / str(pid))
            initial_tasks[pid] = tids(pid)
            result['initialTasks'] += len(initial_tasks[pid])
        except (OSError, ValueError, RuntimeError) as error:
            failed(pid, None, error)
    for pid, initial in initial_tasks.items():
        for tid in sorted(initial):
            directory = proc / str(pid) / 'task' / str(tid)
            try:
                require(time.monotonic() - started <= budget_seconds, 'ProcessAuditBudgetExceeded')
                initial_start = start_ticks(directory)
                task_starts[(pid, tid)] = initial_start
                state = bounded_text(directory / 'stat', 65536).rsplit(')', 1)[1].split()[0]
                if state == 'Z':
                    info = bounded_text(directory / 'status', 65536)
                    require('Threads:\t1' in info, 'ZombieTaskCoverageUnknown')
                    with os.scandir(directory / 'fd') as descriptors:
                        require(not any(descriptors), 'ZombieDescriptorsPresent')
                    require(bounded_text(directory / 'maps') == '', 'ZombieMappingsPresent')
                    require(start_ticks(directory) == initial_start
                            and bounded_text(directory / 'stat', 65536).rsplit(')', 1)[1].split()[0] == 'Z',
                            'ZombieIdentityChanged')
                    result['tasks'].append({'pid': pid, 'tid': tid, 'startTicks': initial_start,
                                            'zombieFdAndMapEmptyVerified': True})
                    continue
                namespace, mounts = mount_identity(directory, devices)
                ns = result['namespaces'].setdefault(namespace, {
                    'representativePid': pid, 'representativeTid': tid,
                    'processCount': 0, 'taskCount': 0, 'pids': [], **mounts})
                # Different task root views can yield different mountinfo text
                # within one namespace. Compare this SAME task before/after.
                root_before = os.stat(directory / 'root')
                root_link = os.readlink(directory / 'root')
                ns['taskCount'] += 1
                if pid not in ns['pids']:
                    ns['pids'].append(pid)
                    ns['processCount'] += 1
                fd_count = 0
                # Keep scandir's own descriptor open while walking our own task.
                with os.scandir(directory / 'fd') as entries:
                    for entry in entries:
                        require(entry.name.isdigit(), 'ProcFdParseGap')
                        try:
                            value = os.stat(entry.path)
                        except FileNotFoundError:
                            result['races'].append({'pid': pid, 'tid': tid, 'kind': 'FdVanished', 'fd': entry.name})
                            continue
                        fd_count += 1
                        identity = (os.major(value.st_dev), os.minor(value.st_dev), value.st_ino)
                        if identity in subjects:
                            result['holders'].append({'pid': pid, 'tid': tid, 'kind': 'FD',
                                                      'fd': entry.name, 'identity': list(identity)})
                map_count = 0
                for line in bounded_text(directory / 'maps').splitlines():
                    parts = line.split(None, 5)
                    require(len(parts) >= 5 and re.fullmatch(r'[0-9a-fA-F]+-[0-9a-fA-F]+', parts[0])
                            and re.fullmatch(r'[r-][w-][x-][ps]', parts[1])
                            and re.fullmatch(r'[0-9a-fA-F]+', parts[2])
                            and re.fullmatch(r'[0-9a-fA-F]+:[0-9a-fA-F]+', parts[3])
                            and parts[4].isdigit(), 'ProcMapsParseGap')
                    major, minor = (int(item, 16) for item in parts[3].split(':'))
                    identity = (major, minor, int(parts[4]))
                    map_count += 1
                    if identity in subjects:
                        result['holders'].append({'pid': pid, 'tid': tid, 'kind': 'mmap',
                                                  'range': parts[0], 'identity': list(identity)})
                namespace_after, mounts_after = mount_identity(directory, devices)
                root_after = os.stat(directory / 'root')
                if (start_ticks(directory) != initial_start or namespace_after != namespace
                        or mounts_after['mountinfoSha256'] != mounts['mountinfoSha256']
                        or (root_before.st_dev, root_before.st_ino) != (root_after.st_dev, root_after.st_ino)
                        or os.readlink(directory / 'root') != root_link):
                    result['races'].append({'pid': pid, 'tid': tid, 'kind': 'TaskIdentityOrNamespaceChanged'})
                result['tasks'].append({'pid': pid, 'tid': tid, 'startTicks': initial_start,
                                        'mountNamespace': namespace, 'descriptorsChecked': fd_count,
                                        'mapLinesChecked': map_count})
            except (OSError, ValueError, RuntimeError) as error:
                failed(pid, tid, error)
    after = pids() if selected_pids is None else set(selected_pids)
    result['newProcessesNotScanned'] = sorted(after - before)
    for pid in sorted(before & after):
        try:
            require(time.monotonic() - started <= budget_seconds, 'ProcessAuditBudgetExceeded')
            if start_ticks(proc / str(pid)) != leader_starts.get(pid):
                result['races'].append({'pid': pid, 'kind': 'ProcessIdentityChanged'})
            current = tids(pid)
            for tid in sorted(current - initial_tasks.get(pid, set())):
                result['newTasksNotScanned'].append({'pid': pid, 'tid': tid})
            for tid in sorted(current & initial_tasks.get(pid, set())):
                try:
                    value = start_ticks(proc / str(pid) / 'task' / str(tid))
                    if value != task_starts.get((pid, tid)):
                        result['races'].append({'pid': pid, 'tid': tid, 'kind': 'TaskIdentityChangedAfterScan'})
                except (OSError, ValueError, RuntimeError) as error:
                    failed(pid, tid, error)
        except (OSError, ValueError, RuntimeError) as error:
            failed(pid, None, error)
    elapsed = time.monotonic() - started
    if elapsed > budget_seconds:
        result['errors'].append({'kind': 'ProcessAuditBudgetExceeded', 'detail': 'EndOfAuditBudgetExceeded'})
    result['coverageComplete'] = not (result['errors'] or result['races']
        or result['newProcessesNotScanned'] or result['newTasksNotScanned'])
    result['noSubjectHoldersObserved'] = not result['holders']
    result['elapsedMs'] = round(elapsed * 1000, 1)
    return result

def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def fingerprint(container):
    host = copy.deepcopy(container['HostConfig'])
    for key in ('Binds', 'CapAdd', 'CapDrop', 'SecurityOpt', 'GroupAdd'):
        if isinstance(host.get(key), list):
            host[key].sort()
    value = {'config': {k: container['Config'].get(k) for k in CONFIG_FIELDS},
        'env': sorted(container['Config']['Env']), 'host': host,
        'mounts': sorted((m['Type'], m.get('Name'), m['Source'], m['Destination'], m['RW'])
                         for m in container['Mounts']),
        'networks': sorted(container['NetworkSettings']['Networks'])}
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def command(args, accepted=(0,), timeout=15):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    if result.returncode not in accepted or result.stderr != b'':
        error = RuntimeError('HostCommandUnverified')
        error.diagnostic = {'command': Path(args[0]).name, 'exit': result.returncode,
                            'stdoutBytes': len(result.stdout), 'stderrBytes': len(result.stderr),
                            'stderrSha256': 'sha256:' + hashlib.sha256(result.stderr).hexdigest()}
        raise error
    return result.stdout


def docker(*args):
    return command(['/usr/bin/docker', '--host', 'unix:///var/run/docker.sock', *args], timeout=30)


def identity(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'DatabaseFileCustodyInvalid')
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def subject_files(context, allow_absent_selected=False):
    request = context['request']; root = Path(request['volume']['Source'])
    result, subjects = {}, set()
    for path in request['files']:
        name = Path(path).name
        require(str(Path('/finance-data') / name) == path, 'SubjectPathInvalid')
        host = root / name
        try:
            info = host.lstat()
        except FileNotFoundError:
            require(path.endswith(('-wal', '-shm')) or
                    (allow_absent_selected and path == request['authority']['newDatabasePath']),
                    'RequiredDatabaseAbsent')
            result[name] = None
            continue
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_uid == info.st_gid == 1654
                and stat.S_IMODE(info.st_mode) in (0o600, 0o644), 'DatabaseFileCustodyInvalid')
        result[name] = {field: getattr(info, field) for field in FIELDS}
        subjects.add((os.major(info.st_dev), os.minor(info.st_dev), info.st_ino))
    return result, subjects


def api_current():
    ids = docker('ps', '-aq', '--no-trunc', '--filter', 'label=com.docker.compose.project=' + PROJECT,
                 '--filter', 'label=com.docker.compose.service=api').decode().split()
    require(len(ids) == 1 and re.fullmatch('[0-9a-f]{64}', ids[0]), 'ApiIdentityAmbiguous')
    return json.loads(docker('inspect', ids[0]))[0]


def validate_mounts(container, volume):
    matches = [m for m in container['Mounts'] if m.get('Destination') == '/finance-data']
    require(matches == [volume], 'FinanceVolumeChanged')
    source = Path(volume['Source'])
    for mount in container['Mounts']:
        if mount is matches[0]:
            continue
        target, other = Path(mount['Destination']), Path(mount['Source'])
        require(not target.is_relative_to('/finance-data') and not Path('/finance-data').is_relative_to(target)
                and not source.is_relative_to(other) and not other.is_relative_to(source),
                'FinanceMountOverlay')
    actual = json.loads(docker('volume', 'inspect', volume['Name']))
    require(len(actual) == 1 and actual[0]['Name'] == volume['Name']
            and actual[0]['Mountpoint'] == volume['Source'] and actual[0]['Driver'] == 'local'
            and not actual[0].get('Options'), 'FinanceVolumeChanged')


def host_fences(context):
    request = context['request']; epoch = request['hostEpoch']
    require(Path('/proc/1/comm').read_text().strip() == 'systemd', 'HostProcViewRequired')
    require(Path('/proc/sys/kernel/random/boot_id').read_text().strip() == epoch['bootId'], 'HostBootChanged')
    for key, expected in (('MainPID', epoch['dockerPid']),
                          ('ExecMainStartTimestampMonotonic', epoch['dockerStartedMonotonic'])):
        require(command(['/usr/bin/systemctl', 'show', 'docker.service', '-p', key, '--value']).decode().strip()
                == str(expected), 'DockerDaemonChanged')
    require(command(['/usr/bin/systemctl', 'is-enabled', 'bigbrain.service'], (1,)).decode().strip() == 'disabled',
            'SystemdStartNotBlocked')
    require(command(['/usr/bin/systemctl', 'show', 'bigbrain.service', '-p', 'DropInPaths', '--value']).decode().strip()
            == str(DROPIN), 'SystemdDropinChanged')
    marker = MARKER.lstat()
    require(stat.S_ISREG(marker.st_mode) and marker.st_uid == 0 and marker.st_nlink == 1
            and stat.S_IMODE(marker.st_mode) == 0o600 and marker.st_size == 0
            and dict(device=marker.st_dev, inode=marker.st_ino, mtimeNs=marker.st_mtime_ns)
                == request['startBarrier'], 'StartMarkerChanged')
    require(context['receipts'].read_owned(DROPIN, 0, 0, 0o600)
            == b'[Unit]\nConditionPathExists=!/run/bigbrain-finance-maintenance.block\n',
            'SystemdDropinChanged')
    condition = json.loads(command(['/usr/bin/busctl', '--json=short', 'get-property',
        'org.freedesktop.systemd1', '/org/freedesktop/systemd1/unit/bigbrain_2eservice',
        'org.freedesktop.systemd1.Unit', 'Conditions']))['data']
    require(any(len(row) == 5 and row[:4] == ['ConditionPathExists', False, True, str(MARKER)]
                for row in condition), 'LoadedStartConditionUnverified')
    cron = Path('/var/spool/cron/crontabs')
    for path in sorted(cron.iterdir()) if cron.exists() else []:
        require(stat.S_ISREG(path.lstat().st_mode) and path.lstat().st_nlink == 1, 'CrontabCustodyInvalid')
        for line in path.read_text().splitlines():
            require(not (line.strip() and not line.lstrip().startswith('#')
                    and not re.match(r'^\s*[A-Za-z_][A-Za-z_0-9]*\s*=', line)), 'UserCrontabReviewRequired')
    api = api_current()
    web = json.loads(docker('inspect', request['web']['id']))[0]
    for item in (api, web):
        policy=item['HostConfig'].get('RestartPolicy',{})
        require(policy.get('Name') in ('no','unless-stopped') and policy.get('MaximumRetryCount',0)==0,
                'AutomaticDockerRestartNotBlocked')
        state = item['State']
        require(state['Running'] is False and state['Pid'] == 0 and state['Restarting'] is False
                and state['OOMKilled'] is False and state['Dead'] is False
                and (state['ExitCode'] == 0 or context['phase'] == 'rollback' and item is api
                     and state['ExitCode'] == 1), 'ApiOrWebNotCleanlyStopped')
        scope = Path('/sys/fs/cgroup/system.slice') / ('docker-' + item['Id'] + '.scope')
        if scope.exists():
            events = dict(line.split() for line in (scope / 'cgroup.events').read_text().splitlines())
            require(events.get('populated') == '0'
                    and all(not p.read_text().strip() for p in scope.rglob('cgroup.procs')), 'CgroupStillPopulated')
    expected = (request['originalApi'] if context['phase'] == 'prepared' else
                context['rollback' if context['phase'] == 'recovered' else 'release']['services']['api'])
    if context['phase'] == 'prepared':
        require(api['Id'] == expected['id'] and api['Image'] == expected['image']
                and fingerprint(api) == expected['fingerprint']
                and api['State'].get('FinishedAt') == expected['finishedAt'], 'StoppedApiChanged')
    else:
        require(api['Image'] == expected['image']
                and api['Config']['Labels']['org.opencontainers.image.revision'] == request['authority'][
                    'priorRevision' if context['phase'] == 'recovered' else 'revision'],
                'CandidateApiChanged')
    require(web['Id'] == request['web']['id'] and web['Image'] == request['web']['image']
            and fingerprint(web) == request['web']['fingerprint']
            and web['State'].get('FinishedAt') == request['web']['finishedAt'], 'StoppedWebChanged')
    validate_mounts(api, request['volume'])
    return api, web


def holder_audit(context, allow_absent_selected=False):
    before, subjects = subject_files(context, allow_absent_selected)
    input_path = Path(context['request']['authority']['qualifiedInputPath'])
    input_info = input_path.lstat()
    require(stat.S_ISREG(input_info.st_mode) and input_info.st_nlink == 1
            and input_info.st_uid == input_info.st_gid == 1000
            and stat.S_IMODE(input_info.st_mode) == 0o600, 'QualifiedInputCustodyInvalid')
    subjects.add((os.major(input_info.st_dev), os.minor(input_info.st_dev), input_info.st_ino))
    process = scan_processes(Path('/proc'), subjects)
    require(process['coverageComplete'] and process['noSubjectHoldersObserved'], 'ProcessAuditUnknownOrHolder')
    root = Path(context['request']['volume']['Source'])
    files = [str(root / name) for name, value in before.items() if value is not None] + [str(input_path)]
    exclusions = []
    devices = {f'{major}:{minor}' for major, minor, _ in subjects}
    for path in ('/run/user/110/doc', '/run/user/1000/doc', '/run/user/1000/gvfs'):
        result = subprocess.run(['/usr/bin/findmnt', '-rn', '-M', path, '-o', 'FSTYPE,MAJ:MIN'],
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
        require(not result.stderr, 'FuseMountAuditUnknown')
        if result.returncode == 1 and not result.stdout:
            continue
        values = result.stdout.decode().split()
        require(result.returncode == 0 and len(values) == 2 and values[0].startswith('fuse')
                and values[1] not in devices, 'FuseSubjectCoverageUnknown')
        exclusions += ['-e', path]
    for args in (['/usr/bin/lsof', '-nP', '+w', *exclusions, '-FpcufaiDtn', '--', *files],
                 ['/usr/bin/fuser', '-I', '-v', *files]):
        require(command(args, (1,), timeout=20) == b'', 'FileHolderOrAuditWarning')
    for line in Path('/proc/locks').read_text().splitlines():
        for token in line.split():
            match = re.fullmatch(r'([0-9a-fA-F]+):([0-9a-fA-F]+):([0-9]+)', token)
            require(not (match and tuple(int(match[i], 16 if i < 3 else 10) for i in (1, 2, 3)) in subjects),
                    'SubjectLockPresent')
    after, _ = subject_files(context, allow_absent_selected)
    require(after == before, 'SubjectFilesChangedDuringAudit')
    return before, process


def open_readonly(path, allowed_tables, seconds=5, closed_stop_verified=False):
    sidecars = [Path(str(path) + suffix) for suffix in ('-wal', '-shm')]
    present = [p.exists() or p.is_symlink() for p in sidecars]
    require(not Path(str(path) + '-journal').exists(), 'RollbackJournalRequiresManualReview')
    require(present in ([True, True], [False, False]), 'IncompleteWalRecoveryFiles')
    require(any(present) or closed_stop_verified, 'VerifiedClosedStopRequired')
    uri = path.as_uri() + '?mode=ro' + ('&immutable=1' if not any(present) else '')
    started = time.monotonic()
    connection = sqlite3.connect(uri, uri=True, timeout=1)
    connection.enable_load_extension(False)
    connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 2_000_000)
    connection.execute('PRAGMA query_only=ON')
    connection.execute('PRAGMA trusted_schema=OFF')
    connection.execute('PRAGMA temp_store=MEMORY')
    connection.set_progress_handler(lambda: int(time.monotonic() - started > seconds), 1000)
    def authorize(action, first, second, database, trigger):
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_TRANSACTION):
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            return sqlite3.SQLITE_OK if database == 'main' and first in allowed_tables | {'sqlite_master'} and trigger is None else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_OK if second in ('count', 'max') else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_PRAGMA:
            return sqlite3.SQLITE_OK if (first == 'table_xinfo' and second in allowed_tables
                or first == 'query_only' and second is None) else sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_DENY
    connection.set_authorizer(authorize)
    connection.execute('BEGIN')
    return connection


def selected_state(path, schema, schema_contract=None, allow_committed_actions=False):
    tables = {'finance_schema_migrations', 'finance_scientific_lease', 'research_runs',
              'recurring_research_program', 'learning_finite_session', 'acquisitions',
              'eodhd_action_revisions', 'eodhd_action_events', 'research_schedule_opportunities'}
    connection = open_readonly(path, tables, closed_stop_verified=True)
    try:
        require(connection.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone() == (schema,),
                'SelectedSchemaInvalid')
        if schema == 100:
            require(schema_contract is not None, 'Schema100ContractMissing')
            names = ('acquisitions', 'eodhd_action_revisions', 'eodhd_action_events',
                     'ix_eodhd_action_latest', 'eodhd_action_revisions_no_update', 'eodhd_action_events_no_update')
            actual = connection.execute('SELECT type,name,tbl_name,sql FROM main.sqlite_master WHERE name IN ('
                + ','.join('?' for _ in names) + ') ORDER BY type,name', names).fetchall()
            require([list(row) for row in actual] == schema_contract, 'Schema100ObjectsChanged')
            require(connection.execute('SELECT name FROM main.finance_schema_migrations WHERE version=100').fetchone()
                    == ('EODHD source-specific corporate action evidence',), 'Schema100MigrationRecordChanged')
            for table in (() if allow_committed_actions else ('eodhd_action_revisions', 'eodhd_action_events')):
                require(connection.execute('SELECT COUNT(*) FROM main.' + table).fetchone() == (0,),
                        'UnexpectedBootstrapActionWrites')
        lease = connection.execute('SELECT COUNT(*) FROM main.finance_scientific_lease').fetchone()[0]
        states = dict(connection.execute('SELECT state,COUNT(*) FROM main.research_runs GROUP BY state'))
        require(set(states) <= {'Pending', 'Running', 'Completed', 'Failed'}, 'ResearchStateUnknown')
        require(not states.get('Pending', 0) and not states.get('Running', 0), 'ResearchWorkPending')
        require(connection.execute("SELECT COUNT(*) FROM main.research_schedule_opportunities WHERE state='Started'").fetchone() == (0,),
                'StartedResearchOpportunityRequiresReconciliation')
        require(connection.execute('SELECT COUNT(*) FROM main.recurring_research_program').fetchone() == (0,),
                'RecurringResearchAuthorityRequiresReview')
        require(connection.execute('SELECT COUNT(*) FROM main.learning_finite_session').fetchone() == (0,),
                'FiniteResearchAuthorityRequiresReview')
        require(type(lease) is int and lease == 0, 'ScientificLeaseRequiresManualDisposition')
        return lease
    finally:
        connection.close()


def qualified_govinfo_before_write(context, database):
    native = context['native']; authority = context['request']['authority']
    body = context['receipts'].read_owned(Path(authority['nativeGovInfoPackagePath']),1000,1000,0o600,native.MAX_BYTES)
    package = validated_package(body,authority['sevenGovInfoNativeMetadataSha256'],native)
    connection = open_readonly(database,set(native.COLUMNS)|{'finance_schema_migrations'},closed_stop_verified=True)
    try:
        require(connection.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone()==(99,),
                'QualifiedInputSchemaChanged')
        for expected in package['tables']:
            table = expected['table']
            require([list(row) for row in native.layout(connection,table)]==expected['layout'],
                    'QualifiedGovInfoLayoutChanged')
            selector='canonical_revision_id' if table=='macro_candidates' else 'revision_id'
            rows=native.rows_for(connection,table,selector,tuple(pack[1] for pack in native.PACKS),native.Budget())
            actual={**expected,'rows':[[native.typed(value) for value in row] for row in rows]}
            require(package_rows(actual,native)==package_rows(expected,native),'QualifiedGovInfoInputNotCurrent')
        return context['receipts'].digest(native.encoded([{'table':t['table'],'sha256':t['sha256']} for t in package['tables']]))
    finally:
        connection.close()


def prepared_input_hash(path, expected, size, maximum_seconds=600):
    before=identity(path)
    require(before[2]==size,'PreparedInputSizeChanged')
    started=time.monotonic();hashed=hashlib.sha256();read=0;next_progress=5
    if os.isatty(1):print('PR145: verifierar den kvalificerade 99-inputens SHA-256.',flush=True)
    with path.open('rb') as stream:
        while True:
            require(time.monotonic()-started<=maximum_seconds,'PreparedInputHashBudgetExceeded')
            body=stream.read(8*1024*1024)
            if not body:break
            read+=len(body);require(read<=size,'PreparedInputSizeChanged');hashed.update(body)
            if os.isatty(1) and read*100//size>=next_progress:
                print('PR145: inputkontroll '+str(min(100,read*100//size))+'%.',flush=True);next_progress+=5
    require(read==size and identity(path)==before
            and 'sha256:'+hashed.hexdigest()==expected,'PreparedInputSha256Changed')
    return round((time.monotonic()-started)*1000,1)


def source_inventory(context, scope, original):
    """Fresh SOURCE-to-SOURCE key/state comparison; never mixed-source==target."""
    proof = scope.get('sourceInventory')
    fields = {'collectorPath','collectorSha256','packagePath','packageSha256',
              'inventoryFieldPath','inventorySha256','queryContractSha256','queryContract'}
    require(isinstance(proof,dict) and set(proof)==fields, 'StoppedSourceInventoryProofRequired')
    provenance=proof['collectorPath']
    require(isinstance(provenance,str) and '..' not in Path(provenance).parts
            and Path(provenance).name=='finance-eodhd-delta-scope.py'
            and (Path(provenance).is_absolute()
                 or provenance=='scripts/diagnostics/finance-eodhd-delta-scope.py')
            and proof['inventoryFieldPath']==['result','currentInventory'], 'SourceInventoryContractInvalid')
    # collectorPath is capture provenance only. Execute exclusively the local
    # fixed-basename component below, after its independent SHA check.
    def sha(value):
        require(isinstance(value,str) and re.fullmatch(r'(sha256:)?[0-9a-f]{64}',value), 'SourceInventoryDigestInvalid')
        return value.removeprefix('sha256:')
    code=(DIAGNOSTICS/'finance-eodhd-delta-scope.py').read_bytes()
    require(hashlib.sha256(code).hexdigest()==sha(proof['collectorSha256']), 'SourceInventoryCollectorChanged')
    contract=json.dumps(proof['queryContract'],sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
    require(hashlib.sha256(contract).hexdigest()==sha(proof['queryContractSha256']), 'SourceInventoryQueryContractChanged')
    path=Path(proof['packagePath'])
    require(path.is_absolute() and path.is_relative_to(ALLOWED_INPUT_ROOT)
            and path.resolve(strict=True)==path, 'SourceInventoryPackagePathInvalid')
    body=context['receipts'].read_owned(path,1000,1000,0o600,8*1024*1024)
    require(hashlib.sha256(body).hexdigest()==sha(proof['packageSha256']), 'SourceInventoryPackageChanged')
    package=context['receipts'].decode(body)
    require(package['format']=='finance-eodhd-scope-source-v1' and package['status']=='SCOPE_CAPTURED',
            'SourceInventoryCaptureIncomplete')
    captured=package['result']['currentInventory']
    require(captured['format']=='finance-eodhd-key-inventory-v1' and captured['schemaVersion']==99
            and captured['bodyTablesRead'] is False and captured['releaseAuthority'] is False,
            'SourceInventoryCaptureInvalid')
    namespace={'__name__':'finance145_stopped_source_inventory', '__file__':str(DIAGNOSTICS/'finance-eodhd-delta-scope.py')}
    exec(compile(code,namespace['__file__'],'exec'),namespace)
    require(hashlib.sha256(namespace['encoded'](captured)).hexdigest()==sha(proof['inventorySha256']),
            'SourceInventoryCapturedDigestChanged')
    before=identity(original)
    connection=open_readonly(original,{'finance_schema_migrations','sqlite_sequence'},closed_stop_verified=True)
    try:
        actual=namespace['inventory'](connection)
    finally:
        connection.close()
    require(identity(original)==before, 'SourceChangedDuringInventory')
    require(namespace['encoded'](actual)==namespace['encoded'](captured), 'StoppedSourceInventoryChanged')
    return dict(capturedSha256='sha256:'+sha(proof['inventorySha256']),
        stoppedSha256='sha256:'+hashlib.sha256(namespace['encoded'](actual)).hexdigest(),
        collectorSha256='sha256:'+sha(proof['collectorSha256']),packageSha256='sha256:'+sha(proof['packageSha256']),
        queryContractSha256='sha256:'+sha(proof['queryContractSha256']),bodyTablesRead=False,writerStopVerified=True)


def scoped_readback(scope, source, target):
    value=scope.get('readback')
    if value is None:return None
    require(isinstance(value,dict) and set(value)=={'runId','checksum'}
            and isinstance(value['runId'],str) and re.fullmatch(r'backtest-[0-9a-f]{16}',value['runId'])
            and isinstance(value['checksum'],str) and re.fullmatch(r'sha256:[0-9a-f]{64}',value['checksum']),
            'ScopedReadbackIdentityInvalid')
    for connection in (source,target):
        rows=connection.execute('SELECT run_id,checksum FROM main.backtest_runs WHERE run_id=?',(value['runId'],)).fetchall()
        require(rows==[(value['runId'],value['checksum'])], 'ScopedReadbackNativeIdentityChanged')
    return value


def qualified_scope_before_write(context,database):
    authority=context['request']['authority'];native=context['native']
    body=context['receipts'].read_owned(Path(authority['qualifiedScopePath']),0,1000,0o640)
    require(context['receipts'].digest(body)==authority['qualifiedScopeSha256'],'ApprovedScopeChanged')
    scope=context['receipts'].decode(body)
    require(scope['version']==1 and scope['coverage']=='owner-approved-qualified-scope'
            and scope['unresolvedExclusions']==[] and 0<len(scope['tables'])<=58,'ApprovedScopeIncomplete')
    original,_=paths(context)
    source_inventory(context,scope,original)
    tables={entry['table'] for entry in scope['tables']}|{'finance_schema_migrations','finance_scientific_lease','backtest_runs'}
    left=open_readonly(original,tables,seconds=60,closed_stop_verified=True)
    right=open_readonly(database,tables,seconds=60,closed_stop_verified=True)
    results=[];started=time.monotonic()
    try:
        require(left.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone()==(99,)
                and right.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone()==(99,),
                'QualifiedPrewriteSchemaChanged')
        scoped_readback(scope,left,right)
        require(left.execute('SELECT COUNT(*) FROM main.finance_scientific_lease').fetchone()==(0,),
                'IncumbentScientificLeaseOwnershipRequiresReview')
        for entry in scope['tables']:
            require(time.monotonic()-started<=60,'PrewriteScopeBudgetExceeded')
            deadline=time.monotonic()+5
            for connection in (left,right):
                connection.set_progress_handler(lambda end=deadline:int(time.monotonic()>end),1000)
            source,_=scope_table(left,entry,native);working,_=scope_table(right,entry,native)
            if source!=working:
                error=RuntimeError('QualifiedPrewriteNativeScopeMismatch')
                error.diagnostic={'table':entry['table'],**compare_rows(source,working)}
                raise error
            results.append({'table':entry['table'],'sha256':scoped_native_digest(entry,source,native)})
    finally:
        left.close();right.close()
    return context['receipts'].digest(encoded(results))


def sync_counters(context):
    """Only the new qualified input's two actual native counters may change."""
    require(context['phase'] == 'prepared', 'CounterSyncPhaseInvalid')
    host_fences(context)
    before_files, _ = holder_audit(context, allow_absent_selected=True)
    authority = context['request']['authority']
    require(authority['qualifiedInputSha256'] !=
            'sha256:5bf19006fbb9bac3fc4432d61c4e2209898dca3671d03a82c4b814fc5d67f15b',
            'ProtectedHistoricalInputMustRemainUnchanged')
    original, active = paths(context)
    require(not active.exists() and not active.is_symlink(), 'SelectedTargetAlreadyExists')
    working = Path(authority['qualifiedInputPath'])
    require(working.resolve(strict=True) == working and working.is_relative_to(ALLOWED_INPUT_ROOT),
            'QualifiedSourcePathInvalid')
    initial = identity(working)
    require(initial == context['request']['qualifiedInputIdentity']
            and initial[:2] != identity(original)[:2], 'QualifiedInputIdentityInvalid')
    info = working.lstat()
    require(info.st_uid == info.st_gid == 1000 and stat.S_IMODE(info.st_mode) == 0o600,
            'QualifiedInputCustodyInvalid')
    for suffix in ('-wal','-shm','-journal'):
        require(not Path(str(working)+suffix).exists() and not Path(str(working)+suffix).is_symlink(),
                'QualifiedInputNotClosed')
    hash_ms=prepared_input_hash(working,authority['qualifiedInputSha256'],authority['qualifiedInputBytes'])
    gov_sha=qualified_govinfo_before_write(context,working)
    scope_sha=qualified_scope_before_write(context,working)
    require(identity(working)==initial,'QualifiedInputChangedDuringPrecheck')
    allowed = {'sqlite_sequence','finance_schema_migrations'}
    source = open_readonly(original, allowed, closed_stop_verified=True)
    target = open_readonly(working, allowed, closed_stop_verified=True)
    try:
        require(source.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone() == (99,)
                and target.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone() == (99,),
                'CounterSyncSchemaInvalid')
        actual_source, actual_input = sequence_identity(source), sequence_identity(target)
    finally:
        source.close(); target.close()
    require(all(counter >= dict(actual_input)[name] for name, counter in actual_source),
            'NativeCounterRegressionRequiresReview')
    changes = [(name, counter) for name, counter in actual_source
               if dict(actual_input)[name] != counter]
    intent = dict(version=1,requestSha256=context['requestSha256'],
        baseInputSha256=authority['qualifiedInputSha256'],inputBeforeIdentity=initial,
        observedSourceCounters=actual_source,inputCountersBefore=actual_input,
        plannedCounterUpdates=len(changes),basePreparedSha256Verified=True,
        preparedInputHashElapsedMs=hash_ms,prewriteQualifiedNativeScopeSha256=scope_sha,
        prewriteGovInfoNativeTablesSha256=gov_sha,sevenGovInfoNativeMetadataSha256=authority['sevenGovInfoNativeMetadataSha256'])
    context['receipts'].write_exclusive(context['folder']/'corporate-cutover-counter-intent.json',encoded(intent))
    if changes:
        connection = sqlite3.connect(working.as_uri()+'?mode=rw',uri=True,timeout=1)
        try:
            connection.execute('PRAGMA trusted_schema=OFF')
            connection.execute('PRAGMA foreign_keys=ON')
            def authorize(action, first, second, database, trigger):
                if action == sqlite3.SQLITE_UPDATE:
                    return sqlite3.SQLITE_OK if first == 'sqlite_sequence' and second == 'seq' and database == 'main' and trigger is None else sqlite3.SQLITE_DENY
                if action == sqlite3.SQLITE_READ:
                    return sqlite3.SQLITE_OK if first == 'sqlite_sequence' and database == 'main' and trigger is None else sqlite3.SQLITE_DENY
                if action == sqlite3.SQLITE_SELECT:
                    return sqlite3.SQLITE_OK
                if action == sqlite3.SQLITE_TRANSACTION:
                    return sqlite3.SQLITE_OK if first in ('BEGIN','COMMIT','ROLLBACK') else sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_DENY
            connection.set_authorizer(authorize)
            deadline = time.monotonic()+5
            connection.set_progress_handler(lambda:int(time.monotonic()>deadline),1000)
            connection.execute('BEGIN IMMEDIATE')
            require(sequence_identity(connection) == actual_input, 'InputCountersChangedBeforeSync')
            for name, counter in changes:
                result = connection.execute('UPDATE main.sqlite_sequence SET seq=? WHERE name=?',(counter,name))
                require(result.rowcount == 1, 'CounterSyncCardinalityInvalid')
            require(connection.total_changes == len(changes)
                    and sequence_identity(connection) == actual_source, 'CounterSyncChangesInvalid')
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()
    for suffix in ('-wal','-shm','-journal'):
        require(not Path(str(working)+suffix).exists() and not Path(str(working)+suffix).is_symlink(),
                'QualifiedInputRecoveryFilesMustBePreservedForReview')
    host_fences(context)
    require(subject_files(context,allow_absent_selected=True)[0] == before_files,
            'OriginalSqliteFilesChangedDuringCounterSync')
    final = identity(working)
    require(final[:2] == initial[:2], 'QualifiedInputFileReplaced')
    report = dict(**intent,inputAfterIdentity=final,inputCountersAfter=actual_source,
                  changedRows=len(changes),totalChanges=len(changes),originalSqliteFilesUnchanged=True,
                  scope='two-native-sqlite-sequence-counters-only; no MAX(id), no research-row rewrite')
    context['receipts'].write_exclusive(context['folder']/'corporate-cutover-counter-reconciliation.json',encoded(report))
    return report


def publish(context):
    host_fences(context)
    before, _ = holder_audit(context, allow_absent_selected=True)
    authority = context['request']['authority']; root = Path(context['request']['volume']['Source'])
    source, target = Path(authority['qualifiedInputPath']), root / Path(authority['newDatabasePath']).name
    require(source.resolve(strict=True) == source and source.is_relative_to(ALLOWED_INPUT_ROOT),
            'QualifiedSourcePathInvalid')
    original = source.lstat()
    counter_body = context['receipts'].read_owned(context['folder']/'corporate-cutover-counter-reconciliation.json',0,1000,0o640)
    counter = context['receipts'].decode(counter_body)
    require(counter['requestSha256'] == context['requestSha256']
            and counter['baseInputSha256'] == authority['qualifiedInputSha256']
            and counter['inputBeforeIdentity'] == context['request']['qualifiedInputIdentity']
            and counter['inputAfterIdentity'] == identity(source)
            and type(counter['changedRows']) is int and counter['changedRows'] in (0,1,2)
            and counter['totalChanges'] == counter['changedRows']
            and counter['originalSqliteFilesUnchanged'] is True, 'CounterReconciliationBindingChanged')
    require(stat.S_ISREG(original.st_mode) and original.st_nlink == 1 and original.st_uid == original.st_gid == 1000
            and stat.S_IMODE(original.st_mode) == 0o600, 'QualifiedSourceCustodyInvalid')
    for suffix in ('-wal', '-shm', '-journal'):
        require(not Path(str(source) + suffix).exists() and not Path(str(source) + suffix).is_symlink(),
                'QualifiedInputNotClosed')
    require(not target.exists() and not target.is_symlink(), 'SelectedTargetAlreadyExists')
    free = shutil.disk_usage(root).free
    require(free >= original.st_size + 2_000_000_000, 'InsufficientQualifiedPublicationSpace')
    intent = dict(requestSha256=context['requestSha256'], sourceIdentity=identity(source),
                  target=str(target), qualifiedInputSha256=authority['qualifiedInputSha256'])
    context['receipts'].write_exclusive(context['folder'] / 'corporate-cutover-publication-intent.json', encoded(intent))
    hashed = hashlib.sha256();copied=0;next_progress=5
    if os.isatty(1):print('PR145: publicerar separat aktiv kopia; 99-inputen bevaras.',flush=True)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with source.open('rb') as src, os.fdopen(fd, 'wb') as dst:
        os.fchown(dst.fileno(), 1654, 1654)
        while True:
            body = src.read(8 * 1024 * 1024)
            if not body:
                break
            hashed.update(body); dst.write(body);copied+=len(body)
            if os.isatty(1) and copied*100//original.st_size>=next_progress:
                print('PR145: kopiering '+str(min(100,copied*100//original.st_size))+'%.',flush=True);next_progress+=5
        dst.flush(); os.fsync(dst.fileno())
    require(identity(source) == intent['sourceIdentity']
            and (counter['changedRows'] != 0 or 'sha256:' + hashed.hexdigest() == authority['qualifiedInputSha256'])
            and target.stat().st_size == original.st_size, 'QualifiedPublicationMismatch')
    # Read actual destination bytes, including unchanged historical bodies.
    # This is sequential file verification, not a second copy or SQL graph scan.
    target_readback_ms=prepared_input_hash(target,'sha256:'+hashed.hexdigest(),original.st_size)
    host_fences(context)
    after, _ = subject_files(context)
    old_names = [Path(authority['oldDatabasePath'] + suffix).name for suffix in ('', '-wal', '-shm')]
    require(all(before[name] == after[name] for name in old_names), 'OriginalSqliteFilesChanged')
    result = dict(version=1, requestSha256=context['requestSha256'], targetIdentity=identity(target),
        sha256='sha256:' + hashed.hexdigest(), bytes=original.st_size,
        targetReadbackVerified=True,targetReadbackMs=target_readback_ms,
        preMigrationInput=dict(path=str(source),identity=identity(source),bytes=original.st_size,
            sha256='sha256:' + hashed.hexdigest(),baseSha256=authority['qualifiedInputSha256'],
            sequenceReceiptSha256=context['receipts'].digest(counter_body)))
    context['receipts'].write_exclusive(context['folder'] / 'corporate-cutover-publication.json', encoded(result))
    return result


def map_boot(context, target):
    host_fences(context)
    expected = context['rollback'] if target == 'rollback' else context['release']
    authority = context['request']['authority']; project = Path(authority['bootProjectDirectory'])
    baseline = context['bootBaseline']
    api = expected['services']['api']
    require('build' not in api and api['pull_policy'] == 'never', 'BootApiNotPinned')
    values = copy.deepcopy(baseline)
    values['services']['api'] = api
    # Compose's !override removes the old floating build/depends_on fields.
    # The complete rendered non-API model carries forward byte-for-value.
    lines = []
    for key, value in values.items():
        if key == 'services':
            lines.append('services:')
            for role, service in value.items():
                tag = '!override ' if role == 'api' else ''
                lines.append('  ' + json.dumps(role) + ': ' + tag + json.dumps(service, separators=(',', ':')))
        else:
            lines.append(json.dumps(key) + ': ' + json.dumps(value, separators=(',', ':')))
    body = ('\n'.join(lines) + '\n').encode()
    prepared = context['folder'] / ('corporate-cutover-boot-' + target + '.yaml')
    context['receipts'].write_exclusive(prepared, body)
    # Verify !override support and the combined effective model before publication.
    base = project / 'compose.yaml'
    rendered = json.loads(docker('compose', '--project-directory', str(project),
        '-f', str(base), '-f', str(prepared), 'config', '--format', 'json'))
    require(rendered == values, 'PreparedBootMappingMismatch')
    path = project / 'compose.override.yaml'
    existing = None
    if path.exists() or path.is_symlink():
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_uid in (0, OPERATOR_UID) and stat.S_IMODE(info.st_mode) in (0o600, 0o644),
                'ExistingBootOverrideCustodyInvalid')
        existing = path.read_bytes()
    receipt_name = 'corporate-cutover-boot-' + target + '-intent.json'
    intent = dict(requestSha256=context['requestSha256'], target=target,
                  priorOverrideSha256=None if existing is None else context['receipts'].digest(existing),
                  newOverrideSha256=context['receipts'].digest(body))
    context['receipts'].write_exclusive(context['folder'] / receipt_name, encoded(intent))
    if existing is not None:
        context['receipts'].write_exclusive(context['folder'] / ('corporate-cutover-boot-' + target + '-original.bin'), existing)
    temporary = project / ('.finance145-override-' + context['request']['nonce'])
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as output:
        os.fchown(output.fileno(), 1000, 1000)
        output.write(body); output.flush(); os.fsync(output.fileno())
    require((path.read_bytes() if path.exists() else None) == existing, 'BootOverrideChangedDuringPreparation')
    os.replace(temporary, path)
    directory = os.open(project, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(directory)
    finally: os.close(directory)
    actual = json.loads(docker('compose', '--project-directory', str(project), 'config', '--format', 'json'))
    require(actual == values, 'PublishedBootMappingMismatch')
    host_fences(context)
    return dict(requestSha256=context['requestSha256'], target=target,
                persistentMappingSha256='sha256:' + hashlib.sha256(encoded(actual)).hexdigest())
def paths(context):
    root = Path(context['request']['volume']['Source'])
    authority = context['request']['authority']
    return root / Path(authority['oldDatabasePath']).name, root / Path(authority['newDatabasePath']).name


def audit(context):
    api, web = host_fences(context)
    before, process = holder_audit(context)
    original, selected = paths(context)
    selected_identity = identity(selected)
    source_identity = identity(original)
    expected_schema = 99 if context['phase'] == 'prepared' else 100
    selected_state(original, 99)
    scope_body = context['receipts'].read_owned(Path(context['request']['authority']['qualifiedScopePath']), 0, 1000, 0o640)
    require(context['receipts'].digest(scope_body) == context['request']['authority']['qualifiedScopeSha256'],
            'ApprovedScopeChanged')
    scope = context['receipts'].decode(scope_body)
    lease = selected_state(selected, expected_schema, scope.get('schema100Objects'),
                           allow_committed_actions=context['phase'] in ('rollback', 'recovered'))
    after, _ = subject_files(context)
    require(before == after, 'FilesChangedDuringReadOnlyStateAudit')
    publication = context['receipts'].decode(context['receipts'].read_owned(
        context['folder'] / 'corporate-cutover-publication.json', 0, 1000, 0o640))
    require(publication['requestSha256'] == context['requestSha256'], 'PublicationBindingChanged')
    authority = context['request']['authority']
    if context['phase'] == 'prepared':
        require(publication['targetIdentity'] == selected_identity
                and publication['preMigrationInput']['baseSha256'] == authority['qualifiedInputSha256']
                and publication['bytes'] == selected_identity[2], 'PublishedInputChanged')
    else:
        require(publication['targetIdentity'][:2] == selected_identity[:2], 'PublishedInputReplaced')
    require(publication['preMigrationInput']['identity'] == identity(Path(authority['qualifiedInputPath']))
            and publication['preMigrationInput']['path'] == authority['qualifiedInputPath'],
            'PreservedPreMigrationInputChanged')
    baseline_body = context['receipts'].read_owned(context['folder'] / 'corporate-cutover-original-files.json',
                                                  0, 1000, 0o640)
    original_files = {Path(authority['oldDatabasePath'] + suffix).name:
                      after[Path(authority['oldDatabasePath'] + suffix).name] for suffix in ('', '-wal', '-shm')}
    require(context['receipts'].decode(baseline_body)['files'] == original_files, 'OriginalSqliteFilesChanged')
    actual_boot = json.loads(docker('compose', '--project-directory', authority['bootProjectDirectory'],
                                   'config', '--format', 'json'))
    expected = context['rollback'] if context['phase'] in ('rollback', 'recovered') else context['release']
    model = copy.deepcopy(context['bootBaseline'])
    model['services']['api'] = expected['services']['api']
    require(actual_boot == model, 'PersistentMappingMismatch')
    host_fences(context)
    require(subject_files(context)[0] == after, 'FilesChangedAfterAudit')
    return dict(version=1, phase=context['phase'], requestSha256=context['requestSha256'],
        coverageComplete=True, writerStopVerified=True, apiStopped=True, webStopped=True,
        apiIdentityVerified=True, webIdentityVerified=True, mountOverlaysExcluded=True,
        holders=[], auditErrors=[], leaseRows=lease, startBarrier=context['request']['startBarrier'],
        volume=context['request']['volume'], files=context['request']['files'],
        selectedFile=dict(path=authority['newDatabasePath'], device=context['request']['subjectDevice'],
            inode=selected_identity[1], bytes=selected_identity[2],
            sha256=publication['sha256'] if context['phase'] == 'prepared' else None),
        selectedFileIdentity=selected_identity, sourceFileIdentity=source_identity,
        originalFilesSha256=context['receipts'].digest(encoded(original_files)),
        schemaVersion=expected_schema, persistentMappingSha256=context['receipts'].digest(encoded(actual_boot)),
        processAudit=process, subjectFileIdentities=after, preMigrationInput=publication['preMigrationInput'], checks=dict.fromkeys(HOST_CHECKS, True))


def quoted(name):
    require(isinstance(name, str) and re.fullmatch('[a-z][a-z0-9_]*', name), 'ScopeIdentifierInvalid')
    return '"' + name + '"'


def scope_table(connection, entry, native):
    table = entry['table']; quoted(table)
    objects = connection.execute('SELECT type,sql FROM main.sqlite_master WHERE name=?', (table,)).fetchall()
    require(len(objects) == 1 and objects[0][0] == 'table'
            and re.match(r'^CREATE TABLE', objects[0][1], re.IGNORECASE), 'ScopePhysicalTableRequired')
    layout = connection.execute('PRAGMA main.table_xinfo(' + quoted(table) + ')').fetchall()
    require(layout and not any(row[6] for row in layout), 'ScopeLayoutInvalid')
    columns = [row[1] for row in layout]
    keys = [row[1] for row in sorted(layout, key=lambda row: row[5]) if row[5]]
    endpoint_projection = (table == 'acquisitions' and entry.get('schema100EndpointDefaultEod') is True
        and columns == entry['columns'] + ['endpoint']
        and tuple(layout[-1][2:6]) == ('TEXT', 1, "'eod'", 0))
    require(keys and (columns == entry['columns'] or endpoint_projection)
            and keys == entry['primaryKey'], 'ScopeLayoutChanged')
    maximum = entry['maximumRows']
    require(type(maximum) is int and 0 <= maximum <= 10_000, 'ScopeRowBudgetInvalid')
    sql = 'SELECT ' + ','.join(quoted(name) for name in columns) + ' FROM main.' + quoted(table)
    parameters = []
    selector = entry['selector']
    if selector is not None:
        require(set(selector) == {'keys'} and isinstance(selector['keys'], list)
                and len(selector['keys']) <= 10_000, 'ScopeSelectorInvalid')
        values = selector['keys']
        require(all(isinstance(row, list) and len(row) == len(keys)
                    and all(type(value) in (str, int) for value in row) for row in values),
                'ScopeSelectorInvalid')
        require(len({encoded(row) for row in values}) == len(values), 'ScopeDuplicateKey')
        if not values:
            sql += ' WHERE 0'
        else:
            sql += ' WHERE (' + ','.join(quoted(key) for key in keys) + ') IN (VALUES '
            sql += ','.join('(' + ','.join('?' for _ in keys) + ')' for _ in values) + ')'
            parameters = [value for row in values for value in row]
    sql += ' ORDER BY ' + ','.join(quoted(key) + ' COLLATE BINARY' for key in keys) + ' LIMIT ?'
    parameters.append(maximum + 1)
    rows, bytes_read = {}, 0
    positions = [columns.index(key) for key in keys]
    for row in connection.execute(sql, parameters):
        require(not any(row[pos] is None for pos in positions), 'ScopeNullKey')
        if endpoint_projection:
            require(row[-1] == 'eod', 'Schema100EndpointProjectionInvalid')
            row = row[:-1]
        data = [native.typed(value) for value in row]
        key = native.encoded([data[pos] for pos in positions])
        require(key not in rows, 'ScopeDuplicateKey')
        bytes_read += len(native.encoded(data))
        require(bytes_read <= 64 * 1024 * 1024 and len(rows) < maximum, 'ScopeReadBudgetExceeded')
        rows[key] = data
    return rows, bytes_read


def scoped_native_digest(entry, rows, native):
    header = {'format': 'finance-table-identity-v1', 'table': entry['table'],
              'columns': entry['columns'], 'primaryKey': entry['primaryKey']}
    hashed = hashlib.sha256()
    for value in [header, *rows.values()]:
        body = native.encoded(value)
        hashed.update(len(body).to_bytes(8, 'big')); hashed.update(body)
    return 'sha256:' + hashed.hexdigest()


def compare_rows(left, right):
    shared = left.keys() & right.keys()
    return dict(expectedRows=len(left), actualRows=len(right),
        missingRows=len(left.keys() - right.keys()), unexpectedRows=len(right.keys() - left.keys()),
        mismatchedRows=sum(left[key] != right[key] for key in shared),
        mismatchedFields=sum(sum(a != b for a, b in zip(left[key], right[key])) for key in shared))


def package_rows(table, native):
    positions = [table['columns'].index(key) for key in table['primaryKey']]
    result = {}
    for row in table['rows']:
        key = native.encoded([row[pos] for pos in positions])
        require(key not in result, 'GovInfoDuplicateNativeKey')
        result[key] = row
    return result


def validated_package(body, expected, native):
    require(len(body) <= native.MAX_BYTES and 'sha256:' + hashlib.sha256(body).hexdigest() == expected,
            'GovInfoPackageBindingChanged')
    package = json.loads(body)
    require(package['format'] == 'finance-govinfo-native-export-v1' and package['complete'] is True
            and package['schemaVersion'] == 99 and package['writerStopVerified'] is False
            and package['qualifiedCopyCompared'] is False and package['releaseReceipt'] is False,
            'GovInfoPackageInvalid')
    require(package['packs'] == [dict(zip(('pack', 'revision', 'observationCount', 'rawArtifactSha256'), pack))
                                 for pack in native.PACKS], 'GovInfoPackSetChanged')
    require([table['table'] for table in package['tables']] == list(native.COLUMNS), 'GovInfoTableSetChanged')
    for table, count in zip(package['tables'], (7, 7, 1118)):
        name = table['table']
        require(table['columns'] == list(native.COLUMNS[name])
                and table['primaryKey'] == list(native.KEYS[name])
                and table['rowCount'] == len(table['rows']) == count
                and all(len(row) == len(table['columns']) for row in table['rows']), 'GovInfoTableInvalid')
        digest = hashlib.sha256()
        header = {key: table[key] for key in ('format', 'table', 'columns', 'primaryKey')}
        require(header['format'] == 'finance-table-identity-v1', 'GovInfoCodingInvalid')
        for row in [header, *table['rows']]:
            data = native.encoded(row); digest.update(len(data).to_bytes(8, 'big')); digest.update(data)
        require(digest.hexdigest() == table['sha256'], 'GovInfoTableHashChanged')
    return package


def sequence_identity(connection):
    rows = connection.execute('SELECT name,seq FROM main.sqlite_sequence ORDER BY name COLLATE BINARY').fetchall()
    require(len(rows) == 2 and {row[0] for row in rows} == {'acquisitions', 'research_operational_incidents'}
            and all(type(row[1]) is int and row[1] >= 0 for row in rows), 'NativeSequenceCoverageChanged')
    return [list(row) for row in rows]


def reconcile(context):
    host_fences(context)
    folder, authority = context['folder'], context['request']['authority']
    host = context['receipts'].decode(context['receipts'].read_owned(folder /
        ('corporate-cutover-' + context['phase'] + '-host-audit.json'), 0, 1000, 0o640))
    require(host['coverageComplete'] is True and host['writerStopVerified'] is True
            and host['requestSha256'] == context['requestSha256'] and host['phase'] == context['phase'],
            'FreshHostAuditRequired')
    original, selected = paths(context)
    require(identity(original) == host['sourceFileIdentity']
            and identity(selected) == host['selectedFileIdentity']
            and subject_files(context)[0] == host['subjectFileIdentities'], 'StoppedFilesChanged')
    scope_body = context['receipts'].read_owned(Path(authority['qualifiedScopePath']), 0, 1000, 0o640)
    require(context['receipts'].digest(scope_body) == authority['qualifiedScopeSha256'], 'ApprovedScopeChanged')
    scope = context['receipts'].decode(scope_body)
    require(scope['version'] == 1 and scope['coverage'] == 'owner-approved-qualified-scope'
            and scope['unresolvedExclusions'] == [] and isinstance(scope['tables'], list)
            and 0 < len(scope['tables']) <= 58, 'ApprovedScopeIncomplete')
    inventory_proof=source_inventory(context,scope,original)
    # Historical proofs remain explicitly reused; no global graph/body claim is added.
    references = []
    for item in scope['historicalProofs']:
        path = Path(item['path'])
        require(path.is_absolute() and path.is_relative_to(ALLOWED_INPUT_ROOT), 'HistoricalProofPathInvalid')
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid in (0, OPERATOR_UID)
                and 0 < info.st_size <= 16_000_000, 'HistoricalProofCustodyInvalid')
        body = path.read_bytes()
        require(context['receipts'].digest(body) == item['sha256'] and identity(path)[:3] == [
            info.st_dev, info.st_ino, info.st_size], 'HistoricalProofChanged')
        references.append(dict(sha256=item['sha256'], scope=item['scope']))
    require(references, 'HistoricalRecoveryProofRequired')
    require(scope['isolatedRestoreProofSha256'] == authority['isolatedRestoreProofSha256']
            and scope['currentBinaryRollbackProofSha256'] == authority['currentBinaryRollbackProofSha256'],
            'HistoricalProofBindingChanged')
    derived_caches = scope.get('postMigrationDerivedCaches', [])
    require(isinstance(derived_caches, list) and len(derived_caches) == len(set(derived_caches))
            and set(derived_caches) <= {'backtest_catalog_projection', 'backtest_catalog_pending', 'finance_retention_counts'},
            'PostMigrationCachePolicyInvalid')
    exclusions = scope.get('heldExclusions', [])
    require(isinstance(exclusions, list) and all(isinstance(item, dict)
            and isinstance(item.get('scope'), str) and item['scope']
            and isinstance(item.get('reason'), str) and item['reason']
            and item.get('originalRetainedOnPlace') is True for item in exclusions), 'HeldExclusionUnaccounted')
    native = context['native']
    package_body = context['receipts'].read_owned(Path(authority['nativeGovInfoPackagePath']), 1000, 1000, 0o600, native.MAX_BYTES)
    package = validated_package(package_body, authority['sevenGovInfoNativeMetadataSha256'], native)
    tables = {entry['table'] for entry in scope['tables']} | set(native.COLUMNS) | {'finance_schema_migrations', 'sqlite_sequence','backtest_runs'}
    if context['phase'] != 'prepared':
        tables |= {'eodhd_action_revisions', 'eodhd_action_events'}
    require(len({entry['table'] for entry in scope['tables']}) == len(scope['tables']), 'ScopeDuplicateTable')
    # Each bounded read uses the existing five-second statement budget. The
    # whole explicitly approved final delta has a separate fixed 60s ceiling.
    source = open_readonly(original, tables, seconds=60, closed_stop_verified=True)
    target = open_readonly(selected, tables, seconds=60, closed_stop_verified=True)
    started = time.monotonic(); results = []; govinfo_rows = []; readback = None; actions = []
    try:
        require(source.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone() == (99,),
                'SourceSchemaChanged')
        require(target.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone()
                == ((99 if context['phase'] == 'prepared' else 100),), 'TargetSchemaChanged')
        for expected in package['tables']:
            table = expected['table']; selector = 'canonical_revision_id' if table == 'macro_candidates' else 'revision_id'
            revisions = tuple(pack[1] for pack in native.PACKS)
            left_budget, right_budget = native.Budget(), native.Budget()
            left_layout, right_layout = native.layout(source, table), native.layout(target, table)
            require([list(row) for row in left_layout] == expected['layout']
                    == [list(row) for row in right_layout], 'GovInfoNativeLayoutChanged')
            left = [[native.typed(value) for value in row] for row in native.rows_for(source, table, selector, revisions, left_budget)]
            right = [[native.typed(value) for value in row] for row in native.rows_for(target, table, selector, revisions, right_budget)]
            left_index = package_rows({**expected, 'rows': left}, native)
            right_index = package_rows({**expected, 'rows': right}, native)
            packaged = package_rows(expected, native)
            actual_comparison = compare_rows(packaged, right_index)
            source_comparison = compare_rows(packaged, left_index)
            if left_index != packaged:
                error = RuntimeError('CurrentSourceGovInfoMetadataChanged')
                error.diagnostic = {'table': table, 'side': 'incumbent-versus-package', **source_comparison}
                raise error
            actual_comparison['table'] = table
            govinfo_rows.append(actual_comparison)
            if right_index != packaged:
                error = RuntimeError('GovInfoFinalNativeMetadataMismatch')
                error.diagnostic = {'table': table, 'side': 'selected-versus-package', **actual_comparison}
                raise error
        readback=scoped_readback(scope,source,target)
        source_sequences, target_sequences = sequence_identity(source), sequence_identity(target)
        if context['phase'] == 'prepared':
            require(source_sequences == target_sequences, 'NativeSequenceCounterMismatch')
        else:
            require(all(value >= dict(source_sequences)[name] for name, value in target_sequences),
                    'NativeSequenceCounterRegressed')
        for entry in scope['tables']:
            require(time.monotonic() - started <= 60, 'FinalScopeBudgetExceeded')
            deadline = time.monotonic() + 5
            for connection in (source, target):
                connection.set_progress_handler(lambda end=deadline: int(time.monotonic() > end), 1000)
            left, left_bytes = scope_table(source, entry, native)
            right, right_bytes = scope_table(target, entry, native)
            if entry['table'] == 'backtest_runs':
                require('run_id' in entry['columns'] and 'checksum' in entry['columns'] and right,
                        'ReadbackQualifiedRunMissing')
                native_row = right[sorted(right)[0]]
                run = native_row[entry['columns'].index('run_id')]
                checksum = native_row[entry['columns'].index('checksum')]
                require(run[0] == checksum[0] == 'text'
                        and re.fullmatch(r'backtest-[0-9a-f]{16}', run[1])
                        and re.fullmatch(r'sha256:[0-9a-f]{64}', checksum[1]), 'ReadbackNativeIdentityInvalid')
                readback = dict(runId=run[1], checksum=checksum[1])
            row = dict(table=entry['table'], **compare_rows(left, right),
                       sourceBytesRead=left_bytes, targetBytesRead=right_bytes,
                       sourceSha256=scoped_native_digest(entry, left, native),
                       targetSha256=scoped_native_digest(entry, right, native))
            retained_cache = context['phase'] != 'prepared' and entry['table'] in derived_caches
            if left != right and not retained_cache:
                error = RuntimeError('ScopedNativeFieldMismatch')
                error.diagnostic = {'table': entry['table'], **row}
                raise error
            row['comparisonPolicy'] = 'retain-active-derived-cache' if retained_cache else 'exact-native'
            results.append(row)
            require(time.monotonic() - started <= 60, 'FinalScopeBudgetExceeded')
        require(readback is not None, 'ReadbackQualifiedRunMissing')
        if context['phase'] != 'prepared':
            for table in ('eodhd_action_revisions', 'eodhd_action_events'):
                layout = target.execute('PRAGMA main.table_xinfo(' + quoted(table) + ')').fetchall()
                entry = dict(table=table, columns=[row[1] for row in layout],
                    primaryKey=[row[1] for row in sorted(layout, key=lambda row: row[5]) if row[5]],
                    maximumRows=10000, selector=None)
                rows, _ = scope_table(target, entry, native)
                actions.append(dict(table=table, rows=len(rows), sha256=scoped_native_digest(entry, rows, native)))
    finally:
        source.close(); target.close()
    host_fences(context)
    require(identity(original) == host['sourceFileIdentity'] and identity(selected) == host['selectedFileIdentity']
            and subject_files(context)[0] == host['subjectFileIdentities'],
            'FilesChangedDuringFinalScopeRead')
    protected = [row for row in results if row['comparisonPolicy'] == 'exact-native']
    require(protected, 'ProtectedFinalScopeEmpty')
    commitment = context['receipts'].digest(encoded(dict(tables=[
        {'table': row['table'], 'sha256': row['targetSha256']} for row in protected],
        sequences=target_sequences, actions=actions)))
    if context['phase'] == 'recovered':
        before = context['receipts'].decode(context['receipts'].read_owned(folder /
            'corporate-cutover-rollback-scoped-reconciliation.json', 0, 1000, 0o640))
        require(before['requestSha256'] == context['requestSha256'] and before['phase'] == 'rollback'
                and before['qualifiedScopeSha256'] == authority['qualifiedScopeSha256']
                and before['committedStateSha256'] == commitment and before['readback'] == readback
                and before['qualifiedCopyIdentity'][:2] == host['selectedFileIdentity'][:2],
                'PredecessorCommittedWritesChanged')
    result = dict(version=1, requestSha256=context['requestSha256'], phase=context['phase'],
        readback=readback, committedStateSha256=commitment, sourceInventory=inventory_proof, activeNativeSequenceCounters=target_sequences,
        actionTables=actions, comparisonComplete=True, writerStopVerified=True, finalProductionReconciliation=True,
        allNativeFieldsCompared=True, qualifiedScopeSha256=authority['qualifiedScopeSha256'],
        sourceScopedResearchSha256=context['receipts'].digest(encoded({'sequences': source_sequences, 'tables': [
            {'table': row['table'], 'sha256': row['sourceSha256']} for row in protected]})),
        qualifiedScopedResearchSha256=context['receipts'].digest(encoded({'sequences': source_sequences, 'tables': [
            {'table': row['table'], 'sha256': row['targetSha256']} for row in protected]})),
        originalFilesSha256=host['originalFilesSha256'], isolatedRestoreProofSha256=authority['isolatedRestoreProofSha256'],
        currentBinaryRollbackProofSha256=authority['currentBinaryRollbackProofSha256'],
        missingRows=0, unexpectedRows=0, mismatchedRows=0, unresolvedExclusions=0,
        sourceCopyIdentity=host['sourceFileIdentity'], qualifiedCopyIdentity=host['selectedFileIdentity'],
        reusedHistoricalProofs=references, currentNativeTables=results, heldExclusions=exclusions,
        nativeSequenceCounters=source_sequences,
        accountedDerivedCacheDifferences=[row for row in results if row['comparisonPolicy'] == 'retain-active-derived-cache'
            and (row['missingRows'] or row['unexpectedRows'] or row['mismatchedRows'])],
        coverage='explicit-approved-scoped-delta-plus-reused-historical-proofs; no new full-graph claim')
    govinfo = dict(format='finance-govinfo-native-comparison-v1', comparisonComplete=True,
        nativeMetadataMatch=True, packageSha256=authority['sevenGovInfoNativeMetadataSha256'],
        qualifiedCopyIdentity=host['selectedFileIdentity'], tables=govinfo_rows, writerStopVerified=True,
        finalProductionReconciliation=True, releaseReceipt=False,
        requestSha256=context['requestSha256'], phase=context['phase'])
    for name, value in (('scoped-reconciliation', result), ('govinfo-comparison', govinfo)):
        context['receipts'].write_exclusive(folder /
            ('corporate-cutover-' + context['phase'] + '-' + name + '.json'), encoded(value))
    return result
def load_verified(context, name):
    authority = context['request']['authority']
    path = DIAGNOSTICS / name
    body = path.read_bytes()
    require('sha256:' + hashlib.sha256(body).hexdigest() == authority['operatorCodeSha256'][name],
            'OperatorComponentChanged')
    # Execute only bytes whose SHA is in the root-owned, separately approved
    # authority, never a post-check import from a mutable pathname.
    namespace = {'__name__': name.replace('-', '_'), '__file__': str(path)}
    exec(compile(body, str(path), 'exec'), namespace)
    return type('VerifiedComponent', (), namespace)


def custody_body(path, uid, gid, mode, limit=1_000_000):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == uid and before.st_gid == gid
                and stat.S_IMODE(before.st_mode) == mode
                and 0 < before.st_size <= limit, 'EvidenceCustodyInvalid')
        body = stream.read(limit + 1)
        require(len(body) == before.st_size and stable(before, os.fstat(stream.fileno()))
                and stable(before, path.lstat()), 'EvidenceChanged')
    return body


def load_context(run, phase, authority_path):
    require(re.fullmatch(r'run-[0-9a-f]{32}', run), 'RunInvalid')
    folder = STATE / run
    require(folder.resolve(strict=True) == folder, 'RunPathInvalid')
    info = folder.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == info.st_gid == 1000
            and stat.S_IMODE(info.st_mode) == 0o700, 'RunCustodyInvalid')
    authority_body = custody_body(authority_path, 0, 1000, 0o640)
    authority = json.loads(authority_body)
    self_body = Path(__file__).read_bytes()
    require('sha256:' + hashlib.sha256(self_body).hexdigest()
            == authority['operatorCodeSha256'][Path(__file__).name], 'OperatorCodeChanged')
    request_body = custody_body(folder / 'corporate-cutover-request.json', 1000, 1000, 0o600)
    request = json.loads(request_body)
    require(request['authority'] == authority
            and request['authoritySha256'] == 'sha256:' + hashlib.sha256(authority_body).hexdigest(),
            'RootAuthorityBindingChanged')
    context = dict(folder=folder, phase=phase, request=request,
                   requestSha256='sha256:' + hashlib.sha256(request_body).hexdigest())
    context['receipts'] = load_verified(context, 'finance-corporate-cutover-receipt.py')
    context['native'] = load_verified(context, 'finance-govinfo-native-export.py')
    # Use the shared duplicate-key checker after loading its bound bytes.
    require(context['receipts'].decode(request_body) == request
            and context['receipts'].decode(authority_body) == authority, 'DuplicateBindingInvalid')
    for name in ('release', 'rollback'):
        body = custody_body(folder / (name + '.json'), 1000, 1000, 0o600)
        value = context['receipts'].decode(body)
        require(context['receipts'].digest(encoded(value)) == request[name + 'Sha256'],
                'FrozenComposeChanged')
        context[name] = value
    baseline = context['receipts'].decode(custody_body(folder / 'corporate-cutover-boot-baseline.json',
                                                     1000, 1000, 0o600))
    require(context['receipts'].digest(encoded(baseline)) == authority['bootBaselineSha256'],
            'BootBaselineChanged')
    context['bootBaseline'] = baseline
    return context


def save_failure(folder, phase, action, error):
    import traceback
    reason = str(error.args[0]) if error.args else type(error).__name__
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,95}', reason):
        reason = type(error).__name__
    locations = [dict(file=Path(frame.filename).name, line=frame.lineno, function=frame.name)
                 for frame in traceback.extract_tb(error.__traceback__)[-8:]]
    diagnostic = getattr(error, 'diagnostic', {})
    safe = {}
    permitted = {'table', 'side', 'command', 'exit', 'stdoutBytes', 'stderrBytes', 'stderrSha256',
        'expectedRows', 'actualRows', 'missingRows', 'unexpectedRows', 'mismatchedRows', 'mismatchedFields',
        'sourceBytesRead', 'targetBytesRead', 'sourceSha256', 'targetSha256'}
    if isinstance(diagnostic, dict):
        for key, value in diagnostic.items():
            if key in permitted and (type(value) is int or isinstance(value, str)
                    and len(value) <= 160 and re.fullmatch(r'[A-Za-z0-9_.:-]+', value)):
                safe[key] = value
    value = dict(status='UNKNOWN', operation=action, phase=phase, exception=type(error).__name__,
                 reason=reason, locations=locations, diagnostic=safe, releaseReceiptCreated=False,
                 noServiceStart=True, originalDatabaseSqlWritten=False,
                 qualifiedInputSqlState='UNKNOWN' if action == 'counters' else 'NOT_MODIFIED_BY_THIS_STEP')
    path = folder / ('corporate-cutover-' + phase + '-' + action + '-failure.json')
    body = encoded(value)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
    with os.fdopen(fd, 'wb') as stream:
        os.fchown(stream.fileno(), 0, 1000); os.fchmod(stream.fileno(), 0o640)
        stream.write(body); stream.flush(); os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--phase', choices=('prepared', 'migrated', 'rollback', 'recovered'), required=True)
    parser.add_argument('--authority', required=True, type=Path)
    parser.add_argument('--action', choices=('counters', 'publish', 'mapping', 'audit', 'reconcile', 'receipt', 'prepare', 'verify', 'rollback', 'recovered'), required=True)
    args = parser.parse_args()
    require(os.getuid() == os.geteuid() == os.getgid() == os.getegid() == 0, 'LocalRootOperatorRequired')
    require(os.isatty(0) and os.isatty(1), 'InteractiveOperatorRequired')
    # Do not let caller-selected Docker/Compose contexts or interpolation replace
    # the installed unit's real default inputs.
    for key in list(os.environ):
        if key.startswith(('DOCKER_', 'COMPOSE_')):
            del os.environ[key]
    context = load_context(args.run, args.phase, args.authority)
    failure = context['folder'] / ('corporate-cutover-' + args.phase + '-' + args.action + '-failure.json')
    require(not failure.exists() and not failure.is_symlink()
            and not list(context['folder'].glob('corporate-cutover-' + args.phase + '-*-failure.json')),
            'PriorOperationNeedsManualReview')
    print('OPERATÖR: ' + context['request']['authority']['operator'], flush=True)
    try:
        answer = input('Bekräfta inventerade och stoppade API/Web/CLI/restore/hostjobb samt fortsatt spärrade manuella/cron/timer/agent-starter. Skriv INVENTERAT_STOPPAT_ENSAM: ')
        require(answer == 'INVENTERAT_STOPPAT_ENSAM', 'ExclusiveOperatorWindowNotAttested')
        presets = {'prepare': ('prepared', ('counters', 'publish', 'mapping', 'audit', 'reconcile', 'receipt')),
                   'verify': ('migrated', ('audit', 'reconcile', 'receipt')),
                   'rollback': ('rollback', ('mapping', 'audit', 'reconcile', 'receipt')),
                   'recovered': ('recovered', ('audit', 'reconcile', 'receipt'))}
        if args.action in presets:
            phase, actions = presets[args.action]
            require(args.phase == phase, 'PresetPhaseInvalid')
        else:
            actions = (args.action,)
        for action in actions:
            context['operation'] = action
            print('PR145: '+action+'.',flush=True)
            if action == 'counters':
                sync_counters(context)
            elif action == 'publish':
                require(args.phase == 'prepared', 'PublicationPhaseInvalid')
                host_fences(context)
                before, _ = subject_files(context, allow_absent_selected=True)
                authority = context['request']['authority']
                original = {Path(authority['oldDatabasePath'] + suffix).name:
                            before[Path(authority['oldDatabasePath'] + suffix).name] for suffix in ('', '-wal', '-shm')}
                context['receipts'].write_exclusive(context['folder'] / 'corporate-cutover-original-files.json',
                    encoded(dict(requestSha256=context['requestSha256'], files=original)))
                publish(context)
            elif action == 'mapping':
                target = 'rollback' if args.phase in ('rollback', 'recovered') else 'release'
                result = map_boot(context, target)
                context['receipts'].write_exclusive(context['folder'] /
                    ('corporate-cutover-boot-' + target + '-result.json'), encoded(result))
            elif action == 'audit':
                result = audit(context)
                context['receipts'].write_exclusive(context['folder'] /
                    ('corporate-cutover-' + args.phase + '-host-audit.json'), encoded(result))
            elif action == 'reconcile':
                reconcile(context)
            else:
                receipts = context['receipts']; reports = []
                for name in ('host-audit', 'scoped-reconciliation', 'govinfo-comparison'):
                    reports.append(receipts.decode(receipts.read_owned(context['folder'] /
                        ('corporate-cutover-' + args.phase + '-' + name + '.json'), 0, 1000, 0o640)))
                request = receipts.read_owned(context['folder'] / 'corporate-cutover-request.json', 1000, 1000, 0o600)
                authority = receipts.read_owned(args.authority, 0, 1000, 0o640)
                value = receipts.assemble(request, authority, *reports, args.phase)
                host_fences(context)
                original, selected = paths(context)
                require(identity(original) == reports[0]['sourceFileIdentity']
                        and identity(selected) == reports[0]['selectedFileIdentity']
                        and subject_files(context)[0] == reports[0]['subjectFileIdentities'], 'FilesChangedBeforeReceipt')
                receipts.write_exclusive(context['folder'] /
                    ('corporate-cutover-' + args.phase + '.json'), encoded(value))
    except BaseException as error:
        save_failure(context['folder'], args.phase, context.get('operation', args.action), error)
        raise SystemExit('PR145_INCOMPLETE: inspect private operation failure; no automatic retry') from None
    print('PR145_' + args.action.upper() + '_COMPLETE')
    print('Ingen tjänstestart, SQL-skrivning i originaldatabasen, manuell SQLite-filborttagning eller automatisk återställning.')


if __name__ == '__main__':
    main()
