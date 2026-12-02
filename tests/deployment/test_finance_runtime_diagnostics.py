"""Synthetic operator-output and read-only checks; never opens production paths."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('diagnostic', Path(__file__).resolve().parents[2] /
                                            'scripts/diagnostics/finance-runtime-readonly.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class DiagnosticsTests(unittest.TestCase):
    def test_backup_aggregate_output_and_no_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'fixture.db'
            with contextlib.closing(sqlite3.connect(db)) as c:
                for table in d.TABLES:
                    columns = ('instrument_id TEXT,symbol TEXT,session_date TEXT,close TEXT,acquired_utc TEXT,revision_id TEXT'
                               if table == 'observations' else 'result_json TEXT,run_id TEXT,checksum TEXT,strategy_id TEXT,cost_model TEXT'
                               if table == 'backtest_runs' else 'id INTEGER')
                    c.execute('CREATE TABLE ' + table + '(' + columns + ')')
                c.execute("INSERT INTO backtest_runs VALUES ('SECRET_PAYLOAD','SECRET_ID','SECRET_CHECKSUM','SECRET_STRATEGY','SECRET_COST')")
                c.commit()
            before = (hashlib.sha256(db.read_bytes()).digest(), db.stat().st_mtime_ns)
            out = io.StringIO()
            with patch('builtins.input', return_value='YES'), patch.object(d.getpass, 'getpass', return_value=str(db)), contextlib.redirect_stdout(out):
                d.snapshot()
            self.assertNotIn('SECRET', out.getvalue())
            self.assertNotIn(str(db), out.getvalue())
            self.assertEqual(before, (hashlib.sha256(db.read_bytes()).digest(), db.stat().st_mtime_ns))
            self.assertEqual(list(Path(tmp).iterdir()), [db])
            rows = [json.loads(line) for line in out.getvalue().splitlines()]
            self.assertEqual(next(r['aggregate'] for r in rows if r.get('query') == 'count-backtest_runs'), [[1]])
            for suffix in ('-wal', '-shm', '-journal'):
                sidecar = Path(str(db) + suffix); sidecar.touch()
                with patch('builtins.input', return_value='YES'), patch.object(d.getpass, 'getpass', return_value=str(db)), self.assertRaises(ValueError):
                    d.snapshot()
                sidecar.unlink()

    def test_http_one_request_no_body_or_token_output_and_no_redirects(self):
        class Response(io.BytesIO):
            status = 200
        class Opener:
            def open(self, request, timeout):
                self.request = request; self.timeout = timeout
                return Response(b'SECRET_BODY')
        opener = Opener(); handlers = []
        def build(*values):
            handlers.extend(values)
            return opener
        out = io.StringIO()
        with patch('builtins.input', side_effect=['native', 'backtests']), patch.object(d.getpass, 'getpass', return_value='SECRET_TOKEN'), \
             patch.object(d.urllib.request, 'build_opener', side_effect=build), contextlib.redirect_stdout(out):
            d.http()
        self.assertNotIn('SECRET', out.getvalue())
        self.assertEqual(json.loads(out.getvalue())['bytes'], 11)
        self.assertEqual(opener.timeout, 25)
        self.assertEqual(opener.request.get_method(), 'GET')
        self.assertEqual(handlers[0].proxies, {})
        with self.assertRaises(ValueError):
            handlers[1].redirect_request(None, None, None, None, None, None)

    def test_http_failure_does_not_print_exception(self):
        out = io.StringIO()
        with patch('builtins.input', side_effect=['proxy', 'observation']), patch.object(d.getpass, 'getpass', return_value='SECRET'), \
             patch.object(d.urllib.request.OpenerDirector, 'open', side_effect=TimeoutError('SECRET')), contextlib.redirect_stdout(out):
            d.http()
        self.assertNotIn('SECRET', out.getvalue())
        self.assertEqual(json.loads(out.getvalue())['status'], 'TIMEOUT_OR_TRANSPORT_FAILURE')

    def test_proc_is_finite_aggregate_only_without_trace_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task = root / '123/task/456'; task.mkdir(parents=True)
            (task / 'status').write_text('State:\tS (sleeping)\nvoluntary_ctxt_switches:\t4\nnonvoluntary_ctxt_switches:\t2\n')
            (task / 'schedstat').write_text('1000 2000 3')
            (task / 'wchan').write_text('private_futex_wait')
            (root / 'locks').write_text('1: POSIX ADVISORY READ 123 08:00:999 0 1\n2: -> POSIX ADVISORY WRITE 123 08:00:999 0 1\n')
            calls = []
            def metadata(args, **kwargs):
                calls.append(args)
                return SimpleNamespace(stdout=b'abc123\n' if 'ps' in args else b'123\n')
            out = io.StringIO()
            with patch.object(d.subprocess, 'run', side_effect=metadata), patch.object(d, 'Path', side_effect=lambda value: root / Path(value).relative_to('/proc')), \
                 patch.object(d.time, 'sleep') as sleep, contextlib.redirect_stdout(out):
                d.proc()
            rows = [json.loads(line) for line in out.getvalue().splitlines()]
            self.assertEqual(len(rows), 26)
            self.assertEqual(sleep.call_count, 25)
            self.assertEqual(rows[0]['waitCategories'], {'futex': 1})
            self.assertEqual(rows[0]['processFileLocks'], 1)
            self.assertEqual(rows[0]['processBlockedFileLocks'], 1)
            self.assertNotIn('private', out.getvalue())
            self.assertNotIn('08:00', out.getvalue())
            self.assertEqual(len(calls), 2)
            self.assertTrue(all(c[:3] == ('docker', '--host', 'unix:///var/run/docker.sock') for c in calls))


if __name__ == '__main__':
    unittest.main()
