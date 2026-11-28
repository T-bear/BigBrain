"""Cross-contract fixtures: no host commands, network, credentials or real data."""
import copy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

from test_finance_isolation_candidate import candidate, fixture

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('release_contract', ROOT / 'scripts/deploy-standard.py')
standard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(standard)


class ReleaseContractTests(unittest.TestCase):
    def test_standard_image_replacement_cannot_admit_h2_or_h5_runtime_delta(self):
        old, new = 'sha256:' + 'a' * 64, 'sha256:' + 'b' * 64
        original = {'Image': old, 'Config': {'Env': []}, 'HostConfig': {},
                    'Mounts': [], 'NetworkSettings': {'Networks': {'backend': {}, 'media': {}}}}
        with patch.object(standard, 'command', side_effect=AssertionError('No host command')):
            deployment = standard.Deployment('a' * 40, {'api': new}, None, Path('/synthetic'))
            deployment.originals = {'api': original}
            replacement = copy.deepcopy(original)
            replacement['Image'] = new
            self.assertTrue(deployment.runtime_matches('api', replacement, new))
            self.assertTrue(deployment.runtime_matches('api', original, old))
            changed = copy.deepcopy(replacement)
            del changed['NetworkSettings']['Networks']['media']
            self.assertFalse(deployment.runtime_matches('api', changed, new))
            changed = copy.deepcopy(replacement)
            changed['Mounts'].append({'Type': 'bind', 'Source': '/synthetic/archive',
                                      'Destination': '/finance-archive', 'RW': False})
            self.assertFalse(deployment.runtime_matches('api', changed, new))
            changed = copy.deepcopy(replacement)
            changed['Config']['Env'].append('Finance__DataProtection__ReadOnlyArchive=true')
            self.assertFalse(deployment.runtime_matches('api', changed, new))
            self.assertEqual(original['Image'], old)

    def test_unchanged_sentinel_service_does_not_prove_unchanged_shared_network(self):
        model, plan = fixture()
        model['networks']['default'] = {'name': 'synthetic-existing-backend', 'external': True}
        model['services']['sentinel']['networks'] = {'default': None}
        before = copy.deepcopy(model)
        output = candidate.render(model, plan)
        self.assertEqual(model, before)
        self.assertEqual(output['compose']['services']['sentinel'], before['services']['sentinel'])
        self.assertNotEqual(output['compose']['networks']['default'], before['networks']['default'])
        self.assertEqual(output['required_first_jumps'], {
            'raw/PREROUTING': 'BBF_PRE', 'filter/INPUT': 'BBF_INPUT',
            'filter/DOCKER-USER': 'BBF_FORWARD'})
        self.assertEqual(output['status'], 'REVIEW_ONLY_NOT_INSTALLED')
        self.assertTrue(output['release'].startswith('BLOCKED:'))


if __name__ == '__main__':
    unittest.main()
