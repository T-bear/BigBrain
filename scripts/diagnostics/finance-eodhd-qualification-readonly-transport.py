#!/usr/bin/env python3
"""One-shot metadata qualification, reusing reviewed read-only scope isolation.

No event/result export, provider request, database write, service action or retry.
Retain first helpers/evidence. Changed runtime/source scope is incomplete metadata,
never permission to add unknown provider material to the qualified copy.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import types

SCOPE_TRANSPORT_SHA = 'bfe41846c7e98170aabbe59d944ca406c585d4d6b2dcec93a516f3ffd5bf34ad'
QUALIFIER_SHA = '71079a62f878a3405886a0cf9620aea7d845029471cce50ff8919e9bafbf0395'
BASE_PROOF = Path('/tmp/finance145-closed-key-inventory-preflight-20270101.json')
BASE_PROOF_SHA = 'f793bcb78d47cea7f768f970695d8faeeb4b54c2fb6b695a7959687d70baca7b'
RUNTIME_PROOF = Path('/tmp/finance145-isolated-small-metadata-field-parity-20261229.json')
RUNTIME_PROOF_SHA = '895370885c3ecae9d0e437cf5b7eb9f8908801abd56b25e53e392feb388723bf'
CAPTURE_FOLDER = Path('/home/enigma/.local/state/finance145-eodhd-scope-headers-20270101.x6x0ivp2')
CAPTURE_SHA = '163e1056490a921a86c43bb03305e7874bfc32fd3c1b8c7c33e8fd1aad504a57'
CAPTURE_RECEIPT_SHA = 'e89a8266e3894607d8112731523e7fc34111b08057774593910184d4e796a8e1'


def load_scope():
    path = Path(__file__).with_name('finance-eodhd-scope-readonly-transport.py')
    body = path.read_bytes()
    if path.resolve() != path or hashlib.sha256(body).hexdigest() != SCOPE_TRANSPORT_SHA:
        raise ValueError('QualificationScopeCodeChanged')
    result = types.ModuleType('reviewed_scope_transport')
    result.__file__ = str(path)
    exec(compile(body, str(path), 'exec'), result.__dict__)
    return result


previous = load_scope()
transport, collector, need = previous.transport, previous.collector, previous.need
qualifier = previous.load('finance-eodhd-native-qualification.py', QUALIFIER_SHA)


def read_pinned(path, digest, maximum=collector.MAX_BYTES):
    before = previous.private_file(path, maximum)
    body = path.read_bytes()
    after = previous.private_file(path, maximum)
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
         == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
         and hashlib.sha256(body).hexdigest() == digest, 'QualificationInputChanged')
    return json.loads(body)


def inputs():
    # Reuse actual closed inventory f793; do not requery/hash the 54GB baseline.
    base = read_pinned(BASE_PROOF, BASE_PROOF_SHA)
    need(base['status'] == 'CLOSED_KEY_INVENTORY_PASS'
         and tuple(base['qualifiedCopyIdentity']) == previous.BASE_IDENTITY
         and base['bodyRowsRead'] is False and base['productionRead'] is False and base['dataWrites'] is False
         and hashlib.sha256(collector.encoded(base['inventory'])).hexdigest() == base['inventorySha256'],
         'QualificationBaselineInvalid')
    need(previous.closed_identity(previous.BASE_FOLDER / 'qualified-schema99.db') == previous.BASE_IDENTITY,
         'QualificationBaselineChanged')
    complete = read_pinned(previous.BASE_FOLDER / 'complete.json', previous.BASE_COMPLETE_SHA, 65536)
    need(complete['status'] == 'COMPLETE' and complete['workingCopySha256'] == previous.BASE_SHA
         and tuple(complete['workingCopyIdentity']) == previous.BASE_IDENTITY
         and complete['nativeComparison']['nativeMetadataMatch'] is True, 'QualificationBaselineInvalid')
    captured = read_pinned(CAPTURE_FOLDER / 'source-result.json', CAPTURE_SHA)
    receipt = read_pinned(CAPTURE_FOLDER / 'receipt.json', CAPTURE_RECEIPT_SHA, 65536)
    need(receipt['status'] == 'SCOPE_CAPTURED' and receipt['sourceResultSha256'] == CAPTURE_SHA
         and receipt['baselineSha256'] == previous.BASE_SHA
         and receipt['collectorSha256'] == previous.COLLECTOR_SHA, 'QualificationCaptureInvalid')
    previous.validate_result(collector.encoded(captured), base['inventory'])
    runtime = qualifier.runtime_baseline_from_proof(read_pinned(RUNTIME_PROOF, RUNTIME_PROOF_SHA, 65536))
    # Do not transfer duplicate captured inventory; its exact whole SHA remains
    # intent-bound. Only previous scope is used as the observed selection boundary.
    operations = captured['result']['currentInventory']
    package = {'baseline': base['inventory'], 'captured': {**captured,
               'result': {'scope': captured['result']['scope'], 'currentInventory': {
                   'stateColumns': {'research_operations': operations['stateColumns']['research_operations']},
                   'stateHeaders': {'research_operations': operations['stateHeaders']['research_operations']}}}},
               'runtimeBaseline': runtime}
    return package, receipt['api']


def helper_code(package, database=transport.DATABASE):
    _, scope_body = previous.checked_source('finance-eodhd-delta-scope.py', previous.COLLECTOR_SHA)
    _, native_body = previous.checked_source('finance-eodhd-native-qualification.py', QUALIFIER_SHA)
    code = previous.helper_code(package, scope_body.decode(), database)
    # Reuse the exact WAL/header/sidecar/read-only connection and same bounded
    # SHA-bound stdin; replace only the pure snapshot function and report label.
    old = " result=scope['capture_scope'](connection,baseline)\n"
    new = (" import types\n"
           " native={'__name__':'reviewed_eodhd_native_qualification'}\n"
           " exec(compile(" + repr(native_body.decode()) + ",'reviewed-eodhd-native-qualification','exec'),native)\n"
           " result=native['qualify'](connection,baseline['baseline'],baseline['captured'],"
           "baseline['runtimeBaseline'],types.SimpleNamespace(**scope))\n")
    need(code.count(old) == 1, 'QualificationHelperTemplateChanged')
    code = code.replace(old, new)
    code = code.replace("'finance-eodhd-scope-source-v1','status':'SCOPE_CAPTURED'",
                        "'finance-eodhd-native-metadata-source-v1','status':'METADATA_CAPTURED'")
    code = code.replace("'finance-eodhd-scope-source-v1','status':'SCOPE_INCOMPLETE'",
                        "'finance-eodhd-native-metadata-source-v1','status':'METADATA_INCOMPLETE'")
    code = code.replace("('reviewed-eodhd-scope','<string>')",
                        "('reviewed-eodhd-scope','reviewed-eodhd-native-qualification','<string>')")
    need(len(code.encode()) <= 120000, 'QualificationHelperArgumentBudgetExceeded')
    return code


def validate(body, baseline):
    need(type(body) is bytes and 0 < len(body) <= collector.MAX_BYTES, 'QualificationOutputBudgetExceeded')
    report = json.loads(body)
    need(report.get('format') == 'finance-eodhd-native-metadata-source-v1'
         and report.get('status') in ('METADATA_CAPTURED', 'METADATA_INCOMPLETE'), 'QualificationResultInvalid')
    if report['status'] == 'METADATA_INCOMPLETE':
        need(set(report) == {'format', 'status', 'exceptionType', 'frames'}
             and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,79}', report['exceptionType'])
             and type(report['frames']) is list and len(report['frames']) <= 16,
             'QualificationFailureInvalid')
        for frame in report['frames']:
            need(set(frame) == {'function', 'line'} and type(frame['line']) is int
                 and 0 < frame['line'] <= 100000
                 and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]{0,79}|<module>', frame['function']),
                 'QualificationFailureInvalid')
        return report
    result = report['result']
    need(result['format'] == 'finance-eodhd-native-qualification-v1'
         and result['status'] in ('METADATA_QUALIFIED', 'RUNTIME_DISPOSITION_REQUIRED', 'OBSERVED_SCOPE_CHANGED')
         and result['sourceSnapshotCoherent'] is True and result['fullNativeRowsExported'] is False
         and result['writerStopVerified'] is False and result['releaseAuthority'] is False,
         'QualificationAuthorityInvalid')
    # Reuse existing verified inventory/layout/key boundary validation.
    previous.validate_result(collector.encoded({'format': 'finance-eodhd-scope-source-v1', 'status': 'SCOPE_CAPTURED',
                              'result': {'currentInventory': result['currentInventory'], 'scope': result['freshScope']}}),
                             baseline)
    need(set(result['runtimeTables']) == set(qualifier.RUNTIME), 'QualificationRuntimeShapeInvalid')
    for table, entry in result['runtimeTables'].items():
        identity = entry['identity']
        need(identity['format'] == 'finance-table-identity-v1' and identity['table'] == table
             and identity['columns'] == list(qualifier.RUNTIME[table])
             and identity['primaryKey'] == [qualifier.RUNTIME[table][0]]
             and type(identity['rowCount']) is int and 0 <= identity['rowCount'] <= qualifier.MAX_RUNTIME_ROWS
             and re.fullmatch(r'[a-f0-9]{64}', identity['sha256'])
             and type(entry['matchesQualifiedBaseline']) is bool
             and type(entry['currentRowMetadata']) is list
             and len(entry['currentRowMetadata']) <= qualifier.MAX_RUNTIME_ROWS,
             'QualificationRuntimeShapeInvalid')
    if result['status'] == 'METADATA_QUALIFIED':
        need(result['runtimeDispositionComplete'] is True
             and all(entry['matchesQualifiedBaseline'] is True for entry in result['runtimeTables'].values())
             and result['researchDependencyClosureVerified'] is True
             and result['observationEntitlementRowCheck'] == 'PASS', 'QualificationIncomplete')
    return report


def run(folder, call=transport.docker, call_input=previous.docker_stdin):
    folder = transport.private_directory(folder)
    need(not any(folder.iterdir()), 'ExistingQualificationEvidenceRequiresManualReview')
    package, captured_api = inputs()
    code = helper_code(package)
    body_input = collector.encoded(package) + b'\n'
    need(len(body_input) <= collector.MAX_BYTES, 'QualificationInputBudgetExceeded')
    volume = transport.volume_identity(transport.one_json(call('volume', 'inspect', transport.VOLUME)))
    before = transport.api_identity(transport.one_json(call('inspect', transport.API_NAME)), volume)
    need(before == captured_api, 'QualificationRuntimeChanged')
    image = transport.one_json(call('image', 'inspect', transport.BACKUP_IMAGE))
    need(transport.BACKUP_IMAGE in image.get('RepoDigests', []) and not image.get('Config', {}).get('Volumes')
         and re.fullmatch(transport.IMAGE, image.get('Id', '')), 'QualificationHelperImageInvalid')
    name = 'bigbrain-finance-eodhd-qualification-' + transport.uuid.uuid4().hex
    intent = {'format': 'finance-eodhd-native-metadata-intent-v1', 'purpose': 'qualify-observed-current-EODHD-cohort',
              'api': before, 'baselineSha256': previous.BASE_SHA,
              'baselineInventoryProofSha256': BASE_PROOF_SHA, 'runtimeBaselineProofSha256': RUNTIME_PROOF_SHA,
              'priorScopeSha256': CAPTURE_SHA, 'priorScopeReceiptSha256': CAPTURE_RECEIPT_SHA,
              'capturedOperationsFieldPath': ['result', 'currentInventory', 'stateHeaders', 'research_operations'],
              'capturedOperationsColumns': package['captured']['result']['currentInventory']['stateColumns']['research_operations'],
              'capturedOperationsProjectionSha256': hashlib.sha256(collector.encoded(package['captured']['result']['currentInventory'])).hexdigest(),
              'qualifierSha256': QUALIFIER_SHA, 'collectorSha256': previous.COLLECTOR_SHA,
              'scopeTransportSha256': SCOPE_TRANSPORT_SHA, 'transportSha256': previous.TRANSPORT_SHA,
              'inputSha256': hashlib.sha256(body_input).hexdigest(), 'inputBytes': len(body_input),
              'helperCodeSha256': hashlib.sha256(code.encode()).hexdigest(),
              'helperImage': transport.BACKUP_IMAGE, 'helperImageId': image['Id'], 'name': name,
              'bodyRowsExported': False, 'writerStopVerified': False, 'releaseAuthority': False}
    transport.save(folder / 'input-package.json', body_input)
    transport.save(folder / 'intent.json', transport.json_bytes(intent))
    args = ['create', '--interactive', '--name', name, '--pull', 'never', '--user', '1654:1654',
            '--network', 'none', '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--restart', 'no', '--memory', '256m', '--memory-swap', '256m', '--cpus', '1',
            '--pids-limit', '32', '--log-driver', 'none',
            '--mount', 'type=volume,source=' + transport.VOLUME + ',target=/finance-data,readonly,volume-nocopy',
            '--entrypoint', 'python3', transport.BACKUP_IMAGE, '-I', '-B', '-c', code]
    identifier = call(*args, mutation=True).decode().strip()
    need(re.fullmatch(transport.CID, identifier), 'QualificationHelperIdentityInvalid')
    transport.save(folder / 'helper-identity.json', transport.json_bytes({'containerId': identifier, 'imageId': image['Id']}))
    previous.stdin_isolation(transport.one_json(call('inspect', identifier)), image, volume, name, code, identifier)
    body = call_input('start', '--attach', '--interactive', identifier, input_data=body_input, timeout=30)
    previous.stdin_isolation(transport.one_json(call('inspect', identifier)), image, volume, name, code, identifier, completed=True)
    transport.save(folder / 'source-result.json', body)
    after_volume = transport.volume_identity(transport.one_json(call('volume', 'inspect', transport.VOLUME)))
    after = transport.api_identity(transport.one_json(call('inspect', transport.API_NAME)), after_volume)
    need(after == before and after_volume == volume, 'ApiOrVolumeChangedDuringQualification')
    need(previous.closed_identity(previous.BASE_FOLDER / 'qualified-schema99.db') == previous.BASE_IDENTITY,
         'QualificationBaselineChanged')
    previous.checked_source('finance-eodhd-native-qualification.py', QUALIFIER_SHA)
    previous.checked_source('finance-eodhd-delta-scope.py', previous.COLLECTOR_SHA)
    report = validate(body, package['baseline'])
    status = report['result']['status'] if report['status'] == 'METADATA_CAPTURED' else 'METADATA_INCOMPLETE'
    receipt = {'format': 'finance-eodhd-native-metadata-receipt-v1', 'status': status,
               'intentSha256': hashlib.sha256(transport.json_bytes(intent)).hexdigest(),
               'sourceResultSha256': hashlib.sha256(body).hexdigest(),
               'qualifierSha256': QUALIFIER_SHA, 'collectorSha256': previous.COLLECTOR_SHA,
               'api': before, 'helperContainerId': identifier, 'helperImageId': image['Id'],
               'bodyRowsExported': False, 'writerStopVerified': False, 'releaseAuthority': False}
    transport.save(folder / 'receipt.json', transport.json_bytes(receipt))
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-directory', required=True)
    args = parser.parse_args()
    try:
        receipt = run(args.evidence_directory)
    except Exception:
        raise SystemExit('EODHD_METADATA_INCOMPLETE: preserve evidence/helper; manual review; no automatic retry')
    print(json.dumps({key: receipt[key] for key in ('status', 'sourceResultSha256', 'bodyRowsExported', 'releaseAuthority')}))


if __name__ == '__main__':
    main()
