#!/usr/bin/env python3
"""Bounded native metadata qualification of the observed EODHD-only delta.

No connection, file, Docker, provider, payload or database writes. The caller
owns one mode=ro/query_only WAL snapshot and hash-verifies this and scope code.
This does not export event/result bodies, apply rows or authorize a release.
The old 280-run export is already in the qualified baseline, not this delta.
"""
import hashlib
import json
import re
import sqlite3

# Same native table-identity coding as finance-runtime-readonly.py:168-206.
RUNTIME = {
    'market_observation_clock': ('singleton', 'watermark_ticks'),
    'market_observation_receipts': ('id', 'logical_identity', 'ingested_ticks', 'checksum', 'receipt_json'),
    'observation_mapping_manifests': ('id', 'recorded_ticks', 'checksum', 'manifest_json'),
    'observation_mapping_receipts': ('receipt_id', 'manifest_id'),
}
METADATA = {
    'revisions': ('revision_id', 'checksum', 'observation_count', 'payload_count'),
    'acquisitions': ('id', 'provider_symbol', 'outcome', 'checksum', 'revision_id', 'rows'),
    'payloads': ('checksum', 'path', 'created_utc'),
    'observations': ('provider', 'product', 'instrument_id', 'revision_id', 'policy'),
    'feature_revisions': ('revision_id', 'source_revisions_json', 'value_count', 'checksum'),
    'feature_values': ('revision_id', 'instrument_id', 'definition_id', 'definition_version', 'definition_fingerprint', 'source_revision_id'),
    'feature_definitions': ('definition_id', 'version', 'fingerprint'),
    'revision_price_capabilities': ('revision_id',),
    'backtest_events': ('run_id',), 'backtest_fills': ('run_id',), 'backtest_equity': ('run_id',),
    'robustness_run_references': ('evaluation_id', 'run_id'),
    'robustness_windows': ('evaluation_id',), 'robustness_parameter_sensitivity': ('evaluation_id',),
    'robustness_cost_sensitivity': ('evaluation_id',),
    'research_run_experiments': ('run_id', 'experiment_id', 'ordinal'),
    'shadow_predictions': ('prediction_id', 'instrument_id'),
    'risk_evaluations': ('evaluation_id', 'instrument_id'),
}
HELD_GOOGLE = 'backtest-75a9d3296e3f9228'
MAX_RUNTIME_ROWS = 100
MAX_RUNTIME_BYTES = 2_000_000
OPERATIONS_CLOCKS = frozenset(('last_scheduler_evaluation_utc', 'last_success_utc', 'updated_utc'))


class Incomplete(ValueError):
    pass


def need(value, reason):
    if not value:
        raise Incomplete(reason)


def decode(cell):
    if cell[0] == 'null': return None
    if cell[0] == 'integer': return int(cell[1])
    if cell[0] == 'real': return float.fromhex(cell[1])
    if cell[0] == 'text': return cell[1]
    if cell[0] == 'blob': return bytes.fromhex(cell[1])
    raise Incomplete('NativeCellInvalid')


def authorize(scope):
    allowed = {table: set(columns) | {''} for table, columns in METADATA.items()}
    for table, columns in RUNTIME.items():
        allowed[table] = set(columns) | {''}
    for table, key in scope.PARENTS.items():
        allowed.setdefault(table, set()).add(key)
        allowed[table].update(scope.STATES.get(table, ()))
        allowed[table].update(scope.HEADERS.get(table, ()))
    allowed['finance_schema_migrations'] = {'version', ''}
    allowed['sqlite_master'] = {'type', 'name'}
    allowed['sqlite_sequence'] = {'name', 'seq'}

    def check(action, first, second, database, trigger):
        if trigger is not None: return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_SELECT: return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_TRANSACTION:
            return sqlite3.SQLITE_OK if first == 'ROLLBACK' else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_OK if second in ('count', 'max') else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_PRAGMA:
            ok = first == 'query_only' and second is None
            ok |= first == 'table_xinfo' and second in allowed
            return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_READ and database == 'main' and second in allowed.get(first, ()):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    return check


def selected_states(scope, inventory, table, keys):
    rows = {}
    columns = scope.STATES[table]
    for coded in inventory['stateHeaders'][table]:
        row = dict(zip(columns, map(decode, coded)))
        if row[scope.PARENTS[table]] in keys:
            rows[row[scope.PARENTS[table]]] = row
    need(set(rows) == set(keys), 'StateHeaderMissing')
    return rows


def indexed_rows(conn, scope, budget, table, columns, key, value, limit=1001):
    q = scope.quoted
    sql = ('SELECT ' + ','.join(map(q, columns)) + ' FROM main.' + q(table)
           + ' WHERE ' + q(key) + '=? LIMIT ?')
    plan = scope.query_plan(conn, sql, (value, limit))
    need(any('SEARCH' in item and ('INDEX' in item or 'INTEGER PRIMARY KEY' in item) for item in plan),
         'IndexedMetadataRequired')
    rows = list(conn.execute(sql, (value, limit)))
    budget.add([[scope.typed(item) for item in row] for row in rows], header=True)
    need(len(rows) < limit, 'MetadataRowLimit')
    return rows


def child_count(conn, scope, budget, table, key, value):
    q = scope.quoted
    sql = 'SELECT count(*) FROM main.' + q(table) + ' WHERE ' + q(key) + '=?'
    plan = scope.query_plan(conn, sql, (value,))
    need(any('SEARCH' in item and 'INDEX' in item for item in plan), 'IndexedChildCountRequired')
    count, = conn.execute(sql, (value,)).fetchone()
    need(type(count) is int and count >= 0, 'ChildCountInvalid')
    budget.add(count)
    return count


def runtime_row_metadata(scope, table, names, keys, row):
    value = dict(zip(names, row))
    result = {'primaryKey': [scope.typed(value[key]) for key in keys],
              'nativeRowSha256': hashlib.sha256(scope.encoded([scope.typed(item) for item in row])).hexdigest()}
    if table == 'market_observation_clock':
        result['watermarkTicks'] = scope.typed(value['watermark_ticks'])
    elif table == 'observation_mapping_receipts':
        result['manifestId'] = scope.typed(value['manifest_id'])
    else:
        column = 'receipt_json' if table == 'market_observation_receipts' else 'manifest_json'
        try:
            record = json.loads(value[column])
            need(type(record) is dict, 'RuntimeMetadataShape')
            paths = (('version',), ('provider',), ('dataset',), ('adapterVersion',), ('origin',),
                     ('instrument', 'id'), ('policy', 'id'), ('policy', 'version'), ('policyEvidence',))
            if column == 'manifest_json':
                paths = (('version',), ('instrumentId',))
            fields = {}
            for path in paths:
                leaf = record
                for key in path:
                    leaf = leaf.get(key) if type(leaf) is dict else None
                need(leaf is None or type(leaf) in (str, int), 'RuntimeMetadataShape')
                need(type(leaf) is not str or len(leaf) <= 256, 'RuntimeMetadataShape')
                fields['.'.join(path)] = scope.typed(leaf)
            if column == 'manifest_json':
                versions = record.get('versions', [])
                need(type(versions) is list and len(versions) <= 4, 'RuntimeMetadataShape')
                fields['mappingSources'] = []
                for version in versions:
                    mapping = version.get('mapping') if type(version) is dict else None
                    need(type(mapping) is dict, 'RuntimeMetadataShape')
                    source = [mapping.get(key) for key in ('provider', 'providerDataset')]
                    need(all(type(item) is str and len(item) <= 256 for item in source), 'RuntimeMetadataShape')
                    fields['mappingSources'].append([scope.typed(item) for item in source])
            result['sourcePolicyMetadata'] = fields
            result['metadataShape'] = 'PARSED_WHITELIST_ONLY'
        except (ValueError, TypeError, KeyError):
            result['metadataShape'] = 'UNKNOWN'
    return result


def runtime_baseline_from_proof(proof):
    need(proof['scope'] == 'OLD_QUALIFIED_ISOLATED_INPUTS_ONLY_NOT_PRODUCTION'
         and proof['databaseIdentitiesUnchanged'] is True, 'RuntimeBaselineProofInvalid')
    result = {}
    for table, columns in RUNTIME.items():
        item = proof['tables'][table]
        need(item['status'] == 'MATCH' and item['leftSha256'] == item['rightSha256']
             and re.fullmatch(r'[a-f0-9]{64}', item['leftSha256'])
             and item['columns'] == len(columns) and 0 <= item['rows'] <= MAX_RUNTIME_ROWS
             and len(item['admission']) == 2
             and all(row['rows'] == item['rows'] and 0 <= row['fieldBytes'] <= MAX_RUNTIME_BYTES
                     for row in item['admission']), 'RuntimeBaselineProofInvalid')
        result[table] = {'sha256': item['leftSha256'], 'rowCount': item['rows'],
                         'columns': list(columns), 'primaryKey': [columns[0]]}
    return result


def runtime_identity(conn, scope, budget, table, baseline):
    q = scope.quoted
    layout = list(conn.execute('PRAGMA main.table_xinfo(' + q(table) + ')'))
    names = [row[1] for row in layout]
    keys = [row[1] for row in sorted(layout, key=lambda row: row[5]) if row[5]]
    need(tuple(names) == RUNTIME[table] and keys and not any(row[6] for row in layout),
         'RuntimeLayoutInvalid')
    # Admission is checked WHILE streaming. Never materialize up to 100 unknown
    # 2MB JSON rows first; at most one native row and sanitized metadata remain.
    cursor = conn.execute('SELECT ' + ','.join(map(q, names)) + ' FROM main.' + q(table)
                          + ' ORDER BY ' + ','.join(q(key) + ' COLLATE BINARY' for key in keys)
                          + ' LIMIT ?', (MAX_RUNTIME_ROWS + 1,))
    header = {'format': 'finance-table-identity-v1', 'table': table, 'columns': names, 'primaryKey': keys}
    digest, size, count, metadata = hashlib.sha256(), 0, 0, []
    def append(value):
        nonlocal size
        body = scope.encoded(value)
        size += len(body)
        need(size <= MAX_RUNTIME_BYTES, 'RuntimeAdmissionBytesExceeded')
        digest.update(len(body).to_bytes(8, 'big')); digest.update(body)
        budget.add(None)
    append(header)
    for row in cursor:
        count += 1
        need(count <= MAX_RUNTIME_ROWS, 'RuntimeAdmissionRowsExceeded')
        need(all(row[names.index(key)] is not None for key in keys), 'RuntimeNullKey')
        append([scope.typed(item) for item in row])
        metadata.append(runtime_row_metadata(scope, table, names, keys, row))
    identity = {**header, 'rowCount': count, 'sha256': digest.hexdigest()}
    match = (identity['sha256'] == baseline['sha256'] and count == baseline['rowCount']
             and names == baseline['columns'] and keys == baseline['primaryKey'])
    return {'identity': identity, 'matchesQualifiedBaseline': match,
            'disposition': 'REUSE_BASELINE' if match else 'QUALIFICATION_DISPOSITION_REQUIRED',
            'currentRowMetadata': [] if match else metadata}


def operations_changes(captured, current, scope):
    # The source of comparison is the captured SOURCE163e row, not the older
    # qualified baseline. ADR0036 permits exactly these three heartbeat clocks.
    columns = list(scope.STATES['research_operations'])
    before = captured['result']['currentInventory']
    need(list(before['stateColumns']['research_operations']) == columns
         and len(before['stateHeaders']['research_operations']) == 1, 'CapturedOperationsInvalid')
    rows = current['stateHeaders']['research_operations']
    if len(rows) != 1 or list(current['stateColumns']['research_operations']) != columns:
        return ['singleton']
    original = before['stateHeaders']['research_operations'][0]
    need(len(original) == len(columns), 'CapturedOperationsInvalid')
    need(len(rows[0]) == len(columns), 'CurrentOperationsInvalid')
    return [column for index, column in enumerate(columns)
            if column not in OPERATIONS_CLOCKS and original[index] != rows[0][index]]


def qualify(conn, baseline, captured, runtime_baseline, scope):
    """Caller-pinned artifacts + caller-owned ONE active RO snapshot; no auto retry.

    The fresh inventory may have a newer research_operations clock. Every new
    parent key and science classification must still equal the observed scope.
    A new cohort or changed old scientific state is an explicit incomplete read.
    """
    need(captured['format'] == 'finance-eodhd-scope-source-v1'
         and captured['status'] == 'SCOPE_CAPTURED', 'CapturedScopeInvalid')
    previous = captured['result']['scope']
    budget = scope.Budget()  # fixed shared 15s; no fresh per-table deadline
    current = scope.inventory(conn, budget)
    fresh = scope.collect_scope(conn, baseline, current, budget)
    conn.set_authorizer(authorize(scope))
    need(conn.in_transaction and conn.execute('PRAGMA query_only').fetchone() == (1,), 'SnapshotRequired')
    runtime = {table: runtime_identity(conn, scope, budget, table, runtime_baseline[table]) for table in RUNTIME}
    compared = ('newParentKeys', 'newEodhdRevisionCandidates', 'eodhdOnlyScienceCandidates',
                'nonEodhdScienceExcluded', 'mixedScienceRejected', 'featureDependencyUnresolved')
    changed = [field for field in compared if fresh[field] != previous[field]]
    protected_operations = operations_changes(captured, current, scope)
    if protected_operations:
        changed.append('researchOperationsProtectedFields')
    if changed:
        result = {'format': 'finance-eodhd-native-qualification-v1', 'status': 'OBSERVED_SCOPE_CHANGED',
                  'changedScopeFields': changed, 'protectedOperationsFieldsChanged': protected_operations,
                  'currentInventory': current, 'freshScope': fresh,
                  'runtimeTables': runtime, 'runtimeDispositionComplete': all(value['matchesQualifiedBaseline'] for value in runtime.values()),
                  'sourceSnapshotCoherent': True, 'fullNativeRowsExported': False,
                  'researchDependencyClosureVerified': False, 'observationEntitlementRowCheck': 'PENDING',
                  'writerStopVerified': False, 'releaseAuthority': False}
        need(len(scope.encoded(result)) <= scope.MAX_BYTES, 'QualificationOutputTooLarge')
        budget.add(None)
        return result
    for table, keys in fresh['changedExistingStateKeys'].items():
        need(table == 'research_operations' or not keys, 'ExistingScientificStateChanged')
    need(all(not values for values in fresh['mixedScienceRejected'].values())
         and all(not values for values in fresh['featureDependencyUnresolved'].values()),
         'ScienceLineageIncomplete')
    expected_excluded = {table: ([HELD_GOOGLE] if HELD_GOOGLE in previous['newParentKeys'][table] else [])
                         for table in scope.HEADERS}
    need(fresh['nonEodhdScienceExcluded'] == expected_excluded, 'UnreviewedHeldScience')
    keys = {table: list(values) for table, values in fresh['newParentKeys'].items()}
    keys.update(fresh['eodhdOnlyScienceCandidates'])
    need(keys['revisions'] == fresh['newEodhdRevisionCandidates'], 'UnqualifiedRevision')
    need(not keys['risk_halt_state'] and not keys['risk_halt_audit']
         and not keys['research_operational_incidents'] and not keys['research_operations'],
         'UnreviewedOperationalDelta')
    conn.set_authorizer(authorize(scope))
    need(conn.in_transaction and conn.execute('PRAGMA query_only').fetchone() == (1,), 'SnapshotRequired')
    states = {table: selected_states(scope, current, table, keys[table])
              for table in scope.STATES}
    known = lambda table: set(baseline['keys'][table]) | set(keys[table])
    market = {key for key in known('revisions')
              if type(key) is str and re.fullmatch(r'eodhd-[a-f0-9]{16}', key)}
    symbols = dict(zip(scope.INSTRUMENTS, ('SPY.US', 'QQQ.US', 'IWM.US', 'AAPL.US', 'MSFT.US', 'JPM.US', 'XOM.US', 'JNJ.US')))
    acquisitions = states['acquisitions']
    need(all(row['outcome'] == 'success' and row['revision_id'] in keys['revisions']
             and re.fullmatch(r'sha256:[a-f0-9]{64}', row['checksum'] or '')
             and row['revision_id'] == 'eodhd-' + row['checksum'][7:23]
             for row in acquisitions.values()), 'AcquisitionQualificationFailed')
    need({row['revision_id'] for row in acquisitions.values()} == set(keys['revisions']),
         'AcquisitionRevisionClosure')
    rights_counts, payload_metadata = {}, {}
    for revision in keys['revisions']:
        rows = indexed_rows(conn, scope, budget, 'revisions', METADATA['revisions'], 'revision_id', revision)
        need(len(rows) == 1, 'RevisionMissing')
        _, checksum, expected_rows, payload_count = rows[0]
        matching = [row for row in acquisitions.values() if row['revision_id'] == revision]
        need(all(row['checksum'] == checksum for row in matching) and payload_count == 1
             and type(expected_rows) is int and expected_rows > 0, 'RevisionMetadataInvalid')
        total, groups = 0, []
        for instrument in scope.INSTRUMENTS:
            sql = ('SELECT policy,count(*) FROM main.observations WHERE provider=? AND product=?'
                   ' AND instrument_id=? AND revision_id=? GROUP BY policy')
            args = ('EODHD', 'Free', instrument, revision)
            need(any('SEARCH' in row and 'INDEX' in row for row in scope.query_plan(conn, sql, args)),
                 'ObservationIndexRequired')
            for policy, count in conn.execute(sql, args):
                need(policy == scope.POLICY and type(count) is int and count > 0, 'ObservationRightsInvalid')
                total += count; groups.append([instrument, count]); budget.add(None)
        need(total == expected_rows, 'ObservationCoverageIncomplete')
        need(len(groups) == 1 and all(row['provider_symbol'] == symbols[groups[0][0]] for row in matching),
             'AcquisitionInstrumentMismatch')
        for row in matching:
            acquisition = indexed_rows(conn, scope, budget, 'acquisitions', METADATA['acquisitions'], 'id', row['id'])
            need(len(acquisition) == 1 and acquisition[0][-1] == total, 'AcquisitionRowCountMismatch')
        rights_counts[revision] = {'count': total, 'instrumentCounts': groups}
        payload = indexed_rows(conn, scope, budget, 'payloads', METADATA['payloads'], 'checksum', checksum)
        need(len(payload) == 1 and payload[0][1] == '/finance-data/eodhd-payloads/' + checksum[7:] + '.json',
             'PayloadMetadataInvalid')
        payload_metadata[checksum] = list(payload[0])
    definitions = set()
    for table in scope.HEADERS:
        for key in keys[table]:
            column = scope.HEADERS[table][0]
            rows = indexed_rows(conn, scope, budget, table, (column,), scope.PARENTS[table], key)
            need(len(rows) == 1 and set(json.loads(rows[0][0])) <= market, 'QualifiedMarketClosure')
    for feature in keys['feature_revisions']:
        expected = indexed_rows(conn, scope, budget, 'feature_revisions',
                                ('value_count',), 'revision_id', feature)
        sql = ('SELECT instrument_id,source_revision_id,definition_id,definition_version,'
               'definition_fingerprint,count(*) FROM main.feature_values WHERE revision_id=?'
               ' GROUP BY instrument_id,source_revision_id,definition_id,definition_version,definition_fingerprint LIMIT 1001')
        need(any('SEARCH' in row and 'INDEX' in row for row in scope.query_plan(conn, sql, (feature,))),
             'FeatureMetadataIndexRequired')
        groups = list(conn.execute(sql, (feature,)))
        budget.add(groups, header=True)
        need(len(groups) <= 1000 and len(expected) == 1
             and sum(row[5] for row in groups) == expected[0][0], 'FeatureCoverageIncomplete')
        for instrument, revision, definition, version, fingerprint, count in groups:
            need(instrument in scope.INSTRUMENTS and revision in market and count > 0, 'FeatureSourceInvalid')
            definition_key = (definition, version, fingerprint)
            if definition_key not in definitions:
                sql = ('SELECT definition_id FROM main.feature_definitions'
                       ' WHERE definition_id=? AND version=? AND fingerprint=?')
                need(any('SEARCH' in row and 'INDEX' in row for row in scope.query_plan(conn, sql, definition_key)),
                     'DefinitionIndexRequired')
                need(conn.execute(sql, definition_key).fetchall() == [(definition,)], 'DefinitionMissing')
                definitions.add(definition_key)
    # Terminal research and exact native relations, not inferred feature FKs:
    # shadow feature IDs can be legitimate in-memory derived native revisions.
    for run, row in states['research_runs'].items():
        need(row['state'] == 'Completed' and row['completed_utc'] is not None
             and row['idempotency_key'] in keys['research_schedule_opportunities'], 'ResearchRunNotTerminal')
    for row in states['research_experiments'].values():
        need(row['state'] == 'Completed' and row['hypothesis_id'] in known('research_hypotheses')
             and row['robustness_evaluation_id'] in known('robustness_evaluations')
             and row['run_id'] in known('research_runs'), 'ExperimentClosureIncomplete')
    need({row['hypothesis_id'] for row in states['research_experiments'].values()} == set(keys['research_hypotheses']),
         'UnlinkedHypothesis')
    for row in states['research_schedule_opportunities'].values():
        need(row['state'] in ('Completed', 'Skipped') and row['completed_utc'] is not None,
             'OpportunityNotTerminal')
        run = row['research_run_id']
        need(run is None or run in known('research_runs'), 'OpportunityRunMissing')
        if run in states['research_runs']:
            need(states['research_runs'][run]['idempotency_key'] == row['opportunity_id'],
                 'OpportunityRunIdentityMismatch')
    for table in ('shadow_predictions', 'risk_evaluations'):
        for key in keys[table]:
            instrument = indexed_rows(conn, scope, budget, table, ('instrument_id',), scope.PARENTS[table], key)
            need(len(instrument) == 1 and instrument[0][0] in scope.INSTRUMENTS, 'ScientificInstrumentUnqualified')
    for row in states['shadow_predictions'].values():
        need(row['provider'] == 'EODHD' and row['source_revision_id'] in market
             and row['operating_mode'] == 'RESEARCH', 'ShadowQualificationFailed')
    for row in states['shadow_outcomes'].values():
        need(row['prediction_id'] in known('shadow_predictions') and row['source_revision_id'] in market,
             'OutcomeClosureIncomplete')
    for row in states['risk_evaluations'].values():
        need(row['source_revision_id'] in market and row['operating_mode'] == 'RESEARCH'
             and (row['shadow_prediction_id'] is None or row['shadow_prediction_id'] in known('shadow_predictions')),
             'RiskClosureIncomplete')
    counts, links = {}, {}
    child_parent = {'revision_price_capabilities': 'revisions', 'feature_values': 'feature_revisions',
                    'backtest_events': 'backtest_runs', 'backtest_fills': 'backtest_runs',
                    'backtest_equity': 'backtest_runs', 'robustness_run_references': 'robustness_evaluations',
                    'robustness_windows': 'robustness_evaluations', 'robustness_parameter_sensitivity': 'robustness_evaluations',
                    'robustness_cost_sensitivity': 'robustness_evaluations', 'research_run_experiments': 'research_runs'}
    for table, parent in child_parent.items():
        key = scope.CHILDREN[table]
        counts[table] = {value: child_count(conn, scope, budget, table, key, value) for value in keys[parent]}
    referenced_experiments = set()
    for run in keys['research_runs']:
        rows = indexed_rows(conn, scope, budget, 'research_run_experiments',
                            METADATA['research_run_experiments'], 'run_id', run)
        need(len(rows) == counts['research_run_experiments'][run]
             and len({row[2] for row in rows}) == len(rows), 'RunLinkCountMismatch')
        for _, experiment, ordinal in rows:
            need(experiment in keys['research_experiments'] and type(ordinal) is int
                 and states['research_experiments'][experiment]['run_id'] == run, 'RunExperimentClosure')
            referenced_experiments.add(experiment)
        links[run] = [list(row) for row in rows]
    need(referenced_experiments == set(keys['research_experiments']), 'UnlinkedExperiment')
    for evaluation in keys['robustness_evaluations']:
        rows = indexed_rows(conn, scope, budget, 'robustness_run_references',
                            METADATA['robustness_run_references'], 'evaluation_id', evaluation)
        need(len(rows) == counts['robustness_run_references'][evaluation]
             and all(row[1] in known('backtest_runs') for row in rows), 'RobustnessRunClosure')
    complete = all(value['matchesQualifiedBaseline'] for value in runtime.values())
    result = {'format': 'finance-eodhd-native-qualification-v1',
              'status': 'METADATA_QUALIFIED' if complete else 'RUNTIME_DISPOSITION_REQUIRED',
              'selectedParentKeys': keys, 'observationRights': rights_counts, 'payloadMetadata': payload_metadata,
              'childCounts': counts, 'researchRunLinks': links, 'requiredFeatureDefinitions': [list(row) for row in sorted(definitions)],
              'runtimeTables': runtime,
              'currentInventory': current, 'freshScope': fresh,
              'sourceSnapshotCoherent': True, 'fullNativeRowsExported': False,
              'researchDependencyClosureVerified': True, 'observationEntitlementRowCheck': 'PASS',
              'runtimeDispositionComplete': complete, 'writerStopVerified': False, 'releaseAuthority': False}
    need(len(scope.encoded(result)) <= scope.MAX_BYTES, 'QualificationOutputTooLarge')
    budget.add(None)
    return result
