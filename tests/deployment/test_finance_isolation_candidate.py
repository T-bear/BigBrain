"""Synthetic rule evaluation only; no sockets, Docker, privileges or host probes."""
import copy
import importlib.util
import ipaddress
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('isolation', ROOT / 'scripts/finance-isolation-candidate.py')
candidate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)


def fixture():
    model = {'services': {
        'api': {'networks': {'default': None, 'media': None}, 'environment': {
            'Security__FinanceAccessRequired': 'true',
            **{f'Media__{name}__BaseUrl': f'http://{host}:{port}'
               for name, (host, port) in candidate.ADAPTERS.items()}},
                'ports': [{'host_ip': '127.0.0.1', 'published': '18080', 'target': 8080}],
                'volumes': [{'type': 'volume', 'source': 'finance-market-data', 'target': '/finance-data'}]},
        'web': {'ports': [{'published': '13000', 'target': 8080}]},
        'sentinel': {}, 'audiobookshelf': {'networks': {'media': None}},
        'librarr': {'networks': {'media': None}}, 'flaresolverr': {'networks': {'media': None}}},
        'networks': {'media': {'external': True, 'name': 'synthetic-media'}}}
    plan = {'backend_subnet': '192.0.2.0/26', 'media_subnet': '198.51.100.0/24',
            'api_ip': '192.0.2.2', 'backend_bridge': 'br-bbf-test', 'media_bridge': 'br-media-test',
            'archive_source': '/synthetic/protected-archive',
            'external_ingress_addresses': ['203.0.113.8', '2001:db8::8'],
            'adapters': {name: f'198.51.100.{i + 10}' for i, name in enumerate(candidate.ADAPTERS)}}
    return model, plan


def verdict(rules, chain, packet, family='iptables'):
    """Interpret the emitted argv subset independently, rejecting unknown switches.

    RETURN means continue to existing host/Docker policy, never unconditional allow.
    DNAT/local routing and conntrack state are supplied synthetic packet facts.
    """
    fields = {'-i': 'incoming', '-o': 'outgoing', '-s': 'source', '-d': 'destination',
              '-p': 'protocol', '--dport': 'dport', '--sport': 'sport', '--ctstate': 'state',
              '--ctdir': 'direction', '--ctorigsrc': 'original_source',
              '--ctorigdst': 'original_destination', '--ctorigdstport': 'original_port',
              '--dst-type': 'destination_type'}
    for rule in rules:
        if rule[0] != family or rule[4] != chain:
            continue
        matches, negate, index = True, False, 5
        while index < len(rule):
            flag = rule[index]
            if flag == '!':
                negate, index = True, index + 1
                continue
            value = rule[index + 1]
            if flag == '-j':
                if matches:
                    return value
                break
            if flag == '-m':
                index += 2
                continue
            actual = str(packet.get(fields[flag], ''))
            if flag in ('-s', '-d') and '/' in value:
                match = bool(actual) and ipaddress.ip_address(actual) in ipaddress.ip_network(value)
            else:
                match = actual in value.split(',')
            matches &= not match if negate else match
            negate, index = False, index + 2
    return 'RETURN'


class IsolationCandidateTests(unittest.TestCase):
    def setUp(self):
        self.model, self.plan = fixture()
        self.output = candidate.render(self.model, self.plan)
        self.rules = self.output['rules']
        self.media = {'incoming': 'br-media-test', 'outgoing': 'br-bbf-test',
                      'source': '198.51.100.10', 'destination': '192.0.2.2',
                      'protocol': 'tcp', 'sport': 8096, 'dport': 8080,
                      'state': 'NEW', 'direction': 'ORIGINAL'}

    def test_actual_source_dependencies_and_proxy_remain_explicit(self):
        compose = (ROOT / 'compose.yaml').read_text()
        program = (ROOT / 'src/BigBrain.Api/Program.cs').read_text()
        for name, (host, port) in candidate.ADAPTERS.items():
            self.assertIn(f'http://{host}:{port}', compose)
            self.assertIn(f'options.{name}.BaseUrl', program)
        self.assertIn('proxy_pass http://api:8080;', (ROOT / 'src/BigBrain.Web/nginx.conf').read_text())
        self.assertIn('      - media', compose.split('  api:')[1].split('  web:')[0])

    def test_full_compose_projection_preserves_services_storage_and_legitimate_routes(self):
        result = self.output['compose']
        self.assertEqual(set(result['services']), set(self.model['services']))
        api = result['services']['api']
        self.assertEqual(set(api['networks']), {'default'})
        self.assertEqual(api['ports'], self.model['services']['api']['ports'])
        self.assertEqual(api['volumes'][:-1], self.model['services']['api']['volumes'])
        self.assertTrue(api['volumes'][-1]['read_only'])
        self.assertFalse(api['volumes'][-1]['bind']['create_host_path'])
        self.assertEqual(result['services']['web'], self.model['services']['web'])
        self.assertEqual(result['services']['librarr'], self.model['services']['librarr'])
        self.assertEqual(set(self.model['services']['api']['networks']), {'default', 'media'})
        self.assertIn('not STANDARD', self.output['release'])
        for name, (host, _) in candidate.ADAPTERS.items():
            self.assertEqual(api['extra_hosts'][host], self.plan['adapters'][name])

    def test_every_adapter_request_and_only_its_established_reply(self):
        for name, (_, port) in candidate.ADAPTERS.items():
            ip = self.plan['adapters'][name]
            request = dict(self.media, incoming='br-bbf-test', outgoing='br-media-test',
                           source='192.0.2.2', destination=ip, dport=port)
            self.assertEqual('ACCEPT', verdict(self.rules, 'BBF_FORWARD', request))
            reply = dict(self.media, source=ip, sport=port, state='ESTABLISHED', direction='REPLY',
                         original_source='192.0.2.2', original_destination=ip, original_port=port)
            self.assertEqual('ACCEPT', verdict(self.rules, 'BBF_FORWARD', reply))
            for change in ({'state': 'NEW'}, {'direction': 'ORIGINAL'}, {'sport': port + 1},
                           {'original_source': '192.0.2.3'}, {'destination': '192.0.2.3'},
                           {'original_port': port + 1}):
                self.assertEqual('DROP', verdict(self.rules, 'BBF_FORWARD', dict(reply, **change)))
            self.assertEqual('DROP', verdict(self.rules, 'BBF_FORWARD', dict(request, dport=port + 1)))

    def test_direct_web_proxy_and_alternate_published_paths_are_denied(self):
        for destination in ('192.0.2.2', '192.0.2.3', '192.0.2.15'):
            for port in (80, 443, 8080, 13000, 18080, 28080):
                self.assertEqual('DROP', verdict(self.rules, 'BBF_FORWARD',
                                                dict(self.media, destination=destination, dport=port)))
                self.assertEqual('DROP', verdict(self.rules, 'BBF_PRE',
                                                dict(self.media, destination_type='LOCAL', dport=port)))
        self.assertEqual('DROP', verdict(self.rules, 'BBF_INPUT', self.media))
        self.assertEqual('DROP', verdict(self.rules, 'BBF_PRE', dict(self.media, destination='203.0.113.8')))
        self.assertEqual('DROP', verdict(self.rules, 'BBF_PRE',
                                        dict(self.media, destination='2001:db8::8'), 'ip6tables'))
        self.assertEqual('DROP', verdict(self.rules, 'BBF_FORWARD', self.media, 'ip6tables'))
        self.assertEqual('DROP', verdict(self.rules, 'BBF_FORWARD', dict(self.media, source='192.0.2.2')))

    def test_owner_web_proxy_media_peers_and_external_downloads_continue_to_existing_policy(self):
        for packet in (dict(self.media, incoming='owner-interface'),
                       dict(self.media, incoming='br-bbf-test', outgoing='br-bbf-test', source='192.0.2.3'),
                       dict(self.media, outgoing='br-media-test', destination='198.51.100.11'),
                       dict(self.media, outgoing='wan-test', destination='203.0.113.100')):
            self.assertEqual('RETURN', verdict(self.rules, 'BBF_FORWARD', packet))

    def test_unknown_topology_endpoints_and_writable_archive_aliases_fail_closed(self):
        for modify in (
            lambda m, p: m['services']['api']['networks'].update(other=None),
            lambda m, p: m['services']['web'].update(networks={'media': None}),
            lambda m, p: m['services']['api'].update(extra_hosts={'unknown': '192.0.2.9'}),
            lambda m, p: m['services']['api']['environment'].update(Media__Jellyfin__BaseUrl='http://elsewhere'),
            lambda m, p: p.update(backend_subnet=p['media_subnet']),
            lambda m, p: p['adapters'].pop('Librarr'),
            lambda m, p: m['services']['librarr'].update(volumes=[{'type': 'bind', 'source': '/synthetic', 'target': '/data'}]),
            lambda m, p: m['services']['librarr'].update(network_mode='host'),
        ):
            model, plan = copy.deepcopy(self.model), copy.deepcopy(self.plan)
            modify(model, plan)
            with self.assertRaises(ValueError):
                candidate.render(model, plan)


if __name__ == '__main__':
    unittest.main()
