"""Offline #145 schema/identity preparation with synthetic rows and read-only guards."""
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

    def test_counter_identity_preserves_deleted_high_watermark_without_reading_user_rows(self):
        with closing(sqlite3.connect(":memory:")) as source, closing(sqlite3.connect(":memory:")) as target:
            source.executescript("CREATE TABLE retained(id INTEGER PRIMARY KEY AUTOINCREMENT, secret TEXT); "
                                 "INSERT INTO retained(secret) VALUES('private'),('private'); "
                                 "DELETE FROM retained WHERE id=2;")
            self.assertEqual(source.execute("SELECT MAX(id) FROM retained").fetchone()[0], 1)
            source.backup(target)
            def authorize(action, arg1, *rest):
                return sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_READ and arg1 == "retained" else sqlite3.SQLITE_OK
            source.set_authorizer(authorize)
            original = diagnostic.sequence_identity(source)
            self.assertEqual(original, diagnostic.sequence_identity(target))
            expected = hashlib.sha256(json.dumps([["retained", 2]], separators=(",", ":")).encode()).hexdigest()
            self.assertEqual(original["sha256"], expected)
            target.execute("UPDATE sqlite_sequence SET seq=1")
            self.assertNotEqual(original["sha256"], diagnostic.sequence_identity(target)["sha256"])
            self.assertIs(original["comparisonExecuted"], False)
            self.assertIs(original["writerStopVerified"], False)

    def test_ignored_unique_insert_can_advance_counter_without_changing_incident_rows(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.executescript("CREATE TABLE incidents(id INTEGER PRIMARY KEY AUTOINCREMENT, "
                                     "opportunity TEXT NOT NULL UNIQUE, reason TEXT NOT NULL); "
                                     "INSERT OR IGNORE INTO incidents(opportunity,reason) VALUES('same','fixed');")
            before = list(connection.execute("SELECT id,opportunity,reason FROM incidents"))
            original = diagnostic.sequence_identity(connection)
            for _ in range(3):
                connection.execute("INSERT OR IGNORE INTO incidents(opportunity,reason) VALUES('same','fixed')")
            self.assertEqual(before, list(connection.execute("SELECT id,opportunity,reason FROM incidents")))
            self.assertEqual(connection.execute("SELECT seq FROM sqlite_sequence WHERE name='incidents'").fetchone()[0], 4)
            self.assertNotEqual(original["sha256"], diagnostic.sequence_identity(connection)["sha256"])

    def test_missing_duplicate_untyped_or_dangling_sequence_state_is_rejected(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            with self.assertRaises(ValueError): diagnostic.sequence_identity(connection)
            connection.executescript("CREATE TABLE retained(id INTEGER PRIMARY KEY AUTOINCREMENT); "
                                     "INSERT INTO retained DEFAULT VALUES;")
            connection.execute("INSERT INTO sqlite_sequence VALUES('retained', 1)")
            with self.assertRaises(ValueError): diagnostic.sequence_identity(connection)
            connection.execute("DELETE FROM sqlite_sequence")
            for name, value in (("retained", "unknown"), ("retained", -1), ("missing_table", 1)):
                connection.execute("DELETE FROM sqlite_sequence")
                connection.execute("INSERT INTO sqlite_sequence VALUES(?,?)", (name, value))
                with self.assertRaises(ValueError): diagnostic.sequence_identity(connection)

    def test_full_field_identity_detects_same_count_field_or_storage_type_changes(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.executescript("CREATE TABLE retained(id TEXT PRIMARY KEY, field); "
                                     "INSERT INTO retained VALUES('key',1);")
            def identity():
                connection.execute("PRAGMA query_only=ON"); connection.execute("BEGIN")
                try: return diagnostic.table_identity(connection, "retained")
                finally:
                    connection.rollback(); connection.execute("PRAGMA query_only=OFF")
            original = identity()
            self.assertTrue(original["dataRowsRead"])
            self.assertFalse(original["comparisonExecuted"])
            self.assertFalse(original["writerStopVerified"])
            for value in (1.0, "1", b"1", None, "private changed field"):
                connection.execute("UPDATE retained SET field=?", (value,)); connection.commit()
                changed = identity()
                self.assertEqual(original["rowCount"], changed["rowCount"])
                self.assertNotEqual(original["sha256"], changed["sha256"])
                self.assertNotIn("private changed field", json.dumps(changed))

    def test_full_field_identity_preserves_composite_quoted_keys_and_insertion_order_independence(self):
        with closing(sqlite3.connect(":memory:")) as first, closing(sqlite3.connect(":memory:")) as second:
            rows = [("B", "2", "nul\x00unicodeå"), ("a", "1", b"\x00\xff")]
            for connection, ordered in ((first, rows), (second, list(reversed(rows)))):
                connection.execute('CREATE TABLE "odd""table" ("key""a" TEXT, b TEXT, data, PRIMARY KEY(b,"key""a"))')
                connection.executemany('INSERT INTO "odd""table" VALUES(?,?,?)', ordered)
                connection.commit(); connection.execute("PRAGMA query_only=ON"); connection.execute("BEGIN")
            expected = diagnostic.table_identity(first, 'odd"table')
            self.assertEqual(expected, diagnostic.table_identity(second, 'odd"table'))
            self.assertEqual(expected["primaryKey"], ["b", 'key"a'])
            self.assertNotIn("unicode", json.dumps(expected))

    def test_full_field_identity_requires_snapshot_query_only_table_key_and_nonnull_keys(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.executescript("CREATE TABLE keyed(id TEXT PRIMARY KEY, body); "
                                     "CREATE TABLE unkeyed(body); "
                                     "CREATE TABLE generated(id TEXT PRIMARY KEY, body, extra GENERATED ALWAYS AS (body) VIRTUAL); "
                                     "INSERT INTO keyed VALUES(NULL,'private');")
            with self.assertRaises(ValueError): diagnostic.table_identity(connection, "keyed")
            connection.execute("BEGIN")
            with self.assertRaises(ValueError): diagnostic.table_identity(connection, "keyed")
            connection.execute("PRAGMA query_only=ON")
            for table in ("keyed", "unkeyed", "generated", "missing", "sqlite_sequence"):
                with self.subTest(table=table), self.assertRaises(ValueError): diagnostic.table_identity(connection, table)

    def test_full_field_identity_reads_all_fields_without_writes_or_private_output(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.executescript("CREATE TABLE retained(id INTEGER PRIMARY KEY, first TEXT, second BLOB); "
                                     "INSERT INTO retained VALUES(1,'private-field',X'00FF'); "
                                     "PRAGMA query_only=ON; BEGIN;")
            reads = set()
            def authorize(action, arg1, arg2, *rest):
                if action in (sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE): return sqlite3.SQLITE_DENY
                if action == sqlite3.SQLITE_READ and arg1 == "retained": reads.add(arg2)
                return sqlite3.SQLITE_OK
            connection.set_authorizer(authorize)
            value = diagnostic.table_identity(connection, "retained")
            self.assertEqual(reads, {"id", "first", "second"})
            self.assertNotIn("private-field", json.dumps(value))
            self.assertEqual(value["rowCount"], 1)

    def test_temporary_table_cannot_shadow_qualified_main_schema_or_row_identity(self):
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.executescript("CREATE TABLE retained(id TEXT PRIMARY KEY, body TEXT); "
                                     "INSERT INTO main.retained VALUES('same','main'); "
                                     "PRAGMA query_only=ON; BEGIN;")
            schema = diagnostic.schema_layout(connection)
            original = diagnostic.table_identity(connection, "retained")
            connection.rollback(); connection.execute("PRAGMA query_only=OFF")
            connection.executescript("CREATE TEMP TABLE retained(id TEXT PRIMARY KEY, body TEXT, extra TEXT); "
                                     "INSERT INTO temp.retained VALUES('same','temp','different-schema'); "
                                     "PRAGMA query_only=ON; BEGIN;")
            self.assertEqual(schema, diagnostic.schema_layout(connection))
            self.assertEqual(original, diagnostic.table_identity(connection, "retained"))

    def test_unattended_cli_refuses_hidden_path_input_without_opening_a_source(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/diagnostics/finance-runtime-readonly.py"), "layout"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "STOP")


if __name__ == "__main__":
    unittest.main()
