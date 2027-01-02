#!/usr/bin/env python3
"""Read-only PK/state-header preparation for the observed qualified EODHD gap.

Reuses current-scope/export-delta's parent-key boundary and child PK selections.
Caller must provide a private mode=ro/query_only read transaction; live WAL must
be respected. No connection, Docker, provider, payload file or data writes here.
Inventory/scope is NOT a native row export, final reconciliation or release grant.
"""
import hashlib
import json
import re
import sqlite3
import time

PARENTS = {
    'revisions': 'revision_id', 'feature_revisions': 'revision_id', 'backtest_runs': 'run_id',
    'robustness_evaluations': 'evaluation_id', 'research_runs': 'run_id',
    'research_hypotheses': 'hypothesis_id', 'research_experiments': 'experiment_id',
    'shadow_predictions': 'prediction_id', 'shadow_outcomes': 'outcome_id',
    'risk_evaluations': 'evaluation_id', 'research_schedule_opportunities': 'opportunity_id',
    'research_operational_incidents': 'incident_id', 'acquisitions': 'id',
    'research_operations': 'singleton', 'risk_halt_state': 'scope', 'risk_halt_audit': 'audit_id',
}
STATES = {
    'acquisitions': ('id', 'provider_symbol', 'outcome', 'checksum', 'revision_id', 'requested_from', 'requested_to'),
    'research_operations': ('singleton', 'last_scheduler_evaluation_utc', 'last_success_utc', 'last_failure_utc', 'consecutive_operational_failures', 'last_failure_reason', 'updated_utc'),
    'risk_halt_state': ('scope', 'state', 'reason_code', 'policy_version', 'changed_utc'),
    'risk_halt_audit': ('audit_id', 'scope', 'previous_state', 'new_state', 'reason_code', 'policy_version', 'changed_utc'),
    'research_runs': ('run_id', 'state', 'idempotency_key', 'created_utc', 'completed_utc'),
    'research_experiments': ('experiment_id', 'hypothesis_id', 'robustness_evaluation_id', 'state', 'verdict', 'run_id', 'attempt_count'),
    'shadow_predictions': ('prediction_id', 'provider', 'source_revision_id', 'feature_revision_id', 'state', 'operating_mode'),
    'shadow_outcomes': ('outcome_id', 'prediction_id', 'source_revision_id', 'evaluated_utc'),
    'risk_evaluations': ('evaluation_id', 'shadow_prediction_id', 'source_revision_id', 'feature_revision_id', 'verdict', 'operating_mode'),
    'research_schedule_opportunities': ('opportunity_id', 'scheduler_version', 'state', 'research_run_id', 'completed_utc', 'next_eligibility_utc', 'reason'),
    'research_operational_incidents': ('incident_id', 'opportunity_id', 'occurred_utc', 'reason'),
}
HEADERS = {
    'feature_revisions': ('source_revisions_json',),
    'backtest_runs': ('market_revisions_json', 'feature_revision_id'),
    'robustness_evaluations': ('market_revisions_json', 'feature_revision_id'),
}
CHILDREN = {
    'observations': 'revision_id', 'revision_price_capabilities': 'revision_id',
    'feature_values': 'revision_id', 'backtest_events': 'run_id', 'backtest_fills': 'run_id',
    'backtest_equity': 'run_id', 'robustness_run_references': 'evaluation_id',
    'robustness_windows': 'evaluation_id', 'robustness_parameter_sensitivity': 'evaluation_id',
    'robustness_cost_sensitivity': 'evaluation_id', 'research_run_experiments': 'run_id',
}
DERIVED = ('finance_retention_counts', 'backtest_catalog_projection', 'backtest_catalog_pending')
EXCLUDED = ('macro_candidates', 'macro_revisions', 'macro_observations', 'finance_scientific_lease')
MAX_KEYS = 10000
MAX_NEW = 1000
MAX_BYTES = 2_000_000
TIME_LIMIT_SECONDS = 15
HEADER_READ_MAX_BYTES = 16_000_000
POLICY = 'eodhd-free-personal-v2026-08-11'
INSTRUMENTS = ('US:ARCX:SPY', 'US:XNAS:QQQ', 'US:ARCX:IWM', 'US:XNAS:AAPL',
               'US:XNAS:MSFT', 'US:XNYS:JPM', 'US:XNYS:XOM', 'US:XNYS:JNJ')


def need(value):
    if not value:
        raise ValueError('EodhdKeyScopeIncomplete')


def encoded(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=True).encode()


def typed(value):
    # Accepted finance-runtime-readonly native coding, without conversions.
    if value is None: return ['null']
    if type(value) is int: return ['integer', str(value)]
    if type(value) is float: return ['real', value.hex()]
    if type(value) is str: return ['text', value]
    if type(value) is bytes: return ['blob', value.hex()]
    raise ValueError('EodhdKeyScopeIncomplete')


def quoted(value):
    return '"' + value.replace('"', '""') + '"'


class Budget:
    def __init__(self):
        self.deadline = time.monotonic() + TIME_LIMIT_SECONDS
        self.bytes = 0
        self.header_bytes = 0

    def add(self, value, header=False):
        need(type(header) is bool)
        size = len(encoded(value))
        if header:
            self.header_bytes += size
        else:
            self.bytes += size
        need(time.monotonic() <= self.deadline and self.bytes <= MAX_BYTES
             and self.header_bytes <= HEADER_READ_MAX_BYTES)

    def progress(self):
        return int(time.monotonic() > self.deadline)


def authorize(action, first, second, database, trigger):
    if trigger is not None:
        return sqlite3.SQLITE_DENY
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_TRANSACTION):
        return sqlite3.SQLITE_OK if action == sqlite3.SQLITE_SELECT or first in ('BEGIN', 'ROLLBACK') else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_OK if second == 'max' else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_PRAGMA:
        allowed = first == 'query_only' and second is None
        allowed |= first in ('table_xinfo', 'index_list') and second in set(PARENTS) | set(CHILDREN)
        return sqlite3.SQLITE_OK if allowed else sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_READ and database == 'main':
        allowed = {PARENTS[first]} if first in PARENTS else set()
        allowed |= set(STATES.get(first, ())) | set(HEADERS.get(first, ()))
        if first in CHILDREN:
            allowed.add(CHILDREN[first])
        if first == 'observations':
            allowed |= {'provider', 'product', 'instrument_id'}
        if first in ('acquisitions', 'research_operational_incidents', 'research_operations'):
            allowed.add('')  # INTEGER PRIMARY KEY uses a rowid/table-access callback
        if first == 'finance_schema_migrations':
            allowed = {'version', ''}  # SQLite max(INTEGER PRIMARY KEY) table-access callback
        if first == 'sqlite_sequence':
            allowed = {'name', 'seq'}
        if first == 'sqlite_master':
            allowed = {'name', 'type'}
        return sqlite3.SQLITE_OK if second in allowed else sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


def begin_checks(connection, budget):
    need(connection.in_transaction and connection.execute('PRAGMA query_only').fetchone() == (1,))
    connection.enable_load_extension(False)
    connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_BYTES)
    connection.set_authorizer(authorize)
    connection.set_progress_handler(budget.progress, 1000)
    need(connection.execute('SELECT max(version) FROM main.finance_schema_migrations').fetchone() == (99,))


def query_plan(connection, sql, args=()):
    rows = connection.execute('EXPLAIN QUERY PLAN ' + sql, args).fetchall()
    return [row[3] for row in rows]


def inventory(connection, budget=None):
    budget = budget or Budget()
    begin_checks(connection, budget)
    keys, layouts, states = {}, {}, {}
    for table, key in PARENTS.items():
        layout = list(connection.execute('PRAGMA main.table_xinfo(' + quoted(table) + ')'))
        primary = [row[1] for row in sorted(layout, key=lambda row: row[5]) if row[5]]
        need(primary == [key] and len(layout) <= 64 and not any(row[6] for row in layout))
        sql = 'SELECT ' + quoted(key) + ' FROM main.' + quoted(table) + ' ORDER BY ' + quoted(key) + ' COLLATE BINARY LIMIT ?'
        plan = query_plan(connection, sql, (MAX_KEYS + 1,))
        integer_key = next(row[2] == 'INTEGER' for row in layout if row[1] == key)
        need(integer_key or any('COVERING INDEX' in detail for detail in plan))
        values = []
        for row in connection.execute(sql, (MAX_KEYS + 1,)):
            budget.add(row)
            values.append(row[0])
        need(len(values) <= MAX_KEYS and all(type(value) in (int, str) for value in values)
             and len(values) == len(set(values)))
        keys[table] = values
        layouts[table] = [list(row) for row in layout]
        if table in STATES:
            columns = ','.join(map(quoted, STATES[table]))
            rows = connection.execute('SELECT ' + columns + ' FROM main.' + quoted(table)
                                      + ' ORDER BY ' + quoted(key) + ' COLLATE BINARY LIMIT ?', (MAX_KEYS + 1,))
            states[table] = []
            for row in rows:
                value = [typed(item) for item in row]
                budget.add(value)
                states[table].append(value)
            need(len(states[table]) == len(values))
        budget.add(layouts[table])
    exists = connection.execute("SELECT 1 FROM main.sqlite_master WHERE type='table' AND name='sqlite_sequence'").fetchone()
    sequence = list(connection.execute('SELECT name,seq FROM main.sqlite_sequence ORDER BY name COLLATE BINARY LIMIT 129')) if exists else []
    need(len(sequence) <= 128 and all(type(name) is str and type(value) is int and value >= 0 for name, value in sequence))
    budget.add(sequence)
    return {'format': 'finance-eodhd-key-inventory-v1', 'schemaVersion': 99, 'keys': keys, 'layouts': layouts,
            'stateHeaders': states, 'stateColumns': STATES, 'actualSequences': [list(row) for row in sequence],
            'bodyTablesRead': False, 'writerStopVerified': False, 'releaseAuthority': False}


def collect_scope(connection, baseline, current, budget=None):
    budget = budget or Budget()
    begin_checks(connection, budget)
    need(baseline['format'] == current['format'] == 'finance-eodhd-key-inventory-v1'
         and baseline['schemaVersion'] == current['schemaVersion'] == 99
         and set(baseline['keys']) == set(current['keys']) == set(PARENTS))
    new, changed = {}, {}
    for table in PARENTS:
        need(baseline['layouts'][table] == current['layouts'][table])
        old, now = set(baseline['keys'][table]), set(current['keys'][table])
        need(old <= now)
        new[table] = sorted(now - old)
        need(len(new[table]) <= MAX_NEW)
        if table in STATES:
            left = {encoded(row[0]): row for row in baseline['stateHeaders'][table]}
            right = {encoded(row[0]): row for row in current['stateHeaders'][table]}
            changed[table] = [key for key in baseline['keys'][table] if left[encoded(typed(key))] != right[encoded(typed(key))]]
    market = {key for key in current['keys']['revisions'] if type(key) is str and re.fullmatch(r'eodhd-[a-f0-9]{16}', key)}
    candidates, excluded, mixed, unresolved = {}, {}, {}, {}
    features = set(baseline['keys']['feature_revisions'])
    for table, columns in HEADERS.items():
        candidates[table], excluded[table], mixed[table], unresolved[table] = [], [], [], []
        for key in new[table]:
            sql = ('SELECT ' + ','.join(map(quoted, columns)) + ' FROM main.' + quoted(table)
                   + ' WHERE ' + quoted(PARENTS[table]) + '=?')
            need(any('SEARCH' in detail and 'INDEX' in detail for detail in query_plan(connection, sql, (key,))))
            rows = connection.execute(sql, (key,)).fetchall()
            need(len(rows) == 1)
            budget.add(rows, header=True)
            lineage = json.loads(rows[0][0])
            need(type(lineage) is list and lineage and all(type(value) is str for value in lineage))
            references = set(lineage)
            if not references & market:
                excluded[table].append(key)
            elif not references <= market:
                mixed[table].append(key)
            elif len(rows[0]) > 1 and rows[0][1] not in features:
                unresolved[table].append(key)
            else:
                candidates[table].append(key)
                if table == 'feature_revisions':
                    features.add(key)
    child_plans = {}
    for table, key in CHILDREN.items():
        predicate, args = quoted(key) + '=?', ('scope-only-no-row-read',)
        if table == 'observations':
            predicate += ' AND provider=? AND product=? AND instrument_id=?'
            args += ('EODHD', 'Free', 'US:ARCX:SPY')
        sql = 'SELECT ' + quoted(key) + ' FROM main.' + quoted(table) + ' WHERE ' + predicate + ' LIMIT 1'
        plan = query_plan(connection, sql, args)
        need(any('SEARCH' in detail and 'INDEX' in detail for detail in plan))
        child_plans[table] = plan
    result = {'format': 'finance-eodhd-delta-key-scope-v1', 'newParentKeys': new,
              'newEodhdRevisionCandidates': [key for key in new['revisions'] if key in market],
              'eodhdOnlyScienceCandidates': candidates, 'nonEodhdScienceExcluded': excluded,
              'mixedScienceRejected': mixed, 'featureDependencyUnresolved': unresolved,
              'changedExistingStateKeys': changed, 'childAccessPlans': child_plans,
              'actualSequencesBefore': baseline['actualSequences'], 'actualSequencesCurrent': current['actualSequences'],
              'derivedCaches': DERIVED, 'excludedTables': EXCLUDED, 'childDataRowsRead': False,
              'intendedObservationSelector': {'provider': 'EODHD', 'product': 'Free', 'policy': POLICY, 'instruments': INSTRUMENTS},
              'observationEntitlementRowCheck': 'PENDING', 'fullNativeRowsExported': False,
              'researchDependencyClosureVerified': False, 'writerStopVerified': False, 'releaseAuthority': False}
    budget.add(result)
    return result


def capture_scope(connection, baseline):
    # Both live inventories/headers share the same caller-owned read snapshot.
    budget = Budget()
    current = inventory(connection, budget)
    scope = collect_scope(connection, baseline, current, budget)
    result = {'currentInventory': current, 'scope': scope}
    need(len(encoded(result)) <= MAX_BYTES)
    budget.add(None)
    return result
