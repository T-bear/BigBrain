"""Offline #180/#179 stop-boundary tests: synthetic DBs and simulated Docker/root custody."""
import copy
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import test_standard_deployment as standard

d, REV, OLD, NEW = standard.d, standard.REV, standard.OLD, standard.NEW


def receipt(request_hash="sha256:" + "a" * 64):
    return {
        "version": 1, "requestSha256": request_hash,
        "checks": dict.fromkeys(d.SCIENTIFIC_CHECKS, True),
        "files": {name: {"device": "8:2", "inode": 100 + i, "bytes": 4096}
                  for i, name in enumerate(d.SCIENTIFIC_FILES)},
        "schemaVersion": 99, "lsofExit": 1, "lsofWarnings": [], "holderCount": 0,
        "fuserExit": 1, "fuserHolderCount": 0, "auditErrors": [],
        "researchPendingOrRunning": 0, "recurringPrograms": 0,
        "finiteOrLearningUnsettled": False,
        "historyBeforeSha256": "sha256:" + "b" * 64,
        "historyAfterSha256": "sha256:" + "b" * 64,
        "lease": {"disposition": "AbsentAfterStop", "rowsAfter": 0, "deletedRows": 0,
                  "totalChanges": 0, "ownerSha256": None},
    }


class ReceiptTests(unittest.TestCase):
    def validate(self, value):
        return d.validate_scientific_receipt(json.dumps(value).encode(), "sha256:" + "a" * 64, "8:2")

    def test_complete_absent_and_exact_orphan_receipts(self):
        value = receipt()
        self.assertEqual(len(self.validate(value)), 64)
        value["lease"] = {"disposition": "ExactOrphanRemoved", "rowsAfter": 0,
                          "deletedRows": 1, "totalChanges": 1, "ownerSha256": "sha256:" + "c" * 64}
        self.assertEqual(len(self.validate(value)), 64)
        value["files"][d.SCIENTIFIC_FILES[1]] = None
        value["files"][d.SCIENTIFIC_FILES[2]] = None
        self.assertEqual(len(self.validate(value)), 64)

    def test_every_missing_field_or_check_and_false_or_truthy_attestation_rejected(self):
        original = receipt()
        for key in original:
            with self.subTest(field=key):
                value = copy.deepcopy(original); del value[key]
                with self.assertRaises(d.Blocked): self.validate(value)
        for key in d.SCIENTIFIC_CHECKS:
            for replacement in (None, False, 1, "true"):
                with self.subTest(check=key, replacement=replacement):
                    value = copy.deepcopy(original)
                    if replacement is None: del value["checks"][key]
                    else: value["checks"][key] = replacement
                    with self.assertRaises(d.Blocked): self.validate(value)

    def test_warnings_holders_unsettled_authority_history_or_lease_delta_rejected(self):
        mutations = [
            ("requestSha256", "sha256:" + "d" * 64), ("schemaVersion", 100),
            ("lsofExit", 0), ("lsofWarnings", ["incomplete FUSE coverage"]),
            ("holderCount", 1), ("fuserExit", 0), ("fuserHolderCount", 1),
            ("auditErrors", ["unreadable namespace"]), ("researchPendingOrRunning", 1),
            ("recurringPrograms", 1), ("finiteOrLearningUnsettled", True),
            ("historyAfterSha256", "sha256:" + "c" * 64), ("holderCount", False),
        ]
        for key, replacement in mutations:
            with self.subTest(field=key):
                value = receipt(); value[key] = replacement
                with self.assertRaises(d.Blocked): self.validate(value)
        for key, replacement in (("rowsAfter", 1), ("deletedRows", 1), ("totalChanges", 2),
                                  ("disposition", "Unknown"), ("ownerSha256", "unbound")):
            with self.subTest(lease=key):
                value = receipt(); value["lease"][key] = replacement
                with self.assertRaises(d.Blocked): self.validate(value)
        value = receipt(); value["files"][d.SCIENTIFIC_FILES[0]] = None
        with self.assertRaises(d.Blocked): self.validate(value)

    def test_subject_files_cannot_move_to_fuse_or_share_one_inode(self):
        value = receipt(); value["files"][d.SCIENTIFIC_FILES[1]]["device"] = "0:84"
        with self.assertRaises(d.Blocked): self.validate(value)
        value = receipt(); value["files"][d.SCIENTIFIC_FILES[1]]["inode"] = 100
        with self.assertRaises(d.Blocked): self.validate(value)

    def test_duplicate_fields_and_malformed_json_rejected(self):
        for body in (b'{"version":1,"version":1}', b'{', b'[]', b'null'):
            with self.subTest(body=body), self.assertRaises(d.Blocked):
                d.validate_scientific_receipt(body, "sha256:" + "a" * 64, "8:2")

    def test_root_custody_stability_regular_file_size_and_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt"; body = json.dumps(receipt()).encode(); path.write_bytes(body)
            original = path.stat()
            def metadata(**changes):
                values = {k: getattr(original, k) for k in (
                    "st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
                    "st_uid", "st_gid", "st_mode", "st_nlink")}
                values.update(st_uid=0, st_gid=os.getegid(), st_mode=0o100640)
                values.update(changes)
                return SimpleNamespace(**values)
            good = metadata()
            with patch.object(d.os, "fstat", side_effect=[good, good]):
                self.assertEqual(d.root_scientific_receipt(path), body)
            for change in ({"st_uid": 1000}, {"st_gid": os.getegid() + 1}, {"st_mode": 0o100660},
                           {"st_nlink": 2}, {"st_size": 0}, {"st_size": 16385},
                           {"st_mode": 0o10640}):
                with self.subTest(change=change), patch.object(d.os, "fstat", return_value=metadata(**change)):
                    with self.assertRaises(d.Blocked): d.root_scientific_receipt(path)
            with patch.object(d.os, "fstat", side_effect=[good, metadata(st_mtime_ns=good.st_mtime_ns + 1)]):
                with self.assertRaises(d.Blocked): d.root_scientific_receipt(path)
            link = Path(tmp) / "symlink"; link.symlink_to(path)
            with self.assertRaises(OSError): d.root_scientific_receipt(link)


class SubjectMountTests(unittest.TestCase):
    def test_kernel_mount_identity_and_target_fuse_or_device_divergence(self):
        base = "1 0 8:2 / / rw - ext4 /dev/fixture rw\n"
        with patch.object(Path, "read_text", return_value=base):
            self.assertEqual(d.scientific_subject_device("/synthetic/finance"), "8:2")
        for extra in (
                "2 1 0:84 / /synthetic/finance rw - fuse.portal portal rw\n",
                "2 1 8:3 / /synthetic/finance/eodhd-market-memory.db-wal rw - ext4 /dev/other rw\n"):
            with self.subTest(extra=extra), patch.object(Path, "read_text", return_value=base + extra):
                with self.assertRaises(d.Blocked): d.scientific_subject_device("/synthetic/finance")

    def test_block_marker_requires_exact_root_custody(self):
        good = dict(st_mode=0o100600, st_uid=0, st_nlink=1, st_dev=1, st_ino=2, st_mtime_ns=3)
        with patch.object(Path, "lstat", return_value=SimpleNamespace(**good)):
            self.assertEqual(d.scientific_block_identity(), {"device": 1, "inode": 2, "mtimeNs": 3})
        for field, value in (("st_uid", 1000), ("st_mode", 0o100640), ("st_nlink", 2)):
            with self.subTest(field=field), patch.object(Path, "lstat", return_value=SimpleNamespace(**{**good, field: value})):
                with self.assertRaises(d.Blocked): d.scientific_block_identity()


class StopBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.fx = standard.StandardTests(); self.fx.setUp(); self.addCleanup(self.fx.tearDown)
        self.dep = self.fx.dep
        self.dep.finance_latency_release = self.dep.finance_operational_release = True
        self.dep.finance_scientific_maintenance = True
        self.dep.release_roles = ("api",)
        self.dep.overview_digest = "sha256:" + "d" * 64
        old_compose = self.fx.compose
        def compose(path, *args, **kwargs):
            result = old_compose(path, *args, **kwargs)
            if args[0] == "up":
                self.fx.runtime["api"]["Config"]["Labels"][d.MEDIA_COMPOSITE_LABEL] = self.dep.overview_digest
            return result
        self.dep.compose.side_effect = compose
        for table in (self.dep.originals, self.fx.runtime):
            table["api"]["Config"]["Labels"]["org.opencontainers.image.revision"] = d.REGIME_SOURCE_HOLD_BASE
            table["api"]["Config"]["Env"] = ["Finance__Eodhd__DatabasePath=/finance-data/eodhd-market-memory.db"]
            table["api"]["State"]["Pid"] = 123
            table["api"]["State"]["FinishedAt"] = "not-finished"
            table["api"]["Mounts"].append({"Type": "volume", "Destination": "/finance-data",
                "Name": d.PROJECT + "_finance-market-data", "Source": "/synthetic/finance", "RW": True})
        old_docker = self.fx.docker
        def docker(*args, **kwargs):
            result = old_docker(*args, **kwargs)
            if args[0] == "stop":
                self.fx.runtime["api"]["State"].update(Pid=0, FinishedAt="clean-stop")
            return result
        self.patches = [
            patch.object(d.sys.stdin, "isatty", return_value=True),
            patch.object(d, "latency_source_contract", return_value={
                "mode": "finance-regime-source-hold-api", "priorRevision": d.REGIME_SOURCE_HOLD_BASE}),
            patch.object(d, "scientific_block_identity", return_value={"device": 1, "inode": 2, "mtimeNs": 3}),
            patch.object(d, "scientific_subject_device", return_value="8:2"),
            patch.object(d, "docker", side_effect=docker),
            patch.object(d, "root_scientific_receipt", side_effect=lambda path: path.read_bytes()),
            patch.object(self.dep, "await_scientific_operator", side_effect=self.operator),
            patch.object(self.dep, "pending_runs"),
        ]
        for item in self.patches: item.start(); self.addCleanup(item.stop)
        self.change = lambda value: None

    def operator(self):
        self.assertFalse(self.fx.runtime["api"]["State"]["Running"])
        self.assertEqual(self.fx.runtime["api"]["State"]["Pid"], 0)
        self.assertFalse(any(cmd == "compose" and args[0] == "up" for cmd, args in self.fx.calls))
        self.assertEqual(self.fx.phases()[-1], "AWAITING_SCIENTIFIC_MAINTENANCE")
        request = self.dep.folder / "scientific-maintenance-request.json"
        value = receipt("sha256:" + hashlib.sha256(request.read_bytes()).hexdigest())
        self.change(value)
        (self.dep.folder / "scientific-maintenance-receipt.json").write_text(json.dumps(value))

    def assert_manual_stopped(self):
        self.assertEqual(self.fx.phases()[-1], "MANUAL_REVIEW_REQUIRED")
        self.assertNotIn("ROLLING_BACK", self.fx.phases())
        self.assertFalse(self.fx.runtime["api"]["State"]["Running"])
        self.assertFalse(any(cmd == "compose" and args[0] == "up" for cmd, args in self.fx.calls))
        self.assertEqual(self.fx.runtime["web"]["Id"], "web")
        self.assertEqual(self.fx.runtime["web"]["Image"], OLD)

    def test_complete_receipt_allows_only_new_api_after_clean_stop_and_preserves_history(self):
        before = [c.execute("SELECT * FROM household").fetchall() for c in self.fx.databases]
        self.dep.execute()
        self.assertEqual(self.fx.phases(), ["PREPARING", "BUILDING", "SWITCHING_API",
            "AWAITING_SCIENTIFIC_MAINTENANCE", "SCIENTIFIC_MAINTENANCE_VERIFIED", "PASS"])
        self.assertEqual([args[-1] for cmd, args in self.fx.calls if cmd == "compose" and args[0] == "up"], ["api"])
        self.assertEqual(self.fx.runtime["api"]["Image"], NEW)
        self.assertEqual(before, [c.execute("SELECT * FROM household").fetchall() for c in self.fx.databases])

    def test_exact_orphan_receipt_allows_same_api_only_flow(self):
        def removed(value):
            value["lease"] = {"disposition": "ExactOrphanRemoved", "rowsAfter": 0,
                "deletedRows": 1, "totalChanges": 1, "ownerSha256": "sha256:" + "c" * 64}
        self.change = removed
        self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], "PASS")
        self.assertEqual([args[-1] for cmd, args in self.fx.calls if cmd == "compose" and args[0] == "up"], ["api"])

    def test_absent_terminal_from_start_rejects_before_any_mutation_with_old_api_running(self):
        self.dep.await_scientific_operator.side_effect = lambda: d.Deployment.await_scientific_operator(self.dep)
        with patch.object(d.sys.stdin, "isatty", return_value=False):
            with self.assertRaisesRegex(d.Blocked, "ScientificOperatorTerminalRequired"): self.dep.execute()
        self.assertTrue(self.fx.runtime["api"]["State"]["Running"])
        self.assertEqual(self.fx.runtime["api"]["Id"], self.dep.originals["api"]["Id"])
        self.assertEqual(self.fx.runtime["api"]["Image"], OLD)
        self.assertFalse(self.fx.calls)
        self.assertIsNone(self.dep.folder)
        self.assertFalse(self.dep.scientific_maintenance_entered)
        self.dep.pending_runs.assert_not_called()

    def test_terminal_lost_after_verified_stop_requires_manual_review_without_restart(self):
        def disconnected():
            self.assertFalse(self.fx.runtime["api"]["State"]["Running"])
            self.assertEqual(self.fx.runtime["api"]["State"]["Pid"], 0)
            self.assertEqual(self.fx.phases()[-1], "AWAITING_SCIENTIFIC_MAINTENANCE")
            with patch.object(d.sys.stdin, "isatty", return_value=False):
                d.Deployment.await_scientific_operator(self.dep)
        self.dep.await_scientific_operator.side_effect = disconnected
        with self.assertRaisesRegex(d.Blocked, "ScientificOperatorTerminalRequired"): self.dep.execute()
        self.assert_manual_stopped()
        with self.assertRaises(d.Blocked): d.no_pending_run(self.dep.state)

    def test_missing_receipt_stays_stopped(self):
        self.dep.await_scientific_operator.side_effect = lambda: None
        with self.assertRaises(OSError): self.dep.execute()
        self.assert_manual_stopped()

    def test_warning_or_stale_receipt_stays_stopped(self):
        self.change = lambda value: value.update(lsofWarnings=["incomplete FUSE"])
        with self.assertRaises(d.Blocked): self.dep.execute()
        self.assert_manual_stopped()

    def test_unsettled_authority_stays_stopped(self):
        self.change = lambda value: value.update(recurringPrograms=1)
        with self.assertRaises(d.Blocked): self.dep.execute()
        self.assert_manual_stopped()

    def test_unknown_exact_owner_disposition_stays_stopped(self):
        self.change = lambda value: value["lease"].update(disposition="Unknown")
        with self.assertRaises(d.Blocked): self.dep.execute()
        self.assert_manual_stopped()

    def test_operator_interrupt_does_not_restart_old_research(self):
        self.dep.await_scientific_operator.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt): self.dep.execute()
        self.assert_manual_stopped()

    def test_post_start_failure_stops_identified_candidate_without_old_restart(self):
        self.fx.fail = ("health", "api")
        with self.assertRaises(d.Blocked): self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], "MANUAL_REVIEW_REQUIRED")
        self.assertFalse(self.fx.runtime["api"]["State"]["Running"])
        self.assertEqual([args[-1] for cmd, args in self.fx.calls if cmd == "compose" and args[0] == "up"], ["api"])

    def test_receipt_or_controller_changed_during_operator_boundary_rejected(self):
        def operator():
            self.operator()
            self.dep.scientific_barrier = {"device": 9, "inode": 9, "mtimeNs": 9}
        self.dep.await_scientific_operator.side_effect = operator
        with self.assertRaises(d.Blocked): self.dep.execute()
        self.assert_manual_stopped()

    def test_missing_explicit_mode_blocks_before_any_mutation(self):
        self.dep.finance_scientific_maintenance = False
        with self.assertRaisesRegex(d.Blocked, "ScientificMaintenanceRequired"): self.dep.execute()
        self.assertFalse(self.fx.calls)
        self.assertIsNone(self.dep.folder)

    def test_other_source_plan_cannot_use_checkpoint(self):
        d.latency_source_contract.return_value = {"mode": "unrelated", "priorRevision": d.REGIME_SOURCE_HOLD_BASE}
        with self.assertRaisesRegex(d.Blocked, "ScientificMaintenanceScopeInvalid"): self.dep.execute()
        self.assertFalse(self.fx.calls)
        self.assertIsNone(self.dep.folder)
