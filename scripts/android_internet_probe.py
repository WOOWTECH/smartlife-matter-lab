"""Bounded, best-effort shell-Node HTTPS evidence; no App/network-policy claim.

run(stage) reuses an existing owned cache and never calls get_runtime/prepare.
Only the small diagnostic script is pushed. No runtime/dependency installation,
Matter controller, HA request, App input, settings change, redirect or retry.
"""
from pathlib import Path
import ipaddress
import json
import os
import re
import shlex
import subprocess
import time

import android_controller_runtime as runtime_cache
from android_node_runtime import GUEST_ROOT

STAGES = frozenset(('wifi_preflight_failure', 'wifi_before_app_failure', 'vendor_network_error'))
OUT = Path('artifacts')
SCRIPT = Path(__file__).with_name('guest_internet_probe.mjs')
TARGETS = {'gstatic_204': 'https://connectivitycheck.gstatic.com/generate_204',
           'tuya_us_root': 'https://openapi.tuyaus.com/'}
ERROR_CODES = frozenset(('EAI_AGAIN', 'EAI_FAIL', 'ENOTFOUND', 'ENETUNREACH',
    'EHOSTUNREACH', 'ECONNREFUSED', 'ECONNRESET', 'ECONNABORTED', 'ETIMEDOUT',
    'EACCES', 'EPERM', 'EADDRNOTAVAIL', 'EPIPE', 'ERR_TLS_CERT_ALTNAME_INVALID',
    'CERT_HAS_EXPIRED', 'CERT_NOT_YET_VALID', 'DEPTH_ZERO_SELF_SIGNED_CERT',
    'SELF_SIGNED_CERT_IN_CHAIN', 'UNABLE_TO_VERIFY_LEAF_SIGNATURE',
    'UNABLE_TO_GET_ISSUER_CERT_LOCALLY', 'ERR_SSL_WRONG_VERSION_NUMBER',
    'ERR_SSL_SSLV3_ALERT_HANDSHAKE_FAILURE', 'ERR_SSL_TLSV1_ALERT_PROTOCOL_VERSION',
    'ERR_HTTP2_ERROR', 'HPE_HEADER_OVERFLOW', 'DNS_NO_VALID_ADDRESS',
    'DNS_HOST_MISMATCH', 'PROBE_TIMEOUT', 'OTHER_ERROR'))


class _Failure(Exception):
    pass


def adb(*args, serial=None, timeout=5):
    if serial is not None and not re.fullmatch(r'emulator-[0-9]+', serial):
        raise _Failure('EXACT_EMULATOR_SERIAL_REQUIRED')
    if serial is None and args != ('get-serialno',):
        raise _Failure('EXACT_EMULATOR_SERIAL_REQUIRED')
    return subprocess.run(['adb', *(['-s', serial] if serial else []), *args],
                          capture_output=True, text=True, timeout=min(timeout, 30))


def _load_runtime(owner):
    cache = runtime_cache.CACHE
    if not cache.is_file():
        raise _Failure('OWNED_RUNTIME_CACHE_MISSING')
    if cache.stat().st_size > 16384:
        raise _Failure('RUNTIME_CACHE_INVALID')
    saved = json.loads(cache.read_text())
    if saved.get('owner_run') != owner:
        raise _Failure('RUNTIME_OWNER_MISMATCH')
    runtime = saved.get('runtime', {})
    if (runtime.get('ok') is not True or runtime.get('completed') is not True
            or runtime.get('privateguestroot') != GUEST_ROOT):
        raise _Failure('OWNED_RUNTIME_UNAVAILABLE')
    prefix = runtime.get('adb_argv_prefix')
    if not isinstance(prefix, list) or not all(isinstance(x, str) for x in prefix):
        raise _Failure('RUNTIME_PREFIX_INVALID')
    if prefix[:2] == ['adb', 'shell']:
        split, serial = 2, None
    elif len(prefix) >= 4 and prefix[:2] == ['adb', '-s'] and prefix[3] == 'shell':
        split, serial = 4, prefix[2]
        if not re.fullmatch(r'emulator-[0-9]+', serial):
            raise _Failure('RUNTIME_PREFIX_INVALID')
    else:
        raise _Failure('RUNTIME_PREFIX_INVALID')
    launch = prefix[split:]
    lib = GUEST_ROOT + '/lib'
    if (runtime.get('adb_shell_prefix_length') != split or len(launch) != 10
            or launch[:5] != ['/system/bin/env', '-i', 'PATH=/system/bin', 'LANG=C',
                              'TMPDIR=' + GUEST_ROOT + '/tmp']
            or not re.fullmatch(re.escape(lib) + r'/ld[A-Za-z0-9_.-]{1,95}', launch[5])
            or launch[6:] != ['--inhibit-cache', '--library-path', lib, GUEST_ROOT + '/node']):
        raise _Failure('RUNTIME_PREFIX_INVALID')
    version = runtime.get('guest_node_version', '')
    match = re.fullmatch(r'v([0-9]{1,3})\.[0-9]+\.[0-9]+', version)
    if not match or int(match[1]) < 20:
        raise _Failure('NODE_VERSION_UNSUPPORTED')
    return launch, serial, version


def _safe_guest(value):
    if (value.get('schema_version') != 1 or value.get('completed') is not True
            or value.get('identity') != 'shellNode_notvendor'
            or value.get('matter_controller_started') is not False
            or not isinstance(value.get('guest_deadline_reached'), bool)):
        raise _Failure('GUEST_REPORT_INVALID')

    def elapsed(number):
        if type(number) is not int or not 0 <= number <= 30000:
            raise _Failure('GUEST_REPORT_INVALID')
        return number

    def code(raw):
        return raw if isinstance(raw, str) and raw in ERROR_CODES else 'OTHER_ERROR'

    raw_items = value.get('requests')
    if not isinstance(raw_items, list) or len(raw_items) > 2:
        raise _Failure('GUEST_REPORT_INVALID')
    seen, items = set(), []
    for item in raw_items:
        target = item.get('target')
        if target not in TARGETS or target in seen or item.get('url') != TARGETS[target]:
            raise _Failure('GUEST_REPORT_INVALID')
        seen.add(target)
        if item.get('status') not in ('http_response', 'error', 'timeout') or item.get('phase') not in ('dns', 'https'):
            raise _Failure('GUEST_REPORT_INVALID')
        dns = item.get('dns', {})
        if dns.get('status') not in ('resolved', 'error', 'timeout') or not isinstance(dns.get('addresses'), list) or len(dns['addresses']) > 8:
            raise _Failure('GUEST_REPORT_INVALID')
        addresses = []
        for address in dns['addresses']:
            ip = ipaddress.ip_address(address['address'])
            if address.get('family') != ip.version:
                raise _Failure('GUEST_REPORT_INVALID')
            addresses.append({'address': str(ip), 'family': ip.version})
        entry = {key: item[key] for key in ('target', 'url', 'status', 'phase')}
        entry['elapsed_ms'] = elapsed(item.get('elapsed_ms'))
        entry['dns'] = {'status': dns['status'], 'addresses': addresses,
                        'elapsed_ms': elapsed(dns.get('elapsed_ms'))}
        if dns.get('truncated') is True:
            entry['dns']['truncated'] = True
        if 'error_code' in dns:
            entry['dns']['error_code'] = code(dns['error_code'])
        if item['status'] == 'http_response':
            if type(item.get('http_status')) is not int or not 100 <= item['http_status'] <= 599:
                raise _Failure('GUEST_REPORT_INVALID')
            entry['http_status'] = item['http_status']
        else:
            entry['error_code'] = code(item.get('error_code'))
        items.append(entry)
    if not value['guest_deadline_reached'] and seen != set(TARGETS):
        raise _Failure('GUEST_REPORT_INCOMPLETE')
    return {'completed': True, 'guest_deadline_reached': value['guest_deadline_reached'],
            'elapsed_ms': elapsed(value.get('elapsed_ms')), 'requests': items}


def run(stage):
    """Return and atomically save safe JSON. Valid-stage failures never raise to App flow."""
    if not isinstance(stage, str) or stage not in STAGES:
        raise ValueError('InternetProbeStageNotAllowlisted')
    started = time.monotonic()
    deadline = started + 30
    report = {'schema_version': 1, 'completed': False, 'stage': stage, 'status': 'not_run',
              'identity': 'shellNode_notvendor', 'matter_controller_started': False,
              'dns_resolver': 'guest_shell_glibc_lookup_not_android_netd',
              'dns_failure_proves_android_dns_failure': False,
              'vendor_app_connectivity_proven': False, 'network_policy_changed': False,
              'runtime_prepared': False, 'guest_watchdog_seconds': 22, 'requests': []}

    def call(*args, serial=None, timeout=5):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise _Failure('HOST_DEADLINE_REACHED')
        return adb(*args, serial=serial, timeout=min(timeout, remaining))

    try:
        owner = os.environ.get('GITHUB_RUN_ID', '')
        if os.environ.get('GITHUB_ACTIONS') != 'true' or not re.fullmatch(r'[0-9]{1,20}', owner):
            raise _Failure('OWNED_GITHUB_RUN_REQUIRED')
        launch, cached_serial, version = _load_runtime(owner)
        requested_serial = os.environ.get('ANDROID_SERIAL') or cached_serial
        if cached_serial and requested_serial != cached_serial:
            raise _Failure('EMULATOR_SERIAL_MISMATCH')
        selected = call('get-serialno', serial=requested_serial)
        serial = selected.stdout.strip()
        if (selected.returncode or not re.fullmatch(r'emulator-[0-9]+', serial)
                or (requested_serial and serial != requested_serial)):
            raise _Failure('EXACT_EMULATOR_SERIAL_REQUIRED')
        state = call('get-state', serial=serial)
        qemu = call('shell', 'getprop', 'ro.kernel.qemu', serial=serial)
        if state.returncode or state.stdout.strip() != 'device' or qemu.returncode or qemu.stdout.strip() != '1':
            raise _Failure('OWNED_LAB_EMULATOR_REQUIRED')
        report.update(owner_run=owner, emulator_serial=serial, node_version=version)
        guest_script = GUEST_ROOT + '/guest_internet_probe.mjs'
        pushed = call('push', str(SCRIPT), guest_script, serial=serial)
        if pushed.returncode:
            raise _Failure('DIAGNOSTIC_SCRIPT_PUSH_FAILED')
        command = shlex.join(['/system/bin/toybox', 'timeout', '-s', 'KILL', '22',
                              *launch, guest_script])
        report['status'] = 'launching'
        result = call('shell', command, serial=serial, timeout=28)
        report['guest_exit_code'] = result.returncode
        if result.returncode not in (0, 124):
            raise _Failure('GUEST_LAUNCH_OR_WATCHDOG_FAILED')
        if len(result.stdout) > 32768:
            raise _Failure('GUEST_REPORT_INVALID')
        try:
            guest = _safe_guest(json.loads(result.stdout))
        except (ValueError, TypeError, KeyError, AttributeError):
            raise _Failure('GUEST_REPORT_INVALID') from None
        report.update(guest)
        report['guest_exit_code'] = result.returncode
        report['status'] = 'guest_deadline' if guest['guest_deadline_reached'] else 'observed'
    except _Failure as error:
        report['error_code'] = str(error)
        if report['status'] == 'launching':
            report['status'] = 'diagnostic_failed'
    except subprocess.TimeoutExpired:
        report['status'] = 'host_timeout'
        report['error_code'] = 'ADB_TIMEOUT'
    except Exception as error:
        report['error_code'] = 'HOST_DIAGNOSTIC_ERROR'
        report['error_type'] = type(error).__name__
    finally:
        report['completed'] = True
        report['host_elapsed_ms'] = round((time.monotonic() - started) * 1000)
        try:
            OUT.mkdir(parents=True, exist_ok=True)
            output = OUT / ('internet-probe-' + stage + '.json')
            temp = output.with_suffix('.json.tmp')
            temp.write_text(json.dumps(report, indent=2))
            temp.replace(output)
        except OSError:
            report['artifact_write_failed'] = True
    return report
