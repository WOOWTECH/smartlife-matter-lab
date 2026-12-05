"""Opt-in Node --version smoke in an existing x86_64 Android guest.

prepare() copies the runner's trusted Linux Node and only ldd-resolved ELF files.
It installs nothing, changes no Android policy, and never reads Matter inputs.
An ok result proves only --version, not sockets, mDNS, native addons or Matter.

The returned adb_argv_prefix is raw argv and ends with the guest Node executable.
Quote the whole remote invocation once (adb shell joins arguments), or use
node_argv(). With the default transport its first two entries are adb, shell.
The caller owns cleanup of privateguestroot, including after a partial failure.
This directory is shell-private (0700), not an Android application sandbox.
"""
from pathlib import Path
import json
import os
import platform
import re
import shlex
import shutil
import struct
import subprocess


GUEST_ROOT = '/data/local/tmp/woow-matter-controller'
MAX_TOTAL_BYTES = 384 * 1024 * 1024
MAX_FILES = 64
VERSION = re.compile(r'v(\d+)\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?')
LIB_NAME = re.compile(r'[A-Za-z0-9_+.-]+')
LDD_RESOLVED = re.compile(
    r'([A-Za-z0-9_+.-]+)\s+=>\s+(/\S+)\s+\(0x[0-9a-fA-F]+\)')
LDD_DIRECT = re.compile(r'(/\S+)\s+\(0x[0-9a-fA-F]+\)')


class _Failure(Exception):
    def __init__(self, status, exit_code=None):
        self.status = status
        self.exit_code = exit_code
        super().__init__(status)


def _run(argv, timeout=30):
    # Ignore Node/loader injection variables for these trusted, fixed commands.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('NODE_', 'LD_'))}
    env.update(LC_ALL='C', LANG='C')
    return subprocess.run(argv, shell=False, capture_output=True, text=True,
                          errors='replace', timeout=timeout, env=env)


def _shell(adb_prefix, *args, timeout=30):
    return _run([*adb_prefix, 'shell', '-T', shlex.join(args)], timeout)


def _require_success(result, status):
    if result.returncode:
        raise _Failure(status, result.returncode)


def _elf(path, interpreter=False):
    """Read just ELF64 headers, and PT_INTERP for Node; never invoke a shell."""
    if not path.is_file() or not 0 < path.stat().st_size <= MAX_TOTAL_BYTES:
        raise _Failure('host_elf_file_invalid_or_too_large')
    with path.open('rb') as stream:
        header = stream.read(64)
        if (len(header) != 64 or header[:6] != b'\x7fELF\x02\x01'
                or struct.unpack_from('<H', header, 18)[0] != 62
                or struct.unpack_from('<H', header, 16)[0] not in (2, 3)):
            raise _Failure('host_elf_not_linux_x64')
        if not interpreter:
            return None
        phoff = struct.unpack_from('<Q', header, 32)[0]
        phsize, phnum = struct.unpack_from('<HH', header, 54)
        if (phsize != 56 or not 0 < phnum <= 128
                or phoff + phsize * phnum > path.stat().st_size):
            raise _Failure('host_elf_headers_invalid')
        for index in range(phnum):
            stream.seek(phoff + index * phsize)
            ph = stream.read(phsize)
            if struct.unpack_from('<I', ph)[0] == 3:  # PT_INTERP
                offset = struct.unpack_from('<Q', ph, 8)[0]
                size = struct.unpack_from('<Q', ph, 32)[0]
                if not 1 < size <= 512 or offset + size > path.stat().st_size:
                    raise _Failure('host_elf_interpreter_invalid')
                stream.seek(offset)
                raw = stream.read(size)
                if not raw.endswith(b'\0') or b'\0' in raw[:-1]:
                    raise _Failure('host_elf_interpreter_invalid')
                name = raw[:-1].decode('ascii')
                if (not name.startswith('/')
                        or Path(name).name != 'ld-linux-x86-64.so.2'):
                    raise _Failure('host_node_not_glibc_dynamic')
                return name
    raise _Failure('host_node_not_dynamic')


def _dependencies(node, interpreter):
    ldd = shutil.which('ldd')
    if not ldd:
        raise _Failure('host_ldd_missing')
    result = _run([ldd, str(node)])
    _require_success(result, 'host_ldd_failed')
    if len(result.stdout) > 65536:
        raise _Failure('host_ldd_output_invalid')
    files = {}
    loader = None
    for raw_line in result.stdout.splitlines():
        line = raw_line.strip()
        if not line or re.fullmatch(r'linux-vdso\.so\.\d+\s+\(0x[0-9a-fA-F]+\)', line):
            continue
        if '=> not found' in line:
            raise _Failure('host_dependency_missing')
        resolved, direct = LDD_RESOLVED.fullmatch(line), LDD_DIRECT.fullmatch(line)
        if resolved:
            name, filename = resolved.groups()
        elif direct:
            filename = direct.group(1)
            name = Path(filename).name
        else:
            raise _Failure('host_ldd_output_invalid')
        if not LIB_NAME.fullmatch(name) or name in ('.', '..'):
            raise _Failure('host_dependency_name_invalid')
        # Only paths literally emitted by ldd are opened; no globs/search/eval.
        path = Path(filename).resolve(strict=True)
        _elf(path)
        if name in files and files[name] != path:
            raise _Failure('host_dependency_name_collision')
        files[name] = path
        if filename == interpreter:
            loader = name
        if len(files) > MAX_FILES:
            raise _Failure('host_dependency_limit_exceeded')
    if loader is None or 'libc.so.6' not in files:
        raise _Failure('host_glibc_loader_not_resolved_by_ldd')
    return files, loader


def _guest_failure(result):
    """Classify observations, without publishing raw stdout/stderr or claiming cause."""
    output = (result.stdout + '\n' + result.stderr).lower()
    if any(term in output for term in ('avc: denied', 'permission denied',
                                      'operation not permitted', 'failed to map segment')):
        return 'guest_permission_or_policy_denied'
    if 'bad system call' in output or result.returncode in (-31, 159):
        return 'guest_syscall_rejected'
    if 'exec format error' in output or 'wrong elf class' in output:
        return 'guest_elf_or_abi_rejected'
    if 'illegal instruction' in output or result.returncode in (-4, 132):
        return 'guest_cpu_instruction_rejected'
    if ('version ' in output and 'not found' in output) or 'undefined symbol' in output:
        return 'guest_library_abi_mismatch'
    if any(term in output for term in ('cannot open shared object', 'no such file',
                                      'not found', 'cannot link executable')):
        return 'guest_loader_or_dependency_unavailable'
    if 'segmentation fault' in output or 'aborted' in output or result.returncode in (-11, -6, 139, 134):
        return 'guest_runtime_crashed'
    if result.returncode in (-9, 137) or 'killed' in output:
        return 'guest_process_killed'
    return 'guest_node_version_failed'


def prepare(adb_prefix=None, node_path=None):
    """Return a JSON-compatible result; ok gates use of adb_argv_prefix.

    adb_prefix is host argv, e.g. ['adb', '-s', serial]. node_path must be the
    runner's existing trusted Node binary, never an uploaded/untrusted ELF:
    ldd and the local --version preflight may execute that trusted binary.
    An existing guest root is deliberately not reused, overwritten or removed.
    """
    report = dict(completed=False, ok=False, status='preparing', stage='host_preflight',
                  host_node_version=None, guest_node_version=None,
                  dependency_count=0, total_bytes=0, cleanup_required=False,
                  adb_argv_prefix=None, privateguestroot=GUEST_ROOT,
                  scope='node_version_only', policy_changed=False)
    try:
        if platform.system() != 'Linux' or platform.machine().lower() not in ('x86_64', 'amd64'):
            raise _Failure('host_not_linux_x64')
        adb = ['adb'] if adb_prefix is None else list(adb_prefix)
        if (isinstance(adb_prefix, (str, bytes)) or not adb
                or any(not isinstance(arg, str) or not arg or '\0' in arg for arg in adb)):
            raise _Failure('adb_prefix_invalid')
        selected = node_path if node_path is not None else shutil.which('node')
        if not selected:
            raise _Failure('host_node_missing')
        node = Path(selected).resolve(strict=True)
        interpreter = _elf(node, interpreter=True)
        local_version = _run([str(node), '--version'])
        _require_success(local_version, 'host_node_version_failed')
        version = VERSION.fullmatch(local_version.stdout.strip())
        if not version:
            raise _Failure('host_node_version_invalid')
        report['host_node_version'] = version.group(0)
        if int(version.group(1)) < 20:
            raise _Failure('host_node_below_20')
        dependencies, loader_name = _dependencies(node, interpreter)
        report['dependency_count'] = len(dependencies)
        report['total_bytes'] = node.stat().st_size + sum(p.stat().st_size for p in dependencies.values())
        if report['total_bytes'] > MAX_TOTAL_BYTES:
            raise _Failure('host_runtime_size_limit_exceeded')

        report['stage'] = 'guest_preflight'
        abi = _shell(adb, 'getprop', 'ro.product.cpu.abilist')
        _require_success(abi, 'adb_guest_unavailable')
        if 'x86_64' not in abi.stdout.strip().split(','):
            raise _Failure('guest_not_x86_64')
        # mkdir without -p refuses existing roots, including symlinks. No rm.
        report['stage'] = 'guest_directory'
        created = _shell(adb, 'mkdir', '-m', '700', GUEST_ROOT)
        if created.returncode:
            status = ('guest_root_already_exists' if 'file exists' in created.stderr.lower()
                      else 'guest_directory_create_failed')
            raise _Failure(status, created.returncode)
        report['cleanup_required'] = True
        libdir = GUEST_ROOT + '/lib'
        _require_success(_shell(adb, 'mkdir', '-m', '700', libdir, GUEST_ROOT + '/tmp'),
                         'guest_directory_create_failed')

        report['stage'] = 'guest_copy'
        copies = [(node, GUEST_ROOT + '/node')]
        copies += [(path, libdir + '/' + name) for name, path in sorted(dependencies.items())]
        for source, destination in copies:
            _require_success(_run([*adb, 'push', str(source), destination], timeout=90),
                             'adb_push_failed')
            _require_success(_shell(adb, 'chmod', '700', destination),
                             'guest_chmod_failed')

        report['stage'] = 'guest_node_version'
        # Clear the guest loader/Node environment; no host credentials are sent.
        launch = ['/system/bin/env', '-i', 'PATH=/system/bin', 'LANG=C',
                  'TMPDIR=' + GUEST_ROOT + '/tmp',
                  libdir + '/' + loader_name, '--inhibit-cache',
                  '--library-path', libdir, GUEST_ROOT + '/node']
        prefix = [*adb, 'shell', *launch]
        remote_version = _shell(adb, *launch, '--version', timeout=30)
        if remote_version.returncode:
            raise _Failure(_guest_failure(remote_version), remote_version.returncode)
        version = VERSION.fullmatch(remote_version.stdout.strip())
        if not version:
            raise _Failure('guest_node_version_invalid')
        report['guest_node_version'] = version.group(0)
        if version.group(0) != report['host_node_version']:
            raise _Failure('guest_node_version_mismatch')
        report.update(ok=True, status='node_version_smoke_passed',
                      adb_argv_prefix=prefix, adb_shell_prefix_length=len(adb) + 1)
    except _Failure as exc:
        report['status'] = exc.status
        if exc.exit_code is not None:
            report['exit_code'] = exc.exit_code
    except subprocess.TimeoutExpired:
        report['status'] = 'command_timeout'
        report['error'] = 'TimeoutExpired'
    except Exception as exc:
        report['status'] = 'preparation_exception'
        report['error'] = type(exc).__name__
    report['completed'] = True
    return report


def node_argv(runtime, *arguments):
    """Build host argv without echoing or interpreting caller-supplied Node inputs."""
    if not runtime.get('ok') or not runtime.get('adb_argv_prefix'):
        raise ValueError('Node runtime has not passed its version smoke')
    prefix = runtime['adb_argv_prefix']
    split = runtime['adb_shell_prefix_length']
    remote = [*prefix[split:], *[str(arg) for arg in arguments]]
    return [*prefix[:split], shlex.join(remote)]


def safe_report(runtime):
    """Allowlist public smoke metadata, excluding argv and any caller-added inputs."""
    keys = ('completed', 'ok', 'status', 'stage', 'host_node_version',
            'guest_node_version', 'dependency_count', 'total_bytes',
            'cleanup_required', 'privateguestroot', 'scope', 'policy_changed',
            'exit_code', 'error')
    return {key: runtime[key] for key in keys if key in runtime}


if __name__ == '__main__':
    result = prepare()
    print(json.dumps(safe_report(result), sort_keys=True))
    raise SystemExit(0 if result['ok'] else 1)
