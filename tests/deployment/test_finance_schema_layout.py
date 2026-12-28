"""Schema-only #145 preparation; rejects financial-row reads and all writes in the fixture."""
from contextlib import closing, redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "finance_readonly", ROOT / "scripts/diagnostics/finance-runtime-readonly.py")
diagnostic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostic)


class SchemaLayoutTests(unittest.TestCase):
    def test_metadata_only_with_declared_composite_keys_foreign_keys_and_no_secret_values(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.executescript("""
                CREATE TABLE parent(id TEXT PRIMARY KEY, payload TEXT DEFAULT 'private-default');
                CREATE TABLE child(second TEXT, first TEXT, secret TEXT, PRIMARY KEY(first, second),
                    FOREIGN KEY(first) REFERENCES parent(id));
                INSERT INTO parent VALUES('hidden-id','must-not-read-this-value');
                INSERT INTO child VALUES('hidden-second','hidden-id','must-not-read-child');
                PRAGMA query_only=ON;
            """)
            rejected = []
            def authorize(action, arg1, arg2, database, trigger):
                if action == sqlite3.SQLITE_READ and arg1 not in ("sqlite_master", "sqlite_schema"):
                    rejected.append((arg1, arg2))
                    return sqlite3.SQLITE_DENY
                if action in (sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE):
                    rejected.append(("write", arg1))
                    return sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK
            connection.set_authorizer(authorize)
            result = diagnostic.schema_layout(connection)
            self.assertFalse(rejected)
            self.assertEqual([x["table"] for x in result["tables"]], ["child", "parent"])
            child = result["tables"][0]
            self.assertEqual(child["primaryKey"], ["first", "second"])
            self.assertEqual(child["foreignKeys"][0]["table"], "parent")
            self.assertEqual(child["foreignKeys"][0]["from"], "first")
            body = json.dumps(result)
            for hidden in ("hidden-id", "hidden-second", "must-not-read", "private-default"):
                self.assertNotIn(hidden, body)
            for key in ("dataRowsRead", "comparisonExecuted", "inputContentHashReverified",
                        "writerStopVerified", "sourceRightsReverified", "logicalReferenceCoverageVerified"):
                self.assertIs(result[key], False)

    def test_missing_keys_internal_tables_and_generated_columns_are_explicitly_unresolved(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.executescript("""
                CREATE TABLE unkeyed(value TEXT);
                CREATE TABLE counter(id INTEGER PRIMARY KEY AUTOINCREMENT);
                CREATE TABLE derived(id TEXT PRIMARY KEY, value TEXT,
                    output TEXT GENERATED ALWAYS AS (value || 'suffix') VIRTUAL);
            """)
            tables = {x["table"]: x for x in diagnostic.schema_layout(connection)["tables"]}
            self.assertEqual(tables["unkeyed"]["comparisonPreparation"], "PRIMARY_KEY_UNRESOLVED")
            self.assertEqual(tables["sqlite_sequence"]["comparisonPreparation"],
                             "INTERNAL_TABLE_DISPOSITION_REQUIRED")
            self.assertEqual(tables["derived"]["comparisonPreparation"],
                             "GENERATED_COLUMN_DISPOSITION_REQUIRED")

    def test_quoted_identifiers_and_deterministic_layout_hash(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.execute('CREATE TABLE "odd""table" ("odd""key" TEXT PRIMARY KEY, value TEXT)')
            first = diagnostic.schema_layout(connection)
            self.assertEqual(first["tables"][0]["primaryKey"], ['odd"key'])
            self.assertEqual(first["layoutSha256"], diagnostic.schema_layout(connection)["layoutSha256"])
            connection.execute('ALTER TABLE "odd""table" ADD COLUMN another INTEGER')
            self.assertNotEqual(first["layoutSha256"], diagnostic.schema_layout(connection)["layoutSha256"])

    def test_closed_file_layout_preserves_bytes_and_rejects_sidecars_before_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.db"
            with closing(sqlite3.connect(path)) as connection:
                connection.execute("CREATE TABLE evidence(id TEXT PRIMARY KEY, body TEXT)")
                connection.execute("INSERT INTO evidence VALUES('id','private-row')")
                connection.commit()
            before = path.read_bytes()
            output = io.StringIO()
            with patch("builtins.input", return_value="YES"), \
                 patch.object(diagnostic.getpass, "getpass", return_value=str(path)), redirect_stdout(output):
                diagnostic.layout()
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse(json.loads(output.getvalue())["dataRowsRead"])
            for suffix in ("-wal", "-shm", "-journal"):
                sidecar = Path(str(path) + suffix); sidecar.write_bytes(b"synthetic")
                try:
                    with patch("builtins.input", return_value="YES"), \
                         patch.object(diagnostic.getpass, "getpass", return_value=str(path)), \
                         patch.object(diagnostic.sqlite3, "connect") as connect:
                        with self.assertRaises(ValueError): diagnostic.layout()
                        connect.assert_not_called()
                finally:
                    sidecar.unlink()

    def test_unattended_cli_refuses_hidden_path_input_without_opening_a_source(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/diagnostics/finance-runtime-readonly.py"), "layout"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "STOP")


if __name__ == "__main__":
    unittest.main()
