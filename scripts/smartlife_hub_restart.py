"""Restart only this GitHub run's existing Hub; never create or reset a node.

This proves container/storage and commissioned-node continuity, not successful
App reconnection. The caller must separately perform the SL-04 App controls.
"""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time

from matter_stack import HUB_IMAGE, ROOT, RUN, snapshot

RESTART_TIMEOUT = 90
READY_TIMEOUT = 90
INSPECT_FORMAT = (
    '{"id":{{json .Id}},"name":{{json .Name}},'
    '"image_id":{{json .Image}},"image_ref":{{json .Config.Image}},'
    '"run":{{json (index .Config.Labels "woow.smartlife.run")}},'
    '"mounts":{{json .Mounts}},"running":{{json .State.Running}},'
    '"started_at":{{json .State.StartedAt}}}'
)


def _require(condition, reason):
    if not condition:
        raise RuntimeError('OwnedHubRestart:' + reason)


def _read_json(name):
    value = None
    try:
        value = json.loads((ROOT / name).read_text())
    except (OSError, ValueError, UnicodeError):
        pass
    _require(isinstance(value, dict), 'PrivateMetadataUnavailable')
    return value


def _manifest(name):
    value = _read_json('processes.json')
    _require(value.get('run') == RUN, 'ManifestRunMismatch')
    names = value.get('containers')
    _require(isinstance(names, list) and names.count(name) == 1,
             'ManifestHubMismatch')
    _require(value.get('status') != 'stopped', 'ManifestAlreadyStopped')


def _bridge_id():
    value = _read_json('pairing.json').get('bridge_id')
    _require(isinstance(value, str) and 0 < len(value) <= 512,
             'BridgeIdentityUnavailable')
    return value


def _docker(arguments, timeout):
    result = None
    failure = 'DockerInvocationFailed'
    try:
        result = subprocess.run(['docker', *arguments], capture_output=True,
                                text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        failure = 'DockerCommandTimeout'
    except OSError:
        pass
    # Raise outside the handler: do not attach raw command output as context.
    _require(result is not None, failure)
    _require(result.returncode == 0, 'DockerCommandFailed')
    return result.stdout


def _inspect(target, timeout=10):
    raw = _docker(['inspect', '--type', 'container', '--format', INSPECT_FORMAT,
                   target], timeout)
    value = None
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        pass
    _require(isinstance(value, dict), 'InvalidInspection')
    return value


def _identity(value, name):
    _require(value.get('run') == RUN, 'ContainerOwnerMismatch')
    _require(value.get('name') == '/' + name, 'ContainerNameMismatch')
    _require(re.fullmatch(r'[a-f0-9]{64}', value.get('id', '')) is not None,
             'InvalidContainerIdentity')
    _require(value.get('image_ref') == HUB_IMAGE, 'UnexpectedHubImage')
    _require(re.fullmatch(r'sha256:[a-f0-9]{64}', value.get('image_id', '')) is not None,
             'InvalidImageIdentity')
    mounts = value.get('mounts')
    _require(isinstance(mounts, list) and all(isinstance(m, dict) for m in mounts),
             'InvalidMounts')
    lab = [m for m in mounts if m.get('Destination') == '/lab']
    _require(len(lab) == 1 and lab[0].get('Type') == 'bind'
             and lab[0].get('Source') == str(ROOT)
             and lab[0].get('RW') is True, 'LabMountMismatch')
    _require(not any(str(m.get('Destination', '')).startswith('/lab/') for m in mounts),
             'NestedLabMount')
    started = value.get('started_at')
    _require(isinstance(started, str) and re.fullmatch(
        r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z', started)
        is not None and not started.startswith('0001-'), 'InvalidStartTime')


def _mount_signature(value):
    # Compare every mount, ignoring only list ordering. Nothing is published.
    return sorted(json.dumps(m, sort_keys=True, separators=(',', ':'))
                  for m in value['mounts'])


def _snapshot():
    value = None
    try:
        value = snapshot()
    except Exception:
        pass
    _require(isinstance(value, dict), 'SnapshotUnavailable')
    return value


def _ready(value):
    return (type(value.get('fabric_count')) is int and value['fabric_count'] == 1
            and value.get('commissioned') is True
            and value.get('bridge_status') == 'running')


def _safe_snapshot(value, container):
    # Do not forward unknown fields, labels, fabric keys, or friendly names.
    result = {'fabric_count': 1, 'commissioned': True, 'bridge_status': 'running',
              'container_running': True, 'started_at': container['started_at']}
    at = value.get('at')
    if type(at) in (int, float) and math.isfinite(at):
        result['at'] = at
    if value.get('ha_state') in ('on', 'off', 'unavailable', 'unknown'):
        result['ha_state'] = value['ha_state']
    brightness = value.get('brightness')
    if brightness is None or (type(brightness) is int and 0 <= brightness <= 255):
        result['brightness'] = brightness
    return result


def restart_owned_hub():
    """Return safe before/after evidence, or raise a sanitized RuntimeError.

    The restart command has a 90-second timeout. Readiness has a separate
    90-second acceptance deadline; an in-flight existing snapshot() can take
    up to its two 10-second HTTP timeouts, but cannot pass after that deadline.
    """
    _require(os.environ.get('GITHUB_ACTIONS') == 'true', 'NotGitHubActions')
    _require(isinstance(RUN, str) and re.fullmatch(r'[0-9]+', RUN) is not None,
             'InvalidRun')
    _require(os.environ.get('GITHUB_RUN_ID') == RUN, 'EnvironmentRunMismatch')
    # Do not let an otherwise valid runner target a remote/physical Docker host.
    _require(not os.environ.get('DOCKER_HOST')
             and os.environ.get('DOCKER_CONTEXT', '') in ('', 'default'),
             'RemoteDockerOverride')
    _require(isinstance(ROOT, Path) and ROOT.is_absolute(), 'InvalidRuntimeRoot')
    name = 'woow-smartlife-hub-' + RUN
    _manifest(name)
    before_container = _inspect(name)
    _identity(before_container, name)
    _require(before_container.get('running') is True, 'HubNotRunning')
    bridge_id = _bridge_id()
    before = _snapshot()
    _require(_ready(before), 'BeforeNotCommissioned')
    _require(_bridge_id() == bridge_id, 'BridgeIdentityChanged')
    _manifest(name)

    began = time.monotonic()
    # Use the inspected ID so a replacement with the same name is never restarted.
    _docker(['restart', '--time', '20', before_container['id']], RESTART_TIMEOUT)
    deadline = time.monotonic() + READY_TIMEOUT
    while time.monotonic() < deadline:
        _manifest(name)
        _require(_bridge_id() == bridge_id, 'BridgeIdentityChanged')
        remaining = deadline - time.monotonic()
        _require(remaining > 0, 'ReadinessTimeout')
        after_container = _inspect(before_container['id'], min(10, remaining))
        _identity(after_container, name)
        _require(after_container['id'] == before_container['id'], 'ContainerIdentityChanged')
        _require(after_container['image_id'] == before_container['image_id'], 'ImageIdentityChanged')
        _require(_mount_signature(after_container) == _mount_signature(before_container),
                 'MountsChanged')
        after = None
        if (after_container.get('running') is True
                and after_container['started_at'] != before_container['started_at']):
            try:
                after = _snapshot()
            except RuntimeError:
                pass  # HTTP availability may lag container startup.
        _require(_bridge_id() == bridge_id, 'BridgeIdentityChanged')
        if after is not None and _ready(after) and time.monotonic() < deadline:
            return {
                'status': 'restarted_preserving_identity', 'run': RUN,
                'container': name,
                'checks': {
                    'manifest_run_matches': True, 'container_owner_matches': True,
                    'expected_image_matches': True, 'container_id_unchanged': True,
                    'image_id_unchanged': True, 'lab_bind_matches_root': True,
                    'mounts_unchanged': True, 'bridge_id_unchanged': True,
                    'started_at_changed': True, 'fabric_count_one_before_after': True,
                    'commissioned_before_after': True,
                },
                'before': _safe_snapshot(before, before_container),
                'after': _safe_snapshot(after, after_container),
                'elapsed_seconds': round(time.monotonic() - began, 3),
                'app_reconnection': 'not_verified_by_this_helper',
            }
        time.sleep(min(1, max(0, deadline - time.monotonic())))
    raise RuntimeError('OwnedHubRestart:ReadinessTimeout')
