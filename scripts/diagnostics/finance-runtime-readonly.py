#!/usr/bin/env python3
"""Operator-only aggregate diagnostics; no host changes, provider calls or payload output.

snapshot/layout: existing, verified, self-contained, inactive SQLite backup only.
layout reads schema metadata only; it performs no row comparison or qualification.
http: one bounded authenticated GET; proc: kernel counters only, no trace attachment.
Never pass credentials or private paths on argv. Errors deliberately omit exception text.
"""
import collections
from contextlib import closing
import getpass
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

TABLES = (
    'observations', 'revisions', 'payloads', 'feature_values', 'feature_revisions',
    'backtest_runs', 'backtest_events', 'backtest_fills', 'backtest_equity',
    'robustness_evaluations', 'robustness_windows', 'robustness_parameter_sensitivity',
    'robustness_cost_sensitivity', 'robustness_run_references',
)
CANONICAL = '''SELECT o.instrument_id,o.symbol,o.session_date,o.close,o.acquired_utc,o.revision_id
FROM (SELECT DISTINCT instrument_id,session_date FROM observations) AS keys
JOIN observations AS o ON o.rowid=(SELECT latest.rowid FROM observations AS latest
WHERE latest.instrument_id=keys.instrument_id AND latest.session_date=keys.session_date
ORDER BY latest.acquired_utc DESC,latest.revision_id DESC LIMIT 1)
ORDER BY o.instrument_id,o.session_date'''
CATALOG = 'SELECT result_json,run_id,checksum FROM backtest_runs ORDER BY strategy_id,cost_model,run_id'
REVISION = 'bc18db1d192181519d3becfac950efd6f1f7491e'


def emit(**values):
    print(json.dumps(values), flush=True)


def provenance():
    # Metadata only. Never invoke deployer/preflight, compose config, exec or logs.
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location('release', Path(__file__).resolve().parents[1] / 'deploy-standard.py')
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)

    def command(*args):
        if args[0] == 'docker':
            args = ('docker', '--host', 'unix:///var/run/docker.sock', *args[1:])
        return subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30).stdout

    def check(value):
        if not value:
            raise ValueError()

    containers = {}
    for role in ('api', 'web'):
        ids = command('docker', 'ps', '-q', '--filter', 'label=com.docker.compose.project=bigbrain-sprint1',
                      '--filter', 'label=com.docker.compose.service=' + role).split()
        check(len(ids) == 1)
        containers[role] = json.loads(command('docker', 'inspect', ids[0].decode()))[0]
    api, web = containers['api'], containers['web']
    labels = api['Config']['Labels']
    source = labels['com.docker.compose.project.config_files']
    check(release.Deployment.standard_release_compose(source))
    folder = Path(source).parent

    def read(name):
        return json.loads(release.private_release_file(folder / name).read_text())

    def digest(name):
        return hashlib.sha256(release.private_release_file(folder / name).read_bytes()).hexdigest()

    build, receipt, prior, manifest = (read(n) for n in
        ('build.json', 'receipt.json', 'provenance.json', 'operational-composition.json'))
    journal = release.private_release_file(folder / 'journal.jsonl').read_text().splitlines()
    check(journal and json.loads(journal[-1])['phase'] == 'PASS')
    expected = {**release.operational_source_contract(REVISION), 'acceptedMain': REVISION,
                'priorComposition': prior['priorComposition'],
                'priorBuildReceiptSha256': prior['buildReceiptSha256'],
                'priorOverviewReceiptSha256': prior['overviewReceiptSha256']}
    check(manifest == expected)
    check(re.fullmatch(r'run-[0-9a-f]{32}', prior['priorRun']))
    previous = folder.parent / prior['priorRun']
    for name, expected_hash in (('build.json', prior['buildReceiptSha256']),
                                ('receipt.json', prior['overviewReceiptSha256']),
                                ('overview-composition.json', prior['priorComposition'].removeprefix('sha256:'))):
        check(hashlib.sha256(release.private_release_file(previous / name).read_bytes()).hexdigest() == expected_hash)
    previous_receipt = json.loads(release.private_release_file(previous / 'receipt.json').read_text())
    previous_journal = release.private_release_file(previous / 'journal.jsonl').read_text().splitlines()
    check(previous_journal and json.loads(previous_journal[-1])['phase'] == 'PASS')
    check(receipt['previous'] == previous_receipt['images'] and previous_receipt['revision'] == release.OPERATIONAL_RUNTIME)
    composition = 'sha256:' + digest('operational-composition.json')
    images = {r: c['Image'] for r, c in containers.items()}
    check(build['revision'] == receipt['revision'] == labels['org.opencontainers.image.revision'] == REVISION)
    check(receipt.get('deterministicSchedulerEnabled') is True)
    check(build['images'] == receipt['images'] == images)
    check(build['sourceRevision'] == release.PR129_BASE and build['overviewSourceComposition'] == composition)
    check(build['archiveSha256'] == digest('source.tar') == hashlib.sha256(command('git', 'archive', '--format=tar', release.PR129_BASE)).hexdigest())
    check(build['tree'] == command('git', 'rev-parse', release.PR129_BASE + '^{tree}').decode().strip())
    api_refs = {release.RUNTIME_REPOSITORY + ':10.0', release.SDK_REPOSITORY + ':' + release.SDK_VERSION}
    check(set(build['bases']) == api_refs and build['bases'] == {ref: prior['bases'][ref] for ref in api_refs})
    check(build['runtime']['image'] == images['api'] and build['runtime']['dockerfileSha256'] == digest('api.Dockerfile'))
    baseline = read('runtime-baseline.json')['originals']['web']
    check(baseline == dict(id=web['Id'], image=web['Image'], fingerprint=release.fingerprint(web), startedAt=web['State']['StartedAt']))
    check(receipt['previous']['web'] == images['web'])
    for role, c in containers.items():
        image_labels = json.loads(command('docker', 'image', 'inspect', c['Image']))[0]['Config']['Labels']
        expected_revision = REVISION if role == 'api' else release.OPERATIONAL_RUNTIME
        expected_composition = composition if role == 'api' else prior['priorComposition']
        for key, value in (('org.opencontainers.image.revision', expected_revision), (release.MEDIA_COMPOSITE_LABEL, expected_composition)):
            check(c['Config']['Labels'][key] == image_labels[key] == value)
    # This is evidence collection, not an executable release approval or full drift check.
    env = {}
    for entry in api['Config']['Env']:
        key, value = entry.split('=', 1)
        key = key.replace('__', ':').lower()
        check(key not in env)
        env[key] = value
    from datetime import datetime, timezone
    expiry = env.get('finance:eodhd:entitlementendsatutc', '')
    emit(provenance='MATCHED_CURRENT_PR139_ARTIFACTS', acceptedRevision=REVISION,
         apiImage=images['api'], webImage=images['web'], composition=composition,
         buildReceiptSha256=digest('build.json'), receiptSha256=digest('receipt.json'), webUnchanged=True,
         eodhdEnabled=env.get('finance:eodhd:enabled', '').lower() == 'true',
         accountActive=env.get('finance:eodhd:accountactive', '').lower() == 'true',
         tokenPresent=bool(env.get('finance:eodhd:apitoken', '').strip()),
         expiryConfigured=bool(expiry), expiryFuture=(datetime.fromisoformat(expiry.replace('Z', '+00:00')) > datetime.now(timezone.utc)) if expiry else None,
         schedulerEnabled=env.get('finance:researchscheduler:enabled', '').lower() == 'true',
         recurringMode=env.get('finance:researchscheduler:recurringprogrammode', '').lower() == 'true',
         maintenancePaused=env.get('finance:researchoperations:maintenancepaused', '').lower() == 'true',
         settingsSource='container-env-only-not-account-entitlement-proof')



def schema_layout(connection):
    # Catalog/PRAGMA metadata only. Never count, select or deserialize financial rows.
    def quoted(name):
        return '"' + name.replace('"', '""') + '"'
    tables = []
    for (name,) in connection.execute("SELECT name FROM main.sqlite_master WHERE type='table' ORDER BY name"):
        columns = list(connection.execute('PRAGMA main.table_xinfo(' + quoted(name) + ')'))
        keys = [row[1] for row in sorted(columns, key=lambda row: row[5]) if row[5]]
        foreign = list(connection.execute('PRAGMA main.foreign_key_list(' + quoted(name) + ')'))
        unresolved = ('INTERNAL_TABLE_DISPOSITION_REQUIRED' if name.startswith('sqlite_')
                      else 'PRIMARY_KEY_UNRESOLVED' if not keys
                      else 'GENERATED_COLUMN_DISPOSITION_REQUIRED' if any(row[6] for row in columns)
                      else 'DECLARED_KEY_AND_FIELDS_AVAILABLE')
        tables.append({'table': name, 'columns': [
            {'name': row[1], 'declaredType': row[2], 'notNull': bool(row[3]),
             'primaryKeyOrder': row[5], 'hidden': row[6]} for row in columns],
            'primaryKey': keys, 'foreignKeys': [
                {'id': row[0], 'sequence': row[1], 'table': row[2], 'from': row[3], 'to': row[4],
                 'onUpdate': row[5], 'onDelete': row[6], 'match': row[7]} for row in foreign],
            'comparisonPreparation': unresolved})
    digest = hashlib.sha256(json.dumps(tables, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return {'format': 'finance-schema-layout-v1', 'tables': tables, 'layoutSha256': digest,
            'dataRowsRead': False, 'comparisonExecuted': False, 'inputContentHashReverified': False,
            'writerStopVerified': False, 'sourceRightsReverified': False, 'logicalReferenceCoverageVerified': False}



def table_identity(connection, table):
    # Explicit eligible-table projection only; the caller owns rights and snapshot scope.
    if (not connection.in_transaction or connection.execute('PRAGMA query_only').fetchone() != (1,)
            or not isinstance(table, str) or table.startswith('sqlite_')):
        raise ValueError()
    def quoted(name):
        return '"' + name.replace('"', '""') + '"'
    if connection.execute("SELECT 1 FROM main.sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is None:
        raise ValueError()
    columns = list(connection.execute('PRAGMA main.table_xinfo(' + quoted(table) + ')'))
    keys = [row[1] for row in sorted(columns, key=lambda row: row[5]) if row[5]]
    if not keys or any(row[6] for row in columns):
        raise ValueError()
    names = [row[1] for row in columns]
    key_positions = [names.index(key) for key in keys]
    header = {'format': 'finance-table-identity-v1', 'table': table,
              'columns': names, 'primaryKey': keys}
    digest = hashlib.sha256()
    def append(value):
        body = json.dumps(value, separators=(',', ':'), ensure_ascii=True).encode()
        digest.update(len(body).to_bytes(8, 'big')); digest.update(body)
    append(header)
    def typed(value):
        if value is None: return ['null']
        if type(value) is int: return ['integer', str(value)]
        if type(value) is float: return ['real', value.hex()]
        if type(value) is str: return ['text', value]
        if type(value) is bytes: return ['blob', value.hex()]
        raise ValueError()
    query = ('SELECT ' + ','.join(quoted(name) for name in names) + ' FROM main.' + quoted(table)
             + ' ORDER BY ' + ','.join(quoted(key) + ' COLLATE BINARY' for key in keys))
    count = 0
    for row in connection.execute(query):
        if any(row[position] is None for position in key_positions):
            raise ValueError()
        append([typed(value) for value in row]); count += 1
    return {**header, 'rowCount': count, 'sha256': digest.hexdigest(), 'dataRowsRead': True,
            'comparisonExecuted': False, 'writerStopVerified': False,
            'sourceRightsReverified': False, 'logicalReferenceCoverageVerified': False}


def sequence_identity(connection):
    # Explicit, read-only counter metadata. Never infer counters from MAX(id).
    if connection.execute(
            "SELECT 1 FROM main.sqlite_master WHERE type='table' AND name='sqlite_sequence'").fetchone() is None:
        raise ValueError()
    columns = [row[1] for row in connection.execute('PRAGMA main.table_xinfo(sqlite_sequence)')]
    if columns != ['name', 'seq']:
        raise ValueError()
    rows = list(connection.execute('SELECT name,seq FROM main.sqlite_sequence ORDER BY name COLLATE BINARY'))
    names = set()
    for name, sequence in rows:
        if (not isinstance(name, str) or name in names or type(sequence) is not int
                or not 0 <= sequence <= 9223372036854775807
                or connection.execute(
                    "SELECT 1 FROM main.sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is None):
            raise ValueError()
        names.add(name)
    digest = hashlib.sha256(json.dumps(rows, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()
    return {'format': 'finance-sequence-identity-v1', 'rowCount': len(rows), 'sha256': digest,
            'writerStopVerified': False, 'comparisonExecuted': False}


def layout():
    if input('Existing verified self-contained INACTIVE qualified backup, no WAL needed? Type YES: ') != 'YES':
        raise ValueError()
    path = Path(getpass.getpass('Private backup filename (hidden): ')).resolve(strict=True)
    if not path.is_file() or any(Path(str(path) + suffix).exists() for suffix in ('-wal', '-shm', '-journal')):
        raise ValueError()
    # Immutable is only for the already closed, verified input, never a WAL-dependent source.
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=1)) as connection:
        connection.execute('PRAGMA query_only=ON')
        emit(**schema_layout(connection))


def snapshot():
    if input('Existing verified self-contained INACTIVE backup, no WAL needed? Type YES: ') != 'YES':
        raise ValueError()
    path = Path(getpass.getpass('Private backup filename (hidden): ')).resolve(strict=True)
    if not path.is_file() or any(Path(str(path) + suffix).exists() for suffix in ('-wal', '-shm', '-journal')):
        raise ValueError()
    # immutable is valid ONLY for this inactive, complete backup, never the active DB.
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=1)) as c:
        c.execute('PRAGMA temp_store=MEMORY')
        c.execute('PRAGMA query_only=ON')
        emit(sqliteVersion=sqlite3.sqlite_version, source='inactive-backup', liveLocksMeasured=False)
        budget = time.monotonic() + 180

        def query(label, sql, aggregate=True):
            start = time.monotonic()
            deadline = min(budget, start + 60)
            c.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            try:
                cursor = c.execute(sql)
                if aggregate:
                    result = cursor.fetchall()
                else:
                    # Measure full SQL traversal/transfer, discard values. Never deserialize/output.
                    result = sum(1 for _ in cursor)
                emit(query=label, ms=round((time.monotonic()-start)*1000, 2), aggregate=result)
            except sqlite3.Error as error:
                emit(query=label, ms=round((time.monotonic()-start)*1000, 2), status='STOP',
                     sqliteErrorCode=getattr(error, 'sqlite_errorcode', None))
                raise
            finally:
                c.set_progress_handler(None, 0)

        for pragma in ('page_count', 'page_size', 'freelist_count', 'schema_version'):
            query(pragma, 'PRAGMA ' + pragma)
        # Index metadata, not DDL text (which could contain private constants).
        for table in TABLES:
            for index in c.execute('PRAGMA index_list("' + table + '")').fetchall():
                name = index[1]
                columns = c.execute('PRAGMA index_xinfo("' + name.replace('"', '""') + '")').fetchall()
                emit(table=table, index=name, unique=index[2], origin=index[3], partial=index[4], columns=columns)
        for label, sql in [('canonical', CANONICAL), ('catalog', CATALOG)]:
            query(label + '-plan', 'EXPLAIN QUERY PLAN ' + sql)
        for table in TABLES:
            query('count-plan-' + table, 'EXPLAIN QUERY PLAN SELECT COUNT(*) FROM ' + table)
            query('count-' + table, 'SELECT COUNT(*) FROM ' + table)
        query('canonical-key-count', 'SELECT COUNT(*) FROM (SELECT DISTINCT instrument_id,session_date FROM observations)')
        query('result-json-bytes', '''SELECT COUNT(*),COALESCE(SUM(length(CAST(result_json AS BLOB))),0),
            COALESCE(MAX(length(CAST(result_json AS BLOB))),0),COALESCE(AVG(length(CAST(result_json AS BLOB))),0)
            FROM backtest_runs''')
        # Native length(TEXT) also has to traverse/decode strings; report separately.
        query('result-json-chars', 'SELECT SUM(length(result_json)),MAX(length(result_json)) FROM backtest_runs')
        for attempt in (1, 2):
            query('canonical-traverse-' + str(attempt), CANONICAL, False)
            query('catalog-transfer-no-parse-' + str(attempt), CATALOG, False)


def http():
    route = input('Route [native/proxy]: ').strip()
    endpoint = input('Endpoint [backtests/observation/research/scheduler/status]: ').strip()
    if route not in ('native', 'proxy') or endpoint not in ('backtests', 'observation', 'research/scheduler/status'):
        raise ValueError()
    token = getpass.getpass('Existing Finance password (hidden): ')

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            raise ValueError()

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    port = 18080 if route == 'native' else 13000
    # One request per invocation. A timed-out synchronous server read may still run.
    req = urllib.request.Request(f'http://127.0.0.1:{port}/api/v1/modules/finance/{endpoint}',
                                 headers={'Authorization': 'Bearer ' + token})
    start = time.monotonic()
    status, size, ttfb = 'TIMEOUT_OR_TRANSPORT_FAILURE', 0, None
    def deadline(*_):
        raise TimeoutError()
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(25)
    try:
        with opener.open(req, timeout=25) as response:
            status = response.status
            ttfb = round((time.monotonic()-start)*1000, 2)
            while True:
                if time.monotonic() - start > 25:
                    status = 'BODY_BUDGET_EXCEEDED'
                    break
                block = response.read(65536)
                if not block:
                    break
                size += len(block)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
    except (OSError, ValueError):
        status = 'TIMEOUT_OR_TRANSPORT_FAILURE'
    finally:
        signal.alarm(0)
    emit(route=route, endpoint=endpoint, status=status, bytes=size, ttfbMs=ttfb,
         elapsedMs=round((time.monotonic()-start)*1000, 2), cacheState='not-proven')


def proc():
    docker = ('docker', '--host', 'unix:///var/run/docker.sock')
    def metadata(*args):
        return subprocess.run((*docker, *args), check=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=10).stdout.decode().strip()
    ids = metadata('ps', '-q', '--filter', 'label=com.docker.compose.project=bigbrain-sprint1',
                   '--filter', 'label=com.docker.compose.service=api').split()
    if len(ids) != 1:
        raise ValueError()
    pid = int(metadata('inspect', '--format', '{{.State.Pid}}', ids[0]))
    if pid <= 0:
        raise ValueError()
    root = Path('/proc') / str(pid)

    def sample():
        states, waits = collections.Counter(), collections.Counter()
        runtime = queued = slices = voluntary = involuntary = 0
        for task in (root / 'task').iterdir():
            try:
                fields = dict(line.split(':', 1) for line in (task / 'status').read_text().splitlines())
                states[fields['State'].strip().split()[0]] += 1
                voluntary += int(fields['voluntary_ctxt_switches'])
                involuntary += int(fields['nonvoluntary_ctxt_switches'])
                a, b, d = map(int, (task / 'schedstat').read_text().split())
                runtime += a; queued += b; slices += d
                wait = (task / 'wchan').read_text().strip()
                category = ('futex' if 'futex' in wait else 'io' if any(x in wait for x in ('io_', 'folio', 'page', 'wait_on'))
                            else 'lock' if 'lock' in wait else 'unavailable_or_running' if wait == '0' else 'other')
                waits[category] += 1
            except FileNotFoundError:
                continue  # Thread exited during sampling.
        held = blocked = 0
        for line in Path('/proc/locks').read_text().splitlines():
            fields = line.split(); waiting = '->' in fields
            if waiting:
                fields.remove('->')
            if len(fields) > 4 and fields[4] == str(pid):
                blocked += int(waiting); held += int(not waiting)
        return dict(states=dict(states), waitCategories=dict(waits), threadCpuNs=runtime,
                    threadRunqueueNs=queued, threadSlices=slices, voluntarySwitches=voluntary,
                    involuntarySwitches=involuntary, processFileLocks=held, processBlockedFileLocks=blocked)

    # 26 finite samples, so a separately started HTTP request fits. No ptrace/EventPipe/dump.
    for second in range(26):
        emit(sample=second, **sample())
        if second < 25:
            time.sleep(1)


if __name__ == '__main__':
    try:
        if sys.argv[1] in ('snapshot', 'http', 'layout') and not sys.stdin.isatty():
            raise ValueError()  # Never fall back to echoing a credential/private path.
        {'provenance': provenance, 'snapshot': snapshot, 'layout': layout, 'http': http, 'proc': proc}[sys.argv[1]]()
    except Exception:
        emit(status='STOP', reason='input_permission_transport_or_query_budget', details='withheld')
        sys.exit(2)
