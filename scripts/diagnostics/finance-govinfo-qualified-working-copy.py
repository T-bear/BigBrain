#!/usr/bin/env python3
"""Build one new isolated qualified schema-99 copy with the seven native imports.

Never opens the mixed original, FRED material, PR139, Docker or production.
No retry/cleanup, full restore or migration. The old sealed input stays in place.
COMPLETE qualifies only this copy and captured macro metadata, not final cutover.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat

SOURCE = Path('/home/enigma/.local/state/finance-eodhd-recovery.rYnSaY/eligible-schema99.vwXSro/stage.db')
BASE_BYTES = 54192070656
BASE_SHA = '5bf19006fbb9bac3fc4432d61c4e2209898dca3671d03a82c4b814fc5d67f15b'
EVIDENCE = Path('/home/enigma/.local/state/finance145-native-corrected-export-20261231.bqjh8kj5')
PACKAGE = EVIDENCE / 'native-package.json'
RECEIPT = EVIDENCE / 'receipt.json'
PACKAGE_SHA = '5e492ff7163f2bb1bed0ff36336f484e1efa63fe21f8812bccfe2a37cb1518ad'
RECEIPT_SHA = '295406aa5f77b023c4624f3c2c7ee5f695d549236826c7aa0eafdd29eef39640'
NATIVE_SHA = '5d05707ac12a253ddb4a8e1976856da67007adc62b76c4f6442588d10647d9c7'
TRANSPORT_SHA = '4a1c80314d0eed6fe6b53f171e85b9e0011de0db9e271f5189ce36390af46628'
COMPARE_SHA = '963f0673d650188e34c3f9ca1a6c8813c3b27a0d5c8c4209044839ba96236e2e'
HEADROOM = 64 * 1024 * 1024
FILENAME = 'qualified-schema99.db'


def load(name):
    path = Path(__file__).with_name(name)
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


comparison = load('finance-govinfo-native-compare.py')
transport = load('finance-govinfo-readonly-transport.py')
native = comparison.native
require = native.require

def digest(path):
    hashed = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            hashed.update(block)
    return hashed.hexdigest()

def source_identity():
    require(SOURCE.is_absolute() and SOURCE.resolve() == SOURCE)
    info = SOURCE.stat(follow_symlinks=False)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) in (0o400, 0o600) and info.st_size == BASE_BYTES)
    for suffix in ('-wal', '-shm', '-journal'):
        path = Path(str(SOURCE) + suffix)
        require(not path.exists() and not path.is_symlink())
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)

def decode(cell):
    require(type(cell) is list and cell)
    if cell == ['null']:
        return None
    require(len(cell) == 2 and type(cell[1]) is str)
    converters = {'integer': int, 'real': float.fromhex, 'text': lambda value: value, 'blob': bytes.fromhex}
    require(cell[0] in converters)
    value = converters[cell[0]](cell[1])
    require(native.typed(value) == cell)
    return value

def keyed(table, rows):
    positions = [native.COLUMNS[table].index(key) for key in native.KEYS[table]]
    result = {}
    for row in rows:
        key = native.encoded([row[position] for position in positions])
        require(all(row[position] != ['null'] for position in positions) and key not in result)
        result[key] = row
    return result


def inputs():
    comparison.private_file(PACKAGE, native.MAX_BYTES)
    comparison.private_file(RECEIPT, 65536)
    body = PACKAGE.read_bytes()
    receipt_body = RECEIPT.read_bytes()
    require(hashlib.sha256(receipt_body).hexdigest() == RECEIPT_SHA)
    receipt = json.loads(receipt_body)
    package = comparison.validate_package(body, PACKAGE_SHA)
    require(receipt['format'] == 'finance-govinfo-readonly-receipt-v1' and receipt['status'] == 'PASS'
            and receipt['packageSha256'] == PACKAGE_SHA and receipt['exporterSha256'] == NATIVE_SHA
            and receipt['qualifiedCopyCompared'] is False and receipt['writerStopVerified'] is False
            and receipt['releaseAuthority'] is False)
    api = receipt['api']
    require(api['revision'] == transport.API_REVISION and api['image'] == transport.API_IMAGE
            and api['database'] == transport.DATABASE)
    intent_path = RECEIPT.with_name('intent.json')
    comparison.private_file(intent_path, 65536)
    intent_body = intent_path.read_bytes()
    require(hashlib.sha256(intent_body).hexdigest() == receipt['intentSha256'])
    intent = json.loads(intent_body)
    require(intent['helperImage'] == transport.BACKUP_IMAGE and intent['api'] == api
            and intent['helperImageId'] == receipt['helperImageId'] and intent['exporterSha256'] == NATIVE_SHA
            and intent['releaseAuthority'] is False and intent['writerStopVerified'] is False
            and 'purpose' not in intent)
    require(digest(Path(native.__file__)) == NATIVE_SHA
            and digest(Path(transport.__file__)) == TRANSPORT_SHA
            and digest(Path(comparison.__file__)) == COMPARE_SHA)
    for table in package['tables']:
        keyed(table['table'], table['rows'])
        for row in table['rows']:
            for cell in row:
                decode(cell)
    return body, package


def authorize(action, first, second, database, trigger):
    if trigger is not None:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_INSERT:
        return sqlite3.SQLITE_OK if database == 'main' and first in native.COLUMNS else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_TRANSACTION and first == 'COMMIT':
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and database == 'main' and first == 'sqlite_sequence':
        return sqlite3.SQLITE_OK
    return native.authorize(action, first, second, database, trigger)


def metadata(connection):
    schema = connection.execute('SELECT type,name,tbl_name,rootpage,sql FROM main.sqlite_master ORDER BY type,name LIMIT 1025').fetchall()
    history = connection.execute('SELECT * FROM main.finance_schema_migrations ORDER BY version LIMIT 129').fetchall()
    exists = connection.execute("SELECT 1 FROM main.sqlite_master WHERE type='table' AND name='sqlite_sequence'").fetchone()
    sequence = connection.execute('SELECT name,seq FROM main.sqlite_sequence ORDER BY name COLLATE BINARY LIMIT 129').fetchall() if exists else []
    require(len(schema) <= 1024 and len(history) <= 128 and len(sequence) <= 128
            and connection.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone() == (99,))
    return {'schema': schema, 'history': history, 'sequence': sequence}


def copy_base(target, before):
    hashed = hashlib.sha256()
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with SOURCE.open('rb') as source, os.fdopen(descriptor, 'wb') as output:
        info = os.fstat(source.fileno())
        require((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) == before)
        remaining = BASE_BYTES
        while remaining:
            block = source.read(min(1024 * 1024, remaining))
            require(bool(block)); remaining -= len(block)
            output.write(block); hashed.update(block)
        require(source.read(1) == b'')
        output.flush()
        os.fsync(output.fileno())
    require(source_identity() == before and hashed.hexdigest() == BASE_SHA and digest(target) == BASE_SHA)


def insert_native(target, package):
    connection = sqlite3.connect(target, timeout=1, isolation_level=None)
    budget = native.Budget()
    try:
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, native.MAX_BYTES)
        connection.enable_load_extension(False)
        connection.execute('PRAGMA trusted_schema=OFF')
        connection.execute('PRAGMA temp_store=MEMORY')
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('PRAGMA synchronous=FULL')
        connection.set_authorizer(authorize)
        connection.set_progress_handler(budget.progress, 1000)
        connection.execute('BEGIN IMMEDIATE')
        before = metadata(connection)
        revisions = tuple(pack[1] for pack in native.PACKS)
        for expected in package['tables']:
            table = expected['table']
            require([list(row) for row in native.layout(connection, table)] == expected['layout'])
            selector = 'canonical_revision_id' if table == 'macro_candidates' else 'revision_id'
            require(native.rows_for(connection, table, selector, revisions, budget) == [])
            if table == 'macro_candidates':
                require(native.rows_for(connection, table, 'candidate_id', tuple(decode(row[0]) for row in expected['rows']), budget) == [])
        for expected in package['tables']:
            table = expected['table']
            sql = ('INSERT INTO main.' + native.quoted(table) + '('
                   + ','.join(map(native.quoted, native.COLUMNS[table])) + ') VALUES('
                   + ','.join('?' for _ in native.COLUMNS[table]) + ')')
            for row in expected['rows']:
                connection.execute(sql, tuple(decode(cell) for cell in row))
        require(connection.total_changes == 1132 and metadata(connection) == before)
        for expected in package['tables']:
            table = expected['table']
            selector = 'canonical_revision_id' if table == 'macro_candidates' else 'revision_id'
            rows = native.rows_for(connection, table, selector, revisions, budget)
            require(keyed(table, [[native.typed(value) for value in row] for row in rows])
                    == keyed(table, expected['rows']))
        budget.check()
        connection.execute('COMMIT')
        return hashlib.sha256(native.encoded(before)).hexdigest()
    finally:
        if connection.in_transaction:
            connection.execute('ROLLBACK')
        connection.close()


def run(destination):
    folder = Path(destination)
    require(folder.is_absolute() and folder.resolve() == folder)
    info = folder.stat(follow_symlinks=False)
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) == 0o700 and not any(folder.iterdir()))
    body, package = inputs()
    before = source_identity()
    free = shutil.disk_usage(folder).free
    require(free >= BASE_BYTES + HEADROOM)
    codes = {Path(path).name: digest(path) for path in (__file__, native.__file__, comparison.__file__, transport.__file__)}
    transport.save(folder / 'intent.json', transport.json_bytes({'format': 'qualified-govinfo-working-copy-intent-v1',
        'sourceIdentity': before, 'sourceSha256': BASE_SHA, 'sourceBytes': BASE_BYTES,
        'packageSha256': PACKAGE_SHA, 'transportReceiptSha256': RECEIPT_SHA,
        'destinationFilename': FILENAME, 'freeBytesBeforeCopy': free, 'requiredBytes': BASE_BYTES + HEADROOM,
        'codeSha256': codes, 'releaseAuthority': False}))
    target = folder / FILENAME
    copy_base(target, before)
    require(source_identity() == before)
    metadata_sha = insert_native(target, package)
    result = comparison.compare(target, body, PACKAGE_SHA)
    require(result['comparisonComplete'] is True and result['nativeMetadataMatch'] is True)
    identity = comparison.closed_identity(target)
    current_sha = digest(target)
    require(comparison.closed_identity(target) == identity and source_identity() == before
            and all(digest(Path(__file__).with_name(name)) == sha for name, sha in codes.items()))
    transport.save(folder / 'complete.json', transport.json_bytes({'format': 'qualified-govinfo-working-copy-v1',
        'status': 'COMPLETE', 'baseIdentity': before, 'baseSha256': BASE_SHA, 'workingCopyIdentity': identity,
        'workingCopySha256': current_sha, 'packageSha256': PACKAGE_SHA, 'transportReceiptSha256': RECEIPT_SHA,
        'codeSha256': codes, 'logicalInsertedRows': 1132, 'schemaVersion': 99,
        'schemaHistoryAndSequenceSha256': metadata_sha, 'schemaHistoryAndSequencePreserved': True,
        'nativeComparison': result, 'finalProductionReconciliation': False, 'releaseAuthority': False}))
    return {'status': 'COMPLETE', 'logicalInsertedRows': 1132, 'workingCopySha256': current_sha, 'releaseAuthority': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination-directory', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.destination_directory)))
    except Exception:
        raise SystemExit('QUALIFIED_WORKING_COPY_INCOMPLETE: retain files; no retry or cleanup; no release authority')


if __name__ == '__main__':
    main()
