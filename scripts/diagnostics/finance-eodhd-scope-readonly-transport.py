#!/usr/bin/env python3
"""One-shot private EODHD key-scope transport, not a row export or apply engine.

Reuse the closed qualified-copy receipt; never rehash/copy its 54 GB here.
Create one strictly read-only helper after the accepted runtime/isolation checks.
Retain evidence/helper on failure. No retry, cleanup, service or database writes.
"""
import argparse
import hashlib
import types
import json
import math
from pathlib import Path
import re
import sqlite3
import subprocess
import stat

TRANSPORT_SHA = '4a1c80314d0eed6fe6b53f171e85b9e0011de0db9e271f5189ce36390af46628'
COLLECTOR_SHA = 'f81c1136cd26aa099679d1b4e53a43393c907f4f016bcc4bd66c47b3b49b5f1a'
COMPARE_SHA = '963f0673d650188e34c3f9ca1a6c8813c3b27a0d5c8c4209044839ba96236e2e'
NATIVE_SHA = '5d05707ac12a253ddb4a8e1976856da67007adc62b76c4f6442588d10647d9c7'
BASE_FOLDER = Path('/home/enigma/.local/state/finance145-qualified-working-20270101.df6lrljz')
BASE_SHA = '6ef7a38d721f2bfe35c0659e888fedbc99984e41423857364b2204e7af366acb'
BASE_IDENTITY = (2050, 64390214, 54192611328, 1798782106548024514, 1798782106548024514)
BASE_COMPLETE_SHA = '438b686c8f33de95e513c7460b8dbf2344cf874028b624fa7db8054234310226'


def checked_source(name, digest):
    path = Path(__file__).with_name(name)
    if path.resolve() != path:
        raise ValueError('ScopeCodeChanged')
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != digest:
        raise ValueError('ScopeCodeChanged')
    return path, body


def load(name, digest):
    path, body = checked_source(name, digest)
    result = types.ModuleType('reviewed_' + path.stem.replace('-', '_'))
    result.__file__ = str(path)
    exec(compile(body, str(path), 'exec'), result.__dict__)
    return result


checked_source('finance-govinfo-native-export.py', NATIVE_SHA)
transport = load('finance-govinfo-readonly-transport.py', TRANSPORT_SHA)
checked_source('finance-govinfo-native-compare.py', COMPARE_SHA)
collector = load('finance-eodhd-delta-scope.py', COLLECTOR_SHA)
need = transport.need


def private_file(path, maximum=None):
    # Same custody checks as accepted comparator963f, without its nested import.
    need(path.is_absolute() and path.resolve() == path, 'PrivateScopePathInvalid')
    info = path.stat(follow_symlinks=False)
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == transport.os.geteuid()
         and stat.S_IMODE(info.st_mode) == 0o600 and (maximum is None or 0 < info.st_size <= maximum),
         'PrivateScopeFileInvalid')
    return info


def closed_identity(path):
    info = private_file(path)
    for suffix in ('-wal', '-shm', '-journal'):
        sidecar = Path(str(path) + suffix)
        need(not sidecar.exists() and not sidecar.is_symlink(), 'QualifiedBaselineNotClosed')
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def query_contract():
    return {'format': 'finance-eodhd-inventory-query-contract-v1', 'collectorSha256': COLLECTOR_SHA,
            'parentKeys': collector.PARENTS, 'stateColumns': collector.STATES,
            'sequenceColumns': ['name', 'seq'], 'schemaVersion': 99,
            'typedEncoding': 'finance-runtime-readonly-native-types-v1',
            'maxKeysPerParent': collector.MAX_KEYS, 'maxBytes': collector.MAX_BYTES,
            'timeLimitSeconds': collector.TIME_LIMIT_SECONDS, 'sharedWholeScopeDeadline': True,
            'headerReadMaxBytes': collector.HEADER_READ_MAX_BYTES, 'headerReadColumns': collector.HEADERS,
            'parentResultBodiesRead': False, 'childDataRowsRead': False}


def query_contract_sha256():
    return hashlib.sha256(json.dumps(query_contract(), sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True).encode()).hexdigest()


def baseline_inventory():
    database = BASE_FOLDER / 'qualified-schema99.db'
    complete = BASE_FOLDER / 'complete.json'
    private_file(complete, 65536)
    body = complete.read_bytes()
    need(hashlib.sha256(body).hexdigest() == BASE_COMPLETE_SHA, 'BaselineReceiptChanged')
    receipt = json.loads(body)
    need(receipt['status'] == 'COMPLETE' and receipt['schemaVersion'] == 99
         and receipt['workingCopySha256'] == BASE_SHA and tuple(receipt['workingCopyIdentity']) == BASE_IDENTITY
         and receipt['nativeComparison']['nativeMetadataMatch'] is True, 'BaselineProofChanged')
    need(closed_identity(database) == BASE_IDENTITY, 'ClosedBaselineChanged')
    connection = sqlite3.connect(database.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=1)
    try:
        connection.execute('PRAGMA query_only=ON')
        connection.execute('PRAGMA trusted_schema=OFF')
        connection.execute('PRAGMA temp_store=MEMORY')
        connection.execute('BEGIN')
        result = collector.inventory(connection)
        connection.execute('ROLLBACK')
    finally:
        connection.close()
    need(closed_identity(database) == BASE_IDENTITY
         and hashlib.sha256(complete.read_bytes()).hexdigest() == BASE_COMPLETE_SHA, 'ClosedBaselineChanged')
    return result


def budget_observer_code():
    # Only metadata from the exact pinned Budget.add frame. No frame locals are
    # enumerated, formatted or serialized; row/value/sql/environment are unread.
    return (
        " budget_diagnostic={'available':False};known_table=None\n"
        " inventory_function=scope.get('inventory');scope_function=scope.get('collect_scope');budget_class=scope.get('Budget')\n"
        " scan=failure.__traceback__\n"
        " while scan is not None:\n"
        "  frame=scan.tb_frame\n"
        "  if inventory_function is not None and frame.f_code is inventory_function.__code__ and scan.tb_lineno in (162,175,178):\n"
        "   candidate=frame.f_locals.get('table')\n"
        "   if type(candidate) is str and candidate in scope['PARENTS']:known_table=candidate\n"
        "  if scope_function is not None and frame.f_code is scope_function.__code__ and scan.tb_lineno==216:\n"
        "   candidate=frame.f_locals.get('table')\n"
        "   if type(candidate) is str and candidate in scope['HEADERS']:known_table=candidate\n"
        "  if budget_class is not None and frame.f_code is budget_class.add.__code__:\n"
        "   budget=frame.f_locals.get('self')\n"
        "   if type(budget) is scope['Budget']:\n"
        "    amount=budget.bytes;header_amount=budget.header_bytes;header_call=frame.f_locals.get('header');deadline=budget.deadline\n"
        "    import math,time\n"
        "    if type(amount) is int and amount>=0 and type(header_amount) is int and header_amount>=0 and type(header_call) is bool and type(deadline) is float and math.isfinite(deadline):\n"
        "     elapsed=max(0.0,time.monotonic()-(deadline-scope['TIME_LIMIT_SECONDS']))\n"
        "     budget_diagnostic={'available':True,'budgetBytes':amount,'byteLimit':scope['MAX_BYTES'],"
        "'elapsedSecondsAtCapture':elapsed,'timeLimitSeconds':scope['TIME_LIMIT_SECONDS'],"
        "'bytesExceededAtCapture':amount>scope['MAX_BYTES'],'timeExpiredAtCapture':elapsed>scope['TIME_LIMIT_SECONDS'],"
        "'headerReadCall':header_call,'headerReadBytes':header_amount,'headerReadByteLimit':scope['HEADER_READ_MAX_BYTES'],"
        "'headerReadBytesExceededAtCapture':header_amount>scope['HEADER_READ_MAX_BYTES']}\n"
        "  scan=scan.tb_next\n"
        " if budget_diagnostic['available'] and known_table is not None:budget_diagnostic['table']=known_table\n"
        " report['budgetDiagnostic']=budget_diagnostic\n")


def helper_code(baseline, source, database=transport.DATABASE, budget_diagnostic=False):
    baseline_body = collector.encoded(baseline) + b'\n'
    need(0 < len(baseline_body) <= collector.MAX_BYTES, 'BaselineInputBudgetExceeded')
    input_sha = hashlib.sha256(baseline_body).hexdigest()
    code = (
        "import hashlib,json,sqlite3,stat,sys;from pathlib import Path\n"
        "scope={'__name__':'reviewed_eodhd_scope'};connection=None\n"
        "try:\n"
        " exec(compile(" + repr(source) + ",'reviewed-eodhd-scope','exec'),scope)\n"
        " raw=sys.stdin.buffer.read(" + str(len(baseline_body)) + ");scope['need'](len(raw)==" + str(len(baseline_body)) + " and hashlib.sha256(raw).hexdigest()==" + repr(input_sha) + ")\n"
        " baseline=json.loads(raw)\n"
        " database=Path(" + repr(database) + ");need=scope['need']\n"
        " need(database.is_absolute() and database.resolve()==database)\n"
        " info=database.stat(follow_symlinks=False);need(stat.S_ISREG(info.st_mode) and info.st_nlink==1)\n"
        " database_identity=(info.st_dev,info.st_ino)\n"
        " with database.open('rb') as stream:header=stream.read(100)\n"
        " need(header[:16]==b'SQLite format 3\\x00' and len(header)==100 and tuple(header[18:20])==(2,2))\n"
        " for suffix in ('-wal','-shm'):\n"
        "  info=Path(str(database)+suffix).stat(follow_symlinks=False)\n"
        "  need(stat.S_ISREG(info.st_mode) and info.st_nlink==1)\n"
        " connection=sqlite3.connect(database.as_uri()+'?mode=ro',uri=True,timeout=1)\n"
        " connection.execute('PRAGMA query_only=ON');connection.execute('PRAGMA trusted_schema=OFF')\n"
        " connection.execute('PRAGMA temp_store=MEMORY');connection.execute('BEGIN')\n"
        " result=scope['capture_scope'](connection,baseline)\n"
        " after=database.stat(follow_symlinks=False);need((after.st_dev,after.st_ino)==database_identity)\n"
        " connection.execute('ROLLBACK')\n"
        " report={'format':'finance-eodhd-scope-source-v1','status':'SCOPE_CAPTURED','result':result}\n"
        " need(len(json.dumps(report,separators=(',',':'),ensure_ascii=True).encode())<=2000000)\n"
        "except BaseException as failure:\n"
        " frames=[];cursor=failure.__traceback__\n"
        " while cursor is not None:\n"
        "  if cursor.tb_frame.f_code.co_filename in ('reviewed-eodhd-scope','<string>'):\n"
        "   frames.append({'function':cursor.tb_frame.f_code.co_name,'line':cursor.tb_lineno})\n"
        "  cursor=cursor.tb_next\n"
        " report={'format':'finance-eodhd-scope-source-v1','status':'SCOPE_INCOMPLETE',"
        "'exceptionType':type(failure).__name__,'frames':frames}\n"
        + (budget_observer_code() if budget_diagnostic else "")
        + "finally:\n"
        " if connection is not None:connection.close()\n"
        "print(json.dumps(report,separators=(',',':'),ensure_ascii=True))\n")
    need(len(code.encode()) <= 120000, 'ScopeCodeArgumentBudgetExceeded')
    return code


def validate_result(body, baseline):
    need(0 < len(body) <= collector.MAX_BYTES, 'SourceScopeOutputBudgetExceeded')
    report = json.loads(body)
    need(report.get('format') == 'finance-eodhd-scope-source-v1'
         and report.get('status') == 'SCOPE_CAPTURED', 'SourceScopeIncomplete')
    result = report['result']
    current, scope = result['currentInventory'], result['scope']
    need(current['format'] == baseline['format'] == 'finance-eodhd-key-inventory-v1'
         and current['schemaVersion'] == baseline['schemaVersion'] == 99
         and set(current['keys']) == set(baseline['keys']) == set(collector.PARENTS), 'InventoryShapeChanged')
    need(scope['format'] == 'finance-eodhd-delta-key-scope-v1'
         and scope['childDataRowsRead'] is False and scope['fullNativeRowsExported'] is False
         and scope['researchDependencyClosureVerified'] is False and scope['writerStopVerified'] is False
         and scope['releaseAuthority'] is False and scope['observationEntitlementRowCheck'] == 'PENDING',
         'ScopeAuthorityChanged')
    for table in collector.PARENTS:
        need(current['layouts'][table] == baseline['layouts'][table], 'ScopeSchemaChanged')
        old, now = set(baseline['keys'][table]), set(current['keys'][table])
        need(old <= now and len(now) <= collector.MAX_KEYS
             and scope['newParentKeys'][table] == sorted(now - old), 'ScopeKeyBoundaryChanged')
    return result


def validate_budget_diagnostic(body):
    report = json.loads(body)
    need(type(report) is dict and set(report) == {'format', 'status', 'exceptionType', 'frames', 'budgetDiagnostic'}
         and report['format'] == 'finance-eodhd-scope-source-v1' and report['status'] == 'SCOPE_INCOMPLETE'
         and type(report['exceptionType']) is str
         and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,79}', report['exceptionType']) is not None,
         'ScopeBudgetDiagnosticInvalid')
    need(type(report['frames']) is list and len(report['frames']) <= 16, 'ScopeBudgetDiagnosticInvalid')
    for frame in report['frames']:
        need(type(frame) is dict and set(frame) == {'function', 'line'}
             and type(frame['function']) is str and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,79}|<module>', frame['function']) is not None
             and type(frame['line']) is int and 0 < frame['line'] <= 100000, 'ScopeBudgetDiagnosticInvalid')
    observed = report['budgetDiagnostic']
    need(type(observed) is dict and type(observed.get('available')) is bool, 'ScopeBudgetDiagnosticInvalid')
    if not observed['available']:
        need(observed == {'available': False}, 'ScopeBudgetDiagnosticInvalid')
    else:
        fields = {'available', 'budgetBytes', 'byteLimit', 'elapsedSecondsAtCapture', 'timeLimitSeconds',
                  'bytesExceededAtCapture', 'timeExpiredAtCapture', 'headerReadCall', 'headerReadBytes',
                  'headerReadByteLimit', 'headerReadBytesExceededAtCapture'}
        need(set(observed) in (fields, fields | {'table'})
             and type(observed['budgetBytes']) is int and observed['budgetBytes'] >= 0
             and observed['byteLimit'] == collector.MAX_BYTES and observed['timeLimitSeconds'] == collector.TIME_LIMIT_SECONDS
             and type(observed['elapsedSecondsAtCapture']) in (int, float)
             and math.isfinite(observed['elapsedSecondsAtCapture']) and observed['elapsedSecondsAtCapture'] >= 0
             and observed['bytesExceededAtCapture'] is (observed['budgetBytes'] > observed['byteLimit'])
             and observed['timeExpiredAtCapture'] is (observed['elapsedSecondsAtCapture'] > collector.TIME_LIMIT_SECONDS)
             and type(observed['headerReadCall']) is bool
             and type(observed['headerReadBytes']) is int and observed['headerReadBytes'] >= 0
             and observed['headerReadByteLimit'] == collector.HEADER_READ_MAX_BYTES
             and observed['headerReadBytesExceededAtCapture'] is (observed['headerReadBytes'] > observed['headerReadByteLimit'])
             and ('table' not in observed or observed['table'] in collector.PARENTS), 'ScopeBudgetDiagnosticInvalid')
    return report


def stdin_isolation(value, image, volume, name, code, identifier, completed=False):
    # The sole intentional delta from 4a1c is finite, hash-bound stdin. Verify
    # that actual flag explicitly; all remaining old isolation checks stay exact.
    need(value['Config'].get('OpenStdin') is True and value['Config'].get('Tty') is False,
         'ScopeStdinConfigurationChanged')
    checked = {**value, 'Config': {**value['Config'], 'OpenStdin': False}}
    transport.isolation(checked, image, volume, name, code, identifier, completed=completed)


def docker_stdin(*args, input_data, timeout=30):
    need(type(input_data) is bytes and 0 < len(input_data) <= collector.MAX_BYTES, 'BaselineInputBudgetExceeded')
    environment = {key: value for key, value in transport.os.environ.items()
                   if not key.startswith(('DOCKER_', 'COMPOSE_'))}
    try:
        result = subprocess.run(['docker', '--host', 'unix:///var/run/docker.sock', *args], input=input_data,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=False, env=environment)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        raise transport.Uncertain('ScopeStdinInterruptedManualReview') from None
    need(result.returncode == 0 and len(result.stdout) <= collector.MAX_BYTES, 'ScopeStdinCommandFailed')
    return result.stdout


def run(folder, call=transport.docker, call_input=docker_stdin, budget_diagnostic=False):
    folder = transport.private_directory(folder)
    need(not any(folder.iterdir()), 'ExistingScopeEvidenceRequiresManualReview')
    baseline = baseline_inventory()
    source_path, source_body = checked_source('finance-eodhd-delta-scope.py', COLLECTOR_SHA)
    need(type(budget_diagnostic) is bool, 'ScopeDiagnosticFlagInvalid')
    code = helper_code(baseline, source_body.decode(), budget_diagnostic=budget_diagnostic)
    volume = transport.volume_identity(transport.one_json(call('volume', 'inspect', transport.VOLUME)))
    before = transport.api_identity(transport.one_json(call('inspect', transport.API_NAME)), volume)
    image = transport.one_json(call('image', 'inspect', transport.BACKUP_IMAGE))
    need(transport.BACKUP_IMAGE in image.get('RepoDigests', []) and not image.get('Config', {}).get('Volumes')
         and re.fullmatch(transport.IMAGE, image.get('Id', '')) is not None, 'ScopeHelperImageInvalid')
    name = 'bigbrain-finance-eodhd-scope-' + transport.uuid.uuid4().hex
    baseline_body = collector.encoded(baseline) + b'\n'
    contract = query_contract()
    contract_sha = query_contract_sha256()
    intent = {'format': 'finance-eodhd-scope-intent-v1', 'purpose': 'observed-2026-12-24-to-31-EODHD-key-scope',
              'api': before, 'baselineSha256': BASE_SHA, 'baselineCompleteSha256': BASE_COMPLETE_SHA,
              'baselineInventorySha256': hashlib.sha256(baseline_body).hexdigest(),
              'inputTransport': 'bounded-sha256-stdin-v1', 'inputBytes': len(baseline_body),
              'collectorSha256': COLLECTOR_SHA, 'transportSha256': TRANSPORT_SHA, 'nativeReaderSha256': NATIVE_SHA,
              'queryContract': contract, 'queryContractSha256': contract_sha,
              'helperImage': transport.BACKUP_IMAGE, 'helperImageId': image['Id'],
              'helperCodeSha256': hashlib.sha256(code.encode()).hexdigest(), 'name': name, 'releaseAuthority': False}
    if budget_diagnostic:
        intent.update(purpose='scope-budget-failure-diagnosis',
                      priorFailureResultSha256='a277a298a0df3241e179af15d9c1dbb010d9933e47e5885ed5292261ded8120d',
                      budgetDiagnostic=True)
    transport.save(folder / 'baseline-inventory.json', baseline_body)
    transport.save(folder / 'intent.json', transport.json_bytes(intent))
    args = ['create', '--interactive', '--name', name, '--pull', 'never', '--user', '1654:1654',
            '--network', 'none', '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--restart', 'no', '--memory', '256m', '--memory-swap', '256m', '--cpus', '1',
            '--pids-limit', '32', '--log-driver', 'none',
            '--mount', 'type=volume,source=' + transport.VOLUME + ',target=/finance-data,readonly,volume-nocopy',
            '--entrypoint', 'python3', transport.BACKUP_IMAGE, '-I', '-B', '-c', code]
    identifier = call(*args, mutation=True).decode().strip()
    need(re.fullmatch(transport.CID, identifier) is not None, 'ScopeHelperIdentityInvalid')
    transport.save(folder / 'helper-identity.json', transport.json_bytes({'containerId': identifier, 'imageId': image['Id']}))
    stdin_isolation(transport.one_json(call('inspect', identifier)), image, volume, name, code, identifier)
    body = call_input('start', '--attach', '--interactive', identifier, input_data=baseline_body, timeout=30)
    stdin_isolation(transport.one_json(call('inspect', identifier)), image, volume, name, code, identifier, completed=True)
    transport.save(folder / 'source-result.json', body)
    diagnostic = validate_budget_diagnostic(body) if budget_diagnostic and json.loads(body).get('status') == 'SCOPE_INCOMPLETE' else None
    result = validate_result(body, baseline) if diagnostic is None else None
    after_volume = transport.volume_identity(transport.one_json(call('volume', 'inspect', transport.VOLUME)))
    after = transport.api_identity(transport.one_json(call('inspect', transport.API_NAME)), after_volume)
    need(after == before and after_volume == volume, 'ApiOrVolumeChangedDuringScopeRead')
    need(closed_identity(BASE_FOLDER / 'qualified-schema99.db') == BASE_IDENTITY,
         'ClosedBaselineChanged')
    checked_source(source_path.name, COLLECTOR_SHA)
    if diagnostic is not None:
        receipt = {'format': 'finance-eodhd-scope-budget-diagnostic-receipt-v1', 'status': 'DIAGNOSTIC_SAVED',
                   'intentSha256': hashlib.sha256(transport.json_bytes(intent)).hexdigest(),
                   'sourceResultSha256': hashlib.sha256(body).hexdigest(), 'api': before,
                   'helperContainerId': identifier, 'helperImageId': image['Id'], 'collectorSha256': COLLECTOR_SHA,
                   'queryContractSha256': contract_sha, 'budgetDiagnostic': diagnostic['budgetDiagnostic'],
                   'scopeCaptured': False, 'writerStopVerified': False, 'releaseAuthority': False}
        transport.save(folder / 'receipt.json', transport.json_bytes(receipt))
        return receipt
    receipt = {'format': 'finance-eodhd-scope-receipt-v1', 'status': 'SCOPE_CAPTURED',
               'intentSha256': hashlib.sha256(transport.json_bytes(intent)).hexdigest(),
               'sourceResultSha256': hashlib.sha256(body).hexdigest(), 'api': before,
               'baselineSha256': BASE_SHA, 'baselineInventorySha256': intent['baselineInventorySha256'],
               'inputTransport': intent['inputTransport'], 'inputBytes': intent['inputBytes'],
               'collectorSha256': COLLECTOR_SHA, 'transportSha256': TRANSPORT_SHA,
               'sourceInventory': {'collectorPath': str(source_path), 'collectorSha256': COLLECTOR_SHA,
                   'packagePath': str(folder / 'source-result.json'), 'packageSha256': hashlib.sha256(body).hexdigest(),
                   'inventoryFieldPath': ['result', 'currentInventory'],
                   'inventorySha256': hashlib.sha256(collector.encoded(result['currentInventory'])).hexdigest(),
                   'queryContractSha256': contract_sha, 'queryContract': contract},
               'helperContainerId': identifier, 'helperImageId': image['Id'],
               'newParentCounts': {table: len(keys) for table, keys in result['scope']['newParentKeys'].items()},
               'fullNativeRowsExported': False, 'writerStopVerified': False, 'releaseAuthority': False}
    transport.save(folder / 'receipt.json', transport.json_bytes(receipt))
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-directory', required=True)
    parser.add_argument('--diagnose-scope-budget', action='store_true')
    args = parser.parse_args()
    try:
        receipt = run(args.evidence_directory, budget_diagnostic=args.diagnose_scope_budget)
    except Exception:
        raise SystemExit('EODHD_SCOPE_INCOMPLETE: retain evidence/helper; manual review; no automatic retry')
    fields = ('status', 'sourceResultSha256', 'releaseAuthority') if receipt['status'] == 'DIAGNOSTIC_SAVED' else ('status', 'sourceResultSha256', 'newParentCounts', 'releaseAuthority')
    print(json.dumps({key: receipt[key] for key in fields}))


if __name__ == '__main__':
    main()
