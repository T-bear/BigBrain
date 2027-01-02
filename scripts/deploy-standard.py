#!/usr/bin/env python3
"""T2: bounded API+Web image replacement. Independent review required before use.

Build from accepted Git, prove isolated restartability, then replace API+Web.
No merge, explicit schema command, privilege grant or database restore.
Default is read-only preflight. See docs/policy/lanes.md for authority and limits.
"""
import argparse
import copy
import datetime
from contextlib import closing
import fcntl
import hashlib
import http.client
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import signal
import stat
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
ROLES = ('api', 'web')
PROJECT = 'bigbrain-sprint1'
MEMORY_FETCH = '283060d41f4494d2e5606f7c857fb82972e86094'
CHECKS = {'backend', 'frontend', 'documentation', 'secrets'}
# One bounded owner-requested Media release. The accepted source snapshot is fixed;
# this mode is NOT a generic selective-deployment or future-upgrade mechanism.
MEDIA_ACCEPTED_SOURCE = '2c48264c4d57650e639331398dc8d5ebaa52c691'
MEDIA_RUNNING_API = '80fa231773dace31dda60ad0a32c69c1a42b5e50'
MEDIA_RUNNING_WEB = 'acd5c295acc4e3772980fe8b98f3844a742d7267'
MEDIA_COMPOSITE_LABEL = 'org.bigbrain.source.composite'
# Exactly the already deployed, owner-accepted STANDARD Media composite.
# This permit is for migration FROM this rollback image, never for new builds.
PR103_LEGACY_COMPOSITE = 'sha256:7e67217c811035086102ae1f9998806251dd79a34b682bb7eda06f3913866854'
# One-off delivery of the already accepted #101 Finance ingress change. Changes
# to source/build inputs after this accepted tree are not part of this release.
FINANCE_INGRESS_SOURCE = '38698f3377327dfe8c18ae29ef720935faf24b23'
FINANCE_INGRESS_RUNTIME_REVISIONS = {
    'api': 'e8f3e62cc446cf52a89045d1a3ce7d4c3a2116ff',
    'web': '3112868d73c7ef986b4fba5c9a09eb0deb9cd0f9',
}
FINANCE_INGRESS_ENV_KEY = 'BIGBRAIN_FINANCE_ACCESS_TOKEN'
# This one-off release uses the owner's existing persistent env file, not the
# historical Web-composite build worktree (which has no .env).
FINANCE_INGRESS_ENV_DIRECTORY = Path.home() / 'BigBrain/apps/bigbrain'
# One-off BB-045 delivery. Reconstruct the receipt-proven deployed API source,
# then replace exactly one blob; neither current-main Finance nor Web is built.
PR129_SOURCE = '2c4548ff443dfa835b6ed8b0aa38d37dcb0faae5'
PR129_BASE = '873013d2c2f2c0c326acdec7eebd35c87c642ce5'
PR129_PATH = 'src/BigBrain.Modules/Finance/HistoricalDataAcquisition.cs'
PR129_BEFORE = '706b23162ba36c0850d8c957e65ee5b4fd706eb4'
PR129_AFTER = 'ce82e3bcdf09a47e7c8eeda52442f85c13dd9088'
PR129_RUNTIME = {
    'api': ('sha256:e68b2077b860bfb22b1875d127c3b05d692c6acaf87405c4d418f40abb7ed20c',
            PR129_BASE, '85d86a04f6baa5f0e1c75d644bec972f22fe048c9d58d87a0b5692e6b9e6729c'),
    'web': ('sha256:b1c3be37ce2379c5e7ef56cdd22318138f874abdf5d354eb01a8f8fcce457ee9',
            '1e3d203477cc81e8b1e58780dd4a758926469b7d',
            'c93e72e42f6866c74e120c81acbab8109089f7ce3ed13fe109bf596fb0db0148'),
}
# One further source-only Media release: current deployed composite -> PR #68.
# This permission is bounded to the exact accepted commit and exact live images.
MEDIA_FOLLOWUP_SOURCE = '6efba7c9b265dbab0b7e3b14313994a102d2b87b'
MEDIA_FOLLOWUP_BASE = '102f1f021d9a802292be7442b148ab67121b375e'
MEDIA_FOLLOWUP_COMPOSITE = 'sha256:f91b24f75a7ccb07b822008f7213cfca2aabd425b84081549d6077e69ce7b1cf'
MEDIA_FOLLOWUP_RUN = 'run-0648be22242d4f92b3769c81f907044c'
MEDIA_FOLLOWUP_API = {
    'src/BigBrain.Api/Media/AudiobookAcquisition.cs',
    'src/BigBrain.Api/Media/AudiobookMetadata.cs',
}
MEDIA_FOLLOWUP_WEB = {
    'src/BigBrain.Web/src/media-search/AudiobookSearch.test.tsx',
    'src/BigBrain.Web/src/media-search/AudiobookSearch.tsx',
    'src/BigBrain.Web/src/types.ts',
}
MEDIA_KEEP_FINANCE = {
    'src/BigBrain.Api/Finance/EodhdFinanceMarketData.cs',
    'src/BigBrain.Api/Finance/FinanceDataProtection.cs',
}
MEDIA_API = {
    'src/BigBrain.Api/Media/AudiobookAcquisition.cs',
    'src/BigBrain.Api/Media/AudiobookMetadata.cs',
    'src/BigBrain.Api/Media/LibrarrAudiobookAcquisitionProvider.cs',
}
MEDIA_WEB = {
    'src/BigBrain.Web/src/media-search/AudiobookSearch.tsx',
    'src/BigBrain.Web/src/media-search/AudiobookSearch.test.tsx',
    'src/BigBrain.Web/src/types.ts',
}
MEDIA_INPUTS = ('src/', 'Directory.Build.props', 'global.json', '.dockerignore',
                'compose.yaml', 'compose.override.yaml')
SHA = r'[0-9a-f]{40}'
IMAGE = r'sha256:[0-9a-f]{64}'
SDK_VERSION = '10.0.302'
SDK_REPOSITORY = 'mcr.microsoft.com/dotnet/sdk'
RUNTIME_REPOSITORY = 'mcr.microsoft.com/dotnet/aspnet'
RUNTIME_KEYS = ('DOTNET_VERSION', 'ASPNET_VERSION')
BACKUP_IMAGE = 'python@sha256:b658b05ce9c4eb97ec6fc19424818a1f31993659c2b505a532f470e83807815d'
HELPER_HOME = Path('/tmp/bigbrain-standard-backup')
IDENTITY_FIELDS = ('device', 'inode', 'uid', 'gid', 'mode')
NGINX_SOURCE = 'https://github.com/nginx/docker-nginx-unprivileged'
REPOSITORIES = {'git@github.com:T-bear/BigBrain.git', 'https://github.com/T-bear/BigBrain.git',
                'https://github.com/T-bear/BigBrain'}
# Intentionally narrow initial lane. Expansion requires review, never a path-only safety claim.
APP_FILES = {
    'src/BigBrain.Api/MealPlanner/SchoolMealService.cs',
    'src/BigBrain.Api/MealPlanner/MealPlannerStore.SchoolMeals.cs',
    'src/BigBrain.Api/MealPlanner/SchoolMealSourceClient.cs',
    'src/BigBrain.Api/MealPlanner/SchoolMeals.cs',
    'src/BigBrain.Web/src/api.ts',
    'src/BigBrain.Web/src/meal-planner/SchoolLunch.tsx',
    'src/BigBrain.Web/src/meal-planner/SchoolLunch.test.tsx',
}
# These disjoint source trees are copied only by their respective Dockerfiles.
# Other inputs (including root build/config files) remain subject to the shared gate.
# Dockerfile changes themselves are NOT allowed by APP_FILES.
SOURCE_TREES = {
    'api': ('src/BigBrain.Api/', 'src/BigBrain.Modules/', 'src/BigBrain.Sentinel.Contracts/',
            'src/BigBrain.Brain/', 'src/BigBrain.Finance.Hosting/'),
    'web': ('src/BigBrain.Web/',),
}
CONFIG_FIELDS = ('User', 'Cmd', 'Entrypoint', 'WorkingDir', 'Healthcheck', 'StopTimeout', 'StopSignal')
IMAGE_FIELDS = ('User', 'Cmd', 'Entrypoint', 'WorkingDir', 'Env', 'Healthcheck',
                'StopSignal', 'Volumes', 'ExposedPorts', 'Shell', 'OnBuild')
spec = importlib.util.spec_from_file_location('standard_backup', ROOT / 'scripts/approved-ops/backup_support.py')
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


class Blocked(Exception):
    pass


class Uncertain(Blocked):
    """An interrupted Docker mutation may still be running in the daemon."""


def need(value, reason):
    if not value:
        raise Blocked(reason)


def environment_file(value):
    path = Path(value)
    need(path.is_absolute(), 'ComposeEnvironmentMissing')
    backup.no_symlinks(path)
    try:
        info = path.lstat()
    except OSError:
        raise Blocked('ComposeEnvironmentMissing') from None
    if path == Path('/dev/null'):
        need(str(value) == '/dev/null' and stat.S_ISCHR(info.st_mode)
             and info.st_rdev == os.makedev(1, 3), 'ComposeEnvironmentInvalid')
    else:
        need(stat.S_ISREG(info.st_mode), 'ComposeEnvironmentInvalid')
    return path


def command(args, timeout=30, mutation=False, input_data=None):
    # Retain no raw stdout/stderr on failure: Compose/inspect may contain secrets.
    try:
        stream = {'stdin': subprocess.DEVNULL} if input_data is None else {'input': input_data}
        result = subprocess.run(args, cwd=ROOT, **stream,
                                capture_output=True, timeout=timeout, check=False)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        raise Uncertain('CommandInterrupted') if mutation else Blocked('CommandInterrupted') from None
    need(result.returncode == 0, 'CommandFailed')
    return result.stdout


def docker(*args, timeout=30, mutation=False, input_data=None):
    # Fixed local daemon, never a caller-selected context/remote host.
    extra = {} if input_data is None else {'input_data': input_data}
    return command(['docker', '--host', 'unix:///var/run/docker.sock', *args], timeout, mutation, **extra)


def inspect(identifier):
    return json.loads(docker('inspect', identifier))[0]


def image_info(identifier):
    need(re.fullmatch(IMAGE, identifier), 'UnpinnedImage')
    value = json.loads(docker('image', 'inspect', identifier))[0]
    need(value['Id'] == identifier, 'ImageIdentityChanged')
    return value


def fingerprint(c):
    host = copy.deepcopy(c['HostConfig'])
    for key in ('Binds', 'CapAdd', 'CapDrop', 'SecurityOpt', 'GroupAdd'):
        if isinstance(host.get(key), list):
            host[key].sort()
    value = {'config': {k: c['Config'].get(k) for k in CONFIG_FIELDS},
             'env': sorted(c['Config']['Env']), 'host': host,
             'mounts': sorted((m['Type'], m.get('Name'), m['Source'], m['Destination'], m['RW']) for m in c['Mounts']),
             'networks': sorted(c['NetworkSettings']['Networks'])}
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def runtime_versions(env):
    need(isinstance(env, list) and all(isinstance(x, str) and '=' in x for x in env),
         'RuntimeEnvironmentUnknown')
    pairs = [x.split('=', 1) for x in env]
    need(len({k for k, _ in pairs}) == len(pairs), 'RuntimeEnvironmentAmbiguous')
    values = dict(pairs)
    versions = {k: values.get(k, '') for k in RUNTIME_KEYS}
    need(all(re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', v)
             for v in versions.values()) and len(set(versions.values())) == 1,
         'RuntimeVersionInvalid')
    return versions


def runtime_patch(prior, candidate):
    before, after = runtime_versions(prior), runtime_versions(candidate)
    old, new = (tuple(map(int, versions['DOTNET_VERSION'].split('.'))) for versions in (before, after))
    need(old[:2] == new[:2] and new >= old, 'RuntimePatchRequired')
    # Preserve every other entry and its ordering, just like the original image check.
    expected = [x.split('=', 1)[0] + '=' + after[x.split('=', 1)[0]]
                if x.split('=', 1)[0] in RUNTIME_KEYS else x for x in prior]
    need(expected == candidate, 'ImageRuntimeContractChanged')
    return before, after


def healthy(c):
    need(c['State']['Running'] and not c['State']['OOMKilled']
         and c['State'].get('Health', {}).get('Status') == 'healthy', 'NotHealthy')


def http(role, path):
    need((role, path) in {('api', '/health'), ('web', '/'), ('web', '/icons/bigbrain-32.png')}, 'HttpScope')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            raise Blocked('HttpRedirect')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    port = 18080 if role == 'api' else 13000
    with opener.open(f'http://127.0.0.1:{port}{path}', timeout=3) as response:
        need(response.status == 200, 'HttpStatus')
        value = response.read(2 * 1024 * 1024 + 1)
        need(len(value) <= 2 * 1024 * 1024, 'HttpSize')
        return value


def http_health(role):
    if role == 'api':
        http(role, '/health')
    else:
        need(re.search(br'<html[\s>]', http(role, '/'), re.I), 'WebHtml')
        need(http(role, '/icons/bigbrain-32.png').startswith(b'\x89PNG\r\n\x1a\n'), 'WebIcon')


def ci_green(revision):
    value = json.loads(command(['gh', 'api', f'repos/T-bear/BigBrain/commits/{revision}/check-runs?per_page=100']))
    need(value['total_count'] <= 100, 'CiPagination')
    for name in CHECKS:
        runs = [c for c in value['check_runs'] if c['name'] == name and c['app']['slug'] == 'github-actions']
        need(runs and all(c['status'] == 'completed' and c['conclusion'] == 'success' for c in runs), 'CiNotGreen')


def legacy_web_provenance(image):
    """Read only the existing local builder; no tag, supplied receipt or label fallback."""
    prior = image_info(image)
    need(prior['Config'].get('Labels', {}).get('org.opencontainers.image.source') == NGINX_SOURCE,
         'LegacyWebSourceUnknown')
    rows = [json.loads(line) for line in docker('buildx', 'history', 'ls', '--builder', 'default',
            '--no-trunc', '--format', 'json').splitlines()]
    matches = []
    for row in rows:
        if row.get('status') != 'Completed' or 'bigbrain.web' not in row.get('name', '').lower():
            continue
        need(re.fullmatch(r'default/default/[a-z0-9]{25}', row.get('ref', '')), 'BuildRecordLocationUnknown')
        ref = row['ref'].split('/')[-1]
        raw = docker('buildx', 'history', 'inspect', '--builder', 'default', '--format', 'json', ref)
        record = json.loads(raw)
        attachments = record.get('Attachments', [])
        images = [a for a in attachments if a.get('Digest') == image and a.get('Type') in
                  {'application/vnd.oci.image.index.v1+json', 'application/vnd.oci.image.manifest.v1+json'}]
        if not images:
            continue
        need(len(images) == 1 and record.get('Status') == 'completed'
             and record.get('Ref') == ref and record.get('Dockerfile') == 'src/BigBrain.Web/Dockerfile'
             and record.get('VCSRepository') in REPOSITORIES, 'BuildRecordMismatch')
        revision = record.get('VCSRevision', '')
        need(re.fullmatch(SHA, revision), 'BuildRevisionUnknown')
        attestations = [a for a in attachments if a.get('Type') == 'https://slsa.dev/provenance/v1']
        need(len(attestations) == 1 and re.fullmatch(IMAGE, attestations[0].get('Digest', '')), 'BuildProvenanceMissing')
        raw_proof = docker('buildx', 'history', 'inspect', 'attachment', '--builder', 'default',
                           ref, attestations[0]['Digest'])
        proof = json.loads(raw_proof)
        definition, details = proof.get('buildDefinition', {}), proof.get('runDetails', {})
        args = definition.get('externalParameters', {}).get('request', {}).get('root', {}).get('request', {}).get('args', {})
        metadata = details.get('metadata', {})
        vcs = metadata.get('buildkit_metadata', {}).get('vcs', {})
        need(definition.get('buildType') == 'https://github.com/moby/buildkit/blob/master/docs/attestations/slsa-definitions.md'
             and definition.get('externalParameters', {}).get('configSource', {}).get('path') == 'Dockerfile'
             and args.get('vcs:revision') == vcs.get('revision') == revision
             and args.get('vcs:source') == vcs.get('source') == record['VCSRepository']
             and metadata.get('buildkit_completeness', {}).get('request') is True,
             'BuildProvenanceMismatch')
        # Preserve raw builder evidence privately on execute, never print it.
        matches.append({'image': image, 'revision': revision, 'ref': ref,
                        'record': record, 'provenanceDigest': attestations[0]['Digest'], 'provenance': proof})
    need(len(matches) == 1, 'BuildProvenanceAmbiguousOrMissing')
    return matches[0]


def accepted_prior_standard_composite(container):
    """Verify one legacy composite against a private, completed STANDARD receipt."""
    labels = container['Config'].get('Labels', {})
    if labels.get(MEDIA_COMPOSITE_LABEL) != PR103_LEGACY_COMPOSITE:
        return False
    source = labels.get('com.docker.compose.project.config_files', '')
    if not Deployment.standard_release_compose(source):
        return False
    folder = Path(source).parent
    receipt, journal = folder / 'receipt.json', folder / 'journal.jsonl'
    try:
        for file in (receipt, journal):
            backup.no_symlinks(file)
            info = file.lstat()
            if not (stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                    and stat.S_IMODE(info.st_mode) == 0o600):
                return False
        proof = json.loads(receipt.read_text())
        history = [json.loads(line)['phase'] for line in journal.read_text().splitlines()]
        return (history and history[-1] == 'PASS'
                and proof.get('images', {}).get('api') == container['Image']
                and proof.get('revision') == labels.get('org.opencontainers.image.revision'))
    except (OSError, ValueError, KeyError, TypeError, backup.Blocked):
        return False


def finance_ingress_secret(project_directory):
    """Load only an existing private, high-entropy secret; never write/log it."""
    path = project_directory / '.env'
    need(project_directory.is_absolute(), 'FinanceSecretLocation')
    try:
        backup.no_symlinks(path)
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
             and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600,
             'FinanceSecretPermissions')
        with path.open('r', encoding='utf-8') as stream:
            values = [line.rstrip('\r\n').split('=', 1)[1]
                      for line in stream
                      if line.startswith(FINANCE_INGRESS_ENV_KEY + '=')]
    except (OSError, UnicodeError, backup.Blocked):
        raise Blocked('FinanceSecretUnavailable') from None
    need(len(values) == 1 and re.fullmatch(r'[0-9a-f]{64}', values[0]) is not None,
         'FinanceSecretInvalid')
    return values[0]


def private_release_file(path):
    backup.no_symlinks(path)
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
         and stat.S_IMODE(info.st_mode) == 0o600, 'PR129PrivateEvidenceInvalid')
    return path


def pr129_source_contract(revision):
    command(['git', 'merge-base', '--is-ancestor', PR129_SOURCE, revision])
    command(['git', 'merge-base', '--is-ancestor', PR129_BASE, PR129_SOURCE])
    command(['git', 'merge-base', '--is-ancestor', PR129_RUNTIME['web'][1], revision])
    # Only this bounded release implementation may follow the accepted fix.
    paths = set(filter(None, command(['git', 'diff', '--no-renames', '--name-only', '-z',
                                    PR129_SOURCE, revision]).decode().split('\0')))
    if '.github/workflows/ci.yml' in paths:
        # Exact backend-only fetch-depth correction; no general workflow exception.
        need(command(['git', 'rev-parse', revision + ':.github/workflows/ci.yml']).decode().strip()
             == '918dd2768492dac489f889e176febf17c667a946', 'PR129WorkflowChanged')
        paths.remove('.github/workflows/ci.yml')
    need(paths <= {'scripts/deploy-standard.py', 'tests/deployment/test_finance_pr129_release.py',
                   'docs/operations/deployment/README.md'}, 'PR129UnreviewedSource')
    changed = command(['git', 'diff', '--no-renames', '--name-only', '-z',
                       PR129_SOURCE + '^1', PR129_SOURCE, '--', 'src/'])
    need(changed == (PR129_PATH + '\0').encode(), 'PR129DeltaChanged')
    for commit, blob in ((PR129_BASE, PR129_BEFORE), (PR129_SOURCE + '^1', PR129_BEFORE),
                         (PR129_SOURCE, PR129_AFTER)):
        need(command(['git', 'rev-parse', commit + ':' + PR129_PATH]).decode().strip() == blob,
             'PR129BlobPrecondition')


def pr129_provenance(originals):
    for role, (image, revision, config_hash) in PR129_RUNTIME.items():
        old = originals[role]
        labels = old['Config']['Labels']
        prior = image_info(old['Image'])
        need(old['Image'] == image
             and labels.get('org.opencontainers.image.revision') == revision
             and labels.get('com.docker.compose.config-hash') == config_hash
             and prior['Config'].get('Labels', {}).get('org.opencontainers.image.revision') == revision
             and not prior['Config'].get('Labels', {}).get(MEDIA_COMPOSITE_LABEL)
             and (prior.get('Os'), prior.get('Architecture')) == ('linux', 'amd64'),
             'PR129RuntimeBaselineChanged')
    api, web = originals['api'], originals['web']
    need(accepted_prior_standard_composite(api), 'PR129PriorCompositeUnproven')
    need(not web['Config']['Labels'].get(MEDIA_COMPOSITE_LABEL), 'PR129WebCompositeChanged')
    folder = Path(api['Config']['Labels']['com.docker.compose.project.config_files']).parent
    build_path = private_release_file(folder / 'build.json')
    build = json.loads(build_path.read_text())
    tree = command(['git', 'rev-parse', PR129_BASE + '^{tree}']).decode().strip()
    archive_hash = hashlib.sha256(command(['git', 'archive', '--format=tar', PR129_BASE], timeout=120)).hexdigest()
    need(build.get('revision') == PR129_BASE and build.get('tree') == tree
         and build.get('images', {}).get('api') == api['Image']
         and 'mediaSourceComposition' in build and build['mediaSourceComposition'] is None
         and build.get('archiveSha256') == archive_hash
         and backup.digest(private_release_file(folder / 'source.tar')) == archive_hash,
         'PR129PriorSourceUnproven')
    # Reuse the old SDK/runtime digests as well as its sources. No latest-tag upgrade.
    bases = build.get('bases', {})
    selected = {}
    for ref in (SDK_REPOSITORY + ':' + SDK_VERSION, RUNTIME_REPOSITORY + ':10.0'):
        digest = bases.get(ref, '')
        need(re.fullmatch(re.escape(ref.rsplit(':', 1)[0]) + r'@sha256:[0-9a-f]{64}', digest),
             'PR129PriorBaseUnproven')
        selected[ref] = digest
    runtime = build.get('runtime', {})
    need(build.get('sdk', {}).get('version') == SDK_VERSION
         and build['sdk'].get('image') == selected[SDK_REPOSITORY + ':' + SDK_VERSION]
         and runtime.get('image') == api['Image'] and runtime.get('revision') == PR129_BASE
         and runtime.get('base') == selected[RUNTIME_REPOSITORY + ':10.0']
         and runtime.get('dockerfileSha256') == backup.digest(private_release_file(folder / 'api.Dockerfile')),
         'PR129PriorBuildUnproven')
    web_source = web['Config']['Labels'].get('com.docker.compose.project.config_files', '')
    need(Deployment.web_composite_release_compose(web_source), 'PR129WebReceiptMissing')
    web_folder = Path(web_source).parent
    candidate_path = private_release_file(web_folder / 'candidate.json')
    candidate = json.loads(candidate_path.read_text())
    journal = private_release_file(web_folder / 'journal.jsonl').read_text().splitlines()
    need(candidate.get('source') == PR129_RUNTIME['web'][1]
         and candidate.get('candidateImage') == web['Image']
         and journal and json.loads(journal[-1]).get('phase') == 'PASS', 'PR129WebReceiptMismatch')
    return {'sourceBase': PR129_BASE, 'sourceTree': tree, 'archiveSha256': archive_hash,
            'buildReceiptSha256': backup.digest(build_path), 'bases': selected,
            'webReceiptSha256': backup.digest(candidate_path)}


# Fixed source composition, independent of today's runtime observations.
OVERVIEW_SOURCE = '9e58143509b328f0dcf9db501144dfdf8cc1cd5c'
OVERVIEW_API_IMAGE = 'sha256:fd62d9cd6b5a3b9beb66dd42ec717c525dd29270c8cb450aa6221503b798d435'
OVERVIEW_PRIOR_COMPOSITION = 'sha256:adf89c9151d77ebac3a5dddbf1a6366b906980614fd34880715137d8e62558d4'
OVERVIEW_WEB_BASE = PR129_RUNTIME['web'][1]
OVERVIEW_WEB_FILES = {
    'src/api.ts', 'src/types.ts', 'src/styles/modules.css',
    'src/finance/FinanceObservation.tsx', 'src/finance/FinanceObservation.test.tsx',
    'src/finance/FinanceAnalysisResults.tsx', 'src/finance/FinanceAnalysisResults.test.tsx',
    'src/finance/FinanceLearning.tsx', 'src/finance/FinanceLearning.test.tsx',
    'src/finance/financeLearningFixture.ts', 'src/finance/financeLearningTypes.ts',
    'src/finance/financeResultTypes.ts', 'src/finance/useFinanceResultRead.ts',
}
OVERVIEW_BASES = {
    'node:20-alpine': 'node@sha256:fb4cd12c85ee03686f6af5362a0b0d56d50c58a04632e6c0fb8363f609372293',
    'nginxinc/nginx-unprivileged:1.29-alpine': 'nginxinc/nginx-unprivileged@sha256:0c79d56aee561a1d81c63f00eee5fb5fe29279560cdc55e91425133104c7fbe6',
}
# PR139 only, on the owner's already deployed overview. Never build current main wholesale.
OPERATIONAL_SOURCE = '7da989ddcad0c8a5b95be344439512d6000a642e'
OPERATIONAL_RUNTIME = '6c2bce8f61f7b2ce4e3593a18422a5dc8961c947'
OPERATIONAL_BLOBS = {
    'FinanceBacktestStore.cs': ('e33980d974bd4910338351804d06f1c3121b8dd0', 'f53d491ed09884c9674a15c8601c79bc2d9a9a18'),
    'EodhdFinanceMarketData.cs': ('42a7236fd11f28597d5feedf7bf89ac62c4a00f7', '34bf0792ddea2d306cf1f20009dfd58770983e6b'),
    'FinanceEodhdAcquisitionCycle.cs': (None, 'dd195c3bfae833e16a4aa3c28c11552937154364'),
    'FinanceProspectiveCadence.cs': ('be9d213dc3a1940089af90bc2eaa5fa6a240127a', '67315d22c3c55e32fd5dde3ca6447165deb0da56'),
}
OPERATIONAL_CADENCE = '6ed8705bd5b39bab95d1c5fe4c0c36ca6661bc69'
DETERMINISTIC_SCHEDULER = {
    'Finance__ResearchScheduler__Enabled': 'true',
    'Finance__ResearchScheduler__RecurringProgramMode': 'false',
    'Finance__ResearchOperations__MaintenancePaused': 'false',
}


def scheduler_environment(env):
    """Only the three existing scheduler settings; preserve every other value verbatim."""
    keys = {k.replace('__', ':').lower() for k in DETERMINISTIC_SCHEDULER}
    return {**{k: v for k, v in env.items() if k.replace('__', ':').lower() not in keys},
            **DETERMINISTIC_SCHEDULER}


def git_file(revision, path):
    return command(['git', 'show', revision + ':' + path])


def blob_id(value):
    return hashlib.sha1(b'blob ' + str(len(value)).encode() + b'\0' + value).hexdigest()


def overview_changes():
    """Only the learning GET hunk, its implementation, and exact PR134–136 Web blobs."""
    endpoint = 'src/BigBrain.Api/Finance/FinanceEndpoints.cs'
    old = git_file(PR129_BASE, endpoint)
    accepted = git_file(OVERVIEW_SOURCE, endpoint)
    start = b'        endpoints.MapGet("/api/v1/modules/finance/research/learning",'
    anchor = b'        endpoints.MapGet("/api/v1/modules/finance/research/autonomous/runs",'
    need(accepted.count(start) == accepted.count(anchor) == old.count(anchor) == 1,
         'OverviewEndpointContractChanged')
    addition = accepted[accepted.index(start):accepted.index(anchor)]
    need(addition.count(b'\n') == 10 and start not in old, 'OverviewEndpointContractChanged')
    yield endpoint, old, old.replace(anchor, addition + anchor)
    path = 'src/BigBrain.Api/Finance/FinanceLearningOverview.cs'
    need(not command(['git', 'ls-tree', PR129_BASE, '--', path]), 'OverviewSourceAlreadyExists')
    yield path, None, git_file(OVERVIEW_SOURCE, path)
    prefix = 'src/BigBrain.Web/'
    paths = set(filter(None, command(['git', 'diff', '--name-only', '--no-renames', '-z',
                    OVERVIEW_WEB_BASE, OVERVIEW_SOURCE, '--', prefix]).decode().split('\0')))
    need(paths == {prefix + p for p in OVERVIEW_WEB_FILES}, 'OverviewWebDeltaChanged')
    for path in sorted(paths):
        exists = bool(command(['git', 'ls-tree', OVERVIEW_WEB_BASE, '--', path]))
        yield path, git_file(OVERVIEW_WEB_BASE, path) if exists else None, git_file(OVERVIEW_SOURCE, path)


def overview_source_contract(revision):
    need(re.fullmatch(SHA, revision), 'InvalidRevision')
    command(['git', 'merge-base', '--is-ancestor', OVERVIEW_SOURCE, revision])
    # Subsequent documentation/tooling/tests may land; no later source/config enters this release.
    need(not command(['git', 'diff', '--name-only', OVERVIEW_SOURCE, revision, '--',
                      *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']), 'OverviewSourceChanged')
    changes = {p: {'beforeBlob': blob_id(old) if old is not None else None,
                   'afterBlob': blob_id(new)} for p, old, new in overview_changes()}
    dependencies = {}
    shared = ['global.json', 'Directory.Build.props', '.dockerignore']
    api_paths = command(['git', 'ls-tree', '-r', '--name-only', PR129_BASE, '--', 'src/']).decode().splitlines()
    api_paths = [p for p in api_paths if (p.endswith('.csproj') and not p.startswith('src/BigBrain.Web/'))]
    for path in shared + api_paths + ['src/BigBrain.Api/Dockerfile']:
        dependencies[path] = {'source': PR129_BASE, 'blob': blob_id(git_file(PR129_BASE, path))}
    for name in ('package.json', 'package-lock.json', 'Dockerfile', 'nginx.conf'):
        path = 'src/BigBrain.Web/' + name
        dependencies[path] = {'source': OVERVIEW_WEB_BASE, 'blob': blob_id(git_file(OVERVIEW_WEB_BASE, path))}
    return {'dependenciesUnchanged': dependencies,
            'mode': 'finance-research-overview', 'source': OVERVIEW_SOURCE,
            'apiBase': PR129_BASE, 'apiBaselineOverlay': {'path': PR129_PATH, 'blob': PR129_AFTER},
            'webBase': OVERVIEW_WEB_BASE, 'changes': changes}


def operational_changes():
    for name, (before_blob, accepted_blob) in OPERATIONAL_BLOBS.items():
        path = 'src/BigBrain.Api/Finance/' + name
        before = git_file(PR129_BASE, path) if before_blob else None
        accepted = git_file(OPERATIONAL_SOURCE, path)
        need((blob_id(before) if before is not None else None) == before_blob
             and blob_id(accepted) == accepted_blob, 'OperationalBlobChanged')
        after = accepted
        if name == 'FinanceProspectiveCadence.cs':
            old = b'var invalidated = shadow.Invalidated;'
            scalar = b'''var invalidated = Scalar(connection, "SELECT COUNT(*) FROM shadow_predictions WHERE state='Invalidated'");'''
            need(accepted.count(old) == 1 and scalar in before, 'OperationalCadenceChanged')
            after = accepted.replace(old, scalar)
            need(blob_id(after) == OPERATIONAL_CADENCE, 'OperationalCadenceChanged')
        yield path, before, after


def operational_source_contract(revision):
    need(re.fullmatch(SHA, revision), 'InvalidRevision')
    command(['git', 'merge-base', '--is-ancestor', OPERATIONAL_SOURCE, revision])
    need(not command(['git', 'diff', '--name-only', OPERATIONAL_SOURCE, revision, '--',
                      *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']), 'OperationalSourceChanged')
    overview = overview_source_contract(OPERATIONAL_RUNTIME)
    return {'mode': 'finance-operational-api', 'source': OPERATIONAL_SOURCE,
            'overviewRevision': OPERATIONAL_RUNTIME, 'overview': overview,
            'changes': {p: {'beforeBlob': blob_id(old) if old is not None else None,
                           'acceptedBlob': OPERATIONAL_BLOBS[Path(p).name][1],
                           'afterBlob': blob_id(new)} for p, old, new in operational_changes()}}


LATENCY_RUNTIME = 'bc18db1d192181519d3becfac950efd6f1f7491e'
LINEAGE_BASE = 'ac7902f062add7caaeebdb71153516808e1dae42'
LINEAGE_PATH = 'src/BigBrain.Api/Finance/FinanceResearchScheduler.cs'
# One source-only WIKI preview transition from the completed PR143 API.
# Documentation/tests/release tooling may advance; application/build inputs may not.
WIKI_BASE = 'aa5d60cdbd66a78274326a7c87a8e29e7c3411d9'
WIKI_SOURCE = 'a86dddfaaf2445f01debdb73abf16c485d8bf2b6'
WIKI_PATHS = {
    'src/BigBrain.Api/Finance/FinanceBoundedHistoricalResearch.cs': False,
    'src/BigBrain.Api/Finance/FinanceHistoricalResearchCommand.cs': True,
    'src/BigBrain.Modules/Finance/BoundedHistoricalBacktestLineage.cs': False,
    'src/BigBrain.Modules/Finance/DeterministicBacktesting.cs': True,
}
LATENCY_FILES = ('FinanceBacktestStore.cs', 'FinanceBacktestPersistence.cs',
                 'EodhdFinanceMarketData.cs', 'FinanceReadProjections.cs')
LATENCY_PATHS = {'src/BigBrain.Api/Finance/' + name for name in LATENCY_FILES} | {
    'src/BigBrain.Api/Program.cs', 'src/BigBrain.Api/Finance/FinanceEndpoints.cs'}


def latency_changes(revision, include_lineage=False, include_wiki=False):
    """Overlay only the two reader fixes and their background owner on the deployed composition."""
    previous = {p: new for p, old, new in operational_changes()}
    previous.update({p: new for p, old, new in overview_changes() if p.startswith('src/BigBrain.Api/')})
    for name in LATENCY_FILES:
        path = 'src/BigBrain.Api/Finance/' + name
        before = None if name == 'FinanceReadProjections.cs' else previous.get(path, git_file(PR129_BASE, path))
        if before is not None:
            need(git_file(LATENCY_RUNTIME, path) == before, 'LatencyBaselineChanged')
        yield path, before, git_file(revision, path)
    # Main has unrelated Program/endpoints changes. Transplant exactly the bounded hunks.
    for path in ('src/BigBrain.Api/Program.cs', 'src/BigBrain.Api/Finance/FinanceEndpoints.cs'):
        baseline, candidate = git_file(LATENCY_RUNTIME, path), git_file(revision, path)
        before = previous.get(path, git_file(PR129_BASE, path))
        if path.endswith('Program.cs'):
            anchor = b'        builder.Services.AddHostedService<FinanceBacktestBuildWorker>();'
            addition = b'\n        builder.Services.AddHostedService<FinanceReadProjectionWorker>();'
            need(baseline.count(anchor) == before.count(anchor) == 1
                 and candidate == baseline.replace(anchor, anchor + addition), 'LatencyProgramChanged')
            after = before.replace(anchor, anchor + addition)
        else:
            anchor = b'    public static IEndpointRouteBuilder MapFinanceEndpoints'
            start = b'    internal static IResult ReadProjectionResult<T>'
            need(candidate.count(start) == candidate.count(anchor) == 1, 'LatencyEndpointsChanged')
            helper = candidate[candidate.index(start):candidate.index(anchor)]
            def apply(value):
                value = value.replace(anchor, helper + anchor)
                value = value.replace(b'Results.Json(reader.GetSnapshot(), JsonOptions));',
                                      b'ReadProjectionResult(() => reader.GetSnapshot()));', 1)
                return value.replace(b'Results.Json(reader.GetCatalog(), JsonOptions));',
                                     b'ReadProjectionResult(() => reader.GetCatalog()));', 1)
            need(apply(baseline) == candidate, 'LatencyEndpointsChanged')
            after = apply(before)
        yield path, before, after

    if include_lineage:
        before = git_file(LINEAGE_BASE, LINEAGE_PATH)
        need(before == git_file(PR129_BASE, LINEAGE_PATH), 'LineageBaselineChanged')
        yield LINEAGE_PATH, before, git_file(revision, LINEAGE_PATH)

    if include_wiki:
        for path, existed in WIKI_PATHS.items():
            before = git_file(WIKI_BASE, path) if existed else None
            if existed:
                need(before == git_file(PR129_BASE, path), 'WikiBaselineChanged')
            yield path, before, git_file(WIKI_SOURCE, path)


# This transition keeps the stored schema at 99 and adds the rollback reader.
SCHEMA_COMPAT_BASE = 'd2368654baaf5db0e63055bd8cbafabb8ce9ff31'
SCHEMA_COMPAT_BLOBS = {
    'src/BigBrain.Api/Finance/EodhdFinanceMarketData.cs': {
        'beforeBlob': 'dd7996fea1b562b1ce53ae506fca8e2953521c52',
        'afterBlob': '345263d6dfbaad440a3fb8ff0d98301153d786c6',
    },
    'src/BigBrain.Api/Finance/FinanceEodhdAcquisitionCycle.cs': {
        'beforeBlob': 'dd195c3bfae833e16a4aa3c28c11552937154364',
        'afterBlob': '47debd1dae74d5ab5ad6c87fd4dfc0b4f84abe10',
    },
    'src/BigBrain.Api/Finance/FinanceFiniteResearchSession.cs': {
        'beforeBlob': 'ad6388930df1182df6648e8d603bd062bfabdcde',
        'afterBlob': '74ec1fee98f611811d1007b48d088254c891eee5',
    },
    'src/BigBrain.Api/Finance/FinanceLearningLedger.cs': {
        'beforeBlob': 'c888f841bbc6374e9aea7e3811821495722f6782',
        'afterBlob': '27968e36c70bcbe017b188ff37af1197d4066a73',
    },
    'src/BigBrain.Api/Finance/FinanceMarketObservations.cs': {
        'beforeBlob': 'cc4c6423ca4ba828fcc2843e08f64888b371df93',
        'afterBlob': '125796b0c164a64ff158abf0acd098c4d0528674',
    },
    'src/BigBrain.Api/Finance/FinanceSchemaCompatibility.cs': {
        'beforeBlob': None,
        'afterBlob': 'aed1171070f66106086d4eef4b8c81dd142ee503',
    },
    'src/BigBrain.Api/Finance/FinanceSchemaMigrations.cs': {
        'beforeBlob': '6f89a4aa4c6693cd2eba2cec6874cf9e40bfefff',
        'afterBlob': '475a8d1ed761802467d73a0dae3c4cca7357e11b',
    },
}


def schema_compatibility_source_plan(revision):
    """Pinned compatibility overlay, without a self-referencing candidate commit."""
    need(re.fullmatch(SHA, revision), 'InvalidRevision')
    command(['git', 'merge-base', '--is-ancestor', SCHEMA_COMPAT_BASE, revision])
    changed = set(command(['git', 'diff', '--name-only', SCHEMA_COMPAT_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == set(SCHEMA_COMPAT_BLOBS), 'SchemaCompatibilitySourceChanged')
    # The deployed API is a composition, not the complete main source tree.
    composed = {p: new for p, old, new in overview_changes() if p.startswith('src/BigBrain.Api/')}
    composed.update({p: new for p, old, new in operational_changes()})
    composed.update({p: new for p, old, new in latency_changes(SCHEMA_COMPAT_BASE, True, True)})
    for path, spec in SCHEMA_COMPAT_BLOBS.items():
        if spec['beforeBlob'] is None:
            need(not command(['git', 'ls-tree', SCHEMA_COMPAT_BASE, '--', path]), 'SchemaCompatibilityBaselineChanged')
        else:
            before = composed[path] if path in composed else git_file(PR129_BASE, path)
            need(blob_id(before) == spec['beforeBlob']
                 == blob_id(git_file(SCHEMA_COMPAT_BASE, path)), 'SchemaCompatibilityBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'SchemaCompatibilityBlobChanged')
    return {'mode': 'finance-schema100-compatibility-api', 'priorRevision': SCHEMA_COMPAT_BASE,
            'changes': copy.deepcopy(SCHEMA_COMPAT_BLOBS), 'settings': 'unchanged', 'roles': ['api']}


CORPORATE_ACTION_BASE = '8c69b190798609b9daf6ab2e683b46456ad66b9f'
CORPORATE_ACTION_WIKI_BASE = 'f18d827b50a8be0aef952fc2186fe1e520c30309'
CORPORATE_ACTION_ALPACA_BASE = '4b5fd5ba5cd0b8f23c5deaa29f5c869acd89cd2d'
CORPORATE_ACTION_EQUITY_BASE = '7d7eb378f308a8e57f5c3dce20b79803750b917c'
CORPORATE_ACTION_DECEMBER_BASE = 'aaca9df06350605a337efbd0e195a501ec668bc7'
CORPORATE_ACTION_ALPHABET_BASE = '1aaada09aa620f70cacb2db8c47ea4543a43da71'
CORPORATE_ACTION_H15_BASE = '3dd24f16b662c9585382f5630fd9567d46f8cc73'
CORPORATE_ACTION_ACTIVE_RECOVERY_BASE = '75bdd78d0373c057ff5f4efc4cd80c0faabc5491'
CORPORATE_ACTION_REGIME_HOLD_BASE = '4b1a36350d3c5e27805dd37fb47a032796dd40af'
CORPORATE_ACTION_AUTHORITY_BASE = 'b7927246951b601221cdcc7b6fd98a7903f55ef7'
CORPORATE_ACTION_RELEASED_BASE = '19c3f772adc6ab15062ffcebad1977aaca2fb735'
CORPORATE_ACTION_GOVINFO_BASE = 'a5bc629e6eeb0baea76007e17fc1bf838d3590e3'
CORPORATE_ACTION_ALPACA_PROXY_BASE = 'e6efca192f6a63813e1470173da36af045599c7a'
CORPORATE_ACTION_JPM_XOM_BASE = '85c60c2ca0c7117c9324ec68b598a9ef594c38f6'
CORPORATE_ACTION_JNJ_BASE = '5a21a7e80d7af14a6cb82629c1f892212216b168'
CORPORATE_ACTION_CURRENT_BASE = '3154308fc79fc518708e705031eaeb95a5f28816'
CORPORATE_ACTION_BLOBS = {
    'src/BigBrain.Api/Finance/EodhdCorporateActions.cs': {
        'beforeBlob': None, 'afterBlob': '230f0c87077951fe9b1965fac89f81474971fd98'},
    'src/BigBrain.Api/Finance/EodhdFinanceMarketData.cs': {
        'beforeBlob': '345263d6dfbaad440a3fb8ff0d98301153d786c6',
        'afterBlob': '11ff402baa6f2b57c8d017342a91e9e1efd1e00f'},
    'src/BigBrain.Api/Finance/FinanceEodhdAcquisitionCycle.cs': {
        'beforeBlob': '47debd1dae74d5ab5ad6c87fd4dfc0b4f84abe10',
        'afterBlob': 'ce0130bc8ff6a781bfd277b4bc74dd0944583f5a'},
    'src/BigBrain.Api/Finance/FinanceSchemaMigrations.cs': {
        'beforeBlob': '475a8d1ed761802467d73a0dae3c4cca7357e11b',
        'afterBlob': 'f194e15c41e0b202d17d0d31e3c2c5310ed77331'},
}


def corporate_action_source_plan(revision):
    """Git-only preparation; disabled acquisition still installs schema 100 at startup."""
    need(re.fullmatch(SHA, revision), 'InvalidRevision')
    command(['git', 'merge-base', '--is-ancestor', CORPORATE_ACTION_BASE, revision])
    # Retain the published pre-WIKI checkpoint proof while accepting the exact later composition.
    paths = command(['git', 'diff', '--name-only', CORPORATE_ACTION_BASE, revision, '--',
                     *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines()
    with_wiki = 'src/BigBrain.Api/Finance/FinanceWikiResearchScheduler.cs' in paths
    with_alpaca = 'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearchCommand.cs' in paths
    with_equity = 'src/BigBrain.Api/Finance/AlpacaHistoricalResearchScope.cs' in paths
    newer_base = CORPORATE_ACTION_REGIME_HOLD_BASE
    if command(['git', 'merge-base', CORPORATE_ACTION_AUTHORITY_BASE, revision]).decode().strip() == CORPORATE_ACTION_AUTHORITY_BASE:
        base = CORPORATE_ACTION_AUTHORITY_BASE
    elif command(['git', 'merge-base', newer_base, revision]).decode().strip() == newer_base:
        base = newer_base
    elif command(['git', 'merge-base', CORPORATE_ACTION_ACTIVE_RECOVERY_BASE, revision]).decode().strip() == CORPORATE_ACTION_ACTIVE_RECOVERY_BASE:
        base = CORPORATE_ACTION_ACTIVE_RECOVERY_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_H15_BASE, revision]).decode().strip() == CORPORATE_ACTION_H15_BASE:
        base = CORPORATE_ACTION_H15_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_ALPHABET_BASE, revision]).decode().strip() == CORPORATE_ACTION_ALPHABET_BASE:
        base = CORPORATE_ACTION_ALPHABET_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_RELEASED_BASE, revision]).decode().strip() == CORPORATE_ACTION_RELEASED_BASE:
        base = CORPORATE_ACTION_RELEASED_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_GOVINFO_BASE, revision]).decode().strip() == CORPORATE_ACTION_GOVINFO_BASE:
        base = CORPORATE_ACTION_GOVINFO_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_ALPACA_PROXY_BASE, revision]).decode().strip() == CORPORATE_ACTION_ALPACA_PROXY_BASE:
        base = CORPORATE_ACTION_ALPACA_PROXY_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_JPM_XOM_BASE, revision]).decode().strip() == CORPORATE_ACTION_JPM_XOM_BASE:
        base = CORPORATE_ACTION_JPM_XOM_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_JNJ_BASE, revision]).decode().strip() == CORPORATE_ACTION_JNJ_BASE:
        base = CORPORATE_ACTION_JNJ_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_CURRENT_BASE, revision]).decode().strip() == CORPORATE_ACTION_CURRENT_BASE:
        base = CORPORATE_ACTION_CURRENT_BASE
    elif command(['git', 'merge-base', AAPL_SPLIT_BASE, revision]).decode().strip() == AAPL_SPLIT_BASE:
        base = AAPL_SPLIT_BASE
    elif command(['git', 'merge-base', CORPORATE_ACTION_DECEMBER_BASE, revision]).decode().strip() == CORPORATE_ACTION_DECEMBER_BASE:
        base = CORPORATE_ACTION_DECEMBER_BASE
    else:
        base = (CORPORATE_ACTION_EQUITY_BASE if with_equity else CORPORATE_ACTION_ALPACA_BASE if with_alpaca
                else CORPORATE_ACTION_WIKI_BASE if with_wiki else CORPORATE_ACTION_BASE)
    command(['git', 'merge-base', '--is-ancestor', base, revision])
    baseline = latency_source_contract(base)
    compatibility = baseline
    while 'priorSourcePlan' in compatibility:
        compatibility = compatibility['priorSourcePlan']
    changed = set(command(['git', 'diff', '--name-only', base, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == set(CORPORATE_ACTION_BLOBS), 'CorporateActionSourceChanged')
    for path, spec in CORPORATE_ACTION_BLOBS.items():
        entry = command(['git', 'ls-tree', revision, '--', path]).decode().strip()
        need(entry == '100644 blob ' + spec['afterBlob'] + '\t' + path, 'CorporateActionBlobChanged')
        if spec['beforeBlob'] is None:
            need(not command(['git', 'ls-tree', base, '--', path]),
                 'CorporateActionBaselineChanged')
        else:
            # The compatibility contract already proves these deployed overlay blobs.
            need(compatibility['changes'][path]['afterBlob'] == spec['beforeBlob']
                 and blob_id(git_file(base, path)) == spec['beforeBlob'],
                 'CorporateActionBaselineChanged')
    return {'mode': 'finance-corporate-actions-source-only', 'revision': revision,
            'priorRevision': base, 'priorSourcePlan': baseline,
            'changes': copy.deepcopy(CORPORATE_ACTION_BLOBS), 'roles': ['api'],
            'settings': 'unchanged', 'runtimeSettings': {}, 'executeSupported': False,
            'schemaTransition': {'before': 99, 'after': 100},
            'runtimeProof': 'NOT_CHECKED', 'financeSnapshotRestoreProof': 'NOT_CHECKED'}


CORPORATE_ACTION_RECOVERY_SHA256 = '5bf19006fbb9bac3fc4432d61c4e2209898dca3671d03a82c4b814fc5d67f15b'


def qualified_corporate_action_plan(revision, recovery):
    """Bind the existing isolated PR145 proof without opening a deployment path."""
    plan = corporate_action_source_plan(revision)
    predecessors = {CORPORATE_ACTION_REGIME_HOLD_BASE: 'finance-regime-source-hold-api',
                    CORPORATE_ACTION_AUTHORITY_BASE: 'finance-authority-recovery-api'}
    need(plan['priorRevision'] in predecessors
         and plan['priorSourcePlan']['mode'] == predecessors[plan['priorRevision']],
         'CorporateActionApprovedPredecessorRequired')
    backup.no_symlinks(recovery)
    info = recovery.stat()
    need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
         and stat.S_IMODE(info.st_mode) == 0o700, 'CorporateActionRecoveryDirectoryInvalid')

    def evidence(name):
        path = private_release_file(recovery / name)
        need(path.stat().st_size <= 16_384, 'CorporateActionRecoveryReceiptInvalid')
        return path.read_text()

    def database_identity():
        path = private_release_file(recovery / 'stage.db')
        info = path.stat()
        need(info.st_nlink == 1, 'CorporateActionRecoveryDatabaseInvalid')
        for suffix in ('-wal', '-shm', '-journal'):
            sidecar = recovery / (path.name + suffix)
            need(not sidecar.exists() and not sidecar.is_symlink(),
                 'CorporateActionRecoverySidecarPresent')
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns

    expected = evidence('schema99.sha256').strip()
    need(expected == CORPORATE_ACTION_RECOVERY_SHA256, 'CorporateActionRecoveryDigestChanged')
    installed = json.loads(evidence('installed.json'))
    need(installed['schema'] == 99 and installed['productionReconciled'] is False,
         'CorporateActionRecoveryReceiptInvalid')
    original = json.loads(evidence('schema99-evidence.json'))
    need(original == json.loads(evidence('schema99-copy-evidence.json'))
         == json.loads(evidence('schema100-evidence.json'))
         and original['counts']['backtest_runs'] == installed['tableCounts']['backtest_runs']
         and original['counts']['macro_observations'] == installed['tableCounts']['macro_observations'],
         'CorporateActionRecoveryCountsChanged')
    for receipt in ('migrated-evidence.json', 'reopen-evidence.json'):
        need(json.loads(evidence(receipt))['CurrentVersion'] == 100,
             'CorporateActionRecoverySchemaChanged')

    identity = database_identity()
    need(backup.digest(recovery / 'stage.db') == expected and database_identity() == identity,
         'CorporateActionRecoveryDigestChanged')
    plan['isolatedRecovery'] = {'sha256': expected, 'bytes': identity[2],
                                'schema': 99, 'evidenceCounts': original['counts']}
    plan['productionPrerequisites'] = {
        'predecessorInService': 'PENDING',
        'sevenGovInfoNativeMetadataReconciliation': 'REQUIRED',
        'verifiedWriterStopAndLeaseDisposition': 'REQUIRED',
        'finalReconciliation': 'REQUIRED',
        'separateOwnerApproval': 'REQUIRED',
    }
    plan['isolatedRecovery']['scope'] = 'historical-2026-12-26-not-final-production-reconciliation'
    plan['rollback'] = {'database': 'same-active-schema-100', 'preserveSqliteRecoveryFiles': True}
    return plan


WIKI_SCHEDULER_BASE = '8c69b190798609b9daf6ab2e683b46456ad66b9f'
WIKI_SCHEDULER_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceBoundedHistoricalResearch.cs': {'beforeBlob': '4fa9f3afe71ff9b4b33b3ed2ca4edcb0de9a50a3', 'afterBlob': '212fb25b154ac4b8f9487f1e29b2b23c8dd95197'},
    'src/BigBrain.Api/Finance/FinanceLearningOverview.cs': {'beforeBlob': '3ac53c2badd5993f5dce14612e918bf171d0db1d', 'afterBlob': '1c568c9d29526bbc971d74577b1c68db5a6b5bdb'},
    'src/BigBrain.Api/Finance/FinanceResearchScheduler.cs': {'beforeBlob': '7303521ad96980a2c309a2872d3bf37702b89492', 'afterBlob': 'a265dae810b1d2976a8fbe619c73d4f1e500f8a4'},
    'src/BigBrain.Api/Finance/FinanceWikiResearchScheduler.cs': {'beforeBlob': None, 'afterBlob': '98bf29525d12f23b367b4299d55ca4f5dc54b974'},
}
WIKI_SCHEDULER_SETTINGS = {
    'Finance__ResearchScheduler__WikiHistorical__Enabled': 'true',
    'Finance__ResearchScheduler__WikiHistorical__AsOfUtc': '2026-12-03T10:40:00.0000000+00:00',
    'Finance__ResearchScheduler__WikiHistorical__SnapshotChecksum':
        'sha256:ad5db63d5996463ea4ce23a9c28fe53e14aadcd137616dce6267f9bf997c405e',
}


def wiki_scheduler_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', WIKI_SCHEDULER_BASE, revision])
    prior = schema_compatibility_source_plan(WIKI_SCHEDULER_BASE)
    changed = set(command(['git', 'diff', '--name-only', WIKI_SCHEDULER_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == WIKI_SCHEDULER_BLOBS.keys(), 'WikiSchedulerSourceChanged')
    for path, spec in WIKI_SCHEDULER_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', WIKI_SCHEDULER_BASE, '--', path]), 'WikiSchedulerBaselineChanged')
        else:
            need(blob_id(git_file(WIKI_SCHEDULER_BASE, path)) == before, 'WikiSchedulerBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'WikiSchedulerBlobChanged')
    return {'mode': 'finance-wiki-scheduled-research-api', 'priorRevision': WIKI_SCHEDULER_BASE,
            'changes': copy.deepcopy(WIKI_SCHEDULER_BLOBS), 'roles': ['api'],
            'runtimeSettings': WIKI_SCHEDULER_SETTINGS.copy(), 'priorSourcePlan': prior}


def wiki_scheduler_environment(env):
    keys = {key.lower(): key for key in WIKI_SCHEDULER_SETTINGS}
    need(all(key.lower() not in keys or value == WIKI_SCHEDULER_SETTINGS[keys[key.lower()]]
             for key, value in env.items()), 'WikiSchedulerSettingsChanged')
    return {**env, **WIKI_SCHEDULER_SETTINGS}


ALPACA_HISTORICAL_BASE = 'f18d827b50a8be0aef952fc2186fe1e520c30309'
ALPACA_HISTORICAL_BLOBS = {
    'src/BigBrain.Api/Finance/AlpacaHistoricalResearchIntake.cs': {'beforeBlob': None, 'afterBlob': '0c1c55cfde10cfc2f8d4a3070e793fc2ff339f0d'},
    'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearch.cs': {'beforeBlob': None, 'afterBlob': 'dc089d4e3a5cb3d9ccdbbbea5575e6782a3321e5'},
    'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearchCommand.cs': {'beforeBlob': None, 'afterBlob': 'd48e743c9e72292a9b3a472617ed73fdde576487'},
    'src/BigBrain.Api/Finance/FinanceDatasetIntake.cs': {'beforeBlob': 'e2fc629225e59998ca51b4be2527aa4f5445b878', 'afterBlob': '5d73d1f63aafa1d0c300d41e5f4e15df592ce367'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs': {'beforeBlob': 'dd3dc413d3c3a8caf2e31ee79fc5b0f5335708b2', 'afterBlob': '2cd49dccc607e6b7a80e2233e0620ab4deb999a8'},
    'src/BigBrain.Api/Program.cs': {'beforeBlob': '54bd2f78ac31ffd19a47bae91327f87212046dbf', 'afterBlob': '52619c22e5488c9bb93e0b86ccf9e3e2a1649035'},
}

def alpaca_historical_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', ALPACA_HISTORICAL_BASE, revision])
    prior = wiki_scheduler_source_plan(ALPACA_HISTORICAL_BASE)
    changed = set(command(['git', 'diff', '--name-only', ALPACA_HISTORICAL_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == ALPACA_HISTORICAL_BLOBS.keys(), 'AlpacaHistoricalSourceChanged')
    for path, spec in ALPACA_HISTORICAL_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', ALPACA_HISTORICAL_BASE, '--', path]), 'AlpacaHistoricalBaselineChanged')
        else:
            need(blob_id(git_file(ALPACA_HISTORICAL_BASE, path)) == before, 'AlpacaHistoricalBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'AlpacaHistoricalBlobChanged')
    return {'mode': 'finance-alpaca-historical-research-api', 'priorRevision': ALPACA_HISTORICAL_BASE,
            'changes': copy.deepcopy(ALPACA_HISTORICAL_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


ALPACA_EQUITY_BASE = '4b5fd5ba5cd0b8f23c5deaa29f5c869acd89cd2d'
ALPACA_EQUITY_BLOBS = {
    'src/BigBrain.Api/Finance/AlpacaHistoricalResearchIntake.cs': {'beforeBlob': '0c1c55cfde10cfc2f8d4a3070e793fc2ff339f0d', 'afterBlob': '463ddbd47608f55572ad21904ce18daa29bbbe93'},
    'src/BigBrain.Api/Finance/AlpacaHistoricalResearchScope.cs': {'beforeBlob': None, 'afterBlob': 'd0fb327f34add4e8f71a16f96aa83c920feef1e8'},
    'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearch.cs': {'beforeBlob': 'dc089d4e3a5cb3d9ccdbbbea5575e6782a3321e5', 'afterBlob': 'bfc7f0442533a6161a06403f356a193a15bda379'},
    'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearchCommand.cs': {'beforeBlob': 'd48e743c9e72292a9b3a472617ed73fdde576487', 'afterBlob': '0d57c2b2f7e07d92a0721fc127c250f4c78a0f29'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs': {'beforeBlob': '2cd49dccc607e6b7a80e2233e0620ab4deb999a8', 'afterBlob': '7b51ba9e8f24d524ca4113ed064f83a531994f65'},
}

def alpaca_equity_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', ALPACA_EQUITY_BASE, revision])
    prior = alpaca_historical_source_plan(ALPACA_EQUITY_BASE)
    changed = set(command(['git', 'diff', '--name-only', ALPACA_EQUITY_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == ALPACA_EQUITY_BLOBS.keys(), 'AlpacaEquitySourceChanged')
    for path, spec in ALPACA_EQUITY_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', ALPACA_EQUITY_BASE, '--', path]), 'AlpacaEquityBaselineChanged')
        else:
            need(blob_id(git_file(ALPACA_EQUITY_BASE, path)) == before, 'AlpacaEquityBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'AlpacaEquityBlobChanged')
    return {'mode': 'finance-alpaca-equity-research-api', 'priorRevision': ALPACA_EQUITY_BASE,
            'changes': copy.deepcopy(ALPACA_EQUITY_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


MSFT_DIVIDEND_BASE = '7d7eb378f308a8e57f5c3dce20b79803750b917c'
MSFT_DIVIDEND_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceDatasetQuarantine.cs': {'beforeBlob': '4878e16fd56c78b2cd74cbd7687a53c9d127189e', 'afterBlob': 'beff9b49668f56fc3eaf0800621751bec19f0a46'},
    'src/BigBrain.Api/Finance/FinanceMsftDividendReplay.cs': {'beforeBlob': None, 'afterBlob': 'f44e133be9299dfd1483009b51bfa70900761c97'},
    'src/BigBrain.Api/Finance/FinanceResearchCampaigns.cs': {'beforeBlob': '2a0e13d368fce1486d55a8692ad77082ae9b830d', 'afterBlob': '531dafe77c9a518a99450ec702e7d5ca48e51535'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs': {'beforeBlob': '7b51ba9e8f24d524ca4113ed064f83a531994f65', 'afterBlob': 'e8b8e6185d31662d45342566217174de61e1f3bb'},
    'src/BigBrain.Api/Program.cs': {'beforeBlob': '52619c22e5488c9bb93e0b86ccf9e3e2a1649035', 'afterBlob': '34ffdfde71f57d1412be3a42eda8df04449553b7'},
    'src/BigBrain.Modules/Finance/BacktestCashDividends.cs': {'beforeBlob': None, 'afterBlob': '6f79efc5680f3d284ec6282ad27222eab21f5f3d'},
    'src/BigBrain.Modules/Finance/DeterministicBacktesting.cs': {'beforeBlob': '1433ca27c1b5862aa19561e0a767ad306076ca48', 'afterBlob': 'bfe9b9b1a616818740c6b1ac5ceebfa9a1b8033b'},
}

def msft_dividend_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', MSFT_DIVIDEND_BASE, revision])
    prior = alpaca_equity_source_plan(MSFT_DIVIDEND_BASE)
    changed = set(command(['git', 'diff', '--name-only', MSFT_DIVIDEND_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == MSFT_DIVIDEND_BLOBS.keys(), 'MsftDividendSourceChanged')
    for path, spec in MSFT_DIVIDEND_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', MSFT_DIVIDEND_BASE, '--', path]), 'MsftDividendBaselineChanged')
        else:
            need(blob_id(git_file(MSFT_DIVIDEND_BASE, path)) == before, 'MsftDividendBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'MsftDividendBlobChanged')
    return {'mode': 'finance-msft-dividend-research-api', 'priorRevision': MSFT_DIVIDEND_BASE,
            'changes': copy.deepcopy(MSFT_DIVIDEND_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


ETF_SCHEDULER_BASE = 'fe3518fcd28abd32dc2fbab303a519db79ab8d0d'
ETF_SCHEDULER_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceEndpoints.cs': {'beforeBlob': '1650a1ee6cf3cfac694be46e764bf79939d5cc1e', 'afterBlob': '7c78bd8adb8a167cec7ac0e98de4589a2ce112ad'},
    'src/BigBrain.Api/Finance/FinanceEtfHistoricalResearch.cs': {'beforeBlob': None, 'afterBlob': '0631aa4905c229a2b36e81d38a91ccf3f16e666d'},
    'src/BigBrain.Api/Finance/FinanceEtfResearchScheduler.cs': {'beforeBlob': None, 'afterBlob': '850a42e3206a3da5c1fc09d1c3b38d6615a5ce0e'},
    'src/BigBrain.Api/Finance/FinanceLearningOverview.cs': {'beforeBlob': '1c568c9d29526bbc971d74577b1c68db5a6b5bdb', 'afterBlob': 'aead5a5fa29dc52b87822a9a536b3563eb3fbf87'},
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': '8fc2d8dd83a4ce2d63edb1b6ca6d4dd53c025ec1', 'afterBlob': 'aa70366a250dc80ccd0e32cddda2a156fedab860'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs': {'beforeBlob': 'e8b8e6185d31662d45342566217174de61e1f3bb', 'afterBlob': 'a3c72dc8e5206fc6ec4104f4c0859ec804558848'},
    'src/BigBrain.Api/Finance/FinanceResearchOperations.cs': {'beforeBlob': '62870b8c3836779ec59c1de70d620a8a1f174f9f', 'afterBlob': '049795bc24f4b9f89a77c4ed26e9f104a20afdc6'},
    'src/BigBrain.Api/Finance/FinanceResearchScheduler.cs': {'beforeBlob': 'a265dae810b1d2976a8fbe619c73d4f1e500f8a4', 'afterBlob': '9943e57ab040709256a814309262d4708709226b'},
    'src/BigBrain.Api/Program.cs': {'beforeBlob': '34ffdfde71f57d1412be3a42eda8df04449553b7', 'afterBlob': '99e00894962b09a49037ce2ecc169ba8f735a2ae'},
    'src/BigBrain.Modules/Finance/DeterministicBacktesting.cs': {'beforeBlob': 'bfe9b9b1a616818740c6b1ac5ceebfa9a1b8033b', 'afterBlob': '3d119f211c05b41cfa2f6a2586b962506d2a93c6'},
    'src/BigBrain.Modules/Finance/EtfHistoricalReplayCalendar.cs': {'beforeBlob': None, 'afterBlob': 'f6fcb85ae0da140f6f5aec347e17e5e0f4be59ee'},
    'src/BigBrain.Modules/Finance/MacroResearch.cs': {'beforeBlob': 'a77b2bea687b73218d3f5ebdff6e972912564a21', 'afterBlob': '9bfcefc9e9f9bd56957db3338f80699f12d7b5e9'},
}

ETF_REGIME_PATH = 'src/BigBrain.Api/Finance/FinanceEndpoints.cs'
ETF_REGIME_RUNTIME_BEFORE = 'f8324ce6a953731a99c9b6e3a3e2c3c098747500'

ETF_SCHEDULER_SETTINGS = {
    'Finance__ResearchScheduler__EtfHistorical__Enabled': 'true',
    'Finance__ResearchScheduler__EtfHistorical__AsOfUtc': '2026-12-11T17:30:00.0000000+00:00',
    'Finance__ResearchScheduler__EtfHistorical__RevisionSetChecksum':
        'sha256:63d5408ef48722e42ca89f0fa3b4c2b1952ebce3d2facada46b638db1b8241ff',
}


def etf_scheduler_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', ETF_SCHEDULER_BASE, revision])
    prior = msft_dividend_source_plan(ETF_SCHEDULER_BASE)
    changed = set(command(['git', 'diff', '--name-only', ETF_SCHEDULER_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == ETF_SCHEDULER_BLOBS.keys(), 'EtfSchedulerSourceChanged')
    for path, spec in ETF_SCHEDULER_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', ETF_SCHEDULER_BASE, '--', path]), 'EtfSchedulerBaselineChanged')
        else:
            need(blob_id(git_file(ETF_SCHEDULER_BASE, path)) == before, 'EtfSchedulerBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'EtfSchedulerBlobChanged')
    return {'mode': 'finance-etf-scheduled-research-api', 'priorRevision': ETF_SCHEDULER_BASE,
            'changes': copy.deepcopy(ETF_SCHEDULER_BLOBS), 'roles': ['api'],
            'runtimeSettings': ETF_SCHEDULER_SETTINGS.copy(), 'priorSourcePlan': prior}


def etf_scheduler_environment(env):
    keys = {key.lower(): key for key in ETF_SCHEDULER_SETTINGS}
    need(all(key.lower() not in keys or value == ETF_SCHEDULER_SETTINGS[keys[key.lower()]]
             for key, value in env.items()), 'EtfSchedulerSettingsChanged')
    return {**env, **ETF_SCHEDULER_SETTINGS}


GBP_FX_BASE = '06acd29b1a559d7b1b509842ad2c49e3582acb48'
GBP_FX_BLOBS = {
    'src/BigBrain.Api/Finance/EuropeanMacroProviders.cs': {'beforeBlob': '67a95061c9f8a2e8d33a891a4d08ad6885808667', 'afterBlob': 'ba2a33ea81e0e9815a8e925486bd9aeea3acf4d1'},
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': 'aa70366a250dc80ccd0e32cddda2a156fedab860', 'afterBlob': 'c11b9136c28aacae1e27341d44ce4d7e27741769'},
    'src/BigBrain.Modules/Finance/MacroResearch.cs': {'beforeBlob': '9bfcefc9e9f9bd56957db3338f80699f12d7b5e9', 'afterBlob': '93b42946f2b1f398eed5a56f9138148cddb9199b'},
}

def gbp_fx_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', GBP_FX_BASE, revision])
    prior = etf_scheduler_source_plan(GBP_FX_BASE)
    changed = set(command(['git', 'diff', '--name-only', GBP_FX_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == GBP_FX_BLOBS.keys(), 'GbpFxSourceChanged')
    for path, spec in GBP_FX_BLOBS.items():
        need(blob_id(git_file(GBP_FX_BASE, path)) == spec['beforeBlob'], 'GbpFxBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'GbpFxBlobChanged')
    return {'mode': 'finance-riksbank-gbp-fx-api', 'priorRevision': GBP_FX_BASE,
            'changes': copy.deepcopy(GBP_FX_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


WIKI_GOOG_BASE = '2bd6de18a39742bb5470cf8d11f7e62c34472007'
WIKI_GOOG_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceDatasetIntake.cs': {'beforeBlob': '5d73d1f63aafa1d0c300d41e5f4e15df592ce367', 'afterBlob': '2303c119203198b23fa31f873c5c321991e8dc0e'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs': {'beforeBlob': 'a3c72dc8e5206fc6ec4104f4c0859ec804558848', 'afterBlob': 'b631ce82371139af1cc8f740b12b022eed63033d'},
    'src/BigBrain.Api/Finance/FinanceWikiGoogResearch.cs': {'beforeBlob': None, 'afterBlob': 'a208b008af66a1aeaea50bf2e9fc408130910d33'},
    'src/BigBrain.Api/Finance/WikiGoogResearchIntake.cs': {'beforeBlob': None, 'afterBlob': '8715513172bd15e7e286e7a8ac20b2d807d2c57e'},
    'src/BigBrain.Modules/Finance/CanonicalMarketData.cs': {'beforeBlob': 'a6fb33f4f9446a76a0cddc0eab2fc0e744530c22', 'afterBlob': 'f666f51f77617aff71e475873cc775735f7570cf'},
}

def wiki_goog_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', WIKI_GOOG_BASE, revision])
    prior = gbp_fx_source_plan(WIKI_GOOG_BASE)
    changed = set(command(['git', 'diff', '--name-only', WIKI_GOOG_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == WIKI_GOOG_BLOBS.keys(), 'WikiGoogSourceChanged')
    for path, spec in WIKI_GOOG_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', WIKI_GOOG_BASE, '--', path]), 'WikiGoogBaselineChanged')
        else:
            need(blob_id(git_file(WIKI_GOOG_BASE, path)) == before, 'WikiGoogBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'WikiGoogBlobChanged')
    return {'mode': 'finance-wiki-goog-research-api', 'priorRevision': WIKI_GOOG_BASE,
            'changes': copy.deepcopy(WIKI_GOOG_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


DIVIDEND_SETTLEMENT_BASE = '17729e3c4a7dec4c35190558be770a293f95b89b'
DIVIDEND_SETTLEMENT_PATH = 'src/BigBrain.Modules/Finance/BacktestCashDividends.cs'
DIVIDEND_SETTLEMENT_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceMsftDividendReplay.cs': {'beforeBlob': 'f44e133be9299dfd1483009b51bfa70900761c97', 'afterBlob': '3a901952d542396d4f6d5c08f06ad8b65cf9e1b4'},
    'src/BigBrain.Modules/Finance/BacktestCashDividends.cs': {'beforeBlob': '6f79efc5680f3d284ec6282ad27222eab21f5f3d', 'afterBlob': 'b81a894e541ba880a7587f97492cf8e77b9d9003'},
    'src/BigBrain.Modules/Finance/DeterministicBacktesting.cs': {'beforeBlob': '3d119f211c05b41cfa2f6a2586b962506d2a93c6', 'afterBlob': '207f545ed6607e302bf75950ec0477457fb07267'},
}


def dividend_settlement_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', DIVIDEND_SETTLEMENT_BASE, revision])
    prior = wiki_goog_source_plan(DIVIDEND_SETTLEMENT_BASE)
    changed = set(command(['git', 'diff', '--name-only', DIVIDEND_SETTLEMENT_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == DIVIDEND_SETTLEMENT_BLOBS.keys(), 'DividendSettlementSourceChanged')
    for path, spec in DIVIDEND_SETTLEMENT_BLOBS.items():
        need(blob_id(git_file(DIVIDEND_SETTLEMENT_BASE, path)) == spec['beforeBlob'],
             'DividendSettlementBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'DividendSettlementBlobChanged')
    return {'mode': 'finance-dividend-settlement-api', 'priorRevision': DIVIDEND_SETTLEMENT_BASE,
            'changes': copy.deepcopy(DIVIDEND_SETTLEMENT_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


WIKI_GOOG_SUCCESSOR_BASE = 'aaca9df06350605a337efbd0e195a501ec668bc7'
WIKI_GOOG_SUCCESSOR_PATH = 'src/BigBrain.Api/Finance/WikiGoogResearchIntake.cs'
WIKI_GOOG_SUCCESSOR_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceDatasetIntake.cs': {'beforeBlob': '2303c119203198b23fa31f873c5c321991e8dc0e', 'afterBlob': '0a02b30a86ac4b2de9bbf87b76c337967457a479'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs': {'beforeBlob': 'b631ce82371139af1cc8f740b12b022eed63033d', 'afterBlob': 'b5ee81447ca539de231787a6711a5a74bea85aed'},
    'src/BigBrain.Api/Finance/FinanceWikiGoogResearch.cs': {'beforeBlob': 'a208b008af66a1aeaea50bf2e9fc408130910d33', 'afterBlob': 'fd5bd00d054817cf29ab79ff0819bb50ada4e483'},
    'src/BigBrain.Api/Finance/WikiGoogResearchIntake.cs': {'beforeBlob': '8715513172bd15e7e286e7a8ac20b2d807d2c57e', 'afterBlob': '12444fee9b6a0a464b785927444c10676caa7bbe'},
}


def wiki_goog_successor_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', WIKI_GOOG_SUCCESSOR_BASE, revision])
    prior = dividend_settlement_source_plan(WIKI_GOOG_SUCCESSOR_BASE)
    changed = set(command(['git', 'diff', '--name-only', WIKI_GOOG_SUCCESSOR_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == WIKI_GOOG_SUCCESSOR_BLOBS.keys(), 'WikiGoogSuccessorSourceChanged')
    for path, spec in WIKI_GOOG_SUCCESSOR_BLOBS.items():
        need(blob_id(git_file(WIKI_GOOG_SUCCESSOR_BASE, path)) == spec['beforeBlob'], 'WikiGoogSuccessorBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'WikiGoogSuccessorBlobChanged')
    return {'mode': 'finance-wiki-goog-successor-api', 'priorRevision': WIKI_GOOG_SUCCESSOR_BASE,
            'changes': copy.deepcopy(WIKI_GOOG_SUCCESSOR_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


AAPL_SPLIT_BASE = '8bfb535646ee112059dcfe07b8b568099ea131aa'
AAPL_SPLIT_PATH = 'src/BigBrain.Api/Finance/FinanceAaplSplitReplay.cs'
AAPL_SPLIT_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceAaplSplitReplay.cs': {'beforeBlob': None, 'afterBlob': '0300e08b05478b2f23b46ba80fb95ac26e8e6cc3'},
    'src/BigBrain.Api/Finance/FinanceBacktestPersistence.cs': {'beforeBlob': 'bdaff365b9dde22b017c89cb4fa730bf07428841', 'afterBlob': '980b7473c17235f1231b0020a20efebc5aee864b'},
    'src/BigBrain.Api/Finance/FinanceMsftDividendReplay.cs': {'beforeBlob': '3a901952d542396d4f6d5c08f06ad8b65cf9e1b4', 'afterBlob': '8a1560343f25d1e7f623b454c7968d57311c1a31'},
    'src/BigBrain.Api/Program.cs': {'beforeBlob': '99e00894962b09a49037ce2ecc169ba8f735a2ae', 'afterBlob': 'c11ac8999d738a53f85c7120f3a0f7531eb02251'},
    'src/BigBrain.Modules/Finance/BacktestAaplSplit.cs': {'beforeBlob': None, 'afterBlob': 'e5ce3c2d933a862490acf49b4d01b4e8b3f3ae88'},
    'src/BigBrain.Modules/Finance/DeterministicBacktesting.cs': {'beforeBlob': '207f545ed6607e302bf75950ec0477457fb07267', 'afterBlob': '9b061a9ebba4df00879ba0684f39169ed068a019'},
}


def aapl_split_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', AAPL_SPLIT_BASE, revision])
    prior = wiki_goog_successor_source_plan(AAPL_SPLIT_BASE)
    changed = set(command(['git', 'diff', '--name-only', AAPL_SPLIT_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == AAPL_SPLIT_BLOBS.keys(), 'AaplSplitSourceChanged')
    for path, spec in AAPL_SPLIT_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', AAPL_SPLIT_BASE, '--', path]), 'AaplSplitBaselineChanged')
        else:
            need(blob_id(git_file(AAPL_SPLIT_BASE, path)) == before, 'AaplSplitBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'AaplSplitBlobChanged')
    return {'mode': 'finance-aapl-split-api', 'priorRevision': AAPL_SPLIT_BASE,
            'changes': copy.deepcopy(AAPL_SPLIT_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


JNJ_DIVIDEND_BASE = '3154308fc79fc518708e705031eaeb95a5f28816'
JNJ_DIVIDEND_PATH = 'src/BigBrain.Api/Finance/FinanceJnjDividendReplay.cs'
JNJ_DIVIDEND_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceAaplSplitReplay.cs': {'beforeBlob': '0300e08b05478b2f23b46ba80fb95ac26e8e6cc3', 'afterBlob': '4fd9d5dc7350475c3c29f1e9bd57e2012de3cfb0'},
    'src/BigBrain.Api/Finance/FinanceBacktestPersistence.cs': {'beforeBlob': '980b7473c17235f1231b0020a20efebc5aee864b', 'afterBlob': '7e5914bb63ccf000dc2946fd1ce0ede5e12f7590'},
    'src/BigBrain.Api/Finance/FinanceJnjDividendReplay.cs': {'beforeBlob': None, 'afterBlob': '9ba528f96294f205bb1c9c4003e6a4302da12ead'},
    'src/BigBrain.Api/Program.cs': {'beforeBlob': 'c11ac8999d738a53f85c7120f3a0f7531eb02251', 'afterBlob': '351743210db9ed7a4a3f1cfd9e11cd0321037520'},
}


def jnj_dividend_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', JNJ_DIVIDEND_BASE, revision])
    prior = aapl_split_source_plan(JNJ_DIVIDEND_BASE)
    changed = set(command(['git', 'diff', '--name-only', JNJ_DIVIDEND_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == JNJ_DIVIDEND_BLOBS.keys(), 'JnjDividendSourceChanged')
    for path, spec in JNJ_DIVIDEND_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', JNJ_DIVIDEND_BASE, '--', path]), 'JnjDividendBaselineChanged')
        else:
            need(blob_id(git_file(JNJ_DIVIDEND_BASE, path)) == before, 'JnjDividendBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'JnjDividendBlobChanged')
    return {'mode': 'finance-jnj-dividend-api', 'priorRevision': JNJ_DIVIDEND_BASE,
            'changes': copy.deepcopy(JNJ_DIVIDEND_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


JPM_XOM_DIVIDEND_BASE = '5a21a7e80d7af14a6cb82629c1f892212216b168'
JPM_XOM_DIVIDEND_PATH = 'src/BigBrain.Api/Finance/FinanceXomDividendReplay.cs'
JPM_XOM_DIVIDEND_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceIssuerDividendReplay.cs': {'beforeBlob': None, 'afterBlob': '25170b9ac8a340365927132e15216bf4d4d92e20'},
    'src/BigBrain.Api/Finance/FinanceJnjDividendReplay.cs': {'beforeBlob': '9ba528f96294f205bb1c9c4003e6a4302da12ead', 'afterBlob': '089d7741f5e6458c4b98feac32b5357540275652'},
    'src/BigBrain.Api/Finance/FinanceJpmDividendReplay.cs': {'beforeBlob': None, 'afterBlob': 'cb7844866eeb8f710d13d7fbcc3b83a68a0f938c'},
    'src/BigBrain.Api/Finance/FinanceXomDividendReplay.cs': {'beforeBlob': None, 'afterBlob': '638145c5a444fe553196290758a4d4274f349c4f'},
    'src/BigBrain.Api/Program.cs': {'beforeBlob': '351743210db9ed7a4a3f1cfd9e11cd0321037520', 'afterBlob': '04836fbacfd6987bb034505ebe40833b81911e4b'},
}


def jpm_xom_dividend_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', JPM_XOM_DIVIDEND_BASE, revision])
    prior = jnj_dividend_source_plan(JPM_XOM_DIVIDEND_BASE)
    changed = set(command(['git', 'diff', '--name-only', JPM_XOM_DIVIDEND_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == JPM_XOM_DIVIDEND_BLOBS.keys(), 'JpmXomDividendSourceChanged')
    for path, spec in JPM_XOM_DIVIDEND_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', JPM_XOM_DIVIDEND_BASE, '--', path]), 'JpmXomDividendBaselineChanged')
        else:
            need(blob_id(git_file(JPM_XOM_DIVIDEND_BASE, path)) == before, 'JpmXomDividendBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'JpmXomDividendBlobChanged')
    return {'mode': 'finance-jpm-xom-dividend-api', 'priorRevision': JPM_XOM_DIVIDEND_BASE,
            'changes': copy.deepcopy(JPM_XOM_DIVIDEND_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


ALPACA_INDEX_PROXY_BASE = '85c60c2ca0c7117c9324ec68b598a9ef594c38f6'
ALPACA_INDEX_PROXY_PATH = 'src/BigBrain.Api/Finance/AlpacaHistoricalResearchScope.cs'
ALPACA_INDEX_PROXY_BLOBS = {
    'src/BigBrain.Api/Finance/AlpacaHistoricalResearchIntake.cs': {'beforeBlob': '463ddbd47608f55572ad21904ce18daa29bbbe93', 'afterBlob': '9c2cd6b98b16fb064395291723a76fadf00144cb'},
    'src/BigBrain.Api/Finance/AlpacaHistoricalResearchScope.cs': {'beforeBlob': 'd0fb327f34add4e8f71a16f96aa83c920feef1e8', 'afterBlob': 'd43a000b47a5b45bf278a58322fa584bcc3c4a9d'},
    'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearch.cs': {'beforeBlob': 'bfc7f0442533a6161a06403f356a193a15bda379', 'afterBlob': '25fd65594d48e14fa9f36c96e6f140f7cc5a0575'},
    'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearchCommand.cs': {'beforeBlob': '0d57c2b2f7e07d92a0721fc127c250f4c78a0f29', 'afterBlob': 'e6e6ec56baa5e435481b04bb1e7d6644a3d8aa3b'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs': {'beforeBlob': 'b5ee81447ca539de231787a6711a5a74bea85aed', 'afterBlob': 'fdf0cf396d5d09fe7f4e8a5da92e2ba9d991bb67'},
}


def alpaca_index_proxy_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', ALPACA_INDEX_PROXY_BASE, revision])
    prior = jpm_xom_dividend_source_plan(ALPACA_INDEX_PROXY_BASE)
    changed = set(command(['git', 'diff', '--name-only', ALPACA_INDEX_PROXY_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == ALPACA_INDEX_PROXY_BLOBS.keys(), 'AlpacaIndexProxySourceChanged')
    for path, spec in ALPACA_INDEX_PROXY_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', ALPACA_INDEX_PROXY_BASE, '--', path]), 'AlpacaIndexProxyBaselineChanged')
        else:
            need(blob_id(git_file(ALPACA_INDEX_PROXY_BASE, path)) == before, 'AlpacaIndexProxyBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'AlpacaIndexProxyBlobChanged')
    return {'mode': 'finance-alpaca-index-proxy-api', 'priorRevision': ALPACA_INDEX_PROXY_BASE,
            'changes': copy.deepcopy(ALPACA_INDEX_PROXY_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


GOVINFO_MACRO_BASE = 'e6efca192f6a63813e1470173da36af045599c7a'
GOVINFO_MACRO_PATH = 'src/BigBrain.Api/Finance/GovInfoMacroArchive.cs'
GOVINFO_MACRO_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceEndpoints.cs': {'beforeBlob': '7c78bd8adb8a167cec7ac0e98de4589a2ce112ad', 'afterBlob': '3561fdf2032877c552133bc6fa745cf24bd83a60'},
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': 'c11b9136c28aacae1e27341d44ce4d7e27741769', 'afterBlob': '39e22723d1fd12054b94ac81f14212d2ac51ce82'},
    'src/BigBrain.Api/Finance/GovInfoMacroArchive.cs': {'beforeBlob': None, 'afterBlob': '544208bafe2afa5ccfc8927d08e929203df905d4'},
}


def govinfo_macro_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', GOVINFO_MACRO_BASE, revision])
    prior = alpaca_index_proxy_source_plan(GOVINFO_MACRO_BASE)
    changed = set(command(['git', 'diff', '--name-only', GOVINFO_MACRO_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == GOVINFO_MACRO_BLOBS.keys(), 'GovInfoMacroSourceChanged')
    for path, spec in GOVINFO_MACRO_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', GOVINFO_MACRO_BASE, '--', path]), 'GovInfoMacroBaselineChanged')
        else:
            need(blob_id(git_file(GOVINFO_MACRO_BASE, path)) == before, 'GovInfoMacroBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'GovInfoMacroBlobChanged')
    return {'mode': 'finance-govinfo-macro-api', 'priorRevision': GOVINFO_MACRO_BASE,
            'changes': copy.deepcopy(GOVINFO_MACRO_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


GOVINFO_2020_BASE = 'a9aabec167694bceae2bae7ce74b69c8c8a1a321'
GOVINFO_2020_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceEndpoints.cs': {'beforeBlob': '3561fdf2032877c552133bc6fa745cf24bd83a60', 'afterBlob': '06ba50e113e939970ad340d8b33672e60d0816ea'},
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': '39e22723d1fd12054b94ac81f14212d2ac51ce82', 'afterBlob': '65e3fc769e0928877c1d04661f502bc0b943fdd8'},
    'src/BigBrain.Api/Finance/GovInfoMacroArchive.cs': {'beforeBlob': '544208bafe2afa5ccfc8927d08e929203df905d4', 'afterBlob': '0641112876349b7435cecf35c6d28ae3a0b15804'},
}


def govinfo_2020_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', GOVINFO_2020_BASE, revision])
    prior = govinfo_macro_source_plan(GOVINFO_2020_BASE)
    changed = set(command(['git', 'diff', '--name-only', GOVINFO_2020_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == GOVINFO_2020_BLOBS.keys(), 'GovInfo2020SourceChanged')
    for path, spec in GOVINFO_2020_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', GOVINFO_2020_BASE, '--', path]), 'GovInfo2020BaselineChanged')
        else:
            need(blob_id(git_file(GOVINFO_2020_BASE, path)) == before, 'GovInfo2020BaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'GovInfo2020BlobChanged')
    return {'mode': 'finance-govinfo-2020-api', 'priorRevision': GOVINFO_2020_BASE,
            'changes': copy.deepcopy(GOVINFO_2020_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


AAPL_ACTIONS_BASE = 'a5bc629e6eeb0baea76007e17fc1bf838d3590e3'
AAPL_ACTIONS_PATH = 'src/BigBrain.Api/Finance/FinanceAaplCorporateActionsReplay.cs'
AAPL_ACTIONS_BLOBS = {
    'src/BigBrain.Api/Program.cs': {'beforeBlob': '04836fbacfd6987bb034505ebe40833b81911e4b', 'afterBlob': '339d1a90f2eed423899ed819319fd8aa44661db1'},
    'src/BigBrain.Api/Finance/FinanceAaplCorporateActionsReplay.cs': {'beforeBlob': None, 'afterBlob': '926b41413d234b637ab2098cd4d90f2935070414'},
    'src/BigBrain.Api/Finance/FinanceMsftDividendReplay.cs': {'beforeBlob': '8a1560343f25d1e7f623b454c7968d57311c1a31', 'afterBlob': '871367bb99669b1452f6709434c6d179f6983803'},
    'src/BigBrain.Modules/Finance/BacktestAaplSplit.cs': {'beforeBlob': 'e5ce3c2d933a862490acf49b4d01b4e8b3f3ae88', 'afterBlob': '251f9aebc46597715f044cd635833b0ad192d9ea'},
    'src/BigBrain.Modules/Finance/BacktestAaplCorporateActions.cs': {'beforeBlob': None, 'afterBlob': 'daee743a714294c0418afa8444688f64c60612ad'},
    'src/BigBrain.Modules/Finance/DeterministicBacktesting.cs': {'beforeBlob': '9b061a9ebba4df00879ba0684f39169ed068a019', 'afterBlob': '37bec1d936d4868d0b853efb04aedbc964f93d6f'},
}


def aapl_actions_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', AAPL_ACTIONS_BASE, revision])
    prior = govinfo_2020_source_plan(AAPL_ACTIONS_BASE)
    changed = set(command(['git', 'diff', '--name-only', AAPL_ACTIONS_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == AAPL_ACTIONS_BLOBS.keys(), 'AaplActionsSourceChanged')
    for path, spec in AAPL_ACTIONS_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', AAPL_ACTIONS_BASE, '--', path]), 'AaplActionsBaselineChanged')
        else:
            need(blob_id(git_file(AAPL_ACTIONS_BASE, path)) == before, 'AaplActionsBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'AaplActionsBlobChanged')
    return {'mode': 'finance-aapl-corporate-actions-api', 'priorRevision': AAPL_ACTIONS_BASE,
            'changes': copy.deepcopy(AAPL_ACTIONS_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


TREASURY_MACRO_BASE = 'cfd7b3d4ac8f28ebcafcf4b549b958a0c667ab59'
TREASURY_MACRO_PATH = 'src/BigBrain.Api/Finance/TreasuryMacroArchive.cs'
TREASURY_MACRO_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': '65e3fc769e0928877c1d04661f502bc0b943fdd8', 'afterBlob': '166b4f54d12543de2d6103365d68f0119e01ac69'},
    'src/BigBrain.Api/Finance/GovInfoMacroArchive.cs': {'beforeBlob': '0641112876349b7435cecf35c6d28ae3a0b15804', 'afterBlob': '1ebe543ff62fb96ab7457959781771ca43a2d19b'},
    'src/BigBrain.Api/Finance/TreasuryMacroArchive.cs': {'beforeBlob': None, 'afterBlob': '227f9b0334d4741b7dbb0ef80a8143d4e6a47325'},
}


def treasury_macro_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', TREASURY_MACRO_BASE, revision])
    prior = aapl_actions_source_plan(TREASURY_MACRO_BASE)
    changed = set(command(['git', 'diff', '--name-only', TREASURY_MACRO_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == TREASURY_MACRO_BLOBS.keys(), 'TreasuryMacroSourceChanged')
    for path, spec in TREASURY_MACRO_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', TREASURY_MACRO_BASE, '--', path]), 'TreasuryMacroBaselineChanged')
        else:
            need(blob_id(git_file(TREASURY_MACRO_BASE, path)) == before, 'TreasuryMacroBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'TreasuryMacroBlobChanged')
    return {'mode': 'finance-treasury-macro-api', 'priorRevision': TREASURY_MACRO_BASE,
            'changes': copy.deepcopy(TREASURY_MACRO_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


ALPACA_ALPHABET_BASE = '19c3f772adc6ab15062ffcebad1977aaca2fb735'
ALPACA_ALPHABET_PATH = 'src/BigBrain.Api/Finance/AlpacaHistoricalResearchScope.cs'
ALPACA_ALPHABET_BLOBS = {
    'src/BigBrain.Api/Finance/AlpacaHistoricalResearchScope.cs': {'beforeBlob': 'd43a000b47a5b45bf278a58322fa584bcc3c4a9d', 'afterBlob': 'cc730ab2c195e937d8569a15c08737b7315c8e2a'},
    'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearchCommand.cs': {'beforeBlob': 'e6e6ec56baa5e435481b04bb1e7d6644a3d8aa3b', 'afterBlob': '231badcec31fa2964b7c1be66f8b68e836d92789'},
    'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearch.cs': {'beforeBlob': '25fd65594d48e14fa9f36c96e6f140f7cc5a0575', 'afterBlob': 'd6fdd661037f77f33745523c1664edfb06e8ba43'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs': {'beforeBlob': 'fdf0cf396d5d09fe7f4e8a5da92e2ba9d991bb67', 'afterBlob': 'd648ce022febcfa928d6ed7011b383054e39ae58'},
}


def alpaca_alphabet_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', ALPACA_ALPHABET_BASE, revision])
    prior = treasury_macro_source_plan(ALPACA_ALPHABET_BASE)
    changed = set(command(['git', 'diff', '--name-only', ALPACA_ALPHABET_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == ALPACA_ALPHABET_BLOBS.keys(), 'AlpacaAlphabetSourceChanged')
    for path, spec in ALPACA_ALPHABET_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', ALPACA_ALPHABET_BASE, '--', path]), 'AlpacaAlphabetBaselineChanged')
        else:
            need(blob_id(git_file(ALPACA_ALPHABET_BASE, path)) == before, 'AlpacaAlphabetBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'AlpacaAlphabetBlobChanged')
    return {'mode': 'finance-alpaca-alphabet-api', 'priorRevision': ALPACA_ALPHABET_BASE,
            'changes': copy.deepcopy(ALPACA_ALPHABET_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


EARLY_GOVINFO_BASE = '1aaada09aa620f70cacb2db8c47ea4543a43da71'
EARLY_GOVINFO_PATH = 'src/BigBrain.Api/Finance/FinanceMacroMemory.cs'
EARLY_GOVINFO_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': '166b4f54d12543de2d6103365d68f0119e01ac69', 'afterBlob': 'be385beba7ec37c6b16d1576c12bf5e0cb378e71'},
    'src/BigBrain.Api/Finance/GovInfoMacroArchive.cs': {'beforeBlob': '1ebe543ff62fb96ab7457959781771ca43a2d19b', 'afterBlob': 'd7d035aff35451bd3034ebe46c802641f4be2479'},
}


def early_govinfo_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', EARLY_GOVINFO_BASE, revision])
    prior = alpaca_alphabet_source_plan(EARLY_GOVINFO_BASE)
    changed = set(command(['git', 'diff', '--name-only', EARLY_GOVINFO_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == EARLY_GOVINFO_BLOBS.keys(), 'EarlyGovInfoSourceChanged')
    for path, spec in EARLY_GOVINFO_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', EARLY_GOVINFO_BASE, '--', path]), 'EarlyGovInfoBaselineChanged')
        else:
            need(blob_id(git_file(EARLY_GOVINFO_BASE, path)) == before, 'EarlyGovInfoBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'EarlyGovInfoBlobChanged')
    return {'mode': 'finance-early-govinfo-api', 'priorRevision': EARLY_GOVINFO_BASE,
            'changes': copy.deepcopy(EARLY_GOVINFO_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


GOVINFO_COMPAT_BASE = '989c72fc37f85d228647d821af49446a6a249fe0'
GOVINFO_COMPAT_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': 'be385beba7ec37c6b16d1576c12bf5e0cb378e71', 'afterBlob': 'd47b563a0b4aecb4e819218c41e511d19d5fbc1b'},
    'src/BigBrain.Api/Finance/GovInfoMacroArchive.cs': {'beforeBlob': 'd7d035aff35451bd3034ebe46c802641f4be2479', 'afterBlob': '99047c6501459edf5e60442f2c3278432018f89c'},
}


def govinfo_compat_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', GOVINFO_COMPAT_BASE, revision])
    prior = early_govinfo_source_plan(GOVINFO_COMPAT_BASE)
    changed = set(command(['git', 'diff', '--name-only', GOVINFO_COMPAT_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == GOVINFO_COMPAT_BLOBS.keys(), 'GovInfoCompatSourceChanged')
    for path, spec in GOVINFO_COMPAT_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', GOVINFO_COMPAT_BASE, '--', path]), 'GovInfoCompatBaselineChanged')
        else:
            need(blob_id(git_file(GOVINFO_COMPAT_BASE, path)) == before, 'GovInfoCompatBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'GovInfoCompatBlobChanged')
    return {'mode': 'finance-govinfo-compat-api', 'priorRevision': GOVINFO_COMPAT_BASE,
            'changes': copy.deepcopy(GOVINFO_COMPAT_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


BOARD_H15_BASE = '08c7d5f4361b8efd1bbab9026590c826103efb87'
BOARD_H15_PATH = 'src/BigBrain.Api/Finance/BoardH15MacroArchive.cs'
BOARD_H15_BLOBS = {
    'src/BigBrain.Api/Finance/BoardH15MacroArchive.cs': {'beforeBlob': None, 'afterBlob': '12be7205bdda35b7ae0086f3b6689514cbdf2a66'},
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': 'd47b563a0b4aecb4e819218c41e511d19d5fbc1b', 'afterBlob': '3801603ea1403a93fd14338789d9fca1eed4cd26'},
    'src/BigBrain.Modules/Finance/MacroResearch.cs': {'beforeBlob': '93b42946f2b1f398eed5a56f9138148cddb9199b', 'afterBlob': '8e7782169226bd4ba4c52dc39682dbab2ec4d821'},
}


def board_h15_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', BOARD_H15_BASE, revision])
    prior = govinfo_compat_source_plan(BOARD_H15_BASE)
    changed = set(command(['git', 'diff', '--name-only', BOARD_H15_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == BOARD_H15_BLOBS.keys(), 'BoardH15SourceChanged')
    for path, spec in BOARD_H15_BLOBS.items():
        before = spec['beforeBlob']
        if before is None:
            need(not command(['git', 'ls-tree', BOARD_H15_BASE, '--', path]), 'BoardH15BaselineChanged')
        else:
            need(blob_id(git_file(BOARD_H15_BASE, path)) == before, 'BoardH15BaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'BoardH15BlobChanged')
    return {'mode': 'finance-board-h15-api', 'priorRevision': BOARD_H15_BASE,
            'changes': copy.deepcopy(BOARD_H15_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


FRED_PASSIVATION_BASE = '3dd24f16b662c9585382f5630fd9567d46f8cc73'
FRED_PASSIVATION_PATH = 'src/BigBrain.Api/Finance/FinanceMacroMemory.cs'
FRED_PASSIVATION_CHANGE = {
    'beforeBlob': '3801603ea1403a93fd14338789d9fca1eed4cd26',
    'afterBlob': 'd4c3b3e1c9d34080cc74ff87e00cfb1a11cffd35',
}


def fred_passivation_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', FRED_PASSIVATION_BASE, revision])
    prior = board_h15_source_plan(FRED_PASSIVATION_BASE)
    changed = command(['git', 'diff', '--name-only', FRED_PASSIVATION_BASE, revision, '--',
                       *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines()
    need(changed == [FRED_PASSIVATION_PATH], 'FredPassivationSourceChanged')
    need(blob_id(git_file(FRED_PASSIVATION_BASE, FRED_PASSIVATION_PATH)) == FRED_PASSIVATION_CHANGE['beforeBlob']
         and blob_id(git_file(revision, FRED_PASSIVATION_PATH)) == FRED_PASSIVATION_CHANGE['afterBlob'],
         'FredPassivationBlobChanged')
    return {'mode': 'finance-fred-passivation-api', 'priorRevision': FRED_PASSIVATION_BASE,
            'changes': {FRED_PASSIVATION_PATH: copy.deepcopy(FRED_PASSIVATION_CHANGE)}, 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


ACTIVE_RECOVERY_BASE = '5e88fe767d20633fc973999600c8ce95574487bf'
ACTIVE_RECOVERY_PATH = 'src/BigBrain.Api/Finance/FinanceAutonomousResearch.cs'
ACTIVE_RECOVERY_BLOBS = {
    ACTIVE_RECOVERY_PATH: {'beforeBlob': '68bb79af58ca7a82f373a1bf6a29a065fe9288b1', 'afterBlob': '5001d1fd630436f96701671632a8b113a11b03f7'},
}


def active_recovery_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', ACTIVE_RECOVERY_BASE, revision])
    prior = fred_passivation_source_plan(ACTIVE_RECOVERY_BASE)
    changed = set(command(['git', 'diff', '--name-only', ACTIVE_RECOVERY_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == ACTIVE_RECOVERY_BLOBS.keys(), 'ActiveRecoverySourceChanged')
    spec = ACTIVE_RECOVERY_BLOBS[ACTIVE_RECOVERY_PATH]
    need(blob_id(git_file(ACTIVE_RECOVERY_BASE, ACTIVE_RECOVERY_PATH)) == spec['beforeBlob'],
         'ActiveRecoveryBaselineChanged')
    need(blob_id(git_file(revision, ACTIVE_RECOVERY_PATH)) == spec['afterBlob'], 'ActiveRecoveryBlobChanged')
    return {'mode': 'finance-active-recovery-api', 'priorRevision': ACTIVE_RECOVERY_BASE,
            'changes': copy.deepcopy(ACTIVE_RECOVERY_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


REGIME_SOURCE_HOLD_BASE = '75bdd78d0373c057ff5f4efc4cd80c0faabc5491'
REGIME_SOURCE_HOLD_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs':
        {'beforeBlob': 'd4c3b3e1c9d34080cc74ff87e00cfb1a11cffd35',
         'afterBlob': '0ea5e1e2bc3d067383902f41ca315c5fd437c2dc'},
    'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs':
        {'beforeBlob': 'd648ce022febcfa928d6ed7011b383054e39ae58',
         'afterBlob': '7966cbb186222ab04071a95980200fa5b864e983'},
}


def regime_source_hold_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', REGIME_SOURCE_HOLD_BASE, revision])
    prior = active_recovery_source_plan(REGIME_SOURCE_HOLD_BASE)
    changed = set(command(['git', 'diff', '--name-only', REGIME_SOURCE_HOLD_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == REGIME_SOURCE_HOLD_BLOBS.keys(), 'RegimeSourceHoldSourceChanged')
    for path, spec in REGIME_SOURCE_HOLD_BLOBS.items():
        need(blob_id(git_file(REGIME_SOURCE_HOLD_BASE, path)) == spec['beforeBlob'],
             'RegimeSourceHoldBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'RegimeSourceHoldBlobChanged')
    return {'mode': 'finance-regime-source-hold-api', 'priorRevision': REGIME_SOURCE_HOLD_BASE,
            'changes': copy.deepcopy(REGIME_SOURCE_HOLD_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


SUMMER_GOVINFO_BASE = 'a7449e9c38b6820c8cbbd606c829df31511f5a29'
SUMMER_GOVINFO_BLOBS = {
    'src/BigBrain.Api/Finance/FinanceMacroMemory.cs': {'beforeBlob': '0ea5e1e2bc3d067383902f41ca315c5fd437c2dc', 'afterBlob': '7e99413c41f249253b445bfd39b0a4fba7544bc4'},
    'src/BigBrain.Api/Finance/GovInfoMacroArchive.cs': {'beforeBlob': '99047c6501459edf5e60442f2c3278432018f89c', 'afterBlob': '1eca5da1f3f3f72f9fe783842b05f8828e6f581c'},
}


def summer_govinfo_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', SUMMER_GOVINFO_BASE, revision])
    prior = regime_source_hold_plan(SUMMER_GOVINFO_BASE)
    changed = set(command(['git', 'diff', '--name-only', SUMMER_GOVINFO_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == SUMMER_GOVINFO_BLOBS.keys(), 'SummerGovInfoSourceChanged')
    for path, spec in SUMMER_GOVINFO_BLOBS.items():
        need(blob_id(git_file(SUMMER_GOVINFO_BASE, path)) == spec['beforeBlob'], 'SummerGovInfoBaselineChanged')
        need(blob_id(git_file(revision, path)) == spec['afterBlob'], 'SummerGovInfoBlobChanged')
    return {'mode': 'finance-summer-govinfo-api', 'priorRevision': SUMMER_GOVINFO_BASE,
            'changes': copy.deepcopy(SUMMER_GOVINFO_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


AUTHORITY_RECOVERY_BASE = '376d19ed51a1ae6a152ed5bf9bb5bfa35021b36e'
AUTHORITY_RECOVERY_PATH = 'src/BigBrain.Api/Finance/RecurringResearchAuthority.cs'
AUTHORITY_RECOVERY_BLOBS = {
    AUTHORITY_RECOVERY_PATH: {'beforeBlob': '52cc4c836aa7c019b63c36454aad4e562790f39a',
                              'afterBlob': '5fafd432fb05d7498e8350a35d6a8102170f1798'},
}


def authority_recovery_source_plan(revision):
    command(['git', 'merge-base', '--is-ancestor', AUTHORITY_RECOVERY_BASE, revision])
    prior = summer_govinfo_source_plan(AUTHORITY_RECOVERY_BASE)
    changed = set(command(['git', 'diff', '--name-only', AUTHORITY_RECOVERY_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    need(changed == AUTHORITY_RECOVERY_BLOBS.keys(), 'AuthorityRecoverySourceChanged')
    spec = AUTHORITY_RECOVERY_BLOBS[AUTHORITY_RECOVERY_PATH]
    need(blob_id(git_file(AUTHORITY_RECOVERY_BASE, AUTHORITY_RECOVERY_PATH)) == spec['beforeBlob'],
         'AuthorityRecoveryBaselineChanged')
    need(blob_id(git_file(revision, AUTHORITY_RECOVERY_PATH)) == spec['afterBlob'], 'AuthorityRecoveryBlobChanged')
    return {'mode': 'finance-authority-recovery-api', 'priorRevision': AUTHORITY_RECOVERY_BASE,
            'changes': copy.deepcopy(AUTHORITY_RECOVERY_BLOBS), 'roles': ['api'],
            'runtimeSettings': {}, 'priorSourcePlan': prior}


def latency_source_contract(revision):
    need(re.fullmatch(SHA, revision), 'InvalidRevision')
    command(['git', 'merge-base', '--is-ancestor', LATENCY_RUNTIME, revision])
    paths = set(command(['git', 'diff', '--name-only', LATENCY_RUNTIME, revision, '--',
                         *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines())
    if AUTHORITY_RECOVERY_PATH in paths and command(
            ['git', 'merge-base', AUTHORITY_RECOVERY_BASE, revision]).decode().strip() == AUTHORITY_RECOVERY_BASE:
        return authority_recovery_source_plan(revision)
    if SUMMER_GOVINFO_BLOBS.keys() <= paths and command(
            ['git', 'merge-base', SUMMER_GOVINFO_BASE, revision]).decode().strip() == SUMMER_GOVINFO_BASE:
        changed_since_govinfo_base = command(['git', 'diff', '--name-only', SUMMER_GOVINFO_BASE, revision, '--',
                                              *SUMMER_GOVINFO_BLOBS]).strip()
        if changed_since_govinfo_base:
            return summer_govinfo_source_plan(revision)
    if REGIME_SOURCE_HOLD_BLOBS.keys() <= paths and command(
            ['git', 'merge-base', REGIME_SOURCE_HOLD_BASE, revision]).decode().strip() == REGIME_SOURCE_HOLD_BASE:
        changed_since_hold_base = command(['git', 'diff', '--name-only', REGIME_SOURCE_HOLD_BASE, revision, '--',
                                           *REGIME_SOURCE_HOLD_BLOBS]).strip()
        if changed_since_hold_base:
            return regime_source_hold_plan(revision)
    if (BOARD_H15_PATH in paths and ACTIVE_RECOVERY_PATH in paths
            and command(['git', 'merge-base', ACTIVE_RECOVERY_BASE, revision]).decode().strip() == ACTIVE_RECOVERY_BASE
            and command(['git', 'diff', '--name-only', ACTIVE_RECOVERY_BASE, revision, '--',
                         ACTIVE_RECOVERY_PATH]).strip()):
        return active_recovery_source_plan(revision)
    if BOARD_H15_PATH in paths:
        if (FRED_PASSIVATION_PATH in paths
                and command(['git', 'merge-base', FRED_PASSIVATION_BASE, revision]).decode().strip() == FRED_PASSIVATION_BASE
                and command(['git', 'diff', '--name-only', FRED_PASSIVATION_BASE, revision, '--',
                             FRED_PASSIVATION_PATH]).strip()):
            return fred_passivation_source_plan(revision)
        return board_h15_source_plan(revision)
    if (EARLY_GOVINFO_PATH in paths
            and command(['git', 'merge-base', GOVINFO_COMPAT_BASE, revision]).decode().strip() == GOVINFO_COMPAT_BASE
            and command(['git', 'diff', '--name-only', GOVINFO_COMPAT_BASE, revision, '--',
                         EARLY_GOVINFO_PATH]).strip()):
        return govinfo_compat_source_plan(revision)
    if (EARLY_GOVINFO_PATH in paths
            and command(['git', 'merge-base', EARLY_GOVINFO_BASE, revision]).decode().strip() == EARLY_GOVINFO_BASE
            and command(['git', 'diff', '--name-only', EARLY_GOVINFO_BASE, revision, '--',
                         EARLY_GOVINFO_PATH]).strip()):
        return early_govinfo_source_plan(revision)
    if (ALPACA_ALPHABET_PATH in paths
            and command(['git', 'merge-base', ALPACA_ALPHABET_BASE, revision]).decode().strip() == ALPACA_ALPHABET_BASE
            and command(['git', 'diff', '--name-only', ALPACA_ALPHABET_BASE, revision, '--',
                         ALPACA_ALPHABET_PATH]).strip()):
        return alpaca_alphabet_source_plan(revision)
    if TREASURY_MACRO_PATH in paths:
        return treasury_macro_source_plan(revision)
    if AAPL_ACTIONS_PATH in paths:
        return aapl_actions_source_plan(revision)
    if GOVINFO_MACRO_PATH in paths:
        if (command(['git', 'merge-base', GOVINFO_2020_BASE, revision]).decode().strip() == GOVINFO_2020_BASE
                and command(['git', 'diff', '--name-only', GOVINFO_2020_BASE, revision, '--',
                             GOVINFO_MACRO_PATH]).strip()):
            return govinfo_2020_source_plan(revision)
        return govinfo_macro_source_plan(revision)
    if (ALPACA_INDEX_PROXY_PATH in paths
            and command(['git', 'merge-base', ALPACA_INDEX_PROXY_BASE, revision]).decode().strip() == ALPACA_INDEX_PROXY_BASE
            and command(['git', 'diff', '--name-only', ALPACA_INDEX_PROXY_BASE, revision, '--',
                         ALPACA_INDEX_PROXY_PATH]).strip()):
        return alpaca_index_proxy_source_plan(revision)
    if JPM_XOM_DIVIDEND_PATH in paths:
        return jpm_xom_dividend_source_plan(revision)
    if JNJ_DIVIDEND_PATH in paths:
        return jnj_dividend_source_plan(revision)
    if AAPL_SPLIT_PATH in paths:
        return aapl_split_source_plan(revision)
    if 'src/BigBrain.Api/Finance/WikiGoogResearchIntake.cs' in paths:
        if (command(['git', 'merge-base', WIKI_GOOG_SUCCESSOR_BASE, revision]).decode().strip() == WIKI_GOOG_SUCCESSOR_BASE
                and command(['git', 'diff', '--name-only', WIKI_GOOG_SUCCESSOR_BASE, revision, '--',
                             WIKI_GOOG_SUCCESSOR_PATH]).strip()):
            return wiki_goog_successor_source_plan(revision)
        if command(['git', 'diff', '--name-only', DIVIDEND_SETTLEMENT_BASE, revision, '--',
                    DIVIDEND_SETTLEMENT_PATH]).strip():
            return dividend_settlement_source_plan(revision)
        return wiki_goog_source_plan(revision)
    if 'src/BigBrain.Api/Finance/EuropeanMacroProviders.cs' in paths:
        return gbp_fx_source_plan(revision)
    if 'src/BigBrain.Api/Finance/FinanceEtfResearchScheduler.cs' in paths:
        return etf_scheduler_source_plan(revision)
    if 'src/BigBrain.Api/Finance/FinanceMsftDividendReplay.cs' in paths:
        return msft_dividend_source_plan(revision)
    if 'src/BigBrain.Api/Finance/AlpacaHistoricalResearchScope.cs' in paths:
        return alpaca_equity_source_plan(revision)
    if 'src/BigBrain.Api/Finance/FinanceAlpacaHistoricalResearchCommand.cs' in paths:
        return alpaca_historical_source_plan(revision)
    if 'src/BigBrain.Api/Finance/FinanceWikiResearchScheduler.cs' in paths:
        return wiki_scheduler_source_plan(revision)
    if 'src/BigBrain.Api/Finance/FinanceSchemaCompatibility.cs' in paths:
        return schema_compatibility_source_plan(revision)
    include_lineage = LINEAGE_PATH in paths
    include_wiki = bool(paths & WIKI_PATHS.keys())
    expected_paths = LATENCY_PATHS | ({LINEAGE_PATH} if include_lineage else set())
    need(paths == expected_paths | (WIKI_PATHS.keys() if include_wiki else set()), 'LatencySourceChanged')
    if include_wiki:
        need(include_lineage, 'WikiBaselineChanged')
        command(['git', 'merge-base', '--is-ancestor', WIKI_BASE, WIKI_SOURCE])
        command(['git', 'merge-base', '--is-ancestor', WIKI_SOURCE, revision])
        changed = command(['git', 'diff', '--name-only', WIKI_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines()
        need(set(changed) == WIKI_PATHS.keys(), 'WikiSourceChanged')
        need(not command(['git', 'diff', '--name-only', WIKI_SOURCE, revision, '--',
                          *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).strip(), 'WikiSourceChanged')
    elif include_lineage:
        command(['git', 'merge-base', '--is-ancestor', LINEAGE_BASE, revision])
        changed = command(['git', 'diff', '--name-only', LINEAGE_BASE, revision, '--',
                           *MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml']).decode().splitlines()
        need(changed == [LINEAGE_PATH], 'LineageSourceChanged')
    return {'mode': 'finance-wiki-preview-api' if include_wiki else 'finance-read-latency-api',
            'priorRevision': WIKI_BASE if include_wiki else LINEAGE_BASE if include_lineage else LATENCY_RUNTIME,
            'operational': operational_source_contract(LATENCY_RUNTIME),
            'changes': {p: {'beforeBlob': blob_id(old) if old is not None else None,
                           'afterBlob': blob_id(new)} for p, old, new in latency_changes(revision, include_lineage, include_wiki)}}


def latency_release_changes(revision, contract):
    # Pure source composition for the isolated schema-100 reader drill. Production
    # admission still uses latency_source_contract, which rejects this pilot.
    corporate_actions = contract.get('mode') == 'finance-corporate-actions-source-only'
    if corporate_actions:
        need(contract == corporate_action_source_plan(revision), 'CorporateActionPlanChanged')
    prior = contract['priorRevision']
    if corporate_actions or prior in (WIKI_SCHEDULER_BASE, ALPACA_HISTORICAL_BASE, ALPACA_EQUITY_BASE, MSFT_DIVIDEND_BASE, ETF_SCHEDULER_BASE, GBP_FX_BASE, WIKI_GOOG_BASE, DIVIDEND_SETTLEMENT_BASE, WIKI_GOOG_SUCCESSOR_BASE, AAPL_SPLIT_BASE, JNJ_DIVIDEND_BASE, JPM_XOM_DIVIDEND_BASE, ALPACA_INDEX_PROXY_BASE, GOVINFO_MACRO_BASE, GOVINFO_2020_BASE, AAPL_ACTIONS_BASE, TREASURY_MACRO_BASE, ALPACA_ALPHABET_BASE, EARLY_GOVINFO_BASE, GOVINFO_COMPAT_BASE, BOARD_H15_BASE, FRED_PASSIVATION_BASE, ACTIVE_RECOVERY_BASE, REGIME_SOURCE_HOLD_BASE, SUMMER_GOVINFO_BASE, AUTHORITY_RECOVERY_BASE, CORPORATE_ACTION_AUTHORITY_BASE):
        regime_runtime = None
        for path, before, after in latency_release_changes(prior, contract['priorSourcePlan']):
            if prior == ETF_SCHEDULER_BASE and path == ETF_REGIME_PATH:
                regime_runtime = after
            yield path, before, after
        for path, spec in contract['changes'].items():
            before = None if spec['beforeBlob'] is None else git_file(prior, path)
            after = git_file(revision, path)
            if prior == ETF_SCHEDULER_BASE and path == ETF_REGIME_PATH:
                # The composed predecessor differs from its Git tree. Bind its exact bytes
                # and install the accepted endpoint with the HTTP research execution denial.
                need(regime_runtime is not None and blob_id(regime_runtime) == ETF_REGIME_RUNTIME_BEFORE,
                     'EtfRegimeRuntimeBaselineChanged')
                before = regime_runtime
            yield path, before, after
        return
    if prior == SCHEMA_COMPAT_BASE:
        yield from latency_changes(prior, True, True)
        for path, spec in contract['changes'].items():
            before = None if spec['beforeBlob'] is None else git_file(prior, path)
            yield path, before, git_file(revision, path)
        return
    yield from latency_changes(revision, LINEAGE_PATH in contract['changes'], prior == WIKI_BASE)


def require_preserved_eodhd_setting(plan, enable):
    if enable:
        need(plan['priorRevision'] != WIKI_BASE, 'WikiSettingsChanged')
        need(plan['priorRevision'] != SCHEMA_COMPAT_BASE, 'SchemaCompatibilitySettingsChanged')
        need(plan['priorRevision'] != WIKI_SCHEDULER_BASE, 'WikiSchedulerSettingsChanged')
        need(plan['priorRevision'] != ALPACA_HISTORICAL_BASE, 'AlpacaHistoricalSettingsChanged')
        need(plan['priorRevision'] != ALPACA_EQUITY_BASE, 'AlpacaEquitySettingsChanged')
        need(plan['priorRevision'] != MSFT_DIVIDEND_BASE, 'MsftDividendSettingsChanged')
        need(plan['priorRevision'] != ETF_SCHEDULER_BASE, 'EtfSchedulerSettingsChanged')
        need(plan['priorRevision'] != GBP_FX_BASE, 'GbpFxSettingsChanged')
        need(plan['priorRevision'] != WIKI_GOOG_BASE, 'WikiGoogSettingsChanged')
        need(plan['priorRevision'] != DIVIDEND_SETTLEMENT_BASE, 'DividendSettlementSettingsChanged')
        need(plan['priorRevision'] != WIKI_GOOG_SUCCESSOR_BASE, 'WikiGoogSuccessorSettingsChanged')
        need(plan['priorRevision'] != AAPL_SPLIT_BASE, 'AaplSplitSettingsChanged')
        need(plan['priorRevision'] != JNJ_DIVIDEND_BASE, 'JnjDividendSettingsChanged')
        need(plan['priorRevision'] != JPM_XOM_DIVIDEND_BASE, 'JpmXomDividendSettingsChanged')
        need(plan['priorRevision'] != ALPACA_INDEX_PROXY_BASE, 'AlpacaIndexProxySettingsChanged')
        need(plan['priorRevision'] != GOVINFO_MACRO_BASE, 'GovInfoMacroSettingsChanged')
        need(plan['priorRevision'] != GOVINFO_2020_BASE, 'GovInfo2020SettingsChanged')
        need(plan['priorRevision'] != AAPL_ACTIONS_BASE, 'AaplActionsSettingsChanged')
        need(plan['priorRevision'] != TREASURY_MACRO_BASE, 'TreasuryMacroSettingsChanged')
        need(plan['priorRevision'] != ALPACA_ALPHABET_BASE, 'AlpacaAlphabetSettingsChanged')
        need(plan['priorRevision'] != EARLY_GOVINFO_BASE, 'EarlyGovInfoSettingsChanged')
        need(plan['priorRevision'] != GOVINFO_COMPAT_BASE, 'GovInfoCompatSettingsChanged')
        need(plan['priorRevision'] != BOARD_H15_BASE, 'BoardH15SettingsChanged')
        need(plan['priorRevision'] != FRED_PASSIVATION_BASE, 'FredPassivationSettingsChanged')
        need(plan['priorRevision'] != ACTIVE_RECOVERY_BASE, 'ActiveRecoverySettingsChanged')
        need(plan['priorRevision'] != REGIME_SOURCE_HOLD_BASE, 'RegimeSourceHoldSettingsChanged')
        need(plan['priorRevision'] != SUMMER_GOVINFO_BASE, 'SummerGovInfoSettingsChanged')
        need(plan['priorRevision'] != AUTHORITY_RECOVERY_BASE, 'AuthorityRecoverySettingsChanged')


def eodhd_environment(env):
    """Explicit opt-in only. Existing Free account/token/entitlement and scheduler stay exact."""
    normalized = {}
    for key, value in env.items():
        name = key.replace('__', ':').lower()
        need(name not in normalized, 'RuntimeEnvironmentAmbiguous')
        normalized[name] = value
    need(normalized.get('finance:eodhd:accountactive', '').lower() == 'true'
         and bool(normalized.get('finance:eodhd:apitoken', '').strip()), 'EodhdExistingAccountRequired')
    expiry = normalized.get('finance:eodhd:entitlementendsatutc', '')
    if expiry:
        try:
            end = datetime.datetime.fromisoformat(expiry.replace('Z', '+00:00'))
            need(end.tzinfo is not None and end > datetime.datetime.now(datetime.timezone.utc), 'EodhdEntitlementExpired')
        except ValueError:
            raise Blocked('EodhdEntitlementInvalid') from None
    need(all(normalized.get(k.replace('__', ':').lower(), '').lower() == v
             for k, v in DETERMINISTIC_SCHEDULER.items()), 'LatencySchedulerChanged')
    return {**{k: v for k, v in env.items() if k.replace('__', ':').lower() != 'finance:eodhd:enabled'},
            'Finance__Eodhd__Enabled': 'true'}


def latency_provenance(originals):
    api, web = originals['api'], originals['web']
    source = api['Config']['Labels'].get('com.docker.compose.project.config_files', '')
    need(Deployment.standard_release_compose(source), 'LatencyReceiptMissing')
    folder = Path(source).parent
    def read(name):
        return json.loads(private_release_file(folder / name).read_text())
    build, receipt, prior, manifest = (read(n) for n in
        ('build.json', 'receipt.json', 'provenance.json', 'operational-composition.json'))
    journal = private_release_file(folder / 'journal.jsonl').read_text().splitlines()
    need(journal and json.loads(journal[-1]).get('phase') == 'PASS', 'LatencyPriorNotCompleted')
    need(re.fullmatch(r'run-[0-9a-f]{32}', prior.get('priorRun', '')), 'LatencyReceiptMissing')
    previous = folder.parent / prior['priorRun']
    web_source = web['Config']['Labels'].get('com.docker.compose.project.config_files', '')
    if Deployment.standard_release_compose(web_source):
        need(Path(web_source) == previous / 'release.json', 'LatencyWebChanged')
    previous_receipt = json.loads(private_release_file(previous / 'receipt.json').read_text())
    old = copy.deepcopy(originals)
    for role in ROLES:
        old[role]['Image'] = previous_receipt['images'][role]
        old[role]['Config']['Labels'] = dict(image_info(old[role]['Image'])['Config']['Labels'])
        old[role]['Config']['Labels']['com.docker.compose.project.config_files'] = str(previous / 'release.json')
    need(operational_provenance(old) == prior, 'LatencyPriorProvenanceChanged')
    expected = {**operational_source_contract(LATENCY_RUNTIME), 'acceptedMain': LATENCY_RUNTIME,
                'priorComposition': prior['priorComposition'],
                'priorBuildReceiptSha256': prior['buildReceiptSha256'],
                'priorOverviewReceiptSha256': prior['overviewReceiptSha256']}
    need(manifest == expected, 'LatencyCompositionChanged')
    digest = 'sha256:' + backup.digest(folder / 'operational-composition.json')
    images = {r: originals[r]['Image'] for r in ROLES}
    need(build.get('revision') == receipt.get('revision') == LATENCY_RUNTIME
         and build.get('sourceRevision') == PR129_BASE
         and build.get('tree') == command(['git', 'rev-parse', PR129_BASE + '^{tree}']).decode().strip()
         and build.get('archiveSha256') == prior['archiveSha256'] == backup.digest(private_release_file(folder / 'source.tar'))
         and build.get('overviewSourceComposition') == digest
         and build.get('pr129SourceComposition') is None and build.get('mediaSourceComposition') is None
         and build.get('images') == receipt.get('images') == images
         and receipt.get('previous') == previous_receipt['images']
         and receipt.get('deterministicSchedulerEnabled') is True, 'LatencyBuildChanged')
    # API-only builds record exactly SDK/runtime; the prior overview also recorded Web bases.
    refs = {SDK_REPOSITORY + ':' + SDK_VERSION, RUNTIME_REPOSITORY + ':10.0'}
    need(set(build.get('bases', {})) == refs
         and build['bases'] == {ref: prior['bases'][ref] for ref in refs}, 'LatencyBasesChanged')
    runtime = build.get('runtime', {})
    need(runtime.get('image') == images['api'] and runtime.get('revision') == LATENCY_RUNTIME
         and runtime.get('base') == build['bases'][RUNTIME_REPOSITORY + ':10.0']
         and runtime.get('dockerfileSha256') == backup.digest(private_release_file(folder / 'api.Dockerfile'))
         and build.get('sdk', {}).get('version') == SDK_VERSION
         and build['sdk'].get('image') == build['bases'][SDK_REPOSITORY + ':' + SDK_VERSION], 'LatencyBuildChanged')
    need(read('runtime-baseline.json')['originals']['web'] == runtime_baseline(originals, {})['originals']['web']
         and images['web'] == receipt['previous']['web'], 'LatencyWebChanged')
    for role, container in originals.items():
        image = image_info(container['Image'])
        need((image.get('Os'), image.get('Architecture')) == ('linux', 'amd64'), 'LatencyRuntimeChanged')
        for key, value in (('org.opencontainers.image.revision', LATENCY_RUNTIME if role == 'api' else OPERATIONAL_RUNTIME),
                           (MEDIA_COMPOSITE_LABEL, digest if role == 'api' else prior['priorComposition'])):
            need(container['Config']['Labels'].get(key) == image['Config'].get('Labels', {}).get(key) == value,
                 'LatencyRuntimeChanged')
    return {**prior, 'bases': build['bases'], 'priorRun': folder.name,
            'priorComposition': digest, 'buildReceiptSha256': backup.digest(folder / 'build.json'),
            'overviewReceiptSha256': backup.digest(folder / 'receipt.json'),
            'operationalPriorRun': previous.name}


def lineage_provenance(originals, revision=LINEAGE_BASE):
    # Reuse the same receipt validation for the one additional, fixed PR143 hop.
    need(revision in (LINEAGE_BASE, WIKI_BASE, SCHEMA_COMPAT_BASE, WIKI_SCHEDULER_BASE, ALPACA_HISTORICAL_BASE, ALPACA_EQUITY_BASE, MSFT_DIVIDEND_BASE, ETF_SCHEDULER_BASE, GBP_FX_BASE, WIKI_GOOG_BASE, DIVIDEND_SETTLEMENT_BASE, WIKI_GOOG_SUCCESSOR_BASE, AAPL_SPLIT_BASE, JNJ_DIVIDEND_BASE, JPM_XOM_DIVIDEND_BASE, ALPACA_INDEX_PROXY_BASE, GOVINFO_MACRO_BASE, GOVINFO_2020_BASE, AAPL_ACTIONS_BASE, TREASURY_MACRO_BASE, ALPACA_ALPHABET_BASE, EARLY_GOVINFO_BASE, GOVINFO_COMPAT_BASE, BOARD_H15_BASE, FRED_PASSIVATION_BASE, ACTIVE_RECOVERY_BASE, REGIME_SOURCE_HOLD_BASE, SUMMER_GOVINFO_BASE, AUTHORITY_RECOVERY_BASE, CORPORATE_ACTION_AUTHORITY_BASE), 'LatencyPriorRevisionChanged')
    api = originals['api']
    need(api['Config']['Labels'].get('org.opencontainers.image.revision') == revision, 'LatencyRuntimeChanged')
    if revision != LINEAGE_BASE:
        need(Deployment.standard_release_compose(originals['web']['Config']['Labels'].get(
            'com.docker.compose.project.config_files', '')), 'LatencyWebChanged')
    source = api['Config']['Labels'].get('com.docker.compose.project.config_files', '')
    need(Deployment.standard_release_compose(source), 'LatencyReceiptMissing')
    folder = Path(source).parent

    def read(name):
        return json.loads(private_release_file(folder / name).read_text())

    journal = private_release_file(folder / 'journal.jsonl').read_text().splitlines()
    need(journal and json.loads(journal[-1]).get('phase') == 'PASS', 'LatencyPriorNotCompleted')
    build, receipt, prior, manifest = (read(name) for name in
        ('build.json', 'receipt.json', 'provenance.json', 'latency-composition.json'))
    need(re.fullmatch(r'run-[0-9a-f]{32}', prior.get('priorRun', '')), 'LatencyReceiptMissing')
    previous = folder.parent / prior['priorRun']
    previous_receipt = json.loads(private_release_file(previous / 'receipt.json').read_text())
    old = copy.deepcopy(originals)
    old_api = old['api']
    old_api['Image'] = previous_receipt['images']['api']
    old_api['Config']['Labels'] = dict(image_info(old_api['Image'])['Config']['Labels'])
    old_api['Config']['Labels']['com.docker.compose.project.config_files'] = str(previous / 'release.json')
    predecessor = {LINEAGE_BASE: LATENCY_RUNTIME, WIKI_BASE: LINEAGE_BASE,
                   SCHEMA_COMPAT_BASE: WIKI_BASE, WIKI_SCHEDULER_BASE: SCHEMA_COMPAT_BASE,
                   ALPACA_HISTORICAL_BASE: WIKI_SCHEDULER_BASE,
                   ALPACA_EQUITY_BASE: ALPACA_HISTORICAL_BASE,
                   MSFT_DIVIDEND_BASE: ALPACA_EQUITY_BASE,
                   ETF_SCHEDULER_BASE: MSFT_DIVIDEND_BASE, GBP_FX_BASE: ETF_SCHEDULER_BASE, WIKI_GOOG_BASE: GBP_FX_BASE,
                   DIVIDEND_SETTLEMENT_BASE: WIKI_GOOG_BASE,
                   WIKI_GOOG_SUCCESSOR_BASE: DIVIDEND_SETTLEMENT_BASE,
                   AAPL_SPLIT_BASE: WIKI_GOOG_SUCCESSOR_BASE,
                   JNJ_DIVIDEND_BASE: AAPL_SPLIT_BASE, JPM_XOM_DIVIDEND_BASE: JNJ_DIVIDEND_BASE,
                   ALPACA_INDEX_PROXY_BASE: JPM_XOM_DIVIDEND_BASE,
                   GOVINFO_MACRO_BASE: ALPACA_INDEX_PROXY_BASE,
                   GOVINFO_2020_BASE: GOVINFO_MACRO_BASE,
                   AAPL_ACTIONS_BASE: GOVINFO_2020_BASE,
                   TREASURY_MACRO_BASE: AAPL_ACTIONS_BASE,
                   ALPACA_ALPHABET_BASE: TREASURY_MACRO_BASE,
                   EARLY_GOVINFO_BASE: ALPACA_ALPHABET_BASE,
                   GOVINFO_COMPAT_BASE: EARLY_GOVINFO_BASE,
                   BOARD_H15_BASE: GOVINFO_COMPAT_BASE,
                   FRED_PASSIVATION_BASE: BOARD_H15_BASE,
                   ACTIVE_RECOVERY_BASE: FRED_PASSIVATION_BASE,
                   REGIME_SOURCE_HOLD_BASE: ACTIVE_RECOVERY_BASE,
                   SUMMER_GOVINFO_BASE: REGIME_SOURCE_HOLD_BASE,
                   AUTHORITY_RECOVERY_BASE: SUMMER_GOVINFO_BASE,
                   CORPORATE_ACTION_AUTHORITY_BASE: AUTHORITY_RECOVERY_BASE}[revision]
    previous_proof = latency_prior_provenance(old, predecessor)
    need(previous_proof == prior, 'LatencyPriorProvenanceChanged')
    expected = {**latency_source_contract(revision), 'acceptedMain': revision,
                'priorComposition': prior['priorComposition'],
                'priorBuildReceiptSha256': prior['buildReceiptSha256'],
                'priorOperationalReceiptSha256': prior['overviewReceiptSha256']}
    need(manifest == expected, 'LatencyCompositionChanged')
    digest = 'sha256:' + backup.digest(folder / 'latency-composition.json')
    images = {role: originals[role]['Image'] for role in ROLES}
    need(build.get('revision') == receipt.get('revision') == revision
         and build.get('sourceRevision') == PR129_BASE
         and build.get('tree') == command(['git', 'rev-parse', PR129_BASE + '^{tree}']).decode().strip()
         and build.get('archiveSha256') == prior['archiveSha256'] == backup.digest(private_release_file(folder / 'source.tar'))
         and build.get('overviewSourceComposition') == digest
         and build.get('pr129SourceComposition') is None and build.get('mediaSourceComposition') is None
         and build.get('images') == receipt.get('images') == images
         and receipt.get('previous') == previous_receipt['images']
         and (type(receipt.get('eodhdEnabledOptIn')) is bool if revision == WIKI_BASE
              else receipt.get('eodhdEnabledOptIn') is (revision == LINEAGE_BASE))
         and build.get('bases') == prior['bases'], 'LatencyBuildChanged')
    runtime = build.get('runtime', {})
    need(runtime.get('image') == images['api'] and runtime.get('revision') == revision
         and runtime.get('base') == build['bases'][RUNTIME_REPOSITORY + ':10.0']
         and runtime.get('dockerfileSha256') == backup.digest(private_release_file(folder / 'api.Dockerfile'))
         and build.get('sdk', {}).get('version') == SDK_VERSION
         and build['sdk'].get('image') == build['bases'][SDK_REPOSITORY + ':' + SDK_VERSION], 'LatencyBuildChanged')
    need(images['web'] == receipt['previous']['web']
         and read('runtime-baseline.json')['originals']['web'] == runtime_baseline(originals, {})['originals']['web'],
         'LatencyWebChanged')
    image = image_info(images['api'])
    need((image.get('Os'), image.get('Architecture')) == ('linux', 'amd64'), 'LatencyRuntimeChanged')
    for key, value in (('org.opencontainers.image.revision', revision), (MEDIA_COMPOSITE_LABEL, digest)):
        need(api['Config']['Labels'].get(key) == image['Config'].get('Labels', {}).get(key) == value, 'LatencyRuntimeChanged')
    return {**prior, 'priorRun': folder.name, 'priorComposition': digest,
            'buildReceiptSha256': backup.digest(folder / 'build.json'),
            'overviewReceiptSha256': backup.digest(folder / 'receipt.json')}


def latency_prior_provenance(originals, revision):
    if revision in (WIKI_BASE, SCHEMA_COMPAT_BASE, WIKI_SCHEDULER_BASE, ALPACA_HISTORICAL_BASE, ALPACA_EQUITY_BASE, MSFT_DIVIDEND_BASE, ETF_SCHEDULER_BASE, GBP_FX_BASE, WIKI_GOOG_BASE, DIVIDEND_SETTLEMENT_BASE, WIKI_GOOG_SUCCESSOR_BASE, AAPL_SPLIT_BASE, JNJ_DIVIDEND_BASE, JPM_XOM_DIVIDEND_BASE, ALPACA_INDEX_PROXY_BASE, GOVINFO_MACRO_BASE, GOVINFO_2020_BASE, AAPL_ACTIONS_BASE, TREASURY_MACRO_BASE, ALPACA_ALPHABET_BASE, EARLY_GOVINFO_BASE, GOVINFO_COMPAT_BASE, BOARD_H15_BASE, FRED_PASSIVATION_BASE, ACTIVE_RECOVERY_BASE, REGIME_SOURCE_HOLD_BASE, SUMMER_GOVINFO_BASE, AUTHORITY_RECOVERY_BASE, CORPORATE_ACTION_AUTHORITY_BASE):
        return lineage_provenance(originals, revision)
    if revision == LINEAGE_BASE:
        return lineage_provenance(originals)
    need(revision == LATENCY_RUNTIME, 'LatencyPriorRevisionChanged')
    return latency_provenance(originals)


def operational_provenance(originals):
    """The successful overview receipt binds BOTH images; no guessed runtime digests."""
    api = originals['api']
    source = api['Config']['Labels'].get('com.docker.compose.project.config_files', '')
    need(Deployment.standard_release_compose(source), 'OperationalReceiptMissing')
    folder = Path(source).parent
    def read(name):
        return json.loads(private_release_file(folder / name).read_text())
    build, receipt, prior, manifest = (read(n) for n in
        ('build.json', 'receipt.json', 'provenance.json', 'overview-composition.json'))
    journal = private_release_file(folder / 'journal.jsonl').read_text().splitlines()
    need(journal and json.loads(journal[-1]).get('phase') == 'PASS', 'OperationalOverviewNotCompleted')
    expected = {**overview_source_contract(OPERATIONAL_RUNTIME), 'acceptedMain': OPERATIONAL_RUNTIME,
                'priorBuildReceiptSha256': prior.get('buildReceiptSha256'),
                'priorWebReceiptSha256': prior.get('webReceiptSha256')}
    need(all(re.fullmatch(r'[0-9a-f]{64}', expected[k] or '') for k in
             ('priorBuildReceiptSha256', 'priorWebReceiptSha256')) and manifest == expected,
         'OperationalOverviewCompositionChanged')
    digest = 'sha256:' + backup.digest(folder / 'overview-composition.json')
    images = {r: originals[r]['Image'] for r in ROLES}
    archive = hashlib.sha256(command(['git', 'archive', '--format=tar', PR129_BASE], timeout=120)).hexdigest()
    need(build.get('revision') == receipt.get('revision') == OPERATIONAL_RUNTIME
         and build.get('sourceRevision') == PR129_BASE
         and build.get('tree') == command(['git', 'rev-parse', PR129_BASE + '^{tree}']).decode().strip()
         and build.get('archiveSha256') == archive == backup.digest(private_release_file(folder / 'source.tar'))
         and build.get('overviewSourceComposition') == digest
         and build.get('pr129SourceComposition') is None and build.get('mediaSourceComposition') is None
         and build.get('images') == receipt.get('images') == images
         and receipt.get('previous') == {'api': OVERVIEW_API_IMAGE, 'web': PR129_RUNTIME['web'][0]},
         'OperationalOverviewBuildChanged')
    bases = build.get('bases', {})
    need(bases == prior.get('bases') and all(bases.get(k) == v for k, v in OVERVIEW_BASES.items()),
         'OperationalOverviewBasesChanged')
    for ref in (SDK_REPOSITORY + ':' + SDK_VERSION, RUNTIME_REPOSITORY + ':10.0'):
        need(re.fullmatch(re.escape(ref.rsplit(':', 1)[0]) + r'@sha256:[0-9a-f]{64}', bases.get(ref, '')),
             'OperationalOverviewBasesChanged')
    runtime = build.get('runtime', {})
    need(runtime.get('image') == images['api'] and runtime.get('revision') == OPERATIONAL_RUNTIME
         and runtime.get('base') == bases[RUNTIME_REPOSITORY + ':10.0']
         and runtime.get('dockerfileSha256') == backup.digest(private_release_file(folder / 'api.Dockerfile'))
         and build.get('sdk', {}).get('version') == SDK_VERSION
         and build['sdk'].get('image') == bases[SDK_REPOSITORY + ':' + SDK_VERSION],
         'OperationalOverviewBuildChanged')
    for role, c in originals.items():
        labels = c['Config']['Labels']; im = image_info(c['Image']); il = im['Config'].get('Labels', {})
        need(labels.get('org.opencontainers.image.revision') == il.get('org.opencontainers.image.revision') == OPERATIONAL_RUNTIME
             and labels.get(MEDIA_COMPOSITE_LABEL) == il.get(MEDIA_COMPOSITE_LABEL) == digest
             and labels.get('com.docker.compose.project.config_files') == source
             and (im.get('Os'), im.get('Architecture')) == ('linux', 'amd64'), 'OperationalRuntimeChanged')
    # Carry the already used forward decision through the completed overview run.
    # Its historical UNKNOWN is never rewritten into PASS or a current observation.
    reference = folder / 'forward-reference.json'
    forward_hash = None
    if reference.exists():
        forward = read('forward-reference.json')
        name = forward.get('file', '')
        need(re.fullmatch(r'forward-[0-9a-f]{32}\.json', name), 'ReconciliationLocationInvalid')
        forward_hash = backup.digest(private_release_file(folder.parent / name))
        need(forward.get('sha256') == forward_hash and forward.get('historicalStatus') == 'NOT_VERIFIABLE',
             'ReconciliationEvidenceChanged')
        validate_reconciliation(folder.parent, folder.parent / name, read('runtime-baseline.json'), prior)
    return {'sourceBase': PR129_BASE, 'archiveSha256': archive, 'bases': bases,
            'priorRun': folder.name, 'priorComposition': digest,
            'buildReceiptSha256': backup.digest(folder / 'build.json'),
            'overviewReceiptSha256': backup.digest(folder / 'receipt.json'),
            'forwardSha256': forward_hash}


def overview_provenance(originals):
    """Authenticate retained build/source artifacts, NOT success of the historical run."""
    api, web = originals['api'], originals['web']
    labels = api['Config']['Labels']
    need(api['Image'] == OVERVIEW_API_IMAGE
         and labels.get(MEDIA_COMPOSITE_LABEL) == OVERVIEW_PRIOR_COMPOSITION,
         'OverviewRuntimeBaselineChanged')
    source = labels.get('com.docker.compose.project.config_files', '')
    need(Deployment.standard_release_compose(source), 'OverviewPriorReceiptMissing')
    folder = Path(source).parent
    def read(name):
        return json.loads(private_release_file(folder / name).read_text())
    composition, build, receipt, prior = (read(n) for n in
        ('pr129-composition.json', 'build.json', 'receipt.json', 'provenance.json'))
    need('sha256:' + backup.digest(private_release_file(folder / 'pr129-composition.json'))
         == OVERVIEW_PRIOR_COMPOSITION, 'OverviewPriorCompositionChanged')
    revision = labels.get('org.opencontainers.image.revision')
    need(composition == {'mode': 'one-off-finance-pr129-api', 'acceptedMain': revision,
         'sourceBase': PR129_BASE, 'fixSource': PR129_SOURCE, 'path': PR129_PATH,
         'beforeBlob': PR129_BEFORE, 'afterBlob': PR129_AFTER,
         'priorBuildReceiptSha256': prior.get('buildReceiptSha256')}, 'OverviewPriorCompositionChanged')
    pr129_source_contract(revision)
    archive_hash = hashlib.sha256(command(['git', 'archive', '--format=tar', PR129_BASE], timeout=120)).hexdigest()
    need(build.get('revision') == receipt.get('revision') == revision
         and build.get('sourceRevision') == PR129_BASE
         and build.get('tree') == command(['git', 'rev-parse', PR129_BASE + '^{tree}']).decode().strip()
         and build.get('archiveSha256') == archive_hash == prior.get('archiveSha256')
         and backup.digest(private_release_file(folder / 'source.tar')) == archive_hash
         and build.get('pr129SourceComposition') == OVERVIEW_PRIOR_COMPOSITION
         and build.get('mediaSourceComposition') is None
         and build.get('images') == receipt.get('images') == {r: originals[r]['Image'] for r in ROLES}
         and receipt.get('previous') == {r: PR129_RUNTIME[r][0] for r in ROLES},
         'OverviewPriorBuildMismatch')
    # Link back to the original, completed source build, not a bare caller assertion.
    prior_builds = [p for p in folder.parent.glob('run-*/build.json')
                    if backup.digest(private_release_file(p)) == prior.get('buildReceiptSha256')]
    need(len(prior_builds) == 1, 'OverviewOriginalBuildMissing')
    original_build = json.loads(prior_builds[0].read_text())
    original_folder = prior_builds[0].parent
    original_receipt = json.loads(private_release_file(original_folder / 'receipt.json').read_text())
    original_journal = private_release_file(original_folder / 'journal.jsonl').read_text().splitlines()
    need(original_journal and json.loads(original_journal[-1]).get('phase') == 'PASS'
         and original_build.get('revision') == original_receipt.get('revision') == PR129_BASE
         and original_build.get('images', {}).get('api') == original_receipt.get('images', {}).get('api') == PR129_RUNTIME['api'][0]
         and original_build.get('archiveSha256') == archive_hash
         and backup.digest(private_release_file(original_folder / 'source.tar')) == archive_hash
         and original_build.get('mediaSourceComposition') is None
         and {k: original_build.get('bases', {}).get(k) for k in prior.get('bases', {})}
             == build.get('bases') == prior.get('bases'),
         'OverviewOriginalBuildMismatch')
    bases = build.get('bases', {})
    for ref in (SDK_REPOSITORY + ':' + SDK_VERSION, RUNTIME_REPOSITORY + ':10.0'):
        need(re.fullmatch(re.escape(ref.rsplit(':', 1)[0]) + r'@sha256:[0-9a-f]{64}', bases.get(ref, '')),
             'OverviewBuildBaseMissing')
    need(build.get('runtime', {}).get('image') == api['Image']
         and build['runtime'].get('base') == bases[RUNTIME_REPOSITORY + ':10.0']
         and build['runtime'].get('revision') == revision
         and build['runtime'].get('dockerfileSha256') == backup.digest(private_release_file(folder / 'api.Dockerfile'))
         and build.get('sdk', {}).get('image') == bases[SDK_REPOSITORY + ':' + SDK_VERSION]
         and build['sdk'].get('version') == SDK_VERSION, 'OverviewPriorBuildMismatch')
    for role, expected in (('api', OVERVIEW_API_IMAGE), ('web', PR129_RUNTIME['web'][0])):
        c = originals[role]; im = image_info(c['Image']); il = im['Config'].get('Labels', {})
        need(c['Image'] == expected and (im.get('Os'), im.get('Architecture')) == ('linux', 'amd64')
             and il.get('org.opencontainers.image.revision') == c['Config']['Labels'].get('org.opencontainers.image.revision')
             and il.get(MEDIA_COMPOSITE_LABEL) == (OVERVIEW_PRIOR_COMPOSITION if role == 'api' else None),
             'OverviewImageProvenanceChanged')
    web_source = web['Config']['Labels'].get('com.docker.compose.project.config_files', '')
    need(Deployment.web_composite_release_compose(web_source), 'OverviewWebReceiptMissing')
    wf = Path(web_source).parent
    wc = json.loads(private_release_file(wf / 'candidate.json').read_text())
    wj = private_release_file(wf / 'journal.jsonl').read_text().splitlines()
    need(wc.get('source') == web['Config']['Labels'].get('org.opencontainers.image.revision') == OVERVIEW_WEB_BASE
         and wc.get('candidateImage') == web['Image']
         and wj and json.loads(wj[-1]).get('phase') == 'PASS', 'OverviewWebReceiptMismatch')
    return {'sourceBase': PR129_BASE, 'archiveSha256': archive_hash,
            'bases': {**bases, **OVERVIEW_BASES}, 'priorRun': folder.name,
            'buildReceiptSha256': backup.digest(folder / 'build.json'),
            'webReceiptSha256': backup.digest(wf / 'candidate.json'),
            'priorComposition': OVERVIEW_PRIOR_COMPOSITION}


def runtime_baseline(originals, others):
    return {'originals': {r: {'id': c['Id'], 'image': c['Image'], 'fingerprint': fingerprint(c),
                             'startedAt': c['State']['StartedAt']} for r, c in originals.items()},
            'others': json.loads(json.dumps(others))}


def reconciliation_evidence(folder):
    # Content-bound originals remain in place. Never modify their journal or receipts.
    names = ('journal.jsonl', 'build.json', 'receipt.json', 'provenance.json',
             'pr129-composition.json', 'source.tar', 'api.Dockerfile', 'baseline.json',
             'release.json', 'rollback.json')
    return {name: backup.digest(private_release_file(folder / name)) for name in names}


def validate_reconciliation(state, path, baseline, provenance):
    try:
        need(path.parent == state and re.fullmatch(r'forward-[0-9a-f]{32}\.json', path.name),
             'ReconciliationLocationInvalid')
        value = json.loads(private_release_file(path).read_text())
        need(isinstance(value, dict), 'ReconciliationInvalid')
        run = value.get('priorRun', '')
        need(re.fullmatch(r'run-[0-9a-f]{32}', run), 'ReconciliationRunInvalid')
        folder = state / run
        rows = private_release_file(folder / 'journal.jsonl').read_text().splitlines()
        need(rows and json.loads(rows[-1]).get('phase') == 'MANUAL_REVIEW_REQUIRED', 'ReconciliationPhaseInvalid')
        need(value.get('version') == 1 and value.get('decision') == 'FORWARD_ONLY'
             and value.get('historical') == {'status': 'NOT_VERIFIABLE', 'runtimeBaseline': 'UNKNOWN',
                 'otherServices': 'UNKNOWN', 'primaryException': 'UNKNOWN', 'recoveryException': 'UNKNOWN'}
             and isinstance(value.get('observedAtUtc'), str)
             and re.fullmatch(r'\d{4}-\d{2}-\d{2}T[^\s]+', value['observedAtUtc']), 'ReconciliationDecisionInvalid')
        need(value.get('evidence') == reconciliation_evidence(folder), 'ReconciliationEvidenceChanged')
        need(baseline is not None and provenance is not None and provenance.get('priorRun') == run
             and value.get('currentRuntime') == baseline and value.get('currentProvenance') == provenance,
             'ReconciliationBaselineMismatch')
        return run
    except (OSError, ValueError, TypeError, KeyError, AttributeError, backup.Blocked):
        raise Blocked('ReconciliationInvalid') from None


def git_guard(revision, originals, media_release=False, media_followup=False, finance_ingress_release=False,
              finance_pr129_release=False, finance_overview_release=False, finance_operational_release=False, finance_latency_release=False, scientific_execution_revision=None, finance_corporate_actions=False):
    need(re.fullmatch(SHA, revision), 'InvalidRevision')
    execution_revision = scientific_execution_revision or revision
    need(re.fullmatch(SHA, execution_revision), 'InvalidRevision')
    remote = command(['git', 'ls-remote', 'origin', 'refs/heads/main']).decode().split()
    need(remote and remote[0] == execution_revision, 'NotCurrentRemoteMain')
    need(command(['git', 'rev-parse', 'HEAD']).decode().strip() == execution_revision, 'CheckoutNotAcceptedMain')
    if scientific_execution_revision is not None:
        # One accepted application build, driven by separately accepted recovery code.
        need(finance_latency_release and revision == SCIENTIFIC_RECOVERY_SOURCE
             and not any((media_release, media_followup, finance_ingress_release,
                          finance_pr129_release, finance_overview_release, finance_operational_release)),
             'ScientificRecoveryScopeInvalid')
        command(['git', 'merge-base', '--is-ancestor', revision, execution_revision])
        changed = set(filter(None, command(['git', 'diff', '--no-renames', '--name-only', '-z',
                                           revision, execution_revision]).decode().split('\0')))
        need(changed <= {'scripts/deploy-standard.py',
                         'tests/deployment/test_finance_scientific_recovery.py',
                         'tests/deployment/test_finance_scientific_maintenance.py',
                         'docs/operations/deployment/README.md', 'docs/STATUS.md'},
             'ScientificRecoverySourceChanged')
        need(latency_source_contract(revision) == latency_source_contract(execution_revision),
             'ScientificRecoverySourceChanged')
        ci_green(execution_revision)
    need(not command(['git', 'status', '--porcelain', '--untracked-files=no']).strip(), 'TrackedChanges')
    command(['git', 'merge-base', '--is-ancestor', MEMORY_FETCH, revision])
    need(set(originals) == set(ROLES), 'MissingRuntimeBaseline')
    if finance_latency_release:
        need(not (media_release or media_followup or finance_ingress_release or finance_pr129_release
                  or finance_overview_release or finance_operational_release), 'ReleaseModesConflict')
        need(not finance_corporate_actions or scientific_execution_revision is None, 'CorporateCutoverScopeInvalid')
        contract = corporate_action_source_plan(revision) if finance_corporate_actions else latency_source_contract(revision)
        evidence = latency_prior_provenance(originals, contract['priorRevision'])
        ci_green(revision)
        return evidence
    if finance_operational_release:
        need(not (media_release or media_followup or finance_ingress_release or finance_pr129_release
                  or finance_overview_release), 'ReleaseModesConflict')
        operational_source_contract(revision)
        evidence = operational_provenance(originals)
        ci_green(revision)
        ci_green(OPERATIONAL_SOURCE)
        return evidence
    if finance_overview_release:
        need(not (media_release or media_followup or finance_ingress_release or finance_pr129_release), 'ReleaseModesConflict')
        overview_source_contract(revision)
        evidence = overview_provenance(originals)
        ci_green(revision)
        ci_green(OVERVIEW_SOURCE)
        return evidence
    if finance_pr129_release:
        need(not (media_release or media_followup or finance_ingress_release), 'ReleaseModesConflict')
        pr129_source_contract(revision)
        evidence = pr129_provenance(originals)
        ci_green(revision)
        ci_green(PR129_SOURCE)
        return evidence
    need(not media_followup or media_release, 'MediaFollowupModeInvalid')
    need(not (finance_ingress_release and media_release), 'ReleaseModesConflict')
    if finance_ingress_release:
        command(['git', 'merge-base', '--is-ancestor', FINANCE_INGRESS_SOURCE, revision])
        # Only an immutable, already accepted source+build input tree may enter
        # the one-off release. Later fixes to THIS script/tests/docs are allowed.
        change = command(['git', 'diff', '--no-renames', '--name-only', '-z',
                          FINANCE_INGRESS_SOURCE, revision, '--',
                          'src/', 'compose.yaml', 'compose.test.yaml',
                          'Directory.Build.props', 'global.json', '.dockerignore',
                          'infrastructure/'])
        need(not change.strip(b'\0'), 'FinanceIngressSourceChanged')
    for role, old in originals.items():
        label = old['Config']['Labels'].get(MEDIA_COMPOSITE_LABEL)
        allowed = ((media_followup and role == 'api'
                    and label == MEDIA_FOLLOWUP_COMPOSITE)
                   or (not media_release and role == 'api'
                       and accepted_prior_standard_composite(old)))
        need(allowed or not label, 'CompositeRuntimeRequiresReview')
    if media_followup:
        # The review PR moves main; pin the accepted SOURCE and permit only
        # documentation/ops/tests changes above that source commit.
        command(['git', 'merge-base', '--is-ancestor', MEDIA_FOLLOWUP_SOURCE, revision])
        command(['git', 'merge-base', '--is-ancestor', MEDIA_FOLLOWUP_BASE, revision])
        changed = set(filter(None, command(['git', 'diff', '--no-renames',
             '--name-only', '-z', MEDIA_FOLLOWUP_BASE, revision,
             '--', *MEDIA_INPUTS]).decode().split('\0')))
        need(changed == MEDIA_FOLLOWUP_API | MEDIA_FOLLOWUP_WEB,
             'MediaFollowupSourceChanged')
        verify_media_followup_baseline(originals)
    elif media_release:
        command(['git', 'merge-base', '--is-ancestor', MEDIA_ACCEPTED_SOURCE, revision])
        # Only scripts, tests and documentation may have changed since the
        # reviewed source snapshot; Dockerfile and code drift must fail closed.
        changed = command(['git', 'diff', '--no-renames', '--name-only', '-z',
                           MEDIA_ACCEPTED_SOURCE, revision, '--', *MEDIA_INPUTS])
        need(not changed.strip(b'\0'), 'MediaAcceptedSourceChanged')
    evidence = {}
    for role, old in originals.items():
        base = old['Config']['Labels'].get('org.opencontainers.image.revision', '')
        need(re.fullmatch(SHA, base), 'OldRevisionUnknown')
        try:
            need(command(['git', 'cat-file', '-t', base]).strip() == b'commit', 'OldRevisionUnavailable')
        except Blocked:
            if role != 'web' or old['Config']['Labels'].get('org.opencontainers.image.source') != NGINX_SOURCE:
                raise Blocked('OldRevisionUnavailable') from None
            evidence[role] = legacy_web_provenance(old['Image'])
            base = evidence[role]['revision']
            need(command(['git', 'cat-file', '-t', base]).strip() == b'commit', 'OldRevisionUnavailable')
        if finance_ingress_release:
            need(base == FINANCE_INGRESS_RUNTIME_REVISIONS[role], 'FinanceIngressBaselineChanged')
        if media_followup:
            need(base == MEDIA_FOLLOWUP_BASE, 'MediaRuntimeBaselineChanged')
        elif media_release:
            need(base == (MEDIA_RUNNING_API if role == 'api' else MEDIA_RUNNING_WEB),
                 'MediaRuntimeBaselineChanged')
        try:
            command(['git', 'merge-base', '--is-ancestor', base, revision])
        except Blocked:
            raise Blocked('OldRevisionNotAccepted') from None
        paths = command(['git', 'diff', '--no-renames', '--name-only', '-z', base, revision]).decode().split('\0')
        expected = ((MEDIA_FOLLOWUP_API if role == 'api' else MEDIA_FOLLOWUP_WEB)
                    if media_followup else
                    (MEDIA_API | MEDIA_KEEP_FINANCE) if role == 'api' else MEDIA_WEB)
        relevant = set()
        for path in filter(None, paths):
            # The other application's source is checked against its OWN baseline.
            other_role = 'web' if role == 'api' else 'api'
            if path.startswith(SOURCE_TREES[other_role]):
                continue
            if finance_ingress_release:
                # The one-off source input tree is pinned above. Other changes
                # may only be tests/docs/deployment script and policy metadata.
                need(path.startswith(('src/', 'infrastructure/', 'docs/', 'tests/', 'scripts/'))
                     or path in {'compose.yaml', 'compose.test.yaml',
                                 'Directory.Build.props', 'global.json', '.dockerignore',
                                 'AGENTS.md', '.github/workflows/ci.yml', 'README.md',
                                 'ROADMAP.md', 'ARCHITECTURE.md', 'TESTING.md',
                                 '.gitleaksignore'}, 'FinanceIngressUnexpectedPath')
            elif media_release:
                if path.startswith('src/') or path in MEDIA_INPUTS:
                    need(path in expected, 'OutsideMediaScope')
                    relevant.add(path)
                else:
                    need(path.startswith(('docs/', 'tests/', 'scripts/'))
                         or path in {'AGENTS.md', '.github/workflows/ci.yml', 'README.md',
                                     'ROADMAP.md', '.gitleaksignore'},
                         'OutsideMediaScope')
            else:
                need(path in APP_FILES or path.startswith(('docs/', 'tests/', 'scripts/'))
                     or path in {'AGENTS.md', '.github/workflows/ci.yml'}, 'OutsideStandardScope')
        if media_release:
            need(relevant == expected, 'MediaInputsMissing')
    ci_green(revision)
    return evidence


def verify_media_followup_baseline(originals):
    # Bind the current immutable images to the private receipt and composition
    # of the successful first release; a mere container label cannot attest it.
    previous = (Path.home() / '.local/state/bigbrain-standard'
                / MEDIA_FOLLOWUP_RUN)
    for filename in ('receipt.json', 'media-composition.json'):
        path = previous / filename
        backup.no_symlinks(path)
        info = path.stat()
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
             and stat.S_IMODE(info.st_mode) == 0o600,
             'MediaPriorReceiptInvalid')
    receipt = json.loads((previous / 'receipt.json').read_text())
    manifest_path = previous / 'media-composition.json'
    manifest = json.loads(manifest_path.read_text())
    need(receipt.get('revision') == MEDIA_FOLLOWUP_BASE
         and receipt.get('images') == {role: old['Image'] for role, old in originals.items()},
         'MediaPriorReceiptMismatch')
    need('sha256:' + backup.digest(manifest_path) == MEDIA_FOLLOWUP_COMPOSITE
         and manifest.get('acceptedMain') == MEDIA_FOLLOWUP_BASE
         and manifest.get('acceptedSourceBase') == MEDIA_ACCEPTED_SOURCE
         and manifest.get('runningApiBase') == MEDIA_RUNNING_API
         and manifest.get('mode') == 'one-off-media-release',
         'MediaPriorCompositionMismatch')
    blobs = manifest.get('overlaidFinanceBlobs', {})
    need(isinstance(blobs, dict) and set(blobs) == MEDIA_KEEP_FINANCE,
         'MediaPriorFinanceMissing')
    for path in sorted(MEDIA_KEEP_FINANCE):
        old = command(['git', 'rev-parse', MEDIA_RUNNING_API + ':' + path]).decode().strip()
        accepted = command(['git', 'rev-parse', MEDIA_FOLLOWUP_BASE + ':' + path]).decode().strip()
        need(blobs[path] == {'acceptedMainBlob': accepted, 'runningFinanceBlob': old},
             'MediaPriorFinanceMismatch')


def timesync_host_identity(container, service):
    declared = [m for m in service.get('volumes', []) if m.get('target') == '/host-timesync']
    actual = [m for m in container['Mounts'] if m['Destination'] == '/host-timesync']
    need(len(declared) == len(actual) == 1, 'TimesyncMountMissing')
    mount, live = declared[0], actual[0]
    source = Path('/run/systemd/timesync')
    need(mount.get('type') == live.get('Type') == 'bind'
         and mount.get('source') == live.get('Source') == str(source)
         and mount.get('read_only') is True and live.get('RW') is False
         and live.get('Propagation') == 'rprivate'
         and mount.get('bind', {}).get('propagation', 'rprivate') == 'rprivate', 'TimesyncMountMismatch')
    backup.no_symlinks(source)
    before = source.stat()
    need(stat.S_ISDIR(before.st_mode), 'TimesyncNotDirectory')
    return source, before


def timesync_identity(container, service):
    source, before = timesync_host_identity(container, service)
    # stat runs as the existing container user; no writes, shell, root override or restart.
    fields = docker('exec', container['Id'], 'stat', '-c', '%d:%i:%f', '/host-timesync').decode().strip().split(':')
    need(len(fields) == 3 and all(re.fullmatch(r'[0-9a-f]+', x) for x in fields), 'TimesyncIdentityUnknown')
    after = source.stat()
    identity = (before.st_dev, before.st_ino)
    need(identity == (after.st_dev, after.st_ino) == (int(fields[0]), int(fields[1]))
         and stat.S_ISDIR(int(fields[2], 16)), 'TimesyncIdentityMismatch')
    return identity


def writable_layer(role, container, service):
    identity = None
    for row in docker('diff', container['Id']).decode().splitlines():
        if role == 'api' and row == 'A /host-timesync':
            identity = timesync_identity(container, service)
            continue
        # The approved unprivileged Nginx image creates cache directories;
        # Docker reports its two parent directories as metadata-changed.
        # Only C, never A/D, and no other path receives this exception.
        if role == 'web' and row in ('C /var', 'C /var/cache'):
            continue
        need(re.fullmatch(r'[ACD] /.+', row) and any(row[2:] == p or row[2:].startswith(p + '/')
             for p in ('/tmp', '/var/cache/nginx', '/var/run', '/run')), 'RollbackImageHasRuntimeRepairs')
    return identity


def release_config(config, images):
    need(config.get('name') == PROJECT, 'WrongComposeProject')
    result = copy.deepcopy(config)
    result['services'] = {r: result['services'][r] for r in ROLES}
    for role, service in result['services'].items():
        need(not any(k in service for k in ('profiles', 'extends', 'env_file', 'label_file', 'configs', 'secrets', 'develop', 'volumes_from', 'links')), 'UnsupportedCompose')
        service.pop('build', None)
        service.pop('depends_on', None)
        service['image'] = images[role]
        service['pull_policy'] = 'never'
    # Retain only named volumes referenced by the projected API/Web services.
    # Every retained resource remains external: Compose must not create volumes.
    used = {mount['source']
            for service in result['services'].values()
            for mount in service.get('volumes', [])
            if mount.get('type') == 'volume'}
    need(used <= set(result.get('volumes', {})), 'VolumeDeclarationMissing')
    for kind in ('volumes', 'networks'):
        result[kind] = {key: {'name': entry['name'], 'external': True}
                        for key, entry in result.get(kind, {}).items()
                        if kind != 'volumes' or key in used}
    result.pop('configs', None)
    result.pop('secrets', None)
    return result


def schemas(roots):
    result = {}
    for target, names in backup.EXPECTED.items():
        for name in names:
            path = roots[target][0] / name
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=3)) as db:
                db.execute('PRAGMA query_only=ON')
                result[target + '/' + name] = db.execute(
                    'SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name').fetchall()
    return result


def snapshot_matches(rendered, expected):
    # Compose's canonical output is already dollar-escaped for safe re-use.
    # Re-rendering may add empty IPAM metadata or omit empty top-level maps.
    for value in (rendered, expected):
        for network in value.get('networks', {}).values():
            if network.get('ipam') == {}:
                network.pop('ipam')
        for key in ('volumes', 'networks'):
            if value.get(key) == {}:
                value.pop(key)
    return rendered == expected


def save(path, value):
    # Exclusive artifacts: no existing file or recovery evidence is overwritten.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w', encoding='utf8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def failure_detail(error, operation, include_context=True):
    # An exception message (including a Blocked message) may contain private
    # paths, environment values or subprocess output. Only fixed codes escape.
    codes = {
        'CommandFailed', 'CommandInterrupted', 'ServiceIdentityAmbiguous',
        'ReplacementConfigChanged', 'ReplacementIdentityChanged', 'ReplacementExited',
        'HealthDeadline', 'TimesyncIdentityMismatch', 'UncleanStop',
        'OtherServiceChanged', 'RuntimeChanged', 'ProbeStillRunning',
        'BackupDataUnverified', 'BackupDirectoryChanged', 'SchemaChangedNoAutomaticRollback',
        'DatabaseCoverageChanged', 'DatabaseIdentityChanged', 'BackupVolumesChanged',
        'BackupImageIdentity', 'BackupOperatorUser', 'BackupHelperIdentity',
        'BackupHelperIsolation', 'BackupHelperMounts', 'BackupHelperFailed',
        'BackupHelperJournal', 'BackupCopyMismatch', 'BackupRuntimeMismatch',
        'RuntimeImageBindingChanged', 'BuildProvenanceChanged', 'SnapshotChanged',
        'BackupChangedDuringProbe', 'ProbeExited', 'ProbeHealthDeadline',
        'ProbeUncleanStop', 'ProbeSchemaChanged', 'ProbeCleanupUncertain',
    }
    kind = next((name for cls, name in (
        (Uncertain, 'Uncertain'), (Blocked, 'Blocked'), (backup.Blocked, 'BackupBlocked'),
        (KeyboardInterrupt, 'KeyboardInterrupt'), (SystemExit, 'SystemExit'),
        (OSError, 'OSError'), (ValueError, 'ValueError'), (KeyError, 'KeyError'),
        (TypeError, 'TypeError')) if isinstance(error, cls)), 'UnexpectedError')
    reason = (error.args[0] if isinstance(error, (Blocked, backup.Blocked))
              and len(error.args) == 1 and isinstance(error.args[0], str)
              and error.args[0] in codes else kind)
    detail = {'operation': operation, 'kind': kind, 'reason': reason}
    # identify_replacement can fail while handling a failed Compose command.
    # Retain that fixed-code context too, without serializing a traceback.
    if include_context and error.__context__ is not None:
        context = failure_detail(error.__context__, operation, include_context=False)
        detail['context'] = {k: context[k] for k in ('kind', 'reason')}
    return detail


def record(folder, phase, **details):
    with (folder / 'journal.jsonl').open('a', encoding='utf8') as stream:
        stream.write(json.dumps({'phase': phase, 'at': backup.utc(), **details}) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(folder)


def no_pending_run(state, reconciliation=None, baseline=None, provenance=None):
    resolved = validate_reconciliation(state, reconciliation, baseline, provenance) if reconciliation else None
    for folder in state.glob('run-*'):
        journal = folder / 'journal.jsonl'
        try:
            rows = journal.read_text().splitlines() if journal.exists() else []
            phase = json.loads(rows[-1])['phase'] if rows else None
        except (ValueError, KeyError, TypeError):
            raise Blocked('PreviousRunNeedsReview') from None
        need(phase in {'PASS', 'ROLLED_BACK', 'PRE_SWITCH_FAILED'}
             or phase == 'MANUAL_REVIEW_REQUIRED' and folder.name == resolved, 'PreviousRunNeedsReview')


def volume_sources(container):
    """Daemon metadata only; never traverse host production directories."""
    need(container['Config'].get('User') in {'1654', '1654:1654'}, 'BackupApiUser')
    selected = []
    for target in backup.EXPECTED:
        matches = [m for m in container['Mounts'] if m['Destination'] == target]
        need(len(matches) == 1 and matches[0]['Type'] == 'volume', 'BackupMountMismatch')
        mount = matches[0]
        name, source = mount.get('Name', ''), mount['Source']
        need(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]+', name)
             and source == str(Path(source)) and Path(source).is_absolute()
             and '..' not in Path(source).parts, 'BackupVolumeIdentity')
        info = json.loads(docker('volume', 'inspect', name))
        need(len(info) == 1 and info[0]['Name'] == name and info[0]['Mountpoint'] == source
             and info[0]['Driver'] == 'local' and not info[0].get('Options'), 'BackupVolumeIdentity')
        for other in container['Mounts']:
            if other is mount:
                continue
            path = Path(other['Source'])
            need(other.get('Name') != name and not Path(source).is_relative_to(path)
                 and not path.is_relative_to(source)
                 and not other['Destination'].startswith(target + '/'), 'BackupVolumeOverlap')
        selected.append({k: mount[k] for k in ('Type', 'Name', 'Source', 'Destination')})
    need(len(selected) == 5, 'BackupVolumeCoverage')
    return {'Mounts': selected}


def data_snapshot(roots):
    directories = {}
    for target, (path, _) in roots.items():
        backup.no_symlinks(path)
        s = path.stat()
        need(stat.S_ISDIR(s.st_mode) and s.st_uid == 1654 and s.st_gid == 0
             and stat.S_IMODE(s.st_mode) == 0o755, 'BackupDirectoryIdentity')
        directories[target] = [s.st_dev, s.st_ino, s.st_uid, s.st_gid, stat.S_IMODE(s.st_mode)]
    inventory, _ = backup.inventory(roots)
    need(all(v['uid'] == v['gid'] == 1654 and v['mode'] in (0o600, 0o644)
             for v in inventory.values()), 'BackupDatabasePermissions')
    schema = schemas(roots)  # mode=ro/query_only; SQLite may create WAL/SHM files.
    for target, (path, _) in roots.items():
        for name in backup.EXPECTED[target]:
            for suffix in ('-wal', '-shm'):
                sidecar = path / (name + suffix)
                try:
                    s = sidecar.lstat()
                except FileNotFoundError:
                    continue  # normal SQLite close/removal, not a required invariant
                need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == s.st_gid == 1654
                     and stat.S_IMODE(s.st_mode) in (0o600, 0o644), 'BackupSidecarPermissions')
    return json.loads(json.dumps({'directories': directories, 'inventory': inventory, 'schemas': schema}))


def same_data(before, after):
    need(before['directories'] == after['directories'], 'BackupDirectoryChanged')
    need(before['schemas'] == after['schemas'], 'SchemaChangedNoAutomaticRollback')
    old, new = before['inventory'], after['inventory']
    need(old.keys() == new.keys(), 'DatabaseCoverageChanged')
    need(all(old[key][field] == new[key][field] for key in old for field in IDENTITY_FIELDS),
         'DatabaseIdentityChanged')


def backup_helper(request):
    """Internal one-shot entrypoint, copied from accepted code; no new operator CLI."""
    need(os.getuid() == os.getgid() == 1654 and os.getgroups() in ([], [1654]), 'BackupHelperUser')
    need(sqlite3.sqlite_version == '3.53.4', 'BackupSQLiteVersion')
    os.umask(0o077)
    HELPER_HOME.mkdir(mode=0o700)  # exclusive; retained container layer, never tmpfs
    record(HELPER_HOME, 'STARTED')
    try:
        roots = backup.sources(request['sources'])
        before = data_snapshot(roots)
        if request['baseline'] is not None:
            same_data(request['baseline'], before)
        save(HELPER_HOME / 'baseline.json', before)
        result = {'data': before}
        if request['backup']:
            folder = backup.run_backup(roots, HELPER_HOME / 'backups', request['identity'],
                                       lambda: same_data(before, data_snapshot(roots)))
            result.update(backupId=folder.name, manifestSha256=backup.verify_set(folder))
        same_data(before, data_snapshot(roots))
        save(HELPER_HOME / 'result.json', result)
        record(HELPER_HOME, 'PASS')
    except BaseException:
        record(HELPER_HOME, 'MANUAL_REVIEW_REQUIRED')
        raise


def helper_archive(request):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as bundle:
        files = {path: (ROOT / path).read_bytes() for path in
                 ('scripts/deploy-standard.py', 'scripts/approved-ops/backup_support.py')}
        files['request.json'] = json.dumps(request).encode()
        for path, body in files.items():
            info = tarfile.TarInfo('standard-code/' + path)
            info.mode, info.size = 0o444, len(body)
            bundle.addfile(info, io.BytesIO(body))
    return stream.getvalue()


def verify_private_copy(folder):
    """docker cp without -a makes a separate caller-owned copy; persist before use."""
    for path in [folder, *folder.rglob('*')]:
        s = path.lstat()
        need(s.st_uid == os.geteuid() and not path.is_symlink(), 'BackupCopyOwner')
        if stat.S_ISDIR(s.st_mode):
            need(stat.S_IMODE(s.st_mode) == 0o700, 'BackupCopyMode')
            sync_dir(path)
        else:
            need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and stat.S_IMODE(s.st_mode) == 0o600,
                 'BackupCopyMode')
            with path.open('rb') as stream:
                os.fsync(stream.fileno())
    sync_dir(folder.parent)



SCIENTIFIC_RECOVERY_SOURCE = 'a7449e9c38b6820c8cbbd606c829df31511f5a29'
SCIENTIFIC_BLOCK_MARKER = Path('/run/bigbrain-finance-maintenance.block')
SCIENTIFIC_FILES = ('eodhd-market-memory.db', 'eodhd-market-memory.db-wal', 'eodhd-market-memory.db-shm')
SCIENTIFIC_CHECKS = {
    'bootAndSystemdStartsBlocked', 'otherAuthorizedLaunchersBlocked', 'exclusiveOperatorWindow',
    'apiCgroupEmpty', 'allConsumersAndNamespacesAccounted', 'noFileHoldersOrLocks',
    'fuseExemptionsQualified', 'scientificAuthoritySettled', 'sqliteRecoveryFilesPreserved',
    'researchHistoryPreserved',
}


def scientific_block_identity():
    info = SCIENTIFIC_BLOCK_MARKER.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1
         and stat.S_IMODE(info.st_mode) == 0o600, 'ScientificStartBarrierInvalid')
    return {'device': info.st_dev, 'inode': info.st_ino, 'mtimeNs': info.st_mtime_ns}


def scientific_subject_device(source):
    source = Path(source)
    need(source.is_absolute() and ".." not in source.parts, 'ScientificSubjectMountInvalid')
    mounts = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        fields = line.split()
        separator = fields.index('-')
        mount = fields[4]
        for encoded, decoded in ((r'\040', ' '), (r'\011', '\t'), (r'\134', '\\')):
            mount = mount.replace(encoded, decoded)
        mounts.append((Path(mount), fields[2], fields[separator + 1]))
    devices = set()
    for name in SCIENTIFIC_FILES:
        subject = source / name
        candidates = [m for m in mounts if subject == m[0] or m[0] in subject.parents]
        need(bool(candidates), 'ScientificSubjectMountInvalid')
        mount = max(candidates, key=lambda m: len(m[0].parts))
        need(not mount[2].startswith('fuse'), 'ScientificSubjectMountInvalid')
        devices.add(mount[1])
    need(len(devices) == 1, 'ScientificSubjectMountInvalid')
    return devices.pop()


def root_scientific_receipt(path):
    # The root operator attests host observations; this is not an autonomous host audit.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_uid == 0 and before.st_gid == os.getegid()
             and before.st_nlink == 1 and stat.S_IMODE(before.st_mode) == 0o640
             and 0 < before.st_size <= 16384, 'ScientificReceiptCustodyInvalid')
        body = stream.read(16385)
        after = os.fstat(stream.fileno())
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_uid', 'st_gid', 'st_mode', 'st_nlink')
        need(len(body) == before.st_size and all(getattr(before, k) == getattr(after, k) for k in fields),
             'ScientificReceiptChanged')
    return body


def validate_scientific_receipt(body, request_hash, subject_device):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'ScientificReceiptDuplicateKey')
            result[key] = value
        return result
    try:
        value = json.loads(body, object_pairs_hook=pairs)
        need(set(value) == {'version', 'requestSha256', 'checks', 'files', 'schemaVersion',
                           'lsofExit', 'lsofWarnings', 'holderCount', 'fuserExit', 'fuserHolderCount',
                           'auditErrors', 'researchPendingOrRunning', 'recurringPrograms',
                           'finiteOrLearningUnsettled', 'historyBeforeSha256', 'historyAfterSha256', 'lease'},
             'ScientificReceiptFieldsInvalid')
        need(type(value['version']) is int and value['version'] == 1
             and value['requestSha256'] == request_hash, 'ScientificReceiptBindingMismatch')
        need(set(value['checks']) == SCIENTIFIC_CHECKS
             and all(v is True for v in value['checks'].values()), 'ScientificEvidenceIncomplete')
        for key, expected in (('schemaVersion', 99), ('lsofExit', 1), ('holderCount', 0),
                              ('fuserExit', 1), ('fuserHolderCount', 0),
                              ('researchPendingOrRunning', 0), ('recurringPrograms', 0)):
            need(type(value[key]) is int and value[key] == expected, 'ScientificEvidenceIncomplete')
        need(value['lsofWarnings'] == [] and value['auditErrors'] == []
             and value['finiteOrLearningUnsettled'] is False, 'ScientificEvidenceIncomplete')
        need(set(value['files']) == set(SCIENTIFIC_FILES), 'ScientificSubjectFilesInvalid')
        for name, info in value['files'].items():
            if info is None:
                need(name != SCIENTIFIC_FILES[0], 'ScientificSubjectFilesInvalid')
                continue
            need(set(info) == {'device', 'inode', 'bytes'}
                 and re.fullmatch(r'[0-9]+:[0-9]+', info['device']) is not None
                 and type(info['inode']) is int and info['inode'] > 0
                 and type(info['bytes']) is int and info['bytes'] >= 0, 'ScientificSubjectFilesInvalid')
        present = [info for info in value['files'].values() if info is not None]
        need(value['files'][SCIENTIFIC_FILES[0]]['bytes'] > 0
             and all(info['device'] == subject_device for info in present)
             and len({info['inode'] for info in present}) == len(present), 'ScientificSubjectFilesInvalid')
        before, after = value['historyBeforeSha256'], value['historyAfterSha256']
        need(isinstance(before, str) and re.fullmatch(r'sha256:[0-9a-f]{64}', before)
             and before == after, 'ScientificHistoryChanged')
        lease = value['lease']
        need(set(lease) == {'disposition', 'rowsAfter', 'deletedRows', 'totalChanges', 'ownerSha256'},
             'ScientificLeaseDispositionInvalid')
        need(type(lease['rowsAfter']) is int and lease['rowsAfter'] == 0
             and type(lease['deletedRows']) is int and type(lease['totalChanges']) is int,
             'ScientificLeaseDispositionInvalid')
        if lease['disposition'] == 'AbsentAfterStop':
            need(lease['deletedRows'] == lease['totalChanges'] == 0 and lease['ownerSha256'] is None,
                 'ScientificLeaseDispositionInvalid')
        else:
            need(lease['disposition'] == 'ExactOrphanRemoved'
                 and lease['deletedRows'] == lease['totalChanges'] == 1
                 and isinstance(lease['ownerSha256'], str)
                 and re.fullmatch(r'sha256:[0-9a-f]{64}', lease['ownerSha256']),
                 'ScientificLeaseDispositionInvalid')
        return hashlib.sha256(body).hexdigest()
    except (ValueError, TypeError, KeyError, AttributeError):
        raise Blocked('ScientificReceiptInvalid') from None


# One bounded PR145 transition. This deliberately does not grant future migrations.
CORPORATE_ACTION_PRIOR_IMAGE = 'sha256:8c7cf40b28d1cc351e44b13d4a414e365fbb0ebe41cc4243d7725ebe07879d35'
CORPORATE_ACTION_OLD_PATH = '/finance-data/eodhd-market-memory.db'
CORPORATE_ACTION_CUTOVER_CHECKS = {
    'newOwnerApproval', 'exclusiveOperatorWindow', 'allStartPathsBlocked',
    'exclusiveSelectedFilePublication', 'noPendingBackgroundResearchWork',
    'automaticSystemdStartBlocked', 'allAffectedWritersStopped',
    'completeProcessAndFileAudit', 'originalSqliteFilesPreserved',
    'qualifiedInputFullFieldReconciled', 'allSevenGovInfoImportsReconciled',
    'researchHistoryPreserved', 'sameFileRollbackQualified',
    'persistentReleaseAndRollbackMappingsVerified',
}


def cutover_json(body):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'CorporateCutoverDuplicateKey')
            result[key] = value
        return result
    try:
        return json.loads(body, object_pairs_hook=pairs)
    except (ValueError, TypeError):
        raise Blocked('CorporateCutoverEvidenceInvalid') from None


def cutover_digest(value):
    return 'sha256:' + hashlib.sha256(json.dumps(value, sort_keys=True,
        separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()


def validate_cutover_authority(body, revision):
    value = cutover_json(body)
    need(isinstance(value, dict) and set(value) == {
        'version', 'revision', 'priorRevision', 'priorImage', 'operator',
        'ownerApprovalSha256', 'oldDatabasePath', 'newDatabasePath',
        'qualifiedInputSha256', 'qualifiedInputBytes', 'isolatedRestoreProofSha256',
        'currentBinaryRollbackProofSha256', 'sevenGovInfoNativeMetadataSha256',
        'bootProjectDirectory', 'bootBaselineSha256', 'qualifiedScopeSha256',
        'qualifiedInputPath', 'qualifiedScopePath', 'nativeGovInfoPackagePath', 'operatorCodeSha256'}, 'CorporateCutoverAuthorityFields')
    need(type(value['version']) is int and value['version'] == 1
         and value['revision'] == revision
         and value['priorRevision'] == CORPORATE_ACTION_AUTHORITY_BASE
         and value['priorImage'] == CORPORATE_ACTION_PRIOR_IMAGE,
         'CorporateCutoverAuthorityBinding')
    need(isinstance(value['operator'], str) and 1 <= len(value['operator']) <= 160
         and value['operator'].strip() == value['operator']
         and not any(ord(c) < 32 for c in value['operator']), 'CorporateCutoverOperatorInvalid')
    need(value['oldDatabasePath'] == CORPORATE_ACTION_OLD_PATH
         and isinstance(value['newDatabasePath'], str)
         and re.fullmatch(r'/finance-data/eodhd-qualified-[0-9a-f]{16}\.db',
                          value['newDatabasePath']), 'CorporateCutoverDatabaseInvalid')
    for key in ('ownerApprovalSha256', 'qualifiedInputSha256', 'isolatedRestoreProofSha256',
                'currentBinaryRollbackProofSha256', 'sevenGovInfoNativeMetadataSha256',
                'bootBaselineSha256', 'qualifiedScopeSha256'):
        need(isinstance(value[key], str) and re.fullmatch(r'sha256:[0-9a-f]{64}', value[key]),
             'CorporateCutoverProofMissing')
    need(type(value['qualifiedInputBytes']) is int and value['qualifiedInputBytes'] > 0,
         'CorporateCutoverInputInvalid')
    need(value['bootProjectDirectory'] == '/home/enigma/BigBrain/apps/bigbrain',
         'CorporateCutoverBootDirectoryInvalid')
    for key in ('qualifiedInputPath', 'qualifiedScopePath', 'nativeGovInfoPackagePath'):
        path = Path(value[key])
        need(path.is_absolute() and '..' not in path.parts
             and path.is_relative_to('/home/enigma/.local/state/'), 'CorporateCutoverInputPathInvalid')
    expected_code = {'finance-corporate-cutover-operator.py', 'finance-corporate-cutover-receipt.py',
                     'finance-govinfo-native-export.py'}
    need(isinstance(value['operatorCodeSha256'], dict) and set(value['operatorCodeSha256']) == expected_code
         and all(isinstance(v, str) and re.fullmatch(r'sha256:[0-9a-f]{64}', v)
                 for v in value['operatorCodeSha256'].values()), 'CorporateCutoverOperatorCodeInvalid')
    return value


def cutover_finance_mount(container):
    mounts = container.get('Mounts', [])
    matches = [m for m in mounts if m.get('Destination') == '/finance-data']
    need(len(matches) == 1 and matches[0].get('Type') == 'volume' and matches[0].get('RW') is True
         and matches[0].get('Name') == PROJECT + '_finance-market-data', 'CorporateCutoverVolumeChanged')
    selected = matches[0]
    source = Path(selected['Source'])
    need(source.is_absolute() and '..' not in source.parts and str(source) == selected['Source'],
         'CorporateCutoverVolumeChanged')
    for other in mounts:
        if other is selected:
            continue
        target = Path(other['Destination'])
        other_source = Path(other['Source'])
        need(target.is_absolute() and '..' not in target.parts
             and not Path('/finance-data').is_relative_to(target)
             and not target.is_relative_to('/finance-data')
             and not source.is_relative_to(other_source) and not other_source.is_relative_to(source),
             'CorporateCutoverFinanceMountOverlay')
    return selected


def cutover_environment(env, path):
    need(isinstance(env, dict), 'CorporateCutoverEnvironmentInvalid')
    keys = [k for k in env if k.replace('__', ':').lower() == 'finance:eodhd:databasepath']
    need(len(keys) <= 1, 'CorporateCutoverEnvironmentAmbiguous')
    result = copy.deepcopy(env)
    if keys:
        result[keys[0]] = path
    else:
        result['Finance__Eodhd__DatabasePath'] = path
    return result


def cutover_maintenance_environment(env):
    """Temporary first-start isolation; permanent mappings change DatabasePath only."""
    result = copy.deepcopy(env)
    normalized = {}
    for key in result:
        name = key.replace('__', ':').lower()
        need(name not in normalized, 'CorporateCutoverEnvironmentAmbiguous')
        normalized[name] = key
    settings = {
        'Finance__Eodhd__Enabled': 'false', 'Finance__Fred__Enabled': 'false',
        'Finance__ResearchScheduler__Enabled': 'false',
        'Finance__ResearchScheduler__WikiHistorical__Enabled': 'false',
        'Finance__ResearchScheduler__EtfHistorical__Enabled': 'false',
        'Finance__RecurringLocalReasoner__Enabled': 'false',
        'Finance__ObservationRuntime__Enabled': 'false',
        'Finance__ResearchOperations__MaintenancePaused': 'true',
        'Finance__Datasets__OwnerDropDirectory': '/proc/finance-pr145-owner-drop-disabled',
    }
    for key, value in settings.items():
        result[normalized.get(key.replace('__', ':').lower(), key)] = value
    return result


def cutover_mapping(config, path):
    result = copy.deepcopy(config)
    result['services']['api']['environment'] = cutover_environment(
        result['services']['api'].get('environment'), path)
    return result


def validate_cutover_persistent_mapping(before, rendered, expected):
    # The installed systemd unit consumes the default Compose model. Compare its
    # actual rendered model; a private STANDARD snapshot is insufficient.
    need(before.get('name') == rendered.get('name') == PROJECT
         and set(before.get('services', {})) == set(rendered.get('services', {}))
         and 'api' in rendered['services'], 'CorporateCutoverBootMappingInvalid')
    comparison = copy.deepcopy(rendered)
    api = comparison['services']['api']
    need('build' not in api and api.get('pull_policy') == 'never'
         and api == expected,
         'CorporateCutoverBootApiMismatch')
    comparison['services']['api'] = copy.deepcopy(before['services']['api'])
    need(snapshot_matches(comparison, copy.deepcopy(before)), 'CorporateCutoverBootOtherChanged')


def validate_cutover_receipt(body, request, request_hash, phase, selected_identity=None):
    need(phase in ('prepared', 'migrated', 'rollback', 'recovered'), 'CorporateCutoverPhaseInvalid')
    value = cutover_json(body)
    need(isinstance(value, dict) and set(value) == {
        'version', 'requestSha256', 'phase', 'checks', 'originalFilesSha256',
        'selectedFile', 'schemaVersion', 'leaseRows', 'holders', 'auditErrors',
        'sourceScopedResearchSha256', 'qualifiedScopedResearchSha256', 'qualifiedScopeSha256', 'reconciliationSha256',
        'sevenGovInfoNativeMetadataSha256', 'persistentMappingSha256', 'preMigrationInput', 'readback', 'committedStateSha256', 'sourceInventorySha256'},
        'CorporateCutoverReceiptFields')
    need(type(value['version']) is int and value['version'] == 1
         and value['requestSha256'] == request_hash and value['phase'] == phase,
         'CorporateCutoverReceiptBinding')
    need(isinstance(value['checks'], dict) and set(value['checks']) == CORPORATE_ACTION_CUTOVER_CHECKS
         and all(v is True for v in value['checks'].values()), 'CorporateCutoverEvidenceIncomplete')
    authority = request['authority']
    need(type(value['schemaVersion']) is int and value['schemaVersion'] == (99 if phase == 'prepared' else 100)
         and type(value['leaseRows']) is int and value['leaseRows'] == 0
         and value['holders'] == [] and value['auditErrors'] == [],
         'CorporateCutoverEvidenceIncomplete')
    need(value['sevenGovInfoNativeMetadataSha256'] == authority['sevenGovInfoNativeMetadataSha256']
         and value['qualifiedScopeSha256'] == authority['qualifiedScopeSha256']
         and value['sourceScopedResearchSha256'] == value['qualifiedScopedResearchSha256'],
         'CorporateCutoverReconciliationChanged')
    for key in ('originalFilesSha256', 'sourceScopedResearchSha256', 'qualifiedScopedResearchSha256', 'qualifiedScopeSha256',
                'reconciliationSha256', 'persistentMappingSha256', 'sourceInventorySha256'):
        need(isinstance(value[key], str) and re.fullmatch(r'sha256:[0-9a-f]{64}', value[key]),
             'CorporateCutoverProofMissing')
    readback = value['readback']
    need(isinstance(readback, dict) and set(readback) == {'runId', 'checksum'}
         and isinstance(readback['runId'], str) and re.fullmatch(r'backtest-[0-9a-f]{16}', readback['runId'])
         and isinstance(readback['checksum'], str) and re.fullmatch(r'sha256:[0-9a-f]{64}', readback['checksum'])
         and isinstance(value['committedStateSha256'], str)
         and re.fullmatch(r'sha256:[0-9a-f]{64}', value['committedStateSha256']),
         'CorporateCutoverReadbackProofInvalid')
    selected = value['selectedFile']
    need(isinstance(selected, dict) and set(selected) == {'path', 'device', 'inode', 'bytes', 'sha256'}
         and selected['path'] == authority['newDatabasePath']
         and isinstance(selected['device'], str) and re.fullmatch(r'[0-9]+:[0-9]+', selected['device'])
         and selected['device'] == request['subjectDevice']
         and type(selected['inode']) is int and selected['inode'] > 0
         and type(selected['bytes']) is int and selected['bytes'] > 0
         and (selected['sha256'] is None and phase != 'prepared' or isinstance(selected['sha256'], str)
              and re.fullmatch(r'sha256:[0-9a-f]{64}', selected['sha256'])),
         'CorporateCutoverSelectedFileInvalid')
    recovery = value['preMigrationInput']
    need(isinstance(recovery, dict) and set(recovery) == {'path','identity','bytes','sha256','baseSha256','sequenceReceiptSha256'}
         and recovery['path'] == authority['qualifiedInputPath']
         and recovery['baseSha256'] == authority['qualifiedInputSha256']
         and isinstance(recovery['identity'], list) and len(recovery['identity']) == 5
         and all(type(v) is int for v in recovery['identity'])
         and recovery['identity'][0] >= 0 and recovery['identity'][1] > 0
         and type(recovery['bytes']) is int and recovery['identity'][2] == recovery['bytes'] > 0
         and isinstance(recovery['sha256'], str) and re.fullmatch(r'sha256:[0-9a-f]{64}', recovery['sha256'])
         and isinstance(recovery['sequenceReceiptSha256'], str)
         and re.fullmatch(r'sha256:[0-9a-f]{64}', recovery['sequenceReceiptSha256']), 'CorporateCutoverRecoveryInputInvalid')
    need((os.major(recovery['identity'][0]),os.minor(recovery['identity'][0]),recovery['identity'][1])
         != (*map(int,selected['device'].split(':')),selected['inode']), 'CorporateCutoverRecoveryInputIsActiveFile')
    if phase == 'prepared':
        need(selected['sha256'] == recovery['sha256'] and selected['bytes'] == recovery['bytes'],
             'CorporateCutoverInputChanged')
    else:
        need(selected_identity is not None
             and (selected['device'], selected['inode']) == tuple(selected_identity),
             'CorporateCutoverActiveFileChanged')
    return value


class ReadbackUnknown(Blocked):
    pass


def _readback_require(okay, reason):
    if not okay:
        raise ReadbackUnknown(reason)


def _unique_json(pairs):
    result = {}
    for key, value in pairs:
        _readback_require(key not in result, 'ReadbackDuplicateJsonKey')
        result[key] = value
    return result


def cutover_authenticated_readback(environment, expected, *, connection_factory=None):
    require = _readback_require
    require(isinstance(environment, dict), 'ReadbackEnvironmentInvalid')
    require(environment.get('Security__FinanceAccessRequired', '').lower() == 'true', 'ReadbackAccessBoundaryRequired')
    token = environment.get('Security__FinanceAccessToken', '')
    require(isinstance(token, str) and 48 <= len(token) <= 256 and all(33 <= ord(c) <= 126 for c in token), 'ReadbackTokenInvalid')
    require(isinstance(expected, dict) and set(expected) == {'runId', 'checksum'}, 'ReadbackAuthorityInvalid')
    run_id, checksum = expected['runId'], expected['checksum']
    require(isinstance(run_id, str) and re.fullmatch(r'backtest-[0-9a-f]{16}', run_id), 'ReadbackRunIdentityInvalid')
    require(isinstance(checksum, str) and re.fullmatch(r'sha256:[0-9a-f]{64}', checksum), 'ReadbackChecksumInvalid')
    path = '/api/v1/modules/finance/backtests/' + run_id + '?eventLimit=1&fillLimit=1'
    make_connection = connection_factory or http.client.HTTPConnection
    deadline, limit = time.monotonic() + 25, 2 * 1024 * 1024
    def timeout():
        remaining = deadline - time.monotonic()
        require(remaining > 0, 'ReadbackDeadlineExceeded')
        return min(8, remaining)
    def request(authorization):
        connection = None
        try:
            connection = make_connection('127.0.0.1', 18080, timeout=timeout())
            headers = {'Accept': 'application/json', 'Connection': 'close'}
            if authorization:
                headers['Authorization'] = 'Bearer ' + token
            connection.request('GET', path, headers=headers)
            if connection.sock is not None:
                connection.sock.settimeout(timeout())
            response = connection.getresponse()
            length = response.getheader('Content-Length')
            if length is not None:
                require(length.isdecimal() and int(length) <= limit, 'ReadbackResponseTooLarge')
            chunks, size = [], 0
            while True:
                remaining = timeout()
                if connection.sock is not None:
                    connection.sock.settimeout(remaining)
                chunk = response.read1(min(65536, limit + 1 - size))
                if not chunk:
                    break
                size += len(chunk)
                require(size <= limit, 'ReadbackResponseTooLarge')
                chunks.append(chunk)
            return response.status, b''.join(chunks)
        except ReadbackUnknown:
            raise
        except Exception as error:
            raise ReadbackUnknown('ReadbackTransport_' + type(error).__name__) from None
        finally:
            if connection is not None:
                connection.close()
    status, _ = request(False)
    require(status == 401, 'ReadbackUnauthenticatedBoundaryFailed')
    status, body = request(True)
    require(status == 200, 'ReadbackAuthenticatedStatusFailed')
    try:
        data = json.loads(body, object_pairs_hook=_unique_json)
    except ReadbackUnknown:
        raise
    except (ValueError, UnicodeError):
        raise ReadbackUnknown('ReadbackJsonInvalid') from None
    require(isinstance(data, dict) and data.get('runId') == run_id and data.get('checksum') == checksum, 'ReadbackNativeIdentityMismatch')
    return {'version': 1, 'runId': run_id, 'checksum': checksum, 'unauthenticatedStatus': 401, 'authenticatedStatus': 200,
            'responseSha256': 'sha256:' + hashlib.sha256(body).hexdigest()}


class Deployment:
    def __init__(self, revision, images, compose_file, state, media_release=False,
                 media_followup=False, finance_ingress_release=False, finance_pr129_release=False, finance_overview_release=False, reconciliation=None, finance_operational_release=False, enable_deterministic_scheduler=False, finance_latency_release=False, enable_eodhd=False, finance_scientific_maintenance=False, finance_corporate_actions_cutover=None):
        self.revision, self.images, self.source, self.state = revision, images, compose_file, state
        self.media_release = media_release or media_followup
        self.media_followup = media_followup
        self.media_digest = None
        self.finance_ingress_release = finance_ingress_release
        need(not (finance_pr129_release and (self.media_release or finance_ingress_release)),
             'ReleaseModesConflict')
        need(not (finance_overview_release and (self.media_release or finance_ingress_release or finance_pr129_release)),
             'ReleaseModesConflict')
        need(reconciliation is None or finance_overview_release, 'ReconciliationModeRequired')
        need(not (finance_operational_release and (self.media_release or finance_ingress_release
                 or finance_pr129_release or finance_overview_release or reconciliation)), 'ReleaseModesConflict')
        need(not (finance_latency_release and (self.media_release or finance_ingress_release or finance_pr129_release
                 or finance_overview_release or finance_operational_release or reconciliation or enable_deterministic_scheduler)), 'ReleaseModesConflict')
        need(not enable_eodhd or finance_latency_release, 'ReleaseModesConflict')
        self.finance_latency_release = finance_latency_release
        self.enable_eodhd = enable_eodhd
        need(not finance_scientific_maintenance or (finance_latency_release and not enable_eodhd),
             'ScientificMaintenanceScopeInvalid')
        self.finance_scientific_maintenance = finance_scientific_maintenance
        self.scientific_maintenance_entered = False
        self.scientific_barrier = None
        self.enable_wiki_scheduler = False
        self.enable_etf_scheduler = False
        self.finance_operational_release = finance_operational_release or finance_latency_release
        need(not enable_deterministic_scheduler or finance_operational_release, 'ReleaseModesConflict')
        self.enable_deterministic_scheduler = enable_deterministic_scheduler
        self.finance_overview_release = finance_overview_release
        self.reconciliation = reconciliation
        self.overview_digest = None
        self.finance_pr129_release = finance_pr129_release
        self.release_roles = ('api',) if (finance_pr129_release or self.finance_operational_release) else ROLES
        self.pr129_digest = None
        self.finance_ingress_token = None
        self.originals = {}
        self.changed = []
        self.folder = None
        self.source_files = [compose_file] if compose_file else []
        self.project_directory = compose_file.parent if compose_file else None
        self.probes = set()
        self.env_files = []
        self.reconstruct = False
        self.private_web = False
        self.standard_web = False
        self.provenance = {}
        self.timesync = None
        self.data = None
        self.helper_incomplete = False
        self.runtime_build = None
        self.runtime_contract = None
        self.replacement_ids = {}
        self.operation = 'prepare'
        self.scientific_execution_revision = None
        self.finance_corporate_actions_cutover = finance_corporate_actions_cutover
        self.cutover_authority = None
        self.cutover_selected_identity = None
        self.cutover_active = False
        self.cutover_startup_paused = False
        self.cutover_startup_release = None
        self.cutover_startup_rollback = None
        self.cutover_readback_identity = None
        self.cutover_rollback_commitment = None
        self.cutover_rolled_back = False
        self.cutover_web_stopped = False
        self.cutover_web_verified_before = False
        need(not finance_corporate_actions_cutover or (finance_latency_release
             and not finance_scientific_maintenance and not enable_eodhd), 'CorporateCutoverScopeInvalid')

    def source_contract(self):
        return (corporate_action_source_plan(self.revision) if self.finance_corporate_actions_cutover
                else latency_source_contract(self.revision))

    def cutover_compose_override_supported(self):
        # Pure config rendering: detect the required installed Compose feature
        # before any production service can be stopped.
        body = ('name: ' + PROJECT + '\nservices:\n  api: !override {"image": "'
                + CORPORATE_ACTION_PRIOR_IMAGE + '", "pull_policy": "never"}\n').encode()
        model = json.loads(docker('compose', '--project-name', PROJECT, '--project-directory',
            self.cutover_authority['bootProjectDirectory'], '--env-file', '/dev/null',
            '-f', '-', 'config', '--format', 'json', input_data=body))
        need(model.get('services', {}).get('api', {}).get('image') == CORPORATE_ACTION_PRIOR_IMAGE
             and 'build' not in model['services']['api'], 'CorporateCutoverComposeOverrideUnsupported')

    def cutover_capacity(self):
        # Read filesystem capacity inside the already bound b792 API as its
        # existing non-root UID. Missing stat/capacity is detected before stops.
        body = docker('exec', self.originals['api']['Id'], 'stat', '-f', '-c', '%a:%S', '/finance-data')
        fields = body.decode().strip().split(':')
        need(len(fields) == 2 and all(value.isdigit() for value in fields)
             and int(fields[1]) > 0, 'CorporateCutoverCapacityUnknown')
        return int(fields[0]) * int(fields[1])

    def cutover_input_preflight(self):
        source = Path(self.cutover_authority['qualifiedInputPath'])
        backup.no_symlinks(source)
        info = source.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == info.st_gid == os.geteuid()
             and stat.S_IMODE(info.st_mode) == 0o600
             and info.st_size == self.cutover_authority['qualifiedInputBytes'], 'CorporateCutoverInputCustodyInvalid')
        for suffix in ('-wal', '-shm', '-journal'):
            path = Path(str(source) + suffix)
            need(not path.exists() and not path.is_symlink(), 'CorporateCutoverInputNotClosed')
        return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]

    def cutover_preserved_input(self, proof):
        recovery = proof['preMigrationInput']
        path = Path(recovery['path'])
        backup.no_symlinks(path)
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == info.st_gid == os.geteuid()
             and stat.S_IMODE(info.st_mode) == 0o600
             and [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns] == recovery['identity'],
             'CorporateCutoverPreservedInputChanged')
        for suffix in ('-wal','-shm','-journal'):
            sidecar = Path(str(path)+suffix)
            need(not sidecar.exists() and not sidecar.is_symlink(), 'CorporateCutoverPreservedInputNotClosed')

    def cutover_host_epoch(self):
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        require = lambda value: need(value, 'CorporateCutoverHostEpochInvalid')
        pid = command(['systemctl', 'show', 'docker.service', '-p', 'MainPID', '--value']).decode().strip()
        started = command(['systemctl', 'show', 'docker.service', '-p', 'ExecMainStartTimestampMonotonic', '--value']).decode().strip()
        require(re.fullmatch(r'[0-9a-f-]{36}', boot) and pid.isdigit() and int(pid) > 0 and started.isdigit())
        return {'bootId': boot, 'dockerPid': int(pid), 'dockerStartedMonotonic': int(started)}

    def cutover_boot_model(self):
        authority = self.cutover_authority
        # The approved installed unit reads this existing EnvironmentFile and
        # runs default Compose. Do not select private -f release files here.
        conf = Path('/etc/bigbrain/bigbrain.conf')
        backup.no_symlinks(conf)
        fields = {}
        for line in conf.read_text().splitlines():
            if line.strip() and not line.lstrip().startswith('#'):
                key, value = line.split('=', 1)
                need(key not in fields, 'CorporateCutoverBootEnvironmentInvalid')
                fields[key] = value.strip().strip('"')
        need(fields == {'BIGBRAIN_PROJECT_DIR': authority['bootProjectDirectory']},
             'CorporateCutoverBootEnvironmentInvalid')
        return json.loads(docker('compose', '--project-directory', authority['bootProjectDirectory'],
                                  'config', '--format', 'json'))

    def cutover_scope(self):
        need(sys.stdin.isatty() and sys.stdout.isatty(), 'CorporateCutoverOperatorTerminalRequired')
        need(self.release_roles == ('api',) and self.finance_latency_release
             and not self.finance_scientific_maintenance and not self.enable_eodhd,
             'CorporateCutoverScopeInvalid')
        body = root_scientific_receipt(self.finance_corporate_actions_cutover)
        self.cutover_authority = validate_cutover_authority(body, self.revision)
        self.cutover_authority_sha256 = hashlib.sha256(body).hexdigest()
        old = self.originals['api']
        need(old['Image'] == CORPORATE_ACTION_PRIOR_IMAGE
             and old['Config']['Labels'].get('org.opencontainers.image.revision') == CORPORATE_ACTION_AUTHORITY_BASE,
             'CorporateCutoverPriorChanged')
        for role in ('api','web'):
            policy=self.originals[role]['HostConfig'].get('RestartPolicy',{})
            need(policy.get('Name') in ('no','unless-stopped')
                 and policy.get('MaximumRetryCount',0)==0, 'CorporateCutoverAutomaticRestartPolicy')
        self.cutover_input_identity = self.cutover_input_preflight()
        self.cutover_mount = cutover_finance_mount(old)
        volume = json.loads(docker('volume', 'inspect', self.cutover_mount['Name']))
        need(len(volume) == 1 and volume[0]['Name'] == self.cutover_mount['Name']
             and volume[0]['Mountpoint'] == self.cutover_mount['Source']
             and volume[0]['Driver'] == 'local' and not volume[0].get('Options'),
             'CorporateCutoverVolumeChanged')
        self.cutover_compose_override_supported()
        self.cutover_free_bytes = self.cutover_capacity()
        need(self.cutover_free_bytes >= self.cutover_authority['qualifiedInputBytes'] + 2_000_000_000,
             'CorporateCutoverCapacityInsufficient')
        self.cutover_barrier = scientific_block_identity()
        self.cutover_epoch = self.cutover_host_epoch()
        self.cutover_boot_baseline = self.cutover_boot_model()
        need(cutover_digest(self.cutover_boot_baseline) == self.cutover_authority['bootBaselineSha256'],
             'CorporateCutoverBootBaselineChanged')
        source = self.source_contract()
        need(source['priorRevision'] == CORPORATE_ACTION_AUTHORITY_BASE,
             'CorporateCutoverPriorChanged')

    def cutover_checkpoint(self, phase):
        # Both operator boundaries are after a positively verified process stop.
        # Missing input/receipt never starts the old API, candidate or research.
        need(sys.stdin.isatty() and sys.stdout.isatty(), 'CorporateCutoverOperatorTerminalRequired')
        stopped = self.current('api')
        need(not stopped['State']['Running'] and stopped['State'].get('Pid') == 0
             and not stopped['State'].get('Restarting') and not stopped['State'].get('OOMKilled'),
             'CorporateCutoverNotStopped')
        mount = [cutover_finance_mount(stopped)]
        need(mount[0] == self.cutover_mount, 'CorporateCutoverVolumeChanged')
        web = self.current('web')
        need(self.cutover_web_stopped and web['Id'] == self.originals['web']['Id']
             and web['Image'] == self.originals['web']['Image']
             and fingerprint(web) == fingerprint(self.originals['web'])
             and not web['State']['Running'] and web['State'].get('Pid') == 0
             and web['State'].get('FinishedAt') == self.cutover_web_finished, 'CorporateCutoverWebChanged')
        need(scientific_block_identity() == self.cutover_barrier
             and self.cutover_host_epoch() == self.cutover_epoch, 'CorporateCutoverBarrierChanged')
        if phase == 'prepared':
            self.cutover_request = {
                'version': 1, 'run': self.folder.name, 'nonce': uuid.uuid4().hex,
                'authoritySha256': 'sha256:' + self.cutover_authority_sha256,
                'authority': self.cutover_authority, 'volume': mount[0],
                'subjectDevice': scientific_subject_device(mount[0]['Source']),
                'files': [p + suffix for p in (self.cutover_authority['oldDatabasePath'],
                    self.cutover_authority['newDatabasePath']) for suffix in ('', '-wal', '-shm')],
                'web': {'id': self.originals['web']['Id'], 'image': self.originals['web']['Image'],
                    'fingerprint': fingerprint(self.originals['web']), 'finishedAt': self.cutover_web_finished},
                'originalApi': {'id': stopped['Id'], 'image': stopped['Image'],
                    'fingerprint': fingerprint(stopped), 'finishedAt': stopped['State'].get('FinishedAt')},
                'startBarrier': self.cutover_barrier, 'hostEpoch': self.cutover_epoch,
                'qualifiedInputIdentity': self.cutover_input_identity, 'preflightFreeBytes': self.cutover_free_bytes,
                'releaseSha256': cutover_digest(self.release),
                'rollbackSha256': cutover_digest(self.rollback)}
            save(self.folder / 'corporate-cutover-request.json', self.cutover_request)
            self.cutover_request_hash = 'sha256:' + backup.digest(self.folder / 'corporate-cutover-request.json')
        else:
            need(mount[0] == self.cutover_request['volume'], 'CorporateCutoverVolumeChanged')
        record(self.folder, 'AWAITING_CORPORATE_CUTOVER_' + phase.upper(),
               requestSha256=self.cutover_request_hash)
        print('PR145: API stopped; private run ' + self.folder.name
              + '; root receipt corporate-cutover-' + phase + '.json required.', flush=True)
        input('Complete the separately approved PR145 host audit/reconciliation and persistent mapping; press Enter: ')
        body = root_scientific_receipt(self.folder / ('corporate-cutover-' + phase + '.json'))
        proof = validate_cutover_receipt(body, self.cutover_request, self.cutover_request_hash,
                                        phase, self.cutover_selected_identity)
        self.cutover_preserved_input(proof)
        need(hashlib.sha256(root_scientific_receipt(self.finance_corporate_actions_cutover)).hexdigest()
             == self.cutover_authority_sha256
             and 'sha256:' + backup.digest(self.folder / 'corporate-cutover-request.json') == self.cutover_request_hash,
             'CorporateCutoverAuthorityChanged')
        need(scientific_block_identity() == self.cutover_barrier, 'CorporateCutoverBarrierChanged')
        current = self.current('api')
        need(current['Id'] == stopped['Id'] and current['Image'] == stopped['Image']
             and fingerprint(current) == fingerprint(stopped)
             and current['State'].get('FinishedAt') == stopped['State'].get('FinishedAt')
             and not current['State']['Running'] and current['State'].get('Pid') == 0,
             'CorporateCutoverStoppedIdentityChanged')
        need(scientific_subject_device(mount[0]['Source']) == self.cutover_request['subjectDevice'],
             'CorporateCutoverSubjectDeviceChanged')
        web_after = self.current('web')
        need(web_after['Id'] == web['Id'] and web_after['Image'] == web['Image']
             and fingerprint(web_after) == fingerprint(web)
             and not web_after['State']['Running'] and web_after['State'].get('Pid') == 0
             and web_after['State'].get('FinishedAt') == self.cutover_web_finished, 'CorporateCutoverWebChanged')
        need(self.others() == self.other_snapshot, 'OtherServiceChanged')
        need(git_guard(self.revision, self.originals, **self.composition_mode()) == self.provenance,
             'BuildProvenanceChanged')
        self.data_identity()  # Existing household DB guard remains unchanged.
        expected = self.rollback if phase in ('rollback', 'recovered') else self.release
        boot = self.cutover_boot_model()
        validate_cutover_persistent_mapping(self.cutover_boot_baseline, boot, expected['services']['api'])
        need(cutover_digest(boot) == proof['persistentMappingSha256'],
             'CorporateCutoverBootMappingChanged')
        if phase == 'prepared':
            self.cutover_readback_identity = proof['readback']
            self.cutover_source_inventory = proof['sourceInventorySha256']
            selected = proof['selectedFile']
            self.cutover_selected_identity = (selected['device'], selected['inode'])
            self.cutover_original_files_hash = proof['originalFilesSha256']
        else:
            need(proof['originalFilesSha256'] == self.cutover_original_files_hash,
                 'CorporateCutoverOriginalChanged')
        if phase != 'prepared':
            need(proof['readback'] == self.cutover_readback_identity
                 and proof['sourceInventorySha256']==self.cutover_source_inventory, 'CorporateCutoverReadbackChanged')
        if phase == 'rollback':
            self.cutover_rollback_commitment = proof['committedStateSha256']
        if phase == 'recovered':
            need(proof['committedStateSha256'] == self.cutover_rollback_commitment,
                 'CorporateCutoverCommittedWritesChanged')
        record(self.folder, 'CORPORATE_CUTOVER_' + phase.upper() + '_VERIFIED',
               requestSha256=self.cutover_request_hash, receiptSha256=hashlib.sha256(body).hexdigest())

    def cutover_stop_web(self):
        # BB-090's accepted exception explicitly includes a clean Web stop.
        original = self.originals['web']
        need(original['Id'] in self.other_snapshot, 'CorporateCutoverWebBaselineMissing')
        record(self.folder, 'STOPPING_EXISTING_WEB')
        self.scientific_maintenance_entered = True
        self.operation = 'cutover.web-stop'
        self.stop('web')
        stopped = self.current('web')
        need(stopped['Id'] == original['Id'] and stopped['Image'] == original['Image']
             and fingerprint(stopped) == fingerprint(original)
             and stopped['State']['StartedAt'] == original['State']['StartedAt']
             and stopped['State'].get('Pid') == 0, 'CorporateCutoverWebChanged')
        self.cutover_web_stopped = True
        self.cutover_web_verified_before = True
        self.cutover_web_finished = stopped['State'].get('FinishedAt')
        self.other_snapshot[stopped['Id']] = (stopped['Image'], fingerprint(stopped), False,
                                             stopped['State']['StartedAt'])
        need(self.others() == self.other_snapshot, 'OtherServiceChanged')
        record(self.folder, 'EXISTING_WEB_STOPPED')

    def cutover_restore_web(self):
        original = self.originals['web']
        stopped = self.current('web')
        need(self.cutover_web_stopped and stopped['Id'] == original['Id']
             and stopped['Image'] == original['Image'] and fingerprint(stopped) == fingerprint(original)
             and not stopped['State']['Running'] and stopped['State'].get('Pid') == 0
             and stopped['State'].get('FinishedAt') == self.cutover_web_finished,
             'CorporateCutoverWebChanged')
        self.wait_healthy('api', self.originals['api']['Image'] if self.cutover_rolled_back else self.images['api'])
        record(self.folder, 'STARTING_EXISTING_WEB')
        self.operation = 'cutover.web-start'
        docker('start', original['Id'], mutation=True)
        current = self.current('web')
        need(current['Id'] == original['Id'] and current['Image'] == original['Image']
             and fingerprint(current) == fingerprint(original) and current['State']['Running'],
             'CorporateCutoverWebChanged')
        self.wait_healthy('web', original['Image'])
        self.other_snapshot[current['Id']] = (current['Image'], fingerprint(current), True,
                                             current['State']['StartedAt'])
        need(self.others() == self.other_snapshot, 'OtherServiceChanged')
        self.cutover_web_stopped = False
        record(self.folder, 'EXISTING_WEB_RESTORED')

    def cutover_readback(self, recovery=False):
        image = self.originals['api']['Image'] if recovery else self.images['api']
        before = self.current('api')
        need(before['Id'] == self.replacement_ids.get('api') and before['State']['Running']
             and self.cutover_startup_paused and self.runtime_matches('api', before, image),
             'CorporateCutoverReadbackRuntimeChanged')
        result = cutover_authenticated_readback(dict(x.split('=', 1) for x in before['Config']['Env']),
                                                self.cutover_readback_identity)
        after = self.current('api')
        need(after['Id'] == before['Id'] and after['State']['StartedAt'] == before['State']['StartedAt']
             and after['State']['Running'] and self.runtime_matches('api', after, image),
             'CorporateCutoverReadbackRuntimeChanged')
        save(self.folder / ('corporate-cutover-' + ('predecessor' if recovery else 'candidate')
                            + '-readback.json'), result)

    def cutover_switch(self):
        self.cutover_stop_web()
        self.operation = 'cutover.original-stop'
        self.stop('api')
        self.scientific_maintenance_entered = True  # No automatic restart after this point.
        self.operation = 'cutover.prepared'
        self.cutover_checkpoint('prepared')
        self.cutover_active = True
        self.cutover_startup_paused = True
        try:
            self.operation = 'cutover.candidate-first-start'
            self.start_stopped('api')
        except Uncertain:
            raise
        except Blocked:
            # Only a positively identified replacement may be stopped. A root
            # operator must then authorize same-file binary rollback explicitly.
            current = self.current('api')
            need(current['Id'] == self.replacement_ids.get('api')
                 and self.runtime_matches('api', current, self.images['api']),
                 'CorporateCutoverCandidateUncertain')
            self.stop('api', recovery=True)
            self.operation = 'cutover.rollback'
            self.cutover_startup_paused = False
            self.cutover_checkpoint('rollback')
            self.cutover_rolled_back = True
            self.cutover_startup_paused = True
            self.operation = 'cutover.predecessor-paused-start'
            self.start_stopped('api', recovery=True)
            self.operation = 'cutover.predecessor-readback'
            self.cutover_readback(recovery=True)
            self.stop('api', recovery=True)
            self.cutover_startup_paused = False
            self.operation = 'cutover.recovered'
            self.cutover_checkpoint('recovered')
            self.operation = 'cutover.predecessor-reopen'
            self.start_stopped('api', recovery=True)
            self.cutover_restore_web()
            return
        self.operation = 'cutover.candidate-readback'
        self.cutover_readback()
        self.stop('api', recovery=True)
        self.operation = 'cutover.migrated'
        self.cutover_startup_paused = False
        self.cutover_checkpoint('migrated')
        # The root operator has verified schema100 on the same inode while all
        # writers were stopped; this second start retains those committed bytes.
        self.operation = 'cutover.candidate-reopen'
        self.start_stopped('api')
        self.cutover_restore_web()

    def composition_mode(self):
        if self.finance_latency_release:
            return {'finance_latency_release': True, **({'finance_corporate_actions': True}
                    if self.finance_corporate_actions_cutover else {}), **({'scientific_execution_revision': self.scientific_execution_revision}
                    if self.scientific_execution_revision else {})}
        if self.finance_operational_release:
            return {'finance_operational_release': True}
        return {'finance_overview_release': True} if self.finance_overview_release else {}

    def compose_model(self, config, *args):
        environment_file('/dev/null')
        return docker('compose', '--project-name', PROJECT, '--project-directory', str(self.project_directory),
                      '--env-file', '/dev/null', '-f', '-', *args, timeout=120,
                      input_data=json.dumps(config).encode())

    def compose(self, path, *args, mutation=False):
        files = self.source_files if path == self.source else [path]
        # Resolve ordinary YAML/overrides and .env ourselves; no prepared JSON required.
        if path != self.source:
            env_files = [Path('/dev/null')]
        elif self.env_files:
            env_files = self.env_files
        else:
            implicit = self.project_directory / '.env'
            env_files = [implicit if implicit.exists() or implicit.is_symlink() else Path('/dev/null')]
        env_args = [arg for env in env_files for arg in ('--env-file', str(environment_file(env)))]
        return docker('compose', '--project-name', PROJECT, '--project-directory', str(self.project_directory),
                      *env_args,
                      *[arg for source in files for arg in ('-f', str(source))],
                      *args, timeout=120, mutation=mutation)

    @staticmethod
    def trusted_private_release(path, state_name):
        # Recognize only the two existing deployers' privately owned outputs.
        # Neither name/path alone grants authority: content and BOTH runtime
        # Compose hashes are independently verified below.
        source = Path(path)
        root = Path.home() / '.local/state' / state_name
        if (str(source) != path or source.name != 'release.json' or
                source.parent.parent != root or
                not re.fullmatch(r'run-[0-9a-f]{32}', source.parent.name)):
            return False
        try:
            backup.no_symlinks(source)
            directory = [root, source.parent]
            if any(not p.is_dir() or p.stat().st_uid != os.geteuid() or
                   stat.S_IMODE(p.stat().st_mode) != 0o700 for p in directory):
                return False
            info = source.lstat()
            return (stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                    and stat.S_IMODE(info.st_mode) == 0o600)
        except (OSError, backup.Blocked):
            return False

    @staticmethod
    def standard_release_compose(path):
        return Deployment.trusted_private_release(path, 'bigbrain-standard')

    @staticmethod
    def web_composite_release_compose(path):
        return Deployment.trusted_private_release(path, 'bigbrain-web-composite')

    def discover_compose(self):
        if self.source is not None:
            return
        labels = [self.current(r)['Config']['Labels'] for r in ROLES]
        keys = ('com.docker.compose.project.config_files', 'com.docker.compose.project.working_dir')
        need(all(l.get(k) for l in labels for k in keys), 'ComposeProvenanceMissing')
        self.reconstruct = any(labels[0][k] != labels[1][k] for k in keys)
        if self.reconstruct:
            # Only known API origins and known Web origins are permitted.
            # The private Web release must be paired with a private STANDARD API
            # release, never with a legacy gateway reconstruction.
            api_source, web_source = labels[0][keys[0]], labels[1][keys[0]]
            gateway = re.fullmatch(r'/var/lib/bigbrain-approved-ops/runs/[a-zA-Z0-9_-]+/release\.compose\.json', api_source)
            self.private_web = self.web_composite_release_compose(web_source)
            standard_api = self.standard_release_compose(api_source)
            self.standard_web = self.finance_latency_release and standard_api and self.standard_release_compose(web_source)
            ordinary_web = Path(web_source).name == 'compose.yaml'
            need((gateway is not None or standard_api)
                 and (ordinary_web or self.standard_web or (self.private_web and standard_api))
                 and ',' not in web_source, 'ComposeProvenanceMissing')
        selected = labels[1] if self.reconstruct else labels[0]
        self.source_files = [Path(x) for x in selected[keys[0]].split(',')]
        self.source = self.source_files[0]
        env_key = 'com.docker.compose.project.environment_file'
        need(self.reconstruct or labels[0].get(env_key, '') == labels[1].get(env_key, ''), 'ComposeEnvironmentMismatch')
        self.env_files = [environment_file(x) for x in selected.get(env_key, '').split(',') if x]
        self.project_directory = Path(selected[keys[1]])
        need(self.project_directory.is_absolute(), 'ComposeDirectoryInvalid')
        backup.no_symlinks(self.project_directory)

    def configuration(self, originals):
        self.discover_compose()
        for path in self.source_files:
            need(path.is_absolute() and path.is_file(), 'ComposeMissing')
            backup.no_symlinks(path)
        config = json.loads(self.compose(self.source, 'config', '--format', 'json'))
        if self.reconstruct:
            web_hash = self.compose(self.source, 'config', '--hash', 'web').decode().split()
            need(web_hash == ['web', originals['web']['Config']['Labels'].get('com.docker.compose.config-hash')], 'ComposeRuntimeMismatch')
            if self.private_web:
                # The previously accepted Web-only release is itself a private
                # one-service Compose snapshot, never a full application.
                need(config.get('name') == PROJECT and
                     set(config.get('services', {})) == {'web'} and
                     not config.get('volumes') and
                     isinstance(config['services']['web'], dict) and
                     config['services']['web'].get('image') == originals['web']['Image'] and
                     not any(k in config['services']['web'] for k in
                             ('build', 'depends_on', 'profiles', 'extends', 'env_file',
                              'label_file', 'configs', 'secrets', 'develop',
                              'volumes_from', 'links')), 'PrivateWebReleaseInvalid')
            api_origin = originals['api']['Config']['Labels']['com.docker.compose.project.config_files']
            if self.standard_release_compose(api_origin):
                # A prior STANDARD release carries its exact API service, including
                # mounts and environment, which may differ from today's Web template.
                # Prove that PRIVATE source against the running API before using it.
                api_hash = self.compose(Path(api_origin), 'config', '--hash', 'api').decode().split()
                need(api_hash == ['api', originals['api']['Config']['Labels'].get('com.docker.compose.config-hash')],
                     'ComposeRuntimeMismatch')
                backup.no_symlinks(Path(api_origin))
                with Path(api_origin).open('rb') as stream:
                    info = os.fstat(stream.fileno())
                    need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                         and stat.S_IMODE(info.st_mode) == 0o600, 'PrivateReleaseInvalid')
                    private = json.load(stream)
                need(isinstance(private, dict) and private.get('name') == PROJECT
                     and isinstance(private.get('services'), dict)
                     and set(private['services']) == set(ROLES), 'PrivateReleaseInvalid')
                api = private['services']['api']
                need(isinstance(api, dict) and api.get('image') == originals['api']['Image']
                     and not any(k in api for k in ('build', 'depends_on', 'profiles', 'extends',
                         'env_file', 'label_file', 'configs', 'secrets', 'develop', 'volumes_from', 'links')),
                     'PrivateReleaseInvalid')
                if self.private_web:
                    # Reconstruct only from two independently proven, unchanged
                    # private releases. Preserve API mounts, volumes and Media
                    # networks, and Web's exact existing service definition.
                    need(set(config.get('networks', {})).issubset(private.get('networks', {})) and
                         all(isinstance(v, dict) and v.get('ipam', {}) == {} and
                             {k: value for k, value in v.items() if k != 'ipam'}
                             == private['networks'][k]
                             for k, v in config.get('networks', {}).items()), 'PrivateNetworkMismatch')
                    web = copy.deepcopy(config['services']['web'])
                    config = copy.deepcopy(private)
                    config['services']['web'] = web
                elif self.standard_web:
                    # PR139 carried forward the prior STANDARD Web. Both source
                    # hashes and the reconstructed pair must match the runtime.
                    config = private
                else:
                    config['services']['api'] = copy.deepcopy(api)
            else:
                # Older approved gateway runtimes have no private STANDARD source;
                # preserve their existing reconstruction and fail-closed boundaries.
                api = config['services']['api']
                api['image'] = originals['api']['Image']
                api.setdefault('labels', {})['org.opencontainers.image.revision'] = originals['api']['Config']['Labels']['org.opencontainers.image.revision']
                env = originals['api']['Config']['Env']
                need(env and all(isinstance(x, str) and re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', x) for x in env), 'RuntimeEnvironmentUnknown')
                pairs = [x.split('=', 1) for x in env]
                need(len({k for k, v in pairs}) == len(pairs), 'RuntimeEnvironmentAmbiguous')
                api['environment'] = {k: v.replace('$', '$$') for k, v in pairs}
            hashes = dict(line.split() for line in self.compose_model(config, 'config', '--hash', '*').decode().splitlines())
            rendered = json.loads(self.compose_model(config, 'config', '--format', 'json'))
            need(snapshot_matches(rendered, copy.deepcopy(config)), 'SnapshotChanged')
        else:
            hashes = dict(line.split() for line in self.compose(self.source, 'config', '--hash', '*').decode().splitlines())
        need(all(hashes.get(r) and hashes[r] == originals[r]['Config']['Labels'].get('com.docker.compose.config-hash') for r in ROLES), 'ComposeRuntimeMismatch')
        return config

    def current(self, role):
        ids = docker('ps', '-aq', '--no-trunc', '--filter', f'label=com.docker.compose.project={PROJECT}',
                     '--filter', f'label=com.docker.compose.service={role}').decode().split()
        need(len(ids) == 1, 'ServiceIdentityAmbiguous')
        return inspect(ids[0])

    def others(self):
        target_ids = {self.current(r)['Id'] for r in self.release_roles}
        result = {}
        for cid in docker('ps', '-aq', '--no-trunc').decode().split():
            if cid not in target_ids and cid not in self.probes:
                c = inspect(cid)
                result[cid] = (c['Image'], fingerprint(c), c['State']['Running'], c['State']['StartedAt'])
        return result

    def unchanged(self):
        need(all(not inspect(cid)['State']['Running'] for cid in self.probes), 'ProbeStillRunning')
        need(self.others() == self.other_snapshot, 'OtherServiceChanged')
        for role, old in self.originals.items():
            current = self.current(role)
            need(current['Id'] == old['Id'] and current['Image'] == old['Image']
                 and fingerprint(current) == fingerprint(old)
                 and current['State']['StartedAt'] == old['State']['StartedAt'], 'RuntimeChanged')
            healthy(current)
        if self.timesync is not None:
            need(timesync_identity(self.current('api'), self.config['services']['api']) == self.timesync, 'TimesyncIdentityMismatch')

    def preflight(self):
        if self.finance_latency_release:
            plan = self.source_contract()
            require_preserved_eodhd_setting(plan, self.enable_eodhd)
            self.enable_wiki_scheduler = plan['priorRevision'] == WIKI_SCHEDULER_BASE
            self.enable_etf_scheduler = plan['priorRevision'] == ETF_SCHEDULER_BASE
        originals = {r: self.current(r) for r in ROLES}
        self.config = self.configuration(originals)
        for role in ROLES:
            old = originals[role]
            healthy(old)
            prior = image_info(old['Image'])
            label = prior['Config'].get('Labels', {}).get(MEDIA_COMPOSITE_LABEL)
            allowed = ((self.media_followup and role == 'api'
                        and label == MEDIA_FOLLOWUP_COMPOSITE
                        and label == old['Config']['Labels'].get(MEDIA_COMPOSITE_LABEL))
                       or (not self.media_release and role == 'api'
                           and accepted_prior_standard_composite(old)))
            allowed = allowed or (self.finance_overview_release and role == 'api'
                                  and label == OVERVIEW_PRIOR_COMPOSITION
                                  and old['Image'] == OVERVIEW_API_IMAGE)
            allowed = allowed or (self.finance_operational_release
                                  and prior['Config'].get('Labels', {}).get('org.opencontainers.image.revision') in (
                                      (LATENCY_RUNTIME, LINEAGE_BASE, WIKI_BASE, SCHEMA_COMPAT_BASE, WIKI_SCHEDULER_BASE, ALPACA_HISTORICAL_BASE, ALPACA_EQUITY_BASE, MSFT_DIVIDEND_BASE, ETF_SCHEDULER_BASE, GBP_FX_BASE, WIKI_GOOG_BASE, DIVIDEND_SETTLEMENT_BASE, WIKI_GOOG_SUCCESSOR_BASE, AAPL_SPLIT_BASE, JNJ_DIVIDEND_BASE, JPM_XOM_DIVIDEND_BASE, ALPACA_INDEX_PROXY_BASE, GOVINFO_MACRO_BASE, GOVINFO_2020_BASE, AAPL_ACTIONS_BASE, TREASURY_MACRO_BASE, ALPACA_ALPHABET_BASE, EARLY_GOVINFO_BASE, GOVINFO_COMPAT_BASE, BOARD_H15_BASE, FRED_PASSIVATION_BASE, ACTIVE_RECOVERY_BASE, REGIME_SOURCE_HOLD_BASE, SUMMER_GOVINFO_BASE, AUTHORITY_RECOVERY_BASE, CORPORATE_ACTION_AUTHORITY_BASE) if self.finance_latency_release and role == 'api'
                                      else (OPERATIONAL_RUNTIME,))
                                  and label == old['Config']['Labels'].get(MEDIA_COMPOSITE_LABEL))
            need(allowed or not label, 'CompositeRuntimeRequiresReview')
            need(prior['Config'].get('Labels', {}).get('org.opencontainers.image.revision')
                 == old['Config']['Labels'].get('org.opencontainers.image.revision'), 'OldImageRevisionMismatch')
            need(all(old['Config'].get(k) == prior['Config'].get(k)
                     for k in ('User', 'Cmd', 'Entrypoint', 'WorkingDir')), 'RuntimeEntrypointOverride')
            # A healthy container repaired in its writable layer is not a safe rollback image.
            identity = writable_layer(role, old, self.config['services'][role])
            if identity is not None:
                self.timesync = identity
            for name in old['Config']['Env']:
                need('VerifiedInitialNotBeforeUtc=' not in name, 'LegacyBootstrapPresent')
            self.originals[role] = old
            http_health(role)
        self.provenance = git_guard(self.revision, self.originals, self.media_release,
                                    self.media_followup, self.finance_ingress_release,
                                    self.finance_pr129_release,
                                    **self.composition_mode())
        if self.finance_ingress_release:
            self.finance_ingress_token = finance_ingress_secret(FINANCE_INGRESS_ENV_DIRECTORY)
        self.other_snapshot = self.others()
        self.rollback = release_config(self.config, {r: c['Image'] for r, c in self.originals.items()})
        self.release = copy.deepcopy(self.rollback)
        if self.images:
            self.bind_images()
        if self.finance_ingress_release:
            self.apply_finance_ingress()
        # Resolve existing resource IDs; no creation is permitted by the execution snapshot.
        for kind, noun in (('networks', 'network'), ('volumes', 'volume')):
            for value in self.release.get(kind, {}).values():
                docker(noun, 'inspect', value['name'])
        self.sources = volume_sources(self.originals['api'])
        self.unchanged()
        if self.finance_overview_release and self.reconciliation:
            self.pending_runs()


    def inherited_reconciliation(self):
        provenance = operational_provenance
        if self.finance_latency_release:
            prior_revision = self.originals['api']['Config']['Labels'].get('org.opencontainers.image.revision')
            provenance = lambda originals: latency_prior_provenance(originals, prior_revision)
        need(provenance(self.originals) == self.provenance, 'BuildProvenanceChanged')
        folder = self.state / self.provenance.get('operationalPriorRun', self.provenance['priorRun'])
        if not self.provenance['forwardSha256']:
            return None, None, None
        reference = json.loads(private_release_file(folder / 'forward-reference.json').read_text())
        name = reference.get('file', '')
        need(re.fullmatch(r'forward-[0-9a-f]{32}\.json', name), 'ReconciliationLocationInvalid')
        path = private_release_file(self.state / name)
        need(backup.digest(path) == reference.get('sha256') == self.provenance['forwardSha256']
             and reference.get('historicalStatus') == 'NOT_VERIFIABLE', 'ReconciliationEvidenceChanged')
        return (path, json.loads(private_release_file(folder / 'runtime-baseline.json').read_text()),
                json.loads(private_release_file(folder / 'provenance.json').read_text()))

    def pending_runs(self):
        if self.finance_operational_release:
            no_pending_run(self.state, *self.inherited_reconciliation())
            return
        no_pending_run(self.state, self.reconciliation,
                       runtime_baseline(self.originals, self.other_snapshot), self.provenance)

    def scientific_pending_runs(self):
        path, baseline, provenance = self.inherited_reconciliation()
        resolved = validate_reconciliation(self.state, path, baseline, provenance) if path else None
        need(resolved != self.folder.name, 'ScientificRecoveryPhaseInvalid')
        for folder in self.state.glob('run-*'):
            if folder == self.folder:
                continue
            lines = private_release_file(folder / 'journal.jsonl').read_text().splitlines()
            phase = json.loads(lines[-1]).get('phase') if lines else None
            need(phase in {'PASS', 'ROLLED_BACK', 'PRE_SWITCH_FAILED'}
                 or phase == 'MANUAL_REVIEW_REQUIRED' and folder.name == resolved,
                 'PreviousRunNeedsReview')

    def reconcile_forward(self, run):
        need(self.finance_overview_release and self.reconciliation is None
             and run == self.provenance.get('priorRun'), 'ReconciliationModeRequired')
        self.unchanged()
        folder = self.state / run
        rows = private_release_file(folder / 'journal.jsonl').read_text().splitlines()
        need(rows and json.loads(rows[-1]).get('phase') == 'MANUAL_REVIEW_REQUIRED', 'ReconciliationPhaseInvalid')
        value = {'version': 1, 'decision': 'FORWARD_ONLY', 'priorRun': run,
                 'historical': {'status': 'NOT_VERIFIABLE', 'runtimeBaseline': 'UNKNOWN',
                     'otherServices': 'UNKNOWN', 'primaryException': 'UNKNOWN', 'recoveryException': 'UNKNOWN'},
                 'observedAtUtc': backup.utc(), 'evidence': reconciliation_evidence(folder),
                 'currentRuntime': runtime_baseline(self.originals, self.other_snapshot),
                 'currentProvenance': self.provenance}
        path = self.state / ('forward-' + uuid.uuid4().hex + '.json')
        self.unchanged()
        save(path, value)  # exclusive, private, durable; outside the original run
        validate_reconciliation(self.state, path, value['currentRuntime'], self.provenance)
        return path

    def overview_source_overlay(self, source):
        need((self.finance_overview_release or self.finance_operational_release) and self.folder is not None, 'OverviewModeRequired')
        acquisition = source / PR129_PATH
        need(blob_id(acquisition.read_bytes()) == PR129_BEFORE, 'OverviewBaselineChanged')
        replacement = git_file(PR129_SOURCE, PR129_PATH)
        need(blob_id(replacement) == PR129_AFTER, 'OverviewBaselineChanged')
        acquisition.write_bytes(replacement)
        # Web baseline is the complete, separately receipt-proven PR108 source tree.
        prefix = 'src/BigBrain.Web/'
        names = command(['git', 'ls-tree', '-r', '--name-only', OVERVIEW_WEB_BASE, '--', prefix]).decode().splitlines()
        for path in names:
            target = source / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git_file(OVERVIEW_WEB_BASE, path))
        for path, before, after in overview_changes():
            target = source / path
            need((not target.exists() if before is None else target.is_file() and target.read_bytes() == before)
                 and not target.is_symlink(), 'OverviewBlobPrecondition')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(after)
        if self.finance_operational_release:
            for path, before, after in operational_changes():
                target = source / path
                need(not target.is_symlink() and (not target.exists() if before is None
                     else target.is_file() and target.read_bytes() == before), 'OperationalBlobPrecondition')
                target.write_bytes(after)
            if self.finance_latency_release:
                contract = self.source_contract()
                for path, before, after in latency_release_changes(self.revision, contract):
                    target = source / path
                    need(not target.is_symlink() and (not target.exists() if before is None
                         else target.is_file() and target.read_bytes() == before), 'LatencyBlobPrecondition')
                    target.write_bytes(after)
                manifest = {**contract, 'acceptedMain': self.revision,
                            'priorComposition': self.provenance['priorComposition'],
                            'priorBuildReceiptSha256': self.provenance['buildReceiptSha256'],
                            'priorOperationalReceiptSha256': self.provenance['overviewReceiptSha256']}
                save(self.folder / 'latency-composition.json', manifest)
                self.overview_digest = 'sha256:' + backup.digest(self.folder / 'latency-composition.json')
                return
            manifest = {**operational_source_contract(self.revision), 'acceptedMain': self.revision,
                        'priorComposition': self.provenance['priorComposition'],
                        'priorBuildReceiptSha256': self.provenance['buildReceiptSha256'],
                        'priorOverviewReceiptSha256': self.provenance['overviewReceiptSha256']}
            save(self.folder / 'operational-composition.json', manifest)
            self.overview_digest = 'sha256:' + backup.digest(self.folder / 'operational-composition.json')
            return
        manifest = {**overview_source_contract(self.revision), 'acceptedMain': self.revision,
                    'priorBuildReceiptSha256': self.provenance['buildReceiptSha256'],
                    'priorWebReceiptSha256': self.provenance['webReceiptSha256']}
        save(self.folder / 'overview-composition.json', manifest)
        self.overview_digest = 'sha256:' + backup.digest(self.folder / 'overview-composition.json')

    def apply_finance_ingress(self):
        """Modify only new candidate API env/port. Rollback remains byte-for-byte old."""
        need(self.finance_ingress_release and self.finance_ingress_token is not None
             and re.fullmatch(r'[0-9a-f]{64}', self.finance_ingress_token),
             'FinanceSecretInvalid')
        source = self.config['services']['api']
        target = self.release['services']['api']
        need(isinstance(source.get('environment'), dict)
             and isinstance(target.get('environment'), dict)
             and not any(key in source['environment'] for key in
                         ('Security__FinanceAccessRequired', 'Security__FinanceAccessToken')),
             'FinanceAccessAlreadyConfigured')
        old_ports = source.get('ports')
        need(isinstance(old_ports, list) and len(old_ports) == 1
             and old_ports[0].get('target') == 8080
             and str(old_ports[0].get('published')) == '18080'
             and old_ports[0].get('host_ip') in (None, '', '0.0.0.0'),
             'FinanceIngressPortBaseline')
        # No mutation to the base configuration/rollback service.
        target['environment']['Security__FinanceAccessRequired'] = 'true'
        target['environment']['Security__FinanceAccessToken'] = self.finance_ingress_token
        target['ports'][0]['host_ip'] = '127.0.0.1'

    def helper_data(self, make_backup=False):
        need(self.folder is not None, 'HelperRequiresExecute')
        need(os.geteuid() == 1000, 'BackupOperatorUser')
        sources = volume_sources(self.current('api'))
        need(sources == self.sources, 'BackupVolumesChanged')
        image = json.loads(docker('image', 'inspect', BACKUP_IMAGE))[0]
        need(BACKUP_IMAGE in image.get('RepoDigests', []) and not image['Config'].get('Volumes')
             and re.fullmatch(IMAGE, image['Id']), 'BackupImageIdentity')
        request = {'sources': sources, 'baseline': self.data, 'backup': make_backup,
                   'identity': {'containerId': self.originals['api']['Id'], 'image': self.originals['api']['Image'],
                                'revision': self.originals['api']['Config']['Labels']['org.opencontainers.image.revision']}}
        name = 'bigbrain-standard-backup-' + uuid.uuid4().hex
        folder = self.folder / name
        folder.mkdir(mode=0o700)
        save(folder / 'intent.json', {'name': name, 'image': BACKUP_IMAGE, 'sources': sources})
        self.helper_incomplete = True
        record(self.folder, 'HELPER_STARTED')
        code = (
            "import importlib.util,json,signal,sys; from pathlib import Path; "
            "s=importlib.util.spec_from_file_location('standard','/standard-code/scripts/deploy-standard.py'); "
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "signal.alarm(180); "
            "m.backup_helper(json.loads(Path('/standard-code/request.json').read_text()))"
        )
        args = ['create', '--name', name, '--pull', 'never', '--user', '1654:1654',
                '--network', 'none', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
                '--restart', 'no', '--memory', '512m', '--memory-swap', '512m', '--cpus', '1',
                '--pids-limit', '32', '--log-driver', 'none', '--entrypoint', 'python3']
        for mount in sources['Mounts']:
            args += ['--mount', f"type=volume,source={mount['Name']},target={mount['Source']},volume-nocopy"]
        args += [BACKUP_IMAGE, '-I', '-B', '-c', code]
        cid = docker(*args, mutation=True).decode().strip()
        need(re.fullmatch(r'[0-9a-f]{64}', cid), 'BackupHelperIdentity')
        self.probes.add(cid)
        save(folder / 'identity.json', {'containerId': cid, 'imageId': image['Id']})
        c = inspect(cid)
        host = c['HostConfig']
        need(c['Image'] == image['Id'] and c['Config']['User'] == '1654:1654'
             and c['Config']['Entrypoint'] == ['python3'] and c['Config']['Cmd'] == ['-I', '-B', '-c', code]
             and not c['State']['Running'] and host['NetworkMode'] == 'none'
             and not host.get('Privileged') and not host.get('Binds') and not host.get('Devices')
             and not host.get('GroupAdd') and not host.get('CapAdd') and not host.get('PortBindings')
             and host.get('CapDrop') == ['ALL'] and host.get('SecurityOpt') == ['no-new-privileges']
             and host['Memory'] == host['MemorySwap'] == 512 * 1024 * 1024
             and host['NanoCpus'] == 1000000000 and host['PidsLimit'] == 32
             and host['RestartPolicy']['Name'] == 'no' and not host.get('AutoRemove'), 'BackupHelperIsolation')
        actual = sorted((m['Type'], m.get('Name'), m['Source'], m['Destination'], m['RW']) for m in c['Mounts'])
        expected = sorted(('volume', m['Name'], m['Source'], m['Source'], True) for m in sources['Mounts'])
        need(actual == expected, 'BackupHelperMounts')
        docker('cp', '-', cid + ':/', input_data=helper_archive(request), mutation=True)
        # The container exits after this one operation. Timeout/crash is never retried.
        docker('start', '--attach', cid, timeout=210, mutation=True)
        stopped = inspect(cid)
        need(not stopped['State']['Running'] and not stopped['State']['OOMKilled']
             and stopped['State']['ExitCode'] == 0, 'BackupHelperFailed')
        output = folder / 'output'
        output.mkdir(mode=0o700)
        docker('cp', cid + ':' + str(HELPER_HOME) + '/.', str(output), timeout=120, mutation=True)
        verify_private_copy(output)
        result = json.loads((output / 'result.json').read_text())
        journal = [json.loads(row)['phase'] for row in (output / 'journal.jsonl').read_text().splitlines()]
        need(journal == ['STARTED', 'PASS'], 'BackupHelperJournal')
        if self.data is not None:
            same_data(self.data, result['data'])
        if make_backup:
            need(re.fullmatch(r'[0-9]{8}T[0-9]{6}Z-[0-9a-f]{32}', result['backupId']), 'BackupId')
            backup_folder = output / 'backups' / result['backupId']
            need(backup.verify_set(backup_folder) == result['manifestSha256'], 'BackupCopyMismatch')
            manifest = json.loads((backup_folder / 'manifest.json').read_text())
            need(manifest['runtime'] == request['identity'], 'BackupRuntimeMismatch')
            self.data = result['data']
        need(volume_sources(self.current('api')) == sources, 'BackupVolumesChanged')
        self.helper_incomplete = False
        record(self.folder, 'HELPER_VERIFIED')
        return backup_folder if make_backup else result['data']

    def backup_data(self):
        folder = self.helper_data(make_backup=True)
        self.unchanged()
        return folder

    def bind_images(self):
        contract = None
        if self.finance_pr129_release or self.finance_operational_release:
            need(self.images.get('web') == self.originals['web']['Image'], 'PR129WebImageChanged')
        for role in self.release_roles:
            old = self.originals[role]
            prior, candidate = image_info(old['Image']), image_info(self.images[role])
            if self.finance_overview_release or self.finance_operational_release:
                need(self.overview_digest is not None
                     and candidate['Config'].get('Labels', {}).get(MEDIA_COMPOSITE_LABEL) == self.overview_digest
                     and (candidate.get('Os'), candidate.get('Architecture')) == ('linux', 'amd64')
                     and candidate['Config'].get('Env') == prior['Config'].get('Env'),
                     'OverviewImageCompositionMismatch')
            if self.finance_pr129_release:
                need(self.pr129_digest is not None
                     and candidate['Config'].get('Labels', {}).get(MEDIA_COMPOSITE_LABEL) == self.pr129_digest
                     and (candidate.get('Os'), candidate.get('Architecture')) == ('linux', 'amd64')
                     and candidate['Config'].get('Env') == prior['Config'].get('Env'),
                     'PR129ImageCompositionMismatch')
            if self.media_release and role == 'api':
                need(self.media_digest is not None and
                     candidate['Config'].get('Labels', {}).get(MEDIA_COMPOSITE_LABEL)
                     == self.media_digest, 'MediaImageCompositionMismatch')
            need(candidate['Config'].get('Labels', {}).get('org.opencontainers.image.revision') == self.revision, 'ImageRevisionMismatch')
            need(all(candidate['Config'].get(k) == prior['Config'].get(k) for k in IMAGE_FIELDS if k != 'Env'), 'ImageRuntimeContractChanged')
            if candidate['Config'].get('Env') != prior['Config'].get('Env'):
                need(role == 'api', 'ImageRuntimeContractChanged')
                before, after = runtime_patch(prior['Config'].get('Env'), candidate['Config'].get('Env'))
                proof = self.runtime_build
                need(proof is not None and proof['image'] == self.images[role]
                     and proof['revision'] == self.revision and proof['versions'] == after
                     and re.fullmatch(re.escape(RUNTIME_REPOSITORY) + r'@sha256:[0-9a-f]{64}', proof['base']),
                     'RuntimeBuildProofMissing')
                expected = copy.deepcopy(old)
                overrides = self.config['services'][role].get('environment', {})
                need(isinstance(overrides, dict), 'RuntimeEnvironmentUnknown')
                runtime_versions(old['Config']['Env'])
                for key in RUNTIME_KEYS:
                    if key in overrides:
                        need(isinstance(overrides[key], str) and
                             key + '=' + overrides[key].replace('$$', '$') in old['Config']['Env'],
                             'RuntimeEnvironmentOverrideChanged')
                    else:
                        need(key + '=' + before[key] in old['Config']['Env'], 'RuntimeEnvironmentUnknown')
                        expected['Config']['Env'][expected['Config']['Env'].index(key + '=' + before[key])] = key + '=' + after[key]
                runtime_versions(expected['Config']['Env'])
                contract = {'original': old['Image'], 'image': self.images[role],
                            'env': expected['Config']['Env']}
        self.runtime_contract = contract
        self.release = release_config(self.config, self.images)
        if self.finance_corporate_actions_cutover:
            need(self.cutover_authority is not None, 'CorporateCutoverAuthorityRequired')
            path = self.cutover_authority['newDatabasePath']
            self.release = cutover_mapping(self.release, path)
            self.rollback = cutover_mapping(self.rollback, path)
        if self.enable_eodhd:
            env = self.release['services']['api'].get('environment')
            need(isinstance(env, dict), 'RuntimeEnvironmentUnknown')
            self.release['services']['api']['environment'] = eodhd_environment(env)
        if self.enable_deterministic_scheduler:
            env = self.release['services']['api'].get('environment')
            need(isinstance(env, dict), 'RuntimeEnvironmentUnknown')
            self.release['services']['api']['environment'] = scheduler_environment(env)
        if self.enable_wiki_scheduler:
            env = self.release['services']['api'].get('environment')
            need(isinstance(env, dict), 'RuntimeEnvironmentUnknown')
            self.release['services']['api']['environment'] = wiki_scheduler_environment(env)
        if self.enable_etf_scheduler:
            env = self.release['services']['api'].get('environment')
            need(isinstance(env, dict), 'RuntimeEnvironmentUnknown')
            self.release['services']['api']['environment'] = etf_scheduler_environment(env)
        if self.finance_ingress_release:
            self.apply_finance_ingress()
        for role in self.release_roles:
            service = self.release['services'][role]
            service.setdefault('labels', {})['org.opencontainers.image.revision'] = self.revision
        if self.media_release:
            self.release['services']['api'].setdefault('labels', {})[MEDIA_COMPOSITE_LABEL] = self.media_digest
        if self.finance_overview_release or self.finance_operational_release:
            for role in self.release_roles:
                self.release['services'][role].setdefault('labels', {})[MEDIA_COMPOSITE_LABEL] = self.overview_digest
        if self.finance_pr129_release:
            self.release['services']['api'].setdefault('labels', {})[MEDIA_COMPOSITE_LABEL] = self.pr129_digest

        if self.finance_corporate_actions_cutover:
            self.cutover_startup_release = copy.deepcopy(self.release)
            api = self.cutover_startup_release['services']['api']
            api['environment'] = cutover_maintenance_environment(api['environment'])
            self.cutover_startup_rollback = copy.deepcopy(self.rollback)
            rollback_api = self.cutover_startup_rollback['services']['api']
            rollback_api['environment'] = cutover_maintenance_environment(rollback_api['environment'])

    def pr129_source_overlay(self, source):
        need(self.finance_pr129_release and self.folder is not None, 'PR129ModeRequired')
        target = source / PR129_PATH
        need(target.is_file() and not target.is_symlink(), 'PR129SourceMissing')
        def blob(value):
            return hashlib.sha1(b'blob ' + str(len(value)).encode() + b'\0' + value).hexdigest()
        need(blob(target.read_bytes()) == PR129_BEFORE, 'PR129BlobPrecondition')
        replacement = command(['git', 'show', PR129_SOURCE + ':' + PR129_PATH])
        need(blob(replacement) == PR129_AFTER, 'PR129ReplacementChanged')
        target.write_bytes(replacement)
        manifest = {'mode': 'one-off-finance-pr129-api', 'acceptedMain': self.revision,
                    'sourceBase': PR129_BASE, 'fixSource': PR129_SOURCE,
                    'path': PR129_PATH, 'beforeBlob': PR129_BEFORE, 'afterBlob': PR129_AFTER,
                    'priorBuildReceiptSha256': self.provenance['buildReceiptSha256']}
        save(self.folder / 'pr129-composition.json', manifest)
        self.pr129_digest = 'sha256:' + backup.digest(self.folder / 'pr129-composition.json')

    def media_source_overlay(self, source):
        need(self.media_release and self.folder is not None
             and self.originals['api']['Config']['Labels'].get('org.opencontainers.image.revision')
             == (MEDIA_FOLLOWUP_BASE if self.media_followup else MEDIA_RUNNING_API),
             'MediaRuntimeBaselineChanged')
        records = {}
        for path in sorted(MEDIA_KEEP_FINANCE):
            source_file = source / path
            need(source_file.is_file() and not source_file.is_symlink(), 'MediaSourceMissing')
            original_blob = command(['git', 'rev-parse', self.revision + ':' + path]).decode().strip()
            need(hashlib.sha1(b'blob ' + str(source_file.stat().st_size).encode() + b'\0'
                              + source_file.read_bytes()).hexdigest() == original_blob,
                 'MediaArchiveMismatch')
            prior = command(['git', 'show', MEDIA_RUNNING_API + ':' + path])
            prior_blob = command(['git', 'rev-parse', MEDIA_RUNNING_API + ':' + path]).decode().strip()
            need(hashlib.sha1(b'blob ' + str(len(prior)).encode() + b'\0'
                              + prior).hexdigest() == prior_blob
                 and original_blob != prior_blob, 'MediaFinanceBlobMismatch')
            source_file.write_bytes(prior)
            records[path] = {'acceptedMainBlob': original_blob, 'runningFinanceBlob': prior_blob}
        manifest = {'acceptedMain': self.revision,
                    'acceptedSourceBase': (MEDIA_FOLLOWUP_BASE if self.media_followup
                                           else MEDIA_ACCEPTED_SOURCE),
                    'runningApiBase': MEDIA_RUNNING_API,
                    'overlaidFinanceBlobs': records,
                    'mode': 'reviewed-media-followup' if self.media_followup
                            else 'one-off-media-release'}
        if self.media_followup:
            manifest['previousCompositeDigest'] = MEDIA_FOLLOWUP_COMPOSITE
        save(self.folder / 'media-composition.json', manifest)
        self.media_digest = 'sha256:' + backup.digest(self.folder / 'media-composition.json')
        return manifest

    def build_images(self):
        # No workspace/untracked file enters the context. Keep archive + base bindings.
        need(git_guard(self.revision, self.originals, self.media_release,
                       self.media_followup, self.finance_ingress_release, self.finance_pr129_release,
                       **self.composition_mode())
             == self.provenance, 'BuildProvenanceChanged')
        archive = self.folder / 'source.tar'
        source_revision = PR129_BASE if (self.finance_pr129_release or self.finance_overview_release or self.finance_operational_release) else self.revision
        command(['git', 'archive', '--format=tar', '--output=' + str(archive), source_revision], timeout=120)
        if self.finance_pr129_release or self.finance_operational_release:
            need(backup.digest(archive) == self.provenance['archiveSha256'], 'PR129ArchiveChanged')
            self.images['web'] = self.originals['web']['Image']
        source = self.folder / 'source'
        source.mkdir()
        with tarfile.open(archive) as bundle:
            need(all(m.isfile() or m.isdir() for m in bundle.getmembers()), 'UnsupportedBuildTree')
            bundle.extractall(source, filter='data')
        if self.media_release:
            self.media_source_overlay(source)
        if self.finance_overview_release or self.finance_operational_release:
            need(backup.digest(archive) == self.provenance['archiveSha256'], 'OverviewArchiveChanged')
            self.overview_source_overlay(source)
        if self.finance_pr129_release:
            self.pr129_source_overlay(source)
        # Bounded workaround for the accepted 10.0.300/latestPatch contract.
        # Do not modify the archive, extracted sources or ordinary Dockerfiles.
        contract = json.loads((source / 'global.json').read_text())
        need(contract == {'sdk': {'version': '10.0.300', 'rollForward': 'latestPatch'}},
             'UnsupportedSdkContract')
        need(re.fullmatch(r'10\.0\.3[0-9]{2}', SDK_VERSION), 'IncompatibleBuildSdk')
        sdk_ref = SDK_REPOSITORY + ':' + SDK_VERSION
        bases = {}
        runtime = None
        self.runtime_build = None
        for role in self.release_roles:
            original = source / ('src/BigBrain.' + ('Api' if role == 'api' else 'Web') + '/Dockerfile')
            lines = original.read_text().splitlines()
            if self.finance_overview_release and role == 'web':
                # Preserve the accepted PR108 readable-dist fix under private build umask.
                lines[lines.index('RUN npm run build')] += '\nRUN chmod -R a+rX /app/dist'
                line = 'COPY src/BigBrain.Web/nginx.conf /etc/nginx/conf.d/default.conf'
                lines[lines.index(line)] = line.replace('COPY ', 'COPY --chmod=0644 ')
            if role == 'api':
                sdk_from = 'FROM ' + SDK_REPOSITORY + ':10.0 AS build'
                global_copy = 'COPY Directory.Build.props global.json ./'
                need(lines.count(sdk_from) == lines.count(global_copy) == 1, 'UnsupportedSdkBuildDefinition')
                lines[lines.index(sdk_from)] = 'FROM ' + sdk_ref + ' AS build'
                # Resolve with the archived global.json in scope, not image metadata.
                # A missing/wrong SDK fails the build before any database helper runs.
                lines.insert(lines.index(global_copy) + 1,
                             'RUN test "$(dotnet --version)" = "' + SDK_VERSION + '"')
            for index, line in enumerate(lines):
                if not line.upper().startswith('FROM '):
                    continue
                fields = line.split()
                ref = fields[1]
                need(re.fullmatch(r'[a-z0-9./_-]+:[A-Za-z0-9._-]+', ref), 'UnsupportedBuildBase')
                if ref not in bases:
                    pull_ref = self.provenance['bases'][ref] if (self.finance_pr129_release or self.finance_overview_release or self.finance_operational_release) else ref
                    docker('pull', pull_ref, timeout=600, mutation=True)
                    info = json.loads(docker('image', 'inspect', pull_ref))[0]
                    repo = ref.rsplit(':', 1)[0]
                    matches = [x for x in info.get('RepoDigests', []) if x.startswith(repo + '@sha256:')]
                    need(len(matches) == 1 and re.fullmatch(r'.+@sha256:[0-9a-f]{64}', matches[0]), 'UnpinnedBuildBase')
                    if self.finance_pr129_release or self.finance_overview_release or self.finance_operational_release:
                        need(matches[0] == pull_ref, 'PR129BuildBaseChanged')
                    bases[ref] = matches[0]
                    if role == 'api' and repo == RUNTIME_REPOSITORY:
                        runtime = {'base': matches[0], 'versions': runtime_versions(info['Config'].get('Env'))}
                fields[1] = bases[ref]
                lines[index] = ' '.join(fields)
            if role == 'api':
                need(runtime is not None and lines.count('FROM ' + runtime['base'] + ' AS runtime') == 1,
                     'UnsupportedRuntimeBuildDefinition')
                version = runtime['versions']['DOTNET_VERSION']
                # Final-stage content proof, after all COPY/RUN instructions, as the
                # image user. Numeric values are validated before shell interpolation.
                lines.append('RUN runtimes="$(dotnet --list-runtimes)" && test "$runtimes" = "$(printf \'%s\\n\' '
                             + "'Microsoft.AspNetCore.App " + version + " [/usr/share/dotnet/shared/Microsoft.AspNetCore.App]' "
                             + "'Microsoft.NETCore.App " + version + " [/usr/share/dotnet/shared/Microsoft.NETCore.App]')\"")
            pinned = self.folder / (role + '.Dockerfile')
            pinned.write_text('\n'.join(lines) + '\n')
            iid = self.folder / (role + '.iid')
            composition_args = (['--label', MEDIA_COMPOSITE_LABEL + '=' + self.media_digest]
                                if role == 'api' and self.media_release else [])
            if self.finance_overview_release or self.finance_operational_release:
                composition_args = ['--label', MEDIA_COMPOSITE_LABEL + '=' + self.overview_digest]
            if self.finance_pr129_release:
                composition_args = ['--label', MEDIA_COMPOSITE_LABEL + '=' + self.pr129_digest]
            docker('build', '--pull=false', '--file', str(pinned), '--iidfile', str(iid),
                   '--tag', f'bigbrain-standard-{role}:{self.revision}-{self.folder.name}',
                   '--label', 'org.opencontainers.image.revision=' + self.revision,
                   *composition_args, '--build-arg', 'BIGBRAIN_REVISION=' + self.revision,
                   str(source), timeout=1200, mutation=True)
            self.images[role] = iid.read_text().strip()
            image_info(self.images[role])
            if role == 'api':
                self.runtime_build = {**runtime, 'revision': self.revision, 'image': self.images[role],
                                      'dockerfileSha256': backup.digest(pinned),
                                      'verification': 'final-stage dotnet --list-runtimes exact content check'}
            self.unchanged()
        self.bind_images()
        save(self.folder / 'build.json', {'revision': self.revision,
             'mediaSourceComposition': self.media_digest,
             'pr129SourceComposition': self.pr129_digest,
             'overviewSourceComposition': self.overview_digest,
             'sourceRevision': source_revision,
             'tree': command(['git', 'rev-parse', source_revision + '^{tree}']).decode().strip(),
             'archiveSha256': backup.digest(archive), 'bases': bases, 'images': self.images,
             'runtime': self.runtime_build,
             'sdk': {'version': SDK_VERSION, 'image': bases[sdk_ref],
                     'globalJsonSha256': backup.digest(source / 'global.json'),
                     'verification': 'dotnet --version with archived global.json during API build'}})

    def prove_restartability(self, backup_folder):
        results = []
        for role in self.release_roles:
            for purpose, image in (('rollback', self.originals[role]['Image']), ('candidate', self.images[role])):
                self.probe_image(role, image, backup_folder, purpose)
                results.append({'role': role, 'purpose': purpose, 'image': image, 'starts': 2, 'status': 'PASS'})
                self.unchanged()
        save(self.folder / 'restartability.json', {'backupManifestSha256': backup.verify_set(backup_folder),
             'isolation': 'network-none; no production mounts or ports; disposable backup copies', 'results': results})

    def probe_image(self, role, image, backup_folder, purpose):
        # Actual immutable image, entrypoint and non-root user. Never use the old
        # container's writable layer, production mounts, provider network or Docker socket.
        old = self.originals[role]
        uid = old['Config'].get('User', '')
        need(re.fullmatch(r'[1-9][0-9]*(?::[1-9][0-9]*)?', uid), 'ProbeUserUnknown')
        uid_number = uid.split(':')[0]
        gid = uid.split(':')[-1]
        folder = self.folder / ('probe-' + role + '-' + purpose)
        folder.mkdir(mode=0o700)
        args = ['create', '--name', 'bigbrain-standard-' + uuid.uuid4().hex,
                '--label', 'bigbrain.standard.probe=' + self.folder.name,
                '--network', 'none', '--read-only', '--cap-drop', 'ALL',
                '--security-opt', 'no-new-privileges', '--restart', 'no',
                '--memory', '768m', '--cpus', '1', '--pids-limit', '256', '--user', uid,
                '--tmpfs', f'/tmp:rw,nosuid,nodev,uid={uid_number},gid={gid},mode=0700']
        env = dict(entry.split('=', 1) for entry in self.expected_environment(role, image))
        roots = {}
        if role == 'api':
            # Disable external work only in the probe; production snapshot is unchanged.
            for key in list(env):
                if key.lower().endswith('__enabled') or key.lower().endswith('__directaudioimportenabled'):
                    env[key] = 'false'
            for key in ('MealPlanner__SchoolMeals__Enabled', 'MealPlanner__SchoolMeals__RosenfeldtEnabled',
                        'MealPlanner__SchoolMeals__MusikugglanEnabled', 'Sentinel__Enabled',
                        'Finance__RecurringLocalReasoner__Enabled', 'Finance__ResearchScheduler__Enabled',
                        'Finance__ObservationRuntime__Enabled', 'Media__Requests__DirectAudioImportEnabled',
                        'Media__SmartShuffle__Enabled'):
                env[key] = 'false'
            env['Finance__ResearchOperations__MaintenancePaused'] = 'true'
            for target, names in backup.EXPECTED.items():
                copies = folder / target.lstrip('/')
                copies.mkdir()
                # Accessible to the image UID only through its bind mount. The host
                # parent remains 0700; original backups and production stay untouched.
                copies.chmod(0o777)
                for name in names:
                    shutil.copyfile(backup_folder / target.lstrip('/') / name, copies / name)
                    (copies / name).chmod(0o666)
                roots[target] = (copies, 'isolated-copy')
                args += ['--mount', f'type=bind,source={copies},target={target}']
            for target in ('/finance-data', '/app/data'):
                args += ['--tmpfs', f'{target}:rw,nosuid,nodev,uid={uid_number},gid={gid},mode=0700']
        else:
            # nginx resolves its upstream at startup, but no upstream request is made.
            args += ['--add-host', 'api:127.0.0.1', '--tmpfs', f'/var/cache/nginx:uid={uid_number},gid={gid}',
                     '--tmpfs', f'/run:uid={uid_number},gid={gid}']
        need(all('\n' not in k + v and '\r' not in k + v for k, v in env.items()), 'ProbeEnvironmentInvalid')
        env_file = folder / 'environment'
        env_file.write_text(''.join(k + '=' + v + '\n' for k, v in env.items()))
        env_file.chmod(0o600)
        args += ['--env-file', str(env_file), image]
        save(folder / 'intent.json', {'name': args[2], 'image': image})
        cid = docker(*args, mutation=True).decode().strip()
        need(re.fullmatch(r'[0-9a-f]{64}', cid), 'ProbeIdentityUnknown')
        self.probes.add(cid)
        save(folder / 'identity.json', {'containerId': cid, 'image': image})
        initial_schema = schemas(roots) if roots else None
        try:
            for cycle in range(2):
                docker('start', cid, mutation=True)
                deadline = time.monotonic() + 60
                while True:
                    c = inspect(cid)
                    need(c['Image'] == image and c['State']['Running'] and not c['State']['OOMKilled'], 'ProbeExited')
                    need(c['HostConfig']['NetworkMode'] == 'none' and not c['HostConfig'].get('PortBindings')
                         and c['Config']['User'] == uid, 'ProbeIsolationChanged')
                    try:
                        if role == 'api':
                            check = "exec 3<>/dev/tcp/127.0.0.1/8080; printf 'GET /health HTTP/1.1\\r\\nHost: localhost\\r\\nConnection: close\\r\\n\\r\\n' >&3; IFS= read -r line <&3; [[ $line == *' 200 '* ]]"
                            docker('exec', cid, '/bin/bash', '-ec', check)
                        else:
                            docker('exec', cid, 'wget', '--spider', '-q', 'http://127.0.0.1:8080/')
                        break
                    except Blocked:
                        need(time.monotonic() < deadline, 'ProbeHealthDeadline')
                        time.sleep(1)
                docker('stop', '--time', '-1', cid, timeout=90, mutation=True)
                stopped = inspect(cid)
                need(not stopped['State']['Running'] and stopped['State']['ExitCode'] == 0
                     and not stopped['State']['OOMKilled'], 'ProbeUncleanStop')
                if roots:
                    need(schemas(roots) == initial_schema, 'ProbeSchemaChanged')
                record(self.folder, 'PROBE_' + role.upper() + '_' + purpose.upper() + '_' + str(cycle + 1))
        finally:
            # Retain the uniquely owned stopped probe and its private evidence. No rm,
            # production stop or force-kill; uncertain cleanup blocks the release.
            if not isinstance(sys.exc_info()[1], (Uncertain, KeyboardInterrupt, SystemExit)):
                try:
                    c = inspect(cid)
                    if c['State']['Running']:
                        docker('stop', '--time', '-1', cid, timeout=90, mutation=True)
                    need(not inspect(cid)['State']['Running'], 'ProbeStillRunning')
                except BaseException:
                    raise Uncertain('ProbeCleanupUncertain') from None

    def data_identity(self):
        need(self.data is not None, 'BackupDataUnverified')
        same_data(self.data, self.helper_data())

    def expected_environment(self, role, image):
        contract = self.runtime_contract
        if role == 'api' and contract is not None and image != self.originals[role]['Image']:
            need(image == self.images[role] == contract['image']
                 and self.originals[role]['Image'] == contract['original'], 'RuntimeImageBindingChanged')
            value = list(contract['env'])
        else:
            value = list(self.originals[role]['Config']['Env'])
        if role == 'api' and self.enable_eodhd and image != self.originals[role]['Image']:
            value = [k + '=' + v for k, v in eodhd_environment(dict(x.split('=', 1) for x in value)).items()]
        if role == 'api' and self.enable_deterministic_scheduler and image != self.originals[role]['Image']:
            value = [k + '=' + v for k, v in scheduler_environment(dict(x.split('=', 1) for x in value)).items()]
        if role == 'api' and self.enable_wiki_scheduler and image != self.originals[role]['Image']:
            value = [k + '=' + v for k, v in wiki_scheduler_environment(dict(x.split('=', 1) for x in value)).items()]
        if role == 'api' and self.enable_etf_scheduler and image != self.originals[role]['Image']:
            value = [k + '=' + v for k, v in etf_scheduler_environment(dict(x.split('=', 1) for x in value)).items()]
        if role == 'api' and self.finance_ingress_release and image != self.originals[role]['Image']:
            need(self.finance_ingress_token is not None, 'FinanceSecretInvalid')
            need(not any(x.startswith(('Security__FinanceAccessRequired=',
                                      'Security__FinanceAccessToken=')) for x in value),
                 'FinanceAccessAlreadyConfigured')
            value += ['Security__FinanceAccessRequired=true',
                      'Security__FinanceAccessToken=' + self.finance_ingress_token]
        if role == 'api' and self.finance_corporate_actions_cutover and (self.cutover_active or image != self.originals[role]['Image']):
            value = [k + '=' + v for k, v in cutover_environment(dict(x.split('=', 1) for x in value),
                      self.cutover_authority['newDatabasePath']).items()]
        if role == 'api' and self.finance_corporate_actions_cutover and self.cutover_startup_paused and image in (self.images.get('api'), self.originals[role]['Image']):
            value = [k + '=' + v for k, v in cutover_maintenance_environment(dict(x.split('=', 1) for x in value)).items()]
        return value

    def runtime_matches(self, role, container, image):
        expected = copy.deepcopy(self.originals[role])
        expected['Config']['Env'] = self.expected_environment(role, image)
        if role == 'api' and self.finance_corporate_actions_cutover and container['Id'] == self.originals[role]['Id']:
            expected['Config']['Env'] = list(self.originals[role]['Config']['Env'])
        if role == 'api' and self.finance_ingress_release and image != self.originals[role]['Image']:
            bindings = expected['HostConfig'].get('PortBindings', {})
            old = bindings.get('8080/tcp', [])
            if not (len(bindings) == 1 and len(old) == 1 and
                    old[0].get('HostIp') in ('', '0.0.0.0') and
                    old[0].get('HostPort') == '18080'):
                return False
            expected['HostConfig']['PortBindings']['8080/tcp'] = [
                {'HostIp': '127.0.0.1', 'HostPort': '18080'}]
        if self.media_release and role == 'api' and image != self.originals[role]['Image']:
            if (self.media_digest is None or
                    container['Config']['Labels'].get(MEDIA_COMPOSITE_LABEL) != self.media_digest):
                return False
        if self.finance_pr129_release and role == 'api' and image != self.originals[role]['Image']:
            if (self.pr129_digest is None or
                    container['Config']['Labels'].get(MEDIA_COMPOSITE_LABEL) != self.pr129_digest):
                return False
        if (self.finance_overview_release or self.finance_operational_release) and image != self.originals[role]['Image']:
            if (self.overview_digest is None or
                    container['Config']['Labels'].get(MEDIA_COMPOSITE_LABEL) != self.overview_digest):
                return False
        return container['Image'] == image and fingerprint(container) == fingerprint(expected)

    def wait_healthy(self, role, image):
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            c = self.current(role)
            need(self.runtime_matches(role, c, image), 'ReplacementConfigChanged')
            need(c['Id'] == self.replacement_ids.get(role, self.originals[role]['Id']), 'ReplacementIdentityChanged')
            need(c['State']['Running'] or c['State'].get('Restarting'), 'ReplacementExited')
            if role == 'api' and self.timesync is not None and c['State']['Running']:
                need(timesync_identity(c, self.config['services']['api']) == self.timesync, 'TimesyncIdentityMismatch')
            try:
                healthy(c)
                http_health(role)
                return
            except (Blocked, OSError):
                time.sleep(2)
        raise Blocked('HealthDeadline')

    def stop(self, role, recovery=False):
        c = self.current(role)
        original = c['Id'] == self.originals[role]['Id']
        image = (self.originals[role]['Image'] if original or role == 'api'
                 and self.finance_corporate_actions_cutover and self.cutover_rolled_back else self.images[role])
        need((original or recovery and c['Id'] == self.replacement_ids.get(role))
             and self.runtime_matches(role, c, image), 'UncleanStop')
        if c['State']['Running'] or c['State'].get('Restarting'):
            docker('stop', '--time', '-1', c['Id'], timeout=90, mutation=True)
        stopped = inspect(c['Id'])
        need(stopped['Id'] == c['Id'] and self.runtime_matches(role, stopped, image), 'UncleanStop')
        # A failed candidate is not the original healthy service. Its known exit=1
        # must not prevent image rollback, but never waive the original's clean stop.
        failed_candidate = (recovery and stopped['Id'] != self.originals[role]['Id']
                            and stopped['Image'] == self.images[role]
                            and self.runtime_matches(role, stopped, self.images[role])
                            and stopped['State'].get('Status') == 'exited')
        need(not stopped['State']['Running'] and not stopped['State'].get('Restarting')
             and not stopped['State'].get('Dead') and not stopped['State']['OOMKilled']
             and (stopped['State']['ExitCode'] == 0 or failed_candidate and stopped['State']['ExitCode'] == 1), 'UncleanStop')


    def scientific_maintenance_scope(self):
        prior = self.originals.get('api', {}).get('Config', {}).get('Labels', {}).get('org.opencontainers.image.revision')
        if not self.finance_scientific_maintenance and (not self.finance_latency_release or prior != REGIME_SOURCE_HOLD_BASE):
            return  # Unrelated release lanes retain their existing source/rollback flow.
        plan = latency_source_contract(self.revision) if self.finance_latency_release else {}
        required = plan.get('mode') == 'finance-regime-source-hold-api'
        need(not required or self.finance_scientific_maintenance, 'ScientificMaintenanceRequired')
        if self.finance_scientific_maintenance:
            need(required and plan['priorRevision'] == REGIME_SOURCE_HOLD_BASE
                 and self.release_roles == ('api',)
                 and self.originals['api']['Config']['Labels'].get('org.opencontainers.image.revision')
                 == REGIME_SOURCE_HOLD_BASE, 'ScientificMaintenanceScopeInvalid')
            need(sys.stdin.isatty(), 'ScientificOperatorTerminalRequired')
            self.scientific_barrier = scientific_block_identity()

    def restore_scientific_run(self, run):
        # Explicit recovery of the accepted #181 application, never a healthy-baseline waiver.
        need(self.finance_scientific_maintenance and self.finance_latency_release
             and sys.stdin.isatty() and re.fullmatch(r'run-[0-9a-f]{32}', run or ''),
             'ScientificRecoveryScopeInvalid')
        self.scientific_execution_revision = self.revision
        self.revision = SCIENTIFIC_RECOVERY_SOURCE
        self.folder = self.state / run
        need(self.standard_release_compose(str(self.folder / 'release.json')),
             'ScientificRecoveryCustodyInvalid')
        frozen = {}
        def unique(items):
            value = {}
            for key, item in items:
                need(key not in value, 'ScientificRecoveryEvidenceChanged')
                value[key] = item
            return value
        def read_bytes(name):
            path = private_release_file(self.folder / name)
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as stream:
                before = os.fstat(stream.fileno())
                need(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid()
                     and stat.S_IMODE(before.st_mode) == 0o600 and before.st_nlink == 1
                     and 0 < before.st_size <= 16 * 1024 * 1024, 'ScientificRecoveryCustodyInvalid')
                body = stream.read(before.st_size + 1)
                after = os.fstat(stream.fileno())
                current = path.lstat()
                fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns',
                          'st_uid', 'st_gid', 'st_mode', 'st_nlink')
                need(len(body) == before.st_size
                     and all(getattr(before, k) == getattr(after, k) == getattr(current, k) for k in fields),
                     'ScientificRecoveryEvidenceChanged')
            frozen[name] = hashlib.sha256(body).hexdigest()
            return body
        def read(name):
            return json.loads(read_bytes(name), object_pairs_hook=unique)
        journal_path = private_release_file(self.folder / 'journal.jsonl')
        journal_body = read_bytes('journal.jsonl')
        journal = [json.loads(row, object_pairs_hook=unique) for row in journal_body.splitlines()]
        journal_hash = frozen.pop('journal.jsonl')
        need(len(journal) >= 2 and journal[-2].get('phase') == 'AWAITING_SCIENTIFIC_MAINTENANCE'
             and journal[-1].get('phase') == 'MANUAL_REVIEW_REQUIRED'
             and journal[-1].get('failure') == {'operation': 'maintenance.api', 'kind': 'OSError', 'reason': 'OSError'},
             'ScientificRecoveryPhaseInvalid')
        request = read('scientific-maintenance-request.json')
        request_hash = 'sha256:' + frozen['scientific-maintenance-request.json']
        need(request_hash == journal[-2].get('requestSha256')
             and request.get('version') == 1 and request.get('run') == run
             and request.get('revision') == self.revision and request.get('schemaVersion') == 99
             and request.get('files') == list(SCIENTIFIC_FILES)
             and re.fullmatch(r'[0-9a-f]{32}', request.get('nonce', '')),
             'ScientificRecoveryRequestInvalid')
        self.scientific_barrier = request['startBarrier']
        need(scientific_block_identity() == self.scientific_barrier, 'ScientificStartBarrierChanged')
        self.originals = {role: self.current(role) for role in ROLES}
        stopped = self.originals['api']
        self.require_scientific_stopped(request, stopped)
        baseline = read('runtime-baseline.json')
        need(runtime_baseline(self.originals, baseline['others']) == baseline,
             'ScientificRecoveryRuntimeChanged')
        healthy(self.originals['web'])
        http_health('web')
        self.config = self.configuration(self.originals)
        need(self.config == read('baseline.json'), 'ScientificRecoveryConfigChanged')
        self.sources = volume_sources(stopped)
        need([m for m in stopped['Mounts'] if m.get('Destination') == '/finance-data'] == [request['volume']]
             and scientific_subject_device(request['volume']['Source']) == request['subjectDevice'],
             'ScientificVolumeChanged')
        self.provenance = git_guard(self.revision, self.originals, **self.composition_mode())
        need(self.provenance == read('provenance.json'), 'BuildProvenanceChanged')
        build, receipt = read('build.json'), read('receipt.json')
        need(build['revision'] == receipt['revision'] == self.revision
             and build['images'] == receipt['images']
             and receipt['previous'] == {r: c['Image'] for r, c in self.originals.items()}
             and receipt.get('eodhdEnabledOptIn') is False
             and build['sourceRevision'] == PR129_BASE
             and build['archiveSha256'] == self.provenance['archiveSha256'] == backup.digest(self.folder / 'source.tar')
             and build['tree'] == command(['git', 'rev-parse', PR129_BASE + '^{tree}']).decode().strip()
             and build['sdk']['version'] == SDK_VERSION
             and build['bases'] == self.provenance['bases'], 'ScientificRecoveryBuildChanged')
        manifest = {**latency_source_contract(self.revision), 'acceptedMain': self.revision,
                    'priorComposition': self.provenance['priorComposition'],
                    'priorBuildReceiptSha256': self.provenance['buildReceiptSha256'],
                    'priorOperationalReceiptSha256': self.provenance['overviewReceiptSha256']}
        need(read('latency-composition.json') == manifest, 'ScientificRecoveryBuildChanged')
        self.overview_digest = 'sha256:' + frozen['latency-composition.json']
        need(build['overviewSourceComposition'] == self.overview_digest
             and build['runtime']['dockerfileSha256'] == backup.digest(self.folder / 'api.Dockerfile'),
             'ScientificRecoveryBuildChanged')
        self.runtime_build, self.images = build['runtime'], build['images']
        self.bind_images()
        need(self.release == read('release.json')
             and release_config(self.config, {r: c['Image'] for r, c in self.originals.items()}) == read('rollback.json'),
             'ScientificRecoveryConfigChanged')
        backup_relative = Path(receipt['backupPath'])
        need(not backup_relative.is_absolute() and '..' not in backup_relative.parts,
             'ScientificRecoveryBackupChanged')
        backup_folder = self.folder / backup_relative
        need(backup.verify_set(backup_folder) == receipt['backupManifestSha256'], 'BackupCopyMismatch')
        result = read(str(backup_folder.parent.parent.relative_to(self.folder) / 'result.json'))
        need(result['backupId'] == receipt['backupId'] == backup_folder.name
             and result['manifestSha256'] == receipt['backupManifestSha256'], 'ScientificRecoveryBackupChanged')
        backup_manifest = read(str(backup_relative / 'manifest.json'))
        need(backup_manifest['runtime'] == {'containerId': stopped['Id'], 'image': stopped['Image'],
             'revision': REGIME_SOURCE_HOLD_BASE}, 'BackupRuntimeMismatch')
        self.data = result['data']
        expected_probes = [{'role': 'api', 'purpose': purpose, 'image': image, 'starts': 2, 'status': 'PASS'}
                           for purpose, image in (('rollback', stopped['Image']), ('candidate', self.images['api']))]
        need(read('restartability.json') == {'backupManifestSha256': receipt['backupManifestSha256'],
             'isolation': 'network-none; no production mounts or ports; disposable backup copies',
             'results': expected_probes}, 'ScientificRecoveryProbeChanged')
        self.restore_scientific_probes(read)
        self.other_snapshot = {k: tuple(v) for k, v in baseline['others'].items()}
        need(self.others() == self.other_snapshot, 'OtherServiceChanged')
        self.scientific_pending_runs()
        # No missing receipt can trigger any helper or API start on this explicit path.
        body = root_scientific_receipt(self.folder / 'scientific-maintenance-receipt.json')
        receipt_hash = validate_scientific_receipt(body, request_hash, request['subjectDevice'])
        frozen['source.tar'] = self.provenance['archiveSha256']
        frozen['api.Dockerfile'] = build['runtime']['dockerfileSha256']
        need(all(backup.digest(private_release_file(self.folder / name)) == digest for name, digest in frozen.items())
             and backup.digest(journal_path) == journal_hash, 'ScientificRecoveryEvidenceChanged')
        return request, request_hash, stopped, frozen, journal_hash, receipt_hash

    @staticmethod
    def require_scientific_stopped(request, current):
        prior = request['api']
        state = current['State']
        need(current['Id'] == prior['id'] and current['Image'] == prior['image']
             and fingerprint(current) == prior['fingerprint']
             and state['StartedAt'] == prior['startedAt'] and state.get('FinishedAt') == prior['finishedAt']
             and state.get('Pid') == 0 and not state['Running'] and not state.get('Restarting')
             and not state.get('Dead') and not state.get('OOMKilled') and state['ExitCode'] == 0,
             'ScientificRecoveryRuntimeChanged')

    def restore_scientific_probes(self, read):
        directories = list(self.folder.glob('bigbrain-standard-backup-*'))
        directories += [self.folder / ('probe-api-' + p) for p in ('rollback', 'candidate')]
        for path in directories:
            intent = read(str(path.relative_to(self.folder) / 'intent.json'))
            identity = read(str(path.relative_to(self.folder) / 'identity.json'))
            c = inspect(identity['containerId'])
            helper = path.name.startswith('bigbrain-standard-backup-')
            image = identity['imageId'] if helper else identity['image']
            need(c['Id'] == identity['containerId'] and c['Image'] == image
                 and c['Name'].removeprefix('/') == intent['name']
                 and not c['State']['Running'] and not c['State'].get('Restarting')
                 and not c['State'].get('OOMKilled') and c['State']['ExitCode'] == 0
                 and c['Config']['User'] == ('1654:1654' if helper else self.originals['api']['Config']['User'])
                 and c['HostConfig']['NetworkMode'] == 'none'
                 and not c['HostConfig'].get('Privileged') and not c['HostConfig'].get('CapAdd')
                 and c['HostConfig'].get('CapDrop') == ['ALL']
                 and c['HostConfig'].get('SecurityOpt') == ['no-new-privileges']
                 and not c['HostConfig'].get('PortBindings'), 'ScientificRecoveryProbeChanged')
            if helper:
                need(intent['sources'] == self.sources and intent['image'] == BACKUP_IMAGE
                     and BACKUP_IMAGE in image_info(image).get('RepoDigests', []), 'ScientificRecoveryProbeChanged')
                actual = sorted((m['Type'], m.get('Name'), m['Source'], m['Destination'], m['RW']) for m in c['Mounts'])
                expected = sorted(('volume', m['Name'], m['Source'], m['Source'], True) for m in self.sources['Mounts'])
                need(actual == expected, 'ScientificRecoveryProbeChanged')
            else:
                purpose = path.name.removeprefix('probe-api-')
                need(image == (self.originals['api']['Image'] if purpose == 'rollback' else self.images['api'])
                     and c['Config']['Labels'].get('bigbrain.standard.probe') == self.folder.name
                     and c['HostConfig']['ReadonlyRootfs']
                     and all(m['Type'] == 'tmpfs' or m['Type'] == 'bind'
                             and Path(m['Source']).is_relative_to(path) for m in c['Mounts']),
                     'ScientificRecoveryProbeChanged')
            self.probes.add(c['Id'])

    def resume_scientific_run(self, run):
        request, request_hash, stopped, hashes, journal_hash, receipt_hash = self.restore_scientific_run(run)
        intent_path = self.folder / 'scientific-maintenance-resume.json'
        need(not intent_path.exists() and not intent_path.is_symlink()
             and backup.digest(private_release_file(self.folder / 'journal.jsonl')) == journal_hash,
             'ScientificRecoveryAlreadyAttempted')
        save(intent_path, {'version': 1, 'applicationRevision': self.revision,
             'executionRevision': self.scientific_execution_revision, 'journalBeforeSha256': journal_hash,
             'requestSha256': request_hash, 'receiptSha256': receipt_hash, 'evidence': hashes})
        self.scientific_maintenance_entered = True
        record(self.folder, 'SCIENTIFIC_MANUAL_RESUME_INTENT', executionRevision=self.scientific_execution_revision)
        try:
            self.operation = 'maintenance.api.resume-precheck'
            # Reuse the normal writable-layer checks; the stopped API's time bind
            # receives a fresh non-API stat-only proof before application start.
            self.prove_stopped_timesync()
            writable_layer('web', self.originals['web'], self.config['services']['web'])
            need(all(backup.digest(private_release_file(self.folder / name)) == digest
                     for name, digest in hashes.items()), 'ScientificRecoveryEvidenceChanged')
            self.require_scientific_stopped(request, self.current('api'))
            need(self.others() == self.other_snapshot, 'OtherServiceChanged')
            self.verify_scientific_maintenance(request, self.folder / 'scientific-maintenance-request.json', request_hash, stopped)
            self.scientific_pending_runs()
            self.start_stopped('api')
            self.operation = 'post-switch.data'
            self.data_identity()
            need(self.others() == self.other_snapshot, 'OtherServiceChanged')
            record(self.folder, 'PASS')
        except BaseException as error:
            self.scientific_manual_review(failure_detail(error, self.operation))
            raise

    def prove_stopped_timesync(self):
        rows = docker('diff', self.originals['api']['Id']).decode().splitlines()
        for row in rows:
            need(row == 'A /host-timesync' or re.fullmatch(r'[ACD] /.+', row)
                 and any(row[2:] == p or row[2:].startswith(p + '/')
                         for p in ('/tmp', '/var/cache/nginx', '/var/run', '/run')),
                 'RollbackImageHasRuntimeRepairs')
        if 'A /host-timesync' not in rows:
            return
        source, before = timesync_host_identity(self.originals['api'], self.config['services']['api'])
        uid = self.originals['api']['Config']['User']
        need(uid in ('1654', '1654:1654'), 'BackupApiUser')
        image = self.images['api']
        name = 'bigbrain-standard-timeproof-' + uuid.uuid4().hex
        args = ['create', '--name', name, '--pull', 'never', '--user', uid,
                '--network', 'none', '--read-only', '--cap-drop', 'ALL',
                '--security-opt', 'no-new-privileges', '--restart', 'no',
                '--memory', '32m', '--memory-swap', '32m', '--cpus', '0.1', '--pids-limit', '8',
                '--log-driver', 'none', '--mount',
                'type=bind,source=' + str(source) + ',target=/host-timesync,readonly,bind-propagation=rprivate',
                '--entrypoint', 'stat', image, '-c', '%d:%i:%f', '/host-timesync']
        cid = docker(*args, mutation=True).decode().strip()
        need(re.fullmatch(r'[0-9a-f]{64}', cid), 'ProbeIdentityUnknown')
        self.probes.add(cid)
        c = inspect(cid)
        host = c['HostConfig']
        mounts = c['Mounts']
        need(c['Image'] == image and c['Config']['User'] == uid
             and c['Config']['Entrypoint'] == ['stat']
             and c['Config']['Cmd'] == ['-c', '%d:%i:%f', '/host-timesync']
             and not c['State']['Running'] and host['NetworkMode'] == 'none'
             and host['ReadonlyRootfs'] and not host.get('Privileged') and not host.get('CapAdd')
             and not host.get('Binds') and not host.get('Devices') and not host.get('GroupAdd')
             and not host.get('PortBindings') and host.get('CapDrop') == ['ALL']
             and host.get('SecurityOpt') == ['no-new-privileges']
             and host['Memory'] == host['MemorySwap'] == 32 * 1024 * 1024
             and host['NanoCpus'] == 100000000 and host['PidsLimit'] == 8
             and host['RestartPolicy']['Name'] == 'no' and not host.get('AutoRemove')
             and len(mounts) == 1 and mounts[0]['Type'] == 'bind'
             and mounts[0]['Source'] == str(source) and mounts[0]['Destination'] == '/host-timesync'
             and mounts[0]['RW'] is False and mounts[0].get('Propagation') == 'rprivate',
             'ProbeIsolationChanged')
        fields = docker('start', '--attach', cid, timeout=30, mutation=True).decode().strip().split(':')
        stopped = inspect(cid)
        need(not stopped['State']['Running'] and stopped['State']['ExitCode'] == 0
             and not stopped['State'].get('OOMKilled') and len(fields) == 3
             and all(re.fullmatch(r'[0-9a-f]+', field) for field in fields), 'TimesyncIdentityUnknown')
        after = source.stat()
        self.timesync = (before.st_dev, before.st_ino)
        need(self.timesync == (after.st_dev, after.st_ino) == (int(fields[0]), int(fields[1]))
             and stat.S_ISDIR(int(fields[2], 16)), 'TimesyncIdentityMismatch')
        save(self.folder / 'scientific-resume-timesync.json', {'containerId': cid, 'image': image,
             'device': before.st_dev, 'inode': before.st_ino, 'user': uid, 'status': 'PASS'})

    def await_scientific_operator(self):
        # One explicit local operator boundary, never a polling or retry loop.
        need(sys.stdin.isatty(), 'ScientificOperatorTerminalRequired')
        print('SCIENTIFIC MAINTENANCE: API stopped; private run ' + self.folder.name
              + '; root receipt required before any API start.', flush=True)
        input('Complete the approved host audit/disposition; place scientific-maintenance-receipt.json; press Enter: ')

    def scientific_maintenance_checkpoint(self):
        stopped = self.current('api')
        need(stopped['Id'] == self.originals['api']['Id'] and stopped['State'].get('Pid') == 0
             and not stopped['State']['Running'] and not stopped['State'].get('Restarting')
             and self.runtime_matches('api', stopped, self.originals['api']['Image']),
             'ScientificStoppedIdentityChanged')
        mounts = [m for m in stopped['Mounts'] if m.get('Destination') == '/finance-data']
        need(len(mounts) == 1 and mounts[0].get('Type') == 'volume' and mounts[0].get('RW')
             and mounts[0].get('Name') == PROJECT + '_finance-market-data', 'ScientificVolumeChanged')
        env = {}
        for entry in stopped['Config']['Env']:
            key, value = entry.split('=', 1)
            key = key.replace('__', ':').lower()
            need(key not in env, 'ScientificEnvironmentAmbiguous')
            env[key] = value
        need(env.get('finance:eodhd:databasepath') == '/finance-data/' + SCIENTIFIC_FILES[0],
             'ScientificDatabaseChanged')
        need(scientific_block_identity() == self.scientific_barrier, 'ScientificStartBarrierChanged')
        request = {'version': 1, 'run': self.folder.name, 'nonce': uuid.uuid4().hex,
                   'revision': self.revision, 'api': {'id': stopped['Id'], 'image': stopped['Image'],
                   'fingerprint': fingerprint(stopped), 'startedAt': stopped['State']['StartedAt'],
                   'finishedAt': stopped['State'].get('FinishedAt')},
                   'volume': mounts[0], 'subjectDevice': scientific_subject_device(mounts[0]['Source']),
                   'files': list(SCIENTIFIC_FILES), 'schemaVersion': 99,
                   'startBarrier': self.scientific_barrier}
        request_path = self.folder / 'scientific-maintenance-request.json'
        save(request_path, request)
        request_hash = 'sha256:' + backup.digest(request_path)
        record(self.folder, 'AWAITING_SCIENTIFIC_MAINTENANCE', requestSha256=request_hash)
        self.operation = 'maintenance.api.operator-input'
        self.await_scientific_operator()
        self.verify_scientific_maintenance(request, request_path, request_hash, stopped)

    def verify_scientific_maintenance(self, request, request_path, request_hash, stopped):
        self.operation = 'maintenance.api.receipt'
        digest = validate_scientific_receipt(
            root_scientific_receipt(self.folder / 'scientific-maintenance-receipt.json'), request_hash, request['subjectDevice'])
        need(backup.digest(request_path) == request_hash.removeprefix('sha256:'),
             'ScientificRequestChanged')
        need(scientific_block_identity() == self.scientific_barrier, 'ScientificStartBarrierChanged')
        # Revalidate the stopped API and all other service identities after the operator boundary.
        current = self.current('api')
        need(current['State'].get('Pid') == 0 and current['State'].get('FinishedAt') == stopped['State'].get('FinishedAt'),
             'ScientificStoppedIdentityChanged')
        self.stop('api')
        need(scientific_subject_device(request['volume']['Source']) == request['subjectDevice'], 'ScientificSubjectMountChanged')
        need(self.others() == self.other_snapshot, 'OtherServiceChanged')
        need(git_guard(self.revision, self.originals, **self.composition_mode()) == self.provenance,
             'BuildProvenanceChanged')
        self.data_identity()
        record(self.folder, 'SCIENTIFIC_MAINTENANCE_VERIFIED', receiptSha256=digest, requestSha256=request_hash)

    def scientific_manual_review(self, failure):
        cleanup = None
        web_cleanup = None
        if self.finance_corporate_actions_cutover and self.cutover_web_verified_before:
            try:
                current_web = self.current('web')
                need(current_web['Id'] == self.originals['web']['Id']
                     and current_web['Image'] == self.originals['web']['Image']
                     and fingerprint(current_web) == fingerprint(self.originals['web']), 'CorporateCutoverWebChanged')
                if current_web['State']['Running']:
                    self.stop('web')  # Known restarted Web only; never retry an unverified initial stop.
            except BaseException as error:
                web_cleanup = failure_detail(error, 'maintenance.web-stop')
        try:
            current = self.current('api')
            if current['Id'] != self.originals['api']['Id']:
                image = self.originals['api']['Image'] if self.finance_corporate_actions_cutover and self.cutover_rolled_back else self.images['api']
                need(self.runtime_matches('api', current, image), 'ReplacementConfigChanged')
                self.replacement_ids['api'] = current['Id']
                self.stop('api', recovery=True)  # Only stop a positively identified candidate; never restart the old API.
        except BaseException as error:
            cleanup = failure_detail(error, 'maintenance.candidate-stop')
        record(self.folder, 'MANUAL_REVIEW_REQUIRED', failure=failure,
               **({'candidateStopFailure': cleanup} if cleanup else {}),
               **({'webStopFailure': web_cleanup} if web_cleanup else {}))

    def switch(self, role, recovery=False):
        if role == 'api' and self.finance_corporate_actions_cutover:
            need(not recovery, 'CorporateCutoverAutomaticRollbackForbidden')
            return self.cutover_switch()
        need(role in self.release_roles, 'ReleaseRoleForbidden')
        operation = ('rollback.' if recovery else 'switch.') + role
        self.operation = operation + '.stop'
        if role == 'api' and self.finance_scientific_maintenance:
            need(not recovery, 'ScientificAutomaticRecoveryForbidden')
            self.scientific_maintenance_entered = True
        self.stop(role, recovery=recovery)
        if role == 'api' and self.finance_scientific_maintenance:
            self.operation = 'maintenance.api'
            self.scientific_maintenance_checkpoint()
        self.start_stopped(role, recovery)

    def start_stopped(self, role, recovery=False):
        operation = ('rollback.' if recovery else 'switch.') + role
        if role == 'api' and self.finance_corporate_actions_cutover and self.cutover_startup_paused:
            path = self.folder / ('corporate-cutover-rollback-startup.json' if recovery else 'corporate-cutover-startup.json')
        else:
            path = self.folder / ('rollback.json' if recovery else 'release.json')
        self.operation = operation + '.previous-identity'
        previous_id = self.current(role)['Id']
        try:
            self.operation = operation + '.compose-up'
            self.compose(path, 'up', '-d', '--no-deps', '--no-build', '--pull', 'never', '--force-recreate', role, mutation=True)
        except Uncertain:
            raise
        except Blocked:
            self.operation = operation + '.identify-after-compose-failure'
            self.identify_replacement(role, previous_id, recovery)
            self.operation = operation + '.compose-up'
            raise
        self.operation = operation + '.identify'
        self.identify_replacement(role, previous_id, recovery)
        self.operation = operation + '.health'
        self.wait_healthy(role, self.originals[role]['Image'] if recovery else self.images[role])

    def identify_replacement(self, role, previous_id, recovery):
        c = self.current(role)
        image = self.originals[role]['Image'] if recovery else self.images[role]
        need(c['Id'] != previous_id and self.runtime_matches(role, c, image), 'ReplacementConfigChanged')
        self.replacement_ids[role] = c['Id']

    def execute(self):
        if self.finance_corporate_actions_cutover:
            self.cutover_scope()
        self.scientific_maintenance_scope()
        self.pending_runs()
        self.folder = self.state / ('run-' + uuid.uuid4().hex)
        self.folder.mkdir(mode=0o700)
        sync_dir(self.state)
        record(self.folder, 'PREPARING')
        try:
            # Private hashes/identities suffice to compare an unchanged runtime
            # later; never persist raw inspect/environment as diagnostic output.
            save(self.folder / 'runtime-baseline.json', {
                'originals': {r: {'id': c['Id'], 'image': c['Image'],
                                 'fingerprint': fingerprint(c),
                                 'startedAt': c['State']['StartedAt']}
                              for r, c in self.originals.items()},
                'others': self.other_snapshot})
            if self.reconciliation:
                save(self.folder / 'forward-reference.json', {'file': self.reconciliation.name,
                     'sha256': backup.digest(self.reconciliation), 'historicalStatus': 'NOT_VERIFIABLE'})
            save(self.folder / 'baseline.json', self.config)
            if self.finance_corporate_actions_cutover:
                save(self.folder / 'corporate-cutover-boot-baseline.json', self.cutover_boot_baseline)
            save(self.folder / 'provenance.json', self.provenance)
            record(self.folder, 'BUILDING')
            self.operation = 'build'
            self.build_images()
            self.operation = 'freeze-compose'
            save(self.folder / 'release.json', self.release)
            save(self.folder / 'rollback.json', self.rollback)
            if self.finance_corporate_actions_cutover:
                save(self.folder / 'corporate-cutover-startup.json', self.cutover_startup_release)
                save(self.folder / 'corporate-cutover-rollback-startup.json', self.cutover_startup_rollback)
            # Preserve canonical Compose escaping; verify the frozen execution model.
            frozen = [('release', self.release), ('rollback', self.rollback)]
            if self.finance_corporate_actions_cutover:
                frozen.extend((('corporate-cutover-startup', self.cutover_startup_release),
                               ('corporate-cutover-rollback-startup', self.cutover_startup_rollback)))
            for name, expected in frozen:
                rendered = json.loads(self.compose(self.folder / (name + '.json'), 'config', '--format', 'json'))
                need(snapshot_matches(rendered, copy.deepcopy(expected)), 'SnapshotChanged')
            self.operation = 'backup'
            folder = self.backup_data()
            digest = backup.verify_set(folder)
            self.operation = 'restartability'
            self.prove_restartability(folder)
            need(backup.verify_set(folder) == digest, 'BackupChangedDuringProbe')
            save(self.folder / 'receipt.json', {'revision': self.revision, 'images': self.images,
                 **({'eodhdEnabledOptIn': self.enable_eodhd} if self.finance_latency_release else
                    {'deterministicSchedulerEnabled': self.enable_deterministic_scheduler} if self.finance_operational_release else {}),
                 'previous': {r: c['Image'] for r, c in self.originals.items()},
                 'backupId': folder.name, 'backupPath': str(folder.relative_to(self.folder)), 'backupManifestSha256': digest})
            self.operation = 'pre-switch.provenance'
            need(git_guard(self.revision, self.originals, self.media_release,
                           self.media_followup, self.finance_ingress_release, self.finance_pr129_release,
                           **self.composition_mode())
                 == self.provenance, 'BuildProvenanceChanged')
            self.operation = 'pre-switch.runtime'
            self.unchanged()
            if self.reconciliation:
                validate_reconciliation(self.state, self.reconciliation,
                    runtime_baseline(self.originals, self.other_snapshot), self.provenance)
            self.operation = 'pre-switch.data'
            self.data_identity()
            for role in self.release_roles:
                # Persist intent before every mutation; abrupt death blocks automatic retries.
                record(self.folder, 'SWITCHING_' + role.upper())
                self.changed.append(role)
                self.switch(role)
            self.operation = 'post-switch.data'
            self.data_identity()
            self.operation = 'post-switch.others'
            need(self.others() == self.other_snapshot, 'OtherServiceChanged')
            self.operation = 'record-pass'
            record(self.folder, 'ROLLED_BACK' if self.cutover_rolled_back else 'PASS')
        except BaseException as error:
            failure = failure_detail(error, self.operation)
            if self.scientific_maintenance_entered:
                self.scientific_manual_review(failure)
            elif self.helper_incomplete:
                record(self.folder, 'MANUAL_REVIEW_REQUIRED', failure=failure)
            elif not self.changed:
                record(self.folder, 'MANUAL_REVIEW_REQUIRED' if isinstance(error, (Uncertain, KeyboardInterrupt, SystemExit)) else 'PRE_SWITCH_FAILED', failure=failure)
            elif isinstance(error, (Uncertain, KeyboardInterrupt, SystemExit)):
                record(self.folder, 'MANUAL_REVIEW_REQUIRED', failure=failure)
            else:
                try:
                    # No DB restore: preserve writes made after the backup.
                    self.operation = 'rollback.precheck.data'
                    self.data_identity()
                    self.operation = 'rollback.precheck.others'
                    need(self.others() == self.other_snapshot, 'OtherServiceChanged')
                    record(self.folder, 'ROLLING_BACK', failure=failure)
                    for role in self.changed:  # API before Web, also on recovery.
                        self.switch(role, recovery=True)
                    for role in ROLES:
                        self.operation = 'rollback.' + role + '.health'
                        self.wait_healthy(role, self.originals[role]['Image'])
                    self.operation = 'rollback.postcheck.data'
                    self.data_identity()
                    self.operation = 'rollback.postcheck.others'
                    need(self.others() == self.other_snapshot, 'OtherServiceChanged')
                    self.operation = 'record-rolled-back'
                    record(self.folder, 'ROLLED_BACK', failure=failure)
                except BaseException as rollback_error:
                    record(self.folder, 'MANUAL_REVIEW_REQUIRED', failure=failure,
                           rollbackFailure=failure_detail(rollback_error, self.operation))
                    raise Blocked('RollbackFailedManualReview') from None
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--compose', type=Path, help='Optional ordinary Compose file; default discovers active files from runtime labels')
    parser.add_argument('--media-release', action='store_true',
                        help='One-off PR64 Media release preserving exact running Finance source')
    parser.add_argument('--media-followup', action='store_true',
                        help='Reviewed PR68 follow-up from exact Media composite baseline only')
    parser.add_argument('--finance-ingress-release', action='store_true',
                        help='One-off #101 accepted source/runtime Finance security release')
    parser.add_argument('--finance-pr129-release', action='store_true',
                        help='One-off BB-045 API-only overlay on the receipt-proven deployed source')
    parser.add_argument('--finance-overview-release', action='store_true', help='Bounded PR134–136 API+Web composition')
    parser.add_argument('--finance-operational-release', action='store_true', help='PR139 API-only follow-up from the completed 6c2bce8 overview')
    parser.add_argument('--finance-latency-release', action='store_true', help='Bounded API corrections or pinned WIKI preview from their completed receipt chains')
    parser.add_argument('--finance-scientific-maintenance', action='store_true',
                        help='Required #179 stop checkpoint; separately approved host maintenance and root receipt')
    parser.add_argument('--resume-scientific-maintenance-run', help='Explicit reviewed recovery of one stopped #181 run; root receipt must already exist')
    parser.add_argument('--enable-eodhd', action='store_true', help='With latency release only: opt in using existing Free account/token/entitlement')
    parser.add_argument('--enable-deterministic-scheduler', action='store_true', help='With PR139 only: enable existing deterministic scheduler; recurring mode off, maintenance pause off')
    parser.add_argument('--source-plan', action='store_true', help='Print exact source composition; Git only, no runtime reads')
    parser.add_argument('--finance-corporate-actions-plan', action='store_true',
                        help='Git-only disabled pilot preparation on PR146; requires --source-plan, no execute path')
    parser.add_argument('--finance-corporate-actions-cutover', type=Path,
                        help='PR145 only: root-owned separately approved bounded cutover authority; requires execute and latency release')
    parser.add_argument('--finance-qualified-recovery', type=Path,
                        help='Bind the isolated PR145 recovery proof to the Git-only corporate-actions source plan')
    parser.add_argument('--reconciliation', type=Path, help='Explicit forward-only record in the existing STANDARD state directory')
    parser.add_argument('--reconcile-run', help='Record a separately verified current baseline for this manual-review run')
    parser.add_argument('--accept-historical-gap', action='store_true', help='Explicitly retain UNKNOWN historical baseline/exceptions, forward only')
    parser.add_argument('--execute', action='store_true', help='Separately authorized deployment; default is read-only preflight')
    args = parser.parse_args()
    need(not args.finance_corporate_actions_cutover or (args.execute and args.finance_latency_release
         and not args.source_plan and not args.finance_corporate_actions_plan
         and not args.finance_qualified_recovery and not args.finance_scientific_maintenance
         and not args.resume_scientific_maintenance_run and not args.enable_eodhd
         and args.compose is None and not args.reconciliation and not args.reconcile_run
         and not args.accept_historical_gap), 'CorporateCutoverScopeInvalid')
    need(not args.resume_scientific_maintenance_run or (args.execute and args.finance_scientific_maintenance
         and args.finance_latency_release and args.compose is None and not args.source_plan
         and not args.reconcile_run and not args.reconciliation and not args.accept_historical_gap),
         'ScientificRecoveryScopeInvalid')
    if args.finance_corporate_actions_plan:
        need(args.source_plan and not (args.execute or args.compose or args.reconciliation
             or args.reconcile_run or args.accept_historical_gap or args.enable_eodhd
             or args.enable_deterministic_scheduler or args.media_release or args.media_followup
             or args.finance_ingress_release or args.finance_pr129_release or args.finance_overview_release
             or args.finance_operational_release or args.finance_latency_release
              or args.finance_scientific_maintenance or args.resume_scientific_maintenance_run), 'CorporateActionGitOnly')
        plan = (qualified_corporate_action_plan(args.revision, args.finance_qualified_recovery)
                if args.finance_qualified_recovery else corporate_action_source_plan(args.revision))
        print(json.dumps(plan, indent=2, sort_keys=True))
        return
    need(args.finance_qualified_recovery is None, 'CorporateActionGitOnly')
    need(not args.enable_eodhd or args.finance_latency_release, 'ReleaseModesConflict')
    need(not args.finance_scientific_maintenance or (args.execute and args.finance_latency_release
         and not args.source_plan and not args.enable_eodhd), 'ScientificMaintenanceScopeInvalid')
    need(not args.enable_deterministic_scheduler or args.finance_operational_release, 'ReleaseModesConflict')
    os.umask(0o077)
    if args.source_plan:
        need((sum((args.finance_overview_release, args.finance_operational_release, args.finance_latency_release)) == 1) and not (args.execute or args.reconcile_run or args.reconciliation
             or args.accept_historical_gap or args.media_release or args.media_followup
             or args.finance_pr129_release or args.finance_ingress_release), 'ReleaseModesConflict')
        plan = (latency_source_contract if args.finance_latency_release else operational_source_contract if args.finance_operational_release else overview_source_contract)(args.revision)
        if args.finance_latency_release:
            require_preserved_eodhd_setting(plan, args.enable_eodhd)
            if not plan.get('runtimeSettings'):
                plan['runtimeSettings'] = {'Finance__Eodhd__Enabled': 'true'} if args.enable_eodhd else {}
        if args.finance_operational_release:
            plan['runtimeSettings'] = DETERMINISTIC_SCHEDULER if args.enable_deterministic_scheduler else {}
        print(json.dumps(plan, indent=2, sort_keys=True))
        return
    need(bool(args.reconcile_run) == args.accept_historical_gap, 'ReconciliationDecisionRequired')
    need(not args.reconcile_run or (args.finance_overview_release and not args.execute and not args.reconciliation),
         'ReleaseModesConflict')
    # Compose interpolation must not inherit alternative files, projects or orphan removal.
    for name in list(os.environ):
        if name.startswith(('COMPOSE_', 'DOCKER_')):
            del os.environ[name]
    state = Path.home() / '.local/state/bigbrain-standard'
    need(not (args.media_followup and args.media_release), 'MediaReleaseModeConflict')
    need(not (args.finance_ingress_release and (args.media_followup or args.media_release)),
         'ReleaseModesConflict')
    deployment = Deployment(args.revision, {}, args.compose, state,
                            media_release=args.media_release, media_followup=args.media_followup,
                            finance_ingress_release=args.finance_ingress_release,
                            finance_pr129_release=args.finance_pr129_release,
                            finance_overview_release=args.finance_overview_release, reconciliation=args.reconciliation,
                            finance_operational_release=args.finance_operational_release,
                            enable_deterministic_scheduler=args.enable_deterministic_scheduler,
                            finance_latency_release=args.finance_latency_release, enable_eodhd=args.enable_eodhd,
                            finance_scientific_maintenance=args.finance_scientific_maintenance,
                            finance_corporate_actions_cutover=args.finance_corporate_actions_cutover)
    if not args.execute and not args.reconcile_run:
        deployment.preflight()
        if args.finance_overview_release or args.finance_operational_release or args.finance_latency_release:
            deployment.pending_runs()
        print('PREFLIGHT BLOCKED: data inventory/schema/backup DEFERRED to separately authorized --execute; no mutations performed')
        raise SystemExit(2)
    for folder in (state, Path.home() / '.local/state/bigbrain-web-deploy'):
        backup.no_symlinks(folder)
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        need(folder.stat().st_uid == os.geteuid() and folder.stat().st_mode & 0o777 == 0o700, 'UnsafeState')
    # Same lock as the existing Web-only script; no concurrent STANDARD replacement.
    lock = Path.home() / '.local/state/bigbrain-web-deploy/lock'
    fd = os.open(lock, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not (args.finance_overview_release or args.finance_operational_release or args.finance_latency_release):
            no_pending_run(state)
        if args.resume_scientific_maintenance_run:
            deployment.resume_scientific_run(args.resume_scientific_maintenance_run)
            print('PASS: accepted #181 API recovered; prior failure retained; no old API restart')
            return
        deployment.preflight()
        if args.reconcile_run:
            path = deployment.reconcile_forward(args.reconcile_run)
            print('FORWARD BASELINE RECORDED: ' + path.name + '; historical run remains NOT_VERIFIABLE / MANUAL_REVIEW_REQUIRED')
            return
        deployment.execute()
    print(('ROLLED_BACK: PR145 binary; same active schema100 file retained' if deployment.cutover_rolled_back else 'PASS: PR145 API uses qualified schema100 file; original retained') if args.finance_corporate_actions_cutover else 'PASS: corrected Finance API replaced; Web and scheduler unchanged' if args.finance_latency_release else ('PASS: PR139 API replaced; Web unchanged; ' + ('deterministic scheduler enabled' if args.enable_deterministic_scheduler else 'scheduler configuration unchanged')) if args.finance_operational_release else
          'PASS: PR129 API replaced; Web unchanged' if args.finance_pr129_release else 'PASS: API+Web replaced; ' +
          ('Media iPhone/PWA acceptance PENDING' if deployment.media_release
           else 'Finance overview iPhone/PWA acceptance PENDING' if args.finance_overview_release
           else 'iPhone/PWA and school source verification PENDING'))


if __name__ == '__main__':
    try:
        for sig in (signal.SIGHUP, signal.SIGTERM):
            signal.signal(sig, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
        main()
    except SystemExit:
        raise
    except BaseException:
        print('STANDARD BLOCKED: inspect private journal; no automatic retry or database restore', file=sys.stderr)
        sys.exit(1)
