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
# Derived from the seven exact PACKS artifacts and accepted GovInfoMacroArchive.Parse.
# Fields: knowledge_time_utc, per-release artifact hash, realtime_start/end, row count.
# Candidate hashes remain whole-pack SHA; canonical revision hashes remain normalized content.
RELEASES = {
    'summer-2014': (
        ('2014-07-11T04:00:00.0000000+00:00', 'sha256:22ad1fbfcbfa1f4b898737e0e2aaa2eb636f2c84e14a6c88a76561473d192ad3', '2014-07-11', '2014-08-08', 26),
        ('2014-08-09T04:00:00.0000000+00:00', 'sha256:e8c96a8e318708a9f663a937f9a6925821b02647ffb3197ef3a461c2b47ee3de', '2014-08-09', '2014-09-11', 26),
        ('2014-09-12T04:00:00.0000000+00:00', 'sha256:212055efa1bad14de8c8f2db153e223f2839cb1ccd74e23ed2c0cc7b0c33c3da', '2014-09-12', '2014-10-09', 26),
        ('2014-10-10T04:00:00.0000000+00:00', 'sha256:1c5e5c985228a8ac329d29baef612d51e4cb8ccdb51ab17723b4775029e74f76', '2014-10-10', '9999-12-31', 26),
    ),
    'late-2014': (
        ('2014-11-15T05:00:00.0000000+00:00', 'sha256:bb212cebf1f8b02c4c69bc20ed2c1bae52b8fe3a5fb7e492ed3f070b302aaee1', '2014-11-15', '2014-12-10', 26),
        ('2014-12-11T05:00:00.0000000+00:00', 'sha256:cf3745702576dc1bcfe2de3c7d67f87a45bf1b3415def002bbce7fb302a48994', '2014-12-11', '2015-01-14', 26),
        ('2015-01-15T05:00:00.0000000+00:00', 'sha256:af9ddf172a773ae74fbde4e664e315241da7940f084251d6f38b0ab31be86fd8', '2015-01-15', '9999-12-31', 26),
    ),
    'q1-2015': (
        ('2015-02-14T05:00:00.0000000+00:00', 'sha256:44d407d9f4ac9828903c65407e326319c6e8060480f13b08aa1a9364a328322d', '2015-02-14', '2015-03-11', 26),
        ('2015-03-12T04:00:00.0000000+00:00', 'sha256:9efdc2db9e1a21a58b20365ad4d50620afbe225ad16321f3f1d1728db07bfcca', '2015-03-12', '2015-04-09', 26),
        ('2015-04-10T04:00:00.0000000+00:00', 'sha256:e125f5e9a34641d70d2c143e692a06959daf8f8fb862e2e847aa47ec5b44c6ba', '2015-04-10', '9999-12-31', 26),
    ),
    'mid-2015': (
        ('2015-05-14T04:00:00.0000000+00:00', 'sha256:6d64ce73f787303291ebe7bf39c424c9b949bf19c8dd198a20455a50e8fc3990', '2015-05-14', '2015-06-11', 26),
        ('2015-06-12T04:00:00.0000000+00:00', 'sha256:9698368b5417546396356389dba3cd2e4a0a5d271c764f4e66a50e8024914abb', '2015-06-12', '2015-07-09', 26),
        ('2015-07-10T04:00:00.0000000+00:00', 'sha256:d854bfb9d4fe81b64857f8ab7ff78f7f424e7d497fe2fe5cad45d7f3f331b9bf', '2015-07-10', '2015-08-13', 26),
        ('2015-08-14T04:00:00.0000000+00:00', 'sha256:efc06f5af10c89ada94472e3c4f237ea5549e4de99b9b4bc6b1461552bdfad94', '2015-08-14', '2015-09-14', 26),
        ('2015-09-15T04:00:00.0000000+00:00', 'sha256:90125747b53ea66a5646c8526f5d4d9dacecb851da8e9a462b09d07f9b055181', '2015-09-15', '2015-10-08', 26),
        ('2015-10-09T04:00:00.0000000+00:00', 'sha256:bbe0e9966c41b251b5db5a038effcf4fa716d14ea32fc29a5467b16c3d112436', '2015-10-09', '9999-12-31', 26),
    ),
    'oct-2015': (
        ('2015-11-13T05:00:00.0000000+00:00', 'sha256:301000f241435f303b8922aef371af52e307115ff8cf0d0a6dc7b3141ebf5324', '2015-11-13', '9999-12-31', 26),
    ),
    '2016-continuity': (
        ('2016-03-11T05:00:00.0000000+00:00', 'sha256:e6162eec80f9432ac06a3679050515e9da8d8f7dca4cc94ecd45d9af75816185', '2016-03-11', '2016-04-07', 26),
        ('2016-04-08T04:00:00.0000000+00:00', 'sha256:9848dea895d8d66fa02c1ccf655ddf489a050e3c6954f6f73d55a1a38e051f6f', '2016-04-08', '2016-05-11', 26),
        ('2016-05-12T04:00:00.0000000+00:00', 'sha256:6ea9516b7eac275a1c9b03e6db1d255b7b87deefb8b5f581366e4de42f0dd112', '2016-05-12', '2016-06-08', 26),
        ('2016-06-09T04:00:00.0000000+00:00', 'sha256:74e690daa12e45e6df0ff8188cf2c4f3cb07fa664766b859efd95f7e69e6c123', '2016-06-09', '2016-07-13', 26),
        ('2016-07-14T04:00:00.0000000+00:00', 'sha256:764cb9e75726f6cbbad2aef5a76f03f71fe1ad5861fbb8633471711b8674bcbd', '2016-07-14', '2016-08-11', 26),
        ('2016-08-12T04:00:00.0000000+00:00', 'sha256:3eedc8f4a478a91820333feb9a958ac661a5453c5ef0be8d392a1b4a84602d27', '2016-08-12', '2016-09-12', 26),
        ('2016-09-13T04:00:00.0000000+00:00', 'sha256:309946fa23c1ccc419d69ecf858737389cf502ff7f86b1a02779182833ccc5ce', '2016-09-13', '2016-10-14', 26),
        ('2016-10-15T04:00:00.0000000+00:00', 'sha256:7cae4515ca6344ab859904a96ab3bb417b69fe0d896e31b69d39b952b6cd0ef1', '2016-10-15', '2016-11-09', 26),
        ('2016-11-10T05:00:00.0000000+00:00', 'sha256:51f5bc36bfe3ab55e0760d012656531f874143ed8f2044353db5f8a943be6d01', '2016-11-10', '2016-12-12', 26),
        ('2016-12-13T05:00:00.0000000+00:00', 'sha256:f828e7dab32637a8cb1b12aa0ec8219fb8f7e45e06df9be33dc9b1135f94f142', '2016-12-13', '9999-12-31', 26),
    ),
    'wiki-2015-2016': (
        ('2015-09-15T04:00:00.0000000+00:00', 'sha256:90125747b53ea66a5646c8526f5d4d9dacecb851da8e9a462b09d07f9b055181', '2015-09-15', '2015-10-08', 26),
        ('2015-10-09T04:00:00.0000000+00:00', 'sha256:bbe0e9966c41b251b5db5a038effcf4fa716d14ea32fc29a5467b16c3d112436', '2015-10-09', '2015-11-12', 26),
        ('2015-11-13T05:00:00.0000000+00:00', 'sha256:301000f241435f303b8922aef371af52e307115ff8cf0d0a6dc7b3141ebf5324', '2015-11-13', '2015-12-09', 26),
        ('2015-12-10T05:00:00.0000000+00:00', 'sha256:0241f80038c0f140f00292529f9f482425ded032e65fbff8299be6a98081c96c', '2015-12-10', '2016-01-14', 26),
        ('2016-01-15T05:00:00.0000000+00:00', 'sha256:d6eaaa92cb8a917d140a845636dd7f8449a08b4912484ce4867c4256407b3758', '2016-01-15', '2016-02-16', 26),
        ('2016-02-17T05:00:00.0000000+00:00', 'sha256:aa75a23b39ebc402abd987de89e74ce918d3d893491ddbb24d4777324ecc1c99', '2016-02-17', '2016-03-10', 26),
        ('2016-03-11T05:00:00.0000000+00:00', 'sha256:e6162eec80f9432ac06a3679050515e9da8d8f7dca4cc94ecd45d9af75816185', '2016-03-11', '2016-04-07', 26),
        ('2016-04-08T04:00:00.0000000+00:00', 'sha256:9848dea895d8d66fa02c1ccf655ddf489a050e3c6954f6f73d55a1a38e051f6f', '2016-04-08', '2016-05-11', 26),
        ('2016-05-12T04:00:00.0000000+00:00', 'sha256:6ea9516b7eac275a1c9b03e6db1d255b7b87deefb8b5f581366e4de42f0dd112', '2016-05-12', '2016-06-08', 26),
        ('2016-06-09T04:00:00.0000000+00:00', 'sha256:74e690daa12e45e6df0ff8188cf2c4f3cb07fa664766b859efd95f7e69e6c123', '2016-06-09', '2016-07-13', 26),
        ('2016-07-14T04:00:00.0000000+00:00', 'sha256:764cb9e75726f6cbbad2aef5a76f03f71fe1ad5861fbb8633471711b8674bcbd', '2016-07-14', '2016-08-11', 26),
        ('2016-08-12T04:00:00.0000000+00:00', 'sha256:3eedc8f4a478a91820333feb9a958ac661a5453c5ef0be8d392a1b4a84602d27', '2016-08-12', '2016-09-12', 26),
        ('2016-09-13T04:00:00.0000000+00:00', 'sha256:309946fa23c1ccc419d69ecf858737389cf502ff7f86b1a02779182833ccc5ce', '2016-09-13', '2016-10-14', 26),
        ('2016-10-15T04:00:00.0000000+00:00', 'sha256:7cae4515ca6344ab859904a96ab3bb417b69fe0d896e31b69d39b952b6cd0ef1', '2016-10-15', '2016-11-09', 26),
        ('2016-11-10T05:00:00.0000000+00:00', 'sha256:51f5bc36bfe3ab55e0760d012656531f874143ed8f2044353db5f8a943be6d01', '2016-11-10', '2016-12-12', 26),
        ('2016-12-13T05:00:00.0000000+00:00', 'sha256:f828e7dab32637a8cb1b12aa0ec8219fb8f7e45e06df9be33dc9b1135f94f142', '2016-12-13', '9999-12-31', 26),
    ),
}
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
    for pack, revision, count, artifact in PACKS:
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
                    and item['acquired_utc'] == candidate['acquired_utc'] for item in observations))
        releases = RELEASES[pack]
        require({item['knowledge_time_utc'] for item in observations} == {release[0] for release in releases})
        for known, release_hash, start, end, release_count in releases:
            vintage = [item for item in observations if item['knowledge_time_utc'] == known]
            require(len(vintage) == release_count
                    and all(item['artifact_hash'] == release_hash and item['realtime_start'] == start
                            and item['realtime_end'] == end for item in vintage))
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
