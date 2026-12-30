#!/usr/bin/env python3
"""Bounded operator-only native export for the seven delivered GovInfo imports.

Reads a current SQLite snapshot (including committed WAL), never immutable.
No SQL writes, checkpoint, provider access, restore, or production transport.
Output is private evidence, not a release receipt or final stopped reconciliation.
"""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import sqlite3
import stat
import sys
import tempfile
import time

PACKS = (
    ('summer-2014', 'bls-govinfo-fd626f68750e716e', 104, '54c8b9ff451adf0be5f6656df304a67217a796f110423e30d2c6b14eb6f0e9bb'),
    ('late-2014', 'bls-govinfo-d43ccc82e300220a', 78, 'd01a63cb890bb03e7a50bc92adce26c14b80c4d239a3fcf099afd18fc942acb3'),
    ('q1-2015', 'bls-govinfo-170137cc481dd9ab', 78, '1aa58c3b87f73d32b33b5ce80ce2ab5d3cd8c82ba8f9e6b4c946bba86d32443e'),
    ('mid-2015', 'bls-govinfo-3cfd3eac49e5b976', 156, '9f939e0ed732a80c33f4bbdf061a4252fcb38202683f5fca430385149ffba6fd'),
    ('oct-2015', 'bls-govinfo-e7115146328f2567', 26, '16428ed0ee57df3e8d1f5595cedf84e30269e68dec1c58daf9cda3adac61a44a'),
    ('2016-continuity', 'bls-govinfo-da2d1234d0eb8b68', 260, '4550765521483bc138cc2fb62d083b5a4dad60edb98bf7792dc9b28e97b3e2f2'),
    ('wiki-2015-2016', 'bls-govinfo-9b69f0737976c8ae', 416, '90593749ec29b86558a718de7bcb64907ad5b2f5d095146cdeb371d2a7c48c5d'),
)
COLUMNS = {
    'macro_candidates': ('candidate_id', 'provider', 'source_url', 'artifact_path', 'artifact_hash', 'acquired_utc', 'rights_class', 'rights_evidence_url', 'series_json', 'schema_fingerprint', 'validation_result', 'promotion_decision', 'canonical_revision_id'),
    'macro_revisions': ('revision_id', 'provider', 'artifact_hash', 'created_utc', 'evidence_class', 'quality_result'),
    'macro_observations': ('revision_id', 'series_id', 'reference_period', 'value', 'knowledge_time_utc', 'acquired_utc', 'realtime_start', 'realtime_end', 'artifact_hash', 'evidence_class', 'provider', 'region', 'unit', 'frequency', 'base_currency', 'quote_currency'),
}
KEYS = {'macro_candidates': ('candidate_id',), 'macro_revisions': ('revision_id',),
        'macro_observations': ('revision_id', 'series_id', 'reference_period', 'knowledge_time_utc')}
MAX_BYTES = 2_000_000
MAX_SECONDS = 5
PROVIDER = 'BLS-GOVINFO'
EVIDENCE = 'PointInTimeCausal'


def require(value):
    if not value:
        raise ValueError('NativeExportIncomplete')


def quoted(value):
    return '"' + value.replace('"', '""') + '"'


def typed(value):
    # Same native coding as accepted finance-runtime-readonly.table_identity.
    if value is None:
        return ['null']
    if type(value) is int:
        return ['integer', str(value)]
    if type(value) is float:
        require(math.isfinite(value))
        return ['real', value.hex()]
    if type(value) is str:
        return ['text', value]
    if type(value) is bytes:
        return ['blob', value.hex()]
    raise ValueError('NativeExportIncomplete')


def encoded(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=True).encode()


class Budget:
    def __init__(self, seconds=MAX_SECONDS, byte_limit=MAX_BYTES):
        require(0 < seconds <= MAX_SECONDS and 0 < byte_limit <= MAX_BYTES)
        self.deadline = time.monotonic() + seconds
        self.limit = byte_limit
        self.used = 0

    def check(self, size=0):
        self.used += size
        require(time.monotonic() <= self.deadline and self.used <= self.limit)

    def progress(self):
        return int(time.monotonic() > self.deadline)


def authorize(action, first, second, database, trigger):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        allowed = set(COLUMNS) | {'sqlite_master', 'finance_schema_migrations'}
        return sqlite3.SQLITE_OK if database == 'main' and first in allowed and trigger is None else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_OK if second == 'max' else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_TRANSACTION:
        return sqlite3.SQLITE_OK if first in ('BEGIN', 'ROLLBACK') else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_PRAGMA:
        return sqlite3.SQLITE_OK if first == 'table_xinfo' and second in COLUMNS else sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


def layout(connection, table):
    require(connection.execute("SELECT type FROM main.sqlite_master WHERE name=?", (table,)).fetchall() == [('table',)])
    rows = list(connection.execute('PRAGMA main.table_xinfo(' + quoted(table) + ')'))
    require(tuple(row[1] for row in rows) == COLUMNS[table])
    require(all(row[2] == 'TEXT' and row[6] == 0 for row in rows))
    require(tuple(row[1] for row in sorted(rows, key=lambda row: row[5]) if row[5]) == KEYS[table])
    return rows


def rows_for(connection, table, column, values, budget):
    names = COLUMNS[table]
    query = ('SELECT ' + ','.join(map(quoted, names)) + ' FROM main.' + quoted(table)
             + ' WHERE ' + quoted(column) + ' IN (' + ','.join('?' for _ in values) + ') ORDER BY '
             + ','.join(quoted(key) + ' COLLATE BINARY' for key in KEYS[table]) + ' LIMIT 1119')
    result = []
    for row in connection.execute(query, values):
        require(all(row[names.index(key)] is not None for key in KEYS[table]))
        budget.check(len(encoded([typed(value) for value in row])))
        result.append(row)
    require(len(result) <= 1118)
    return result


def read_snapshot(connection, budget):
    # Establish the snapshot before reading any selected table.
    require(connection.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone() == (99,))
    layouts = {table: layout(connection, table) for table in COLUMNS}
    revisions = tuple(pack[1] for pack in PACKS)
    rows = {
        'macro_candidates': rows_for(connection, 'macro_candidates', 'canonical_revision_id', revisions, budget),
        'macro_revisions': rows_for(connection, 'macro_revisions', 'revision_id', revisions, budget),
        'macro_observations': rows_for(connection, 'macro_observations', 'revision_id', revisions, budget),
    }
    require(tuple(len(rows[table]) for table in COLUMNS) == (7, 7, 1118))
    by_revision = {row[0]: dict(zip(COLUMNS['macro_revisions'], row)) for row in rows['macro_revisions']}
    require(set(by_revision) == set(revisions))
    for _, revision, count, artifact in PACKS:
        candidates = [dict(zip(COLUMNS['macro_candidates'], row)) for row in rows['macro_candidates'] if row[-1] == revision]
        observations = [dict(zip(COLUMNS['macro_observations'], row)) for row in rows['macro_observations'] if row[0] == revision]
        require(len(candidates) == 1 and len(observations) == count)
        candidate = candidates[0]
        require(candidate['candidate_id'] == 'bls-govinfo-candidate-' + artifact[:16]
                and candidate['provider'] == PROVIDER and candidate['artifact_hash'] == 'sha256:' + artifact
                and candidate['rights_class'] == 'PublicDomainGovernmentTables'
                and candidate['validation_result'] == 'PASS' and candidate['promotion_decision'] == 'PROMOTED')
        native = by_revision[revision]
        require(native['provider'] == PROVIDER and native['evidence_class'] == EVIDENCE and native['quality_result'] == 'PASS')
        require(type(native['artifact_hash']) is str
                and re.fullmatch(r'sha256:[a-f0-9]{64}', native['artifact_hash']) is not None
                and native['artifact_hash'][7:23] == revision[12:])
        require(all(item['provider'] == PROVIDER and item['evidence_class'] == EVIDENCE
                    and item['artifact_hash'] == 'sha256:' + artifact
                    and item['acquired_utc'] == candidate['acquired_utc'] for item in observations))
    tables = []
    for table in COLUMNS:
        header = {'format': 'finance-table-identity-v1', 'table': table,
                  'columns': list(COLUMNS[table]), 'primaryKey': list(KEYS[table])}
        data = [[typed(value) for value in row] for row in rows[table]]
        digest = hashlib.sha256()
        for item in [header, *data]:
            body = encoded(item)
            digest.update(len(body).to_bytes(8, 'big'))
            digest.update(body)
        tables.append({**header, 'layout': [list(row) for row in layouts[table]],
                       'rowCount': len(data), 'sha256': digest.hexdigest(), 'rows': data})
    result = {'format': 'finance-govinfo-native-export-v1', 'complete': True, 'schemaVersion': 99,
              'packs': [dict(zip(('pack', 'revision', 'observationCount', 'rawArtifactSha256'), pack)) for pack in PACKS],
              'tables': tables, 'writerStopVerified': False, 'qualifiedCopyCompared': False,
              'releaseReceipt': False}
    body = encoded(result) + b'\n'
    require(len(body) <= budget.limit)
    budget.check()
    return body


def export_bytes(database, *, seconds=MAX_SECONDS, byte_limit=MAX_BYTES):
    database = Path(database)
    require(database.is_absolute() and database.resolve() == database)
    before = database.stat(follow_symlinks=False)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1)
    # A mode=ro SQLite open can otherwise create missing WAL/SHM sidecars in a
    # writable directory. Refuse that case before opening SQLite. Live transport
    # must additionally mount the volume read-only; this is not a host audit.
    with database.open('rb') as stream:
        header = stream.read(100)
    require(header[:16] == b'SQLite format 3\x00' and len(header) == 100)
    mode = tuple(header[18:20])
    require(mode in ((1, 1), (2, 2)))
    sidecars = []
    for suffix in ('-wal', '-shm'):
        sidecar = Path(str(database) + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            info = sidecar.stat(follow_symlinks=False)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
            sidecars.append(sidecar)
    require(len(sidecars) == 2 if mode == (2, 2) else len(sidecars) == 0)
    budget = Budget(seconds, byte_limit)
    connection = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True, timeout=1)
    try:
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_BYTES)
        connection.enable_load_extension(False)
        connection.execute('PRAGMA query_only=ON')
        connection.execute('PRAGMA trusted_schema=OFF')
        connection.execute('PRAGMA temp_store=MEMORY')
        connection.set_progress_handler(budget.progress, 1000)
        connection.set_authorizer(authorize)
        connection.execute('BEGIN')
        result = read_snapshot(connection, budget)
        after = database.stat(follow_symlinks=False)
        require((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino))
        connection.execute('ROLLBACK')
        return result
    finally:
        connection.close()


def save_exclusive(output, body):
    output = Path(output)
    require(output.is_absolute() and output.parent.resolve() == output.parent)
    parent = output.parent.stat(follow_symlinks=False)
    require(stat.S_ISDIR(parent.st_mode) and parent.st_uid == os.geteuid()
            and stat.S_IMODE(parent.st_mode) == 0o700)
    require(len(body) <= MAX_BYTES and json.loads(body)['complete'] is True)
    descriptor, temporary = tempfile.mkstemp(prefix='.govinfo-incomplete-', dir=output.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, output, follow_symlinks=False)
        directory = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--output')
    target.add_argument('--stdout', action='store_true', help='emit only the bounded private package; capture it privately')
    args = parser.parse_args()
    try:
        body = export_bytes(args.database)
        if args.stdout:
            sys.stdout.buffer.write(body)
            sys.stdout.buffer.flush()
        else:
            save_exclusive(args.output, body)
    except Exception:
        raise SystemExit('NATIVE_EXPORT_INCOMPLETE: inspect private output; no release authority')
    if not args.stdout:
        print('NATIVE_EXPORT_COMPLETE: seven packs; qualified-copy comparison still required')


if __name__ == '__main__':
    main()
