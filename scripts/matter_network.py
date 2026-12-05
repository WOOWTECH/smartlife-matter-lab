"""Observe genuine Matter DNS-SD and optionally reflect IPv4 mDNS on the runner.

Forward unchanged DNS bytes between the runner NIC and loopback. This does not
create Matter devices, commission nodes, or modify Smart Life. No payload logs.
"""
from pathlib import Path
import hashlib
import json
import os
import signal
import socket
import struct
import threading
import time
from zeroconf import IPVersion, ServiceBrowser, Zeroconf

OUT = Path('artifacts/matter-network-host.json')
TRIGGER = Path('runtime/matter/enable-reflector')
STOP = threading.Event()
LOCK = threading.RLock()
REPORT = {'services': {}, 'reflector': {'status': 'not_requested', 'forwarded': {}}}


def save():
    with LOCK:
        temporary = OUT.with_suffix('.tmp')
        temporary.write_text(json.dumps(REPORT, indent=2))
        temporary.replace(OUT)


class Listener:
    def add_service(self, zc, service_type, name):
        info = zc.get_service_info(service_type, name, timeout=5000)
        if info is None:
            return
        txt = {key.decode(): value.decode(errors='replace')
               for key, value in info.properties.items()
               if key in (b'CM', b'D', b'VP', b'DT') and value is not None}
        with LOCK:
            REPORT['services'][name] = {'server': info.server, 'port': info.port,
                                       'addresses': info.parsed_addresses(),
                                       'public_discovery_txt': txt}
            save()

    def update_service(self, zc, service_type, name):
        self.add_service(zc, service_type, name)

    def remove_service(self, zc, service_type, name):
        pass


def reflect():
    with LOCK:
        REPORT['reflector']['status'] = 'waiting_for_android_baseline'
        save()
    while not STOP.wait(0.2):
        if TRIGGER.exists():
            break
    if STOP.is_set():
        return
    receiver = None
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect(('8.8.8.8', 53))
            physical = route.getsockname()[0]
        interfaces = [physical, '127.0.0.1']
        receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        receiver.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        receiver.setsockopt(socket.IPPROTO_IP, 8, 1)  # Linux IP_PKTINFO
        receiver.bind(('', 5353))
        receiver.settimeout(0.5)
        for address in interfaces:
            receiver.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                                socket.inet_aton('224.0.0.251') + socket.inet_aton(address))
        receiver.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        receiver.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        seen = {}
        with LOCK:
            REPORT['reflector'].update(status='active', interfaces=interfaces,
                                       packet_bytes_modified=False)
            save()
        while not STOP.is_set():
            try:
                data, ancillary, flags, peer = receiver.recvmsg(9000, 128)
            except socket.timeout:
                continue
            if flags & socket.MSG_TRUNC:
                continue
            incoming = None
            for level, kind, value in ancillary:
                if level == socket.IPPROTO_IP and kind == 8:
                    _, local_address, _ = struct.unpack('I4s4s', value[:12])
                    incoming = socket.inet_ntoa(local_address)
            if incoming not in interfaces:
                continue
            key = hashlib.sha256(data).digest()
            now = time.monotonic()
            seen = {k: v for k, v in seen.items() if now-v < 2}
            if key in seen:
                continue
            seen[key] = now
            target = interfaces[1] if incoming == interfaces[0] else interfaces[0]
            receiver.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(target))
            receiver.sendto(data, ('224.0.0.251', 5353))
            direction = 'physical_to_loopback' if target == '127.0.0.1' else 'loopback_to_physical'
            with LOCK:
                counters = REPORT['reflector']['forwarded']
                counters[direction] = counters.get(direction, 0) + 1
                save()
    except Exception as exc:
        with LOCK:
            REPORT['reflector'].update(status='error', error_type=type(exc).__name__)
            save()
    finally:
        if receiver:
            receiver.close()
        with LOCK:
            if REPORT['reflector']['status'] != 'error':
                REPORT['reflector']['status'] = 'stopped'
            save()


def main():
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: STOP.set())
    zc = Zeroconf(ip_version=IPVersion.V4Only)
    browser = ServiceBrowser(zc, '_matterc._udp.local.', Listener())
    worker = None
    if os.environ.get('SMARTLIFE_MDNS_REFLECTOR', '').lower() == 'true':
        worker = threading.Thread(target=reflect, daemon=True)
        worker.start()
    save()
    try:
        while not STOP.wait(1):
            pass
    finally:
        if worker:
            worker.join(timeout=5)
        browser.cancel()
        zc.close()
        save()


if __name__ == '__main__':
    main()
