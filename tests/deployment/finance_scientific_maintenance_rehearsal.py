"""Disposable process/SQLite rehearsal only; no production path or execute mode.

Run explicitly with Python 3 on an authorized Docker host. Requires the already
cached python:3.12-alpine image. No image pulls, real data or privileged container.
"""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
import uuid


def command(*args, check=True, **kwargs):
    return subprocess.run(args, check=check, capture_output=True, text=True,
                          timeout=20, **kwargs)


def consumers(directory):
    ids = command("docker", "ps", "-q").stdout.split()
    if not ids:
        return []
    return [c["Id"] for c in json.loads(command("docker", "inspect", *ids).stdout)
            if any(m.get("Source") == str(directory) for m in c.get("Mounts", []))]


def history(connection):
    return connection.execute(
        "SELECT run_id,state,result_json FROM research_runs ORDER BY run_id").fetchall()


def remove_exact(database, owner, process_stop_verified):
    # Rehearsal SQL, not an operator command. A SQLite transaction alone cannot
    # establish process ownership or prevent later scientific starts.
    if not process_stop_verified:
        raise RuntimeError("WriterStopUnverified")
    with sqlite3.connect(database, timeout=0) as c:
        c.execute("BEGIN IMMEDIATE")
        before = history(c)
        if c.execute("SELECT COUNT(*) FROM research_runs WHERE state IN "
                     "('Pending','Running')").fetchone()[0]:
            raise RuntimeError("ResearchStillActive")
        if c.execute("SELECT COUNT(*) FROM recurring_research_program").fetchone()[0]:
            raise RuntimeError("RecurringAuthorityPresent")
        if c.execute("SELECT COUNT(*) FROM finance_scientific_lease WHERE owner=?",
                     (owner,)).fetchone()[0] != 1:
            raise RuntimeError("ExactOwnerMismatch")
        changed = c.execute("DELETE FROM finance_scientific_lease WHERE owner=?",
                            (owner,)).rowcount
        assert changed == 1 and history(c) == before
    return changed


def must_reject(action, reason):
    try:
        action()
    except RuntimeError as error:
        assert str(error) == reason
    else:
        raise AssertionError(reason + " was not rejected")


def main():
    source = (Path(__file__).resolve().parents[2] /
              "src/BigBrain.Api/Finance/FinanceScientificLease.cs").read_text()
    assert "INSERT INTO finance_scientific_lease(owner) VALUES($id)" in source
    assert "DELETE FROM finance_scientific_lease WHERE owner=$id" in source
    assert "SELECT COUNT(*) FROM recurring_research_program" in source
    image = json.loads(command("docker", "image", "inspect",
                              "python:3.12-alpine").stdout)[0]["Id"]
    names = []
    host_writer = None
    with tempfile.TemporaryDirectory(prefix="bb-science-rehearsal-") as root:
        directory = Path(root).resolve()
        database = directory / "fixture.db"
        with sqlite3.connect(database) as c:
            c.executescript("""
              CREATE TABLE finance_scientific_lease(owner TEXT PRIMARY KEY);
              CREATE TABLE recurring_research_program(singleton INTEGER PRIMARY KEY);
              CREATE TABLE research_runs(run_id TEXT PRIMARY KEY,state TEXT,result_json TEXT);
              INSERT INTO research_runs VALUES('retained-negative','Failed','{"retained":true}');
              INSERT INTO research_runs VALUES('retained-positive','Completed','{"retained":true}');
            """)
            original_history = history(c)
        worker = """
import sqlite3, sys, time
from pathlib import Path
owner=sys.argv[1]
c=sqlite3.connect('/fixture/fixture.db')
c.execute('BEGIN IMMEDIATE')
assert c.execute('SELECT COUNT(*) FROM recurring_research_program').fetchone()[0] == 0
c.execute('INSERT INTO finance_scientific_lease(owner) VALUES(?)',(owner,))
c.commit()
Path('/fixture/'+owner+'.ready').touch()
while True: time.sleep(1)
"""
        try:
            for owner in ("api-owner", "separate-owner"):
                name = "bb-science-rehearsal-" + uuid.uuid4().hex[:12]
                names.append(name)
                command("docker", "run", "--pull=never", "-d", "--name", name,
                        "--user", f"{os.getuid()}:{os.getgid()}",
                        "--network", "none", "--read-only", "--cap-drop", "ALL",
                        "--security-opt", "no-new-privileges:true",
                        "--memory", "64m", "--cpus", "0.5", "--pids-limit", "16",
                        "--restart", "no", "--mount",
                        f"type=bind,source={directory},target=/fixture",
                        image, "python", "-c", worker, owner)
                deadline = time.monotonic() + 8
                while not (directory / (owner + ".ready")).exists():
                    if time.monotonic() >= deadline:
                        raise AssertionError("Synthetic writer startup deadline")
                    time.sleep(0.05)
            with sqlite3.connect(database) as c:
                assert c.execute("SELECT COUNT(*) FROM research_runs WHERE state IN "
                                 "('Pending','Running')").fetchone()[0] == 0
                assert c.execute("SELECT COUNT(*) FROM finance_scientific_lease").fetchone()[0] == 2
            assert len(consumers(directory)) == 2
            must_reject(lambda: remove_exact(database, "api-owner", False),
                        "WriterStopUnverified")
            command("docker", "stop", "-t", "1", names[0])
            assert len(consumers(directory)) == 1
            must_reject(lambda: remove_exact(database, "api-owner", not consumers(directory)),
                        "WriterStopUnverified")
            assert command("docker", "exec", names[0], "python", "-c",
                           "raise SystemExit(0)", check=False).returncode != 0
            command("docker", "stop", "-t", "1", names[1])
            assert not consumers(directory)
            # A host process is independent of the container mount inventory.
            host_writer = subprocess.Popen(
                ["python3", "-c",
                 "import sys,time; f=open(sys.argv[1],'rb'); print('ready',flush=True); time.sleep(30)",
                 str(database)], stdout=subprocess.PIPE, text=True)
            assert host_writer.stdout.readline().strip() == "ready"
            descriptors = Path(f"/proc/{host_writer.pid}/fd")
            assert any(os.path.realpath(f) == str(database) for f in descriptors.iterdir())
            must_reject(lambda: remove_exact(database, "api-owner", False),
                        "WriterStopUnverified")
            host_writer.terminate()
            host_writer.wait(timeout=5)
            assert not Path(f"/proc/{host_writer.pid}").exists()
            # Permission failure remains UNKNOWN, never evidence of no writers.
            must_reject(lambda: remove_exact(database, "api-owner", False),
                        "WriterStopUnverified")
            before = database.read_bytes()
            must_reject(lambda: remove_exact(database, "wrong-owner", True),
                        "ExactOwnerMismatch")
            assert database.read_bytes() == before
            with sqlite3.connect(database) as c:
                c.execute("BEGIN IMMEDIATE")
                contender = command("python3", "-c",
                    "import sqlite3,sys; c=sqlite3.connect(sys.argv[1],timeout=0); "
                    "c.execute(\"INSERT INTO finance_scientific_lease VALUES('late-owner')\")",
                    str(database), check=False)
                assert contender.returncode != 0 and "database is locked" in contender.stderr
                c.rollback()
            assert remove_exact(database, "api-owner", True) == 1
            with sqlite3.connect(database) as c:
                assert history(c) == original_history
                assert c.execute("SELECT owner FROM finance_scientific_lease").fetchall() == [
                    ("separate-owner",)]
                assert c.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            must_reject(lambda: remove_exact(database, "api-owner", True),
                        "ExactOwnerMismatch")
            print(json.dumps({
                "result": "PASS", "syntheticOnly": True,
                "zeroRunsWithTwoLeaseOwners": True,
                "remainingContainerBlocksCleanup": True,
                "stoppedContainerRejectsExec": True,
                "hostFileHolderDetected": True,
                "unverifiedProcessStopRejected": True,
                "wrongOwnerRejectedWithoutWrite": True,
                "competingSqliteWriteRejected": True,
                "exactlyOneOwnerRemoved": True,
                "otherOwnerPreserved": True,
                "researchHistoryPreserved": True,
                "productionWriterStop": "NOT_TESTED",
                "productionLeaseDisposition": "NOT_AUTHORIZED"
            }, sort_keys=True))
        finally:
            if host_writer is not None and host_writer.poll() is None:
                host_writer.terminate()
                host_writer.wait(timeout=5)
            for name in names:
                command("docker", "rm", "-f", name, check=False)


if __name__ == "__main__":
    main()
