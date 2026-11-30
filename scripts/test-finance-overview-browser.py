#!/usr/bin/env python3
"""Offline production-Web/fixture-HTTP browser journey in a private network namespace.
No native API/model or real data. Requires Linux user namespaces and offline binaries.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--web-node-modules', required=True, type=Path)
    parser.add_argument('--puppeteer-node-modules', required=True, type=Path)
    parser.add_argument('--browser', required=True, type=Path)
    args = parser.parse_args()
    if os.getuid() == 0:
        parser.error('Run as an unprivileged user')
    bwrap = shutil.which('bwrap')
    if not bwrap or Path(bwrap).stat().st_mode & (stat.S_ISUID | stat.S_ISGID):
        parser.error('Existing non-setuid bubblewrap required')
    modules, harness, browser = (p.resolve(strict=True) for p in
        (args.web_node_modules, args.puppeteer_node_modules, args.browser))
    if not (modules/'vite/package.json').is_file() or not (harness/'puppeteer/package.json').is_file():
        parser.error('Existing offline Vite and Puppeteer packages required; no downloads')
    spec = importlib.util.spec_from_file_location('deployment', ROOT/'scripts/deploy-standard.py')
    d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
    stage = Path(tempfile.mkdtemp(prefix='finance-overview-browser-'))
    source = stage/'source'; source.mkdir()
    archive = stage/'source.tar'; archive.write_bytes(d.command(['git', 'archive', d.PR129_BASE]))
    with tarfile.open(archive) as bundle:
        bundle.extractall(source, filter='data')
    dep = d.Deployment(d.OVERVIEW_SOURCE, {}, None, stage, finance_overview_release=True)
    dep.folder = stage
    dep.provenance = {'buildReceiptSha256': 'SYNTHETIC_SOURCE_ONLY', 'webReceiptSha256': 'SYNTHETIC_SOURCE_ONLY'}
    dep.overview_source_overlay(source)
    web = source/'src/BigBrain.Web'
    shutil.copyfile(ROOT/'tests/browser/finance-overview.mjs', web/'fixture-browser.mjs')
    (stage/'results').mkdir()
    # TypeScript/Vite write build caches under node_modules; only this disposable copy is writable.
    shutil.copytree(modules, web/'node_modules', symlinks=True)
    # No host home, credentials, Docker socket, production stores or external network.
    # Browser IPC and private loopback are allowed inside this namespace only.
    cmd = [bwrap, '--unshare-all', '--die-with-parent', '--new-session', '--cap-drop', 'ALL',
           '--clearenv', '--tmpfs', '/', '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
           '--dir', '/etc', '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
           '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
           '--bind', str(web), '/web',
           '--ro-bind', str(harness), '/harness/node_modules',
           '--ro-bind', str(browser.parent), '/browser', '--bind', str(stage/'results'), '/results',
           '--setenv', 'PATH', '/usr/bin', '--setenv', 'HOME', '/tmp', '--setenv', 'LANG', 'C.UTF-8',
           '--setenv', 'BROWSER_BINARY', '/browser/'+browser.name, '--chdir', '/web']
    probe = subprocess.run(cmd + ['python3', '-c',
        "import os,socket; assert os.getuid()!=0; assert not os.path.exists('/var/run/docker.sock'); "
        "assert os.listdir('/sys/class/net') == ['lo'] if os.path.exists('/sys/class/net') else True; "
        "s=socket.socket(); s.bind(('127.0.0.1',0)); print('PRIVATE_LOOPBACK_READY')"],
        env={}, capture_output=True, text=True, timeout=15)
    if probe.returncode:
        print('BLOCKED: private network namespace/loopback unavailable; browser NOT RUN. No fallback to host network.')
        print('Prepared synthetic source and results directory: '+str(stage))
        return 2
    for command in (['npm', 'run', 'build'], ['node', 'fixture-browser.mjs']):
        result = subprocess.run(cmd + command, env={}, timeout=300)
        if result.returncode:
            print('FAIL: build or browser journey; results: '+str(stage/'results'))
            return result.returncode
    print('PASS: production Web + fixture-only HTTP browser journey; native API and iPhone/PWA NOT TESTED.')
    print('Results: '+str(stage/'results'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
