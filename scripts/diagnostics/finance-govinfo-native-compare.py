#!/usr/bin/env python3
"""Compare the seven native GovInfo exports with a closed isolated qualified copy.

Read-only comparison, not a repair, writer-stop audit or production release receipt.
The immutable URI is permitted ONLY for the explicitly closed isolated copy.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import stat

spec = importlib.util.spec_from_file_location('govinfo_native_export',
    Path(__file__).with_name('finance-govinfo-native-export.py'))
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


def require(value):
    native.require(value)


def private_file(path, maximum=None):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path)
    info = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600)
    require(maximum is None or 0 < info.st_size <= maximum)
    return info


def validate_package(body, digest):
    require(len(body) <= native.MAX_BYTES and hashlib.sha256(body).hexdigest() == digest)
    package = json.loads(body)
    require(package['format'] == 'finance-govinfo-native-export-v1'
            and package['complete'] is True and package['schemaVersion'] == 99
            and package['writerStopVerified'] is False
            and package['qualifiedCopyCompared'] is False
            and package['releaseReceipt'] is False)
    expected = [dict(zip(('pack', 'revision', 'observationCount', 'rawArtifactSha256'), pack))
                for pack in native.PACKS]
    require(package['packs'] == expected)
    require([table['table'] for table in package['tables']] == list(native.COLUMNS))
    for table, count in zip(package['tables'], (7, 7, 1118)):
        name = table['table']
        require(table['columns'] == list(native.COLUMNS[name])
                and table['primaryKey'] == list(native.KEYS[name])
                and table['rowCount'] == len(table['rows']) == count)
        header = {key: table[key] for key in ('format', 'table', 'columns', 'primaryKey')}
        require(header['format'] == 'finance-table-identity-v1')
        hashed = hashlib.sha256()
        for row in [header, *table['rows']]:
            encoded = native.encoded(row)
            hashed.update(len(encoded).to_bytes(8, 'big'))
            hashed.update(encoded)
        require(hashed.hexdigest() == table['sha256'])
        require(all(len(row) == len(table['columns']) for row in table['rows']))
    return package


def closed_identity(database):
    info = private_file(database)
    for suffix in ('-wal', '-shm', '-journal'):
        sidecar = Path(str(database) + suffix)
        require(not sidecar.exists() and not sidecar.is_symlink())
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def compare(database, body, digest):
    database = Path(database)
    package = validate_package(body, digest)
    before = closed_identity(database)
    budget = native.Budget()
    connection = sqlite3.connect(database.as_uri() + '?mode=ro&immutable=1',
                                 uri=True, timeout=1)
    try:
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, native.MAX_BYTES)
        connection.enable_load_extension(False)
        connection.execute('PRAGMA query_only=ON')
        connection.execute('PRAGMA trusted_schema=OFF')
        connection.execute('PRAGMA temp_store=MEMORY')
        connection.set_authorizer(native.authorize)
        connection.set_progress_handler(budget.progress, 1000)
        connection.execute('BEGIN')
        require(connection.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone() == (99,))
        result = []
        revisions = tuple(pack[1] for pack in native.PACKS)
        for expected in package['tables']:
            table = expected['table']
            layout = native.layout(connection, table)
            require([list(row) for row in layout] == expected['layout'])
            selector = 'canonical_revision_id' if table == 'macro_candidates' else 'revision_id'
            rows = native.rows_for(connection, table, selector, revisions, budget)
            actual = [[native.typed(value) for value in row] for row in rows]
            positions = [native.COLUMNS[table].index(key) for key in native.KEYS[table]]
            def index(values):
                keyed = {}
                for row in values:
                    key = native.encoded([row[position] for position in positions])
                    require(key not in keyed)
                    keyed[key] = row
                return keyed
            left, right = index(expected['rows']), index(actual)
            shared = left.keys() & right.keys()
            mismatches = sum(left[key] != right[key] for key in shared)
            fields = sum(sum(a != b for a, b in zip(left[key], right[key])) for key in shared)
            result.append({'table': table, 'expectedRows': len(left), 'actualRows': len(right),
                           'missingRows': len(left.keys() - right.keys()),
                           'unexpectedRows': len(right.keys() - left.keys()),
                           'mismatchedRows': mismatches, 'mismatchedFields': fields})
        budget.check()
        connection.execute('ROLLBACK')
    finally:
        connection.close()
    require(closed_identity(database) == before)
    matched = all(row['missingRows'] == row['unexpectedRows'] == row['mismatchedRows'] == 0
                  for row in result)
    return {'format': 'finance-govinfo-native-comparison-v1', 'comparisonComplete': True,
            'nativeMetadataMatch': matched, 'packageSha256': digest,
            'qualifiedCopyIdentity': list(before), 'tables': result,
            'writerStopVerified': False, 'finalProductionReconciliation': False,
            'releaseReceipt': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--closed-isolated-database', required=True, type=Path)
    parser.add_argument('--package', required=True, type=Path)
    parser.add_argument('--package-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    private_file(args.package, native.MAX_BYTES)
    result = compare(args.closed_isolated_database, args.package.read_bytes(), args.package_sha256)
    # Existing exclusive publisher deliberately accepts only complete artifacts.
    native.save_exclusive(args.output, native.encoded({**result, 'complete': True}) + b'\n')
    print('NATIVE_COMPARISON_MATCH' if result['nativeMetadataMatch'] else 'NATIVE_COMPARISON_DIFFERENCE')
    raise SystemExit(0 if result['nativeMetadataMatch'] else 2)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        raise SystemExit('NATIVE_COMPARISON_INCOMPLETE: no repair or release authority')
