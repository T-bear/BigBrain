"""Offline characterization for the proposed #179 maintenance decision.

No production, real Docker command or systemd unit is started or changed.
"""
import copy
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_standard_deployment import container, d, REV


class ExistingStandardBoundaryTests(unittest.TestCase):
    def test_new_preflight_rejects_an_already_stopped_api_before_docker_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            dep = d.Deployment(REV, {}, None, Path(tmp), finance_latency_release=True)
            runtime = {role: container(role) for role in d.ROLES}
            runtime["api"]["State"]["Running"] = False
            plan = {"priorRevision": d.REGIME_SOURCE_HOLD_BASE}
            with patch.object(d, "latency_source_contract", return_value=plan), \
                 patch.object(d, "require_preserved_eodhd_setting"), \
                 patch.object(dep, "current", side_effect=lambda role: runtime[role]), \
                 patch.object(dep, "configuration", return_value={}), \
                 patch.object(d, "docker") as docker, \
                 patch.object(d, "command") as command:
                with self.assertRaisesRegex(d.Blocked, "NotHealthy"):
                    dep.preflight()
                docker.assert_not_called()
                command.assert_not_called()

    def test_pre_switch_runtime_check_rejects_an_external_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            dep = d.Deployment(REV, {}, None, Path(tmp), finance_latency_release=True)
            original = {role: container(role) for role in d.ROLES}
            runtime = copy.deepcopy(original)
            runtime["api"]["State"]["Running"] = False
            dep.originals = original
            dep.other_snapshot = {}
            with patch.object(dep, "others", return_value={}), \
                 patch.object(dep, "current", side_effect=lambda role: runtime[role]), \
                 patch.object(d, "docker") as docker:
                with self.assertRaisesRegex(d.Blocked, "NotHealthy"):
                    dep.unchanged()
                docker.assert_not_called()


class TemporarySystemdConditionTests(unittest.TestCase):
    def test_marker_blocks_condition_and_removal_restores_it_without_starting_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "maintenance.block"
            condition = "ConditionPathExists=!" + str(marker)
            before = subprocess.run(
                ["systemd-analyze", "condition", condition],
                capture_output=True, text=True, timeout=10)
            marker.touch()
            during = subprocess.run(
                ["systemd-analyze", "condition", condition],
                capture_output=True, text=True, timeout=10)
            marker.unlink()
            after = subprocess.run(
                ["systemd-analyze", "condition", condition],
                capture_output=True, text=True, timeout=10)
            self.assertEqual((before.returncode, during.returncode, after.returncode),
                             (0, 1, 0))


if __name__ == "__main__":
    unittest.main()
