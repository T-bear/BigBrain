#!/usr/bin/env python3
"""Offline candidate renderer, not a release runner or host inspector.

Inputs are a sanitized Compose JSON model and a reviewed address plan. Output is
review material only. No shell, Docker, DNS, firewall or filesystem mutation.
STANDARD and its pinned Finance ingress exception deliberately remain unchanged.
"""
import argparse
import copy
import ipaddress
import json
import re


# Actual MediaOptions/Program.cs adapters, including playback, posters and Librarr.
ADAPTERS = {'Jellyfin': ('jellyfin', 8096), 'Sonarr': ('sonarr', 8989),
            'Radarr': ('radarr', 7878), 'Prowlarr': ('prowlarr', 9696),
            'Audiobookshelf': ('audiobookshelf', 80), 'Librarr': ('librarr', 5050),
            'QBittorrent': ('qbittorrent', 8080)}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def render(model, plan):
    """Return candidate Compose plus ordered iptables/ip6tables argv (never run)."""
    result = copy.deepcopy(model)
    api, web = result['services']['api'], result['services']['web']
    need(set(api['networks']) == {'default', 'media'}, 'Unexpected API networks')
    need(set(web.get('networks', {'default': None})) == {'default'}, 'Unexpected Web networks')
    need(api['environment']['Security__FinanceAccessRequired'] in ('true', True), 'Guard required')
    for name, service in result['services'].items():
        networks = set(service.get('networks', {'default': None}))
        need(name in ('api', 'web', 'sentinel') or 'default' not in networks,
             'Media/unknown service on backend')
        need(not service.get('network_mode'), 'Network mode bypass')
        need(not service.get('privileged') and not service.get('cap_add'), 'Privileged container')
    backend = ipaddress.IPv4Network(plan['backend_subnet'])
    media = ipaddress.IPv4Network(plan['media_subnet'])
    api_ip = ipaddress.IPv4Address(plan['api_ip'])
    need(not backend.overlaps(media) and api_ip in backend and
         api_ip not in (backend.network_address, backend.broadcast_address), 'Address overlap')
    bridges = [plan['backend_bridge'], plan['media_bridge']]
    need(len(set(bridges)) == 2 and all(re.fullmatch(r'[a-zA-Z0-9_-]{1,15}', b) for b in bridges),
         'Exact distinct bridge interfaces required')
    need(set(plan['adapters']) == set(ADAPTERS), 'Exact adapter inventory required')
    addresses = [ipaddress.IPv4Address(ip) for ip in plan['adapters'].values()]
    need(len(set(addresses)) == len(addresses) and all(ip in media and ip not in
         (media.network_address, media.broadcast_address) for ip in addresses), 'Invalid adapter addresses')
    need(plan['archive_source'].startswith('/') and '..' not in plan['archive_source'].split('/'),
         'Absolute protected archive source required')
    # Full model transformation avoids Compose list merge retaining the media network.
    api['networks'] = {'default': {'ipv4_address': str(api_ip)}}
    result['networks']['default'] = {'driver': 'bridge', 'enable_ipv6': False,
                                   'driver_opts': {'com.docker.network.bridge.name': bridges[0]},
                                   'ipam': {'config': [{'subnet': str(backend)}]}}
    need(not api.get('extra_hosts'), 'Existing host aliases require review')
    api['extra_hosts'] = {host: plan['adapters'][name] for name, (host, _) in ADAPTERS.items()}
    for name, (host, port) in ADAPTERS.items():
        expected = f'http://{host}:{port}'
        need(api['environment'].get(f'Media__{name}__BaseUrl') == expected,
             'Non-default adapter URL requires a separately reviewed plan')
    api['environment']['Finance__DataProtection__BackupDirectory'] = '/finance-archive'
    api['environment']['Finance__DataProtection__ReadOnlyArchive'] = 'true'
    archive = plan['archive_source'].rstrip('/')
    need(archive and archive != '/', 'Archive cannot be filesystem root')
    for service in result['services'].values():
        for mount in service.get('volumes', []):
            need(isinstance(mount, dict), 'Normalized long-form mounts required')
            need(mount.get('target') != '/finance-archive', 'Existing archive mount requires review')
            source = mount.get('source', '').rstrip('/')
            if mount.get('type') == 'bind' and not mount.get('read_only', False):
                need(source and not (archive == source or archive.startswith(source + '/') or
                                     source.startswith(archive + '/')), 'Writable archive alias/ancestor')
    api.setdefault('volumes', []).append({'type': 'bind', 'source': archive,
                                        'target': '/finance-archive', 'read_only': True,
                                        'bind': {'create_host_path': False}})

    # Installation is intentionally not implemented. A reviewed operator cutover must
    # place these jumps BEFORE existing accepts, verify bridge netfilter and Docker's
    # iptables backend, both families, proxy inventory and rollback BEFORE switching.
    rules = []

    def add(tool, table, chain, *args):
        rules.append([tool, '-t', table, '-A', chain, *args])

    app_if, media_if = bridges
    for tool in ('iptables', 'ip6tables'):
        # Host/userland proxy and every local published alias/port, before Docker DNAT.
        add(tool, 'raw', 'BBF_PRE', '-i', media_if, '-m', 'addrtype', '--dst-type', 'LOCAL', '-j', 'DROP')
        add(tool, 'filter', 'BBF_INPUT', '-i', media_if, '-j', 'DROP')
    for ip in plan['external_ingress_addresses']:
        address = ipaddress.ip_address(ip)
        add('iptables' if address.version == 4 else 'ip6tables', 'raw', 'BBF_PRE',
            '-i', media_if, '-d', str(address), '-j', 'DROP')
    add('iptables', 'filter', 'BBF_FORWARD', '-i', media_if, '!', '-s', str(media), '-j', 'DROP')
    for name, (_, port) in ADAPTERS.items():
        address = plan['adapters'][name]
        add('iptables', 'filter', 'BBF_FORWARD', '-i', app_if, '-o', media_if,
            '-s', str(api_ip), '-d', address, '-p', 'tcp', '--dport', str(port),
            '-m', 'conntrack', '--ctstate', 'NEW,ESTABLISHED', '--ctdir', 'ORIGINAL', '-j', 'ACCEPT')
        add('iptables', 'filter', 'BBF_FORWARD', '-i', media_if, '-o', app_if,
            '-s', address, '-d', str(api_ip), '-p', 'tcp', '--sport', str(port),
            '-m', 'conntrack', '--ctstate', 'ESTABLISHED', '--ctdir', 'REPLY',
            '--ctorigsrc', str(api_ip), '--ctorigdst', address, '--ctorigdstport', str(port), '-j', 'ACCEPT')
    add('iptables', 'filter', 'BBF_FORWARD', '-i', media_if, '-d', str(backend), '-j', 'DROP')
    add('iptables', 'filter', 'BBF_FORWARD', '-i', media_if, '-o', app_if, '-j', 'DROP')
    add('iptables', 'filter', 'BBF_FORWARD', '-i', app_if, '-o', media_if, '-j', 'DROP')
    # No IPv6 adapter exception: candidate adapter addressing is IPv4 only.
    add('ip6tables', 'filter', 'BBF_FORWARD', '-i', media_if, '-j', 'DROP')
    add('ip6tables', 'filter', 'BBF_FORWARD', '-i', app_if, '-o', media_if, '-j', 'DROP')
    return {'status': 'REVIEW_ONLY_NOT_INSTALLED', 'compose': result, 'rules': rules,
            'required_first_jumps': {'raw/PREROUTING': 'BBF_PRE', 'filter/INPUT': 'BBF_INPUT',
                                     'filter/DOCKER-USER': 'BBF_FORWARD'},
            'release': 'BLOCKED: separate reviewed risk-3 network/storage cutover; not STANDARD'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sanitized_compose_json')
    parser.add_argument('reviewed_plan_json')
    args = parser.parse_args()
    with open(args.sanitized_compose_json, encoding='utf-8') as stream:
        model = json.load(stream)
    with open(args.reviewed_plan_json, encoding='utf-8') as stream:
        plan = json.load(stream)
    print(json.dumps(render(model, plan), indent=2))
