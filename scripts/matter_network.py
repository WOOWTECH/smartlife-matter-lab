"""Observe genuine Matter DNS-SD and optionally reflect IPv4 mDNS on the runner.

Forward unchanged DNS bytes between the runner NIC and loopback. This does not
create Matter devices, commission nodes, or modify Smart Life. No payload logs.
"""
from pathlib import Path
from concurrent.futures import Future
import hashlib
import json
import os
import signal
import socket
import struct
import tempfile
import threading
import time
from zeroconf import IPVersion, ServiceBrowser, ServiceInfo, Zeroconf
from matter_dns_records import MatterDnsRecords, OPERATIONAL

OUT = Path('artifacts/matter-network-host.json')
TRIGGER = Path('runtime/matter/enable-reflector')
RELAY = Path('runtime/matter/dns-relay.json')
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


class OperationalListener:
    """Resolve into the source cache without publishing operational identity."""
    def add_service(self, zc, service_type, name):
        zc.get_service_info(service_type, name, timeout=2000)

    def update_service(self, zc, service_type, name):
        self.add_service(zc, service_type, name)

    def remove_service(self, zc, service_type, name):
        pass


def write_relay(document):
    """Publish wire bytes privately; readers see only complete snapshots."""
    RELAY.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8',
                                         dir=RELAY.parent, prefix='.dns-relay-',
                                         suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            os.fchmod(stream.fileno(), 0o600)
            json.dump(document, stream, separators=(',', ':'))
            stream.flush()
        temporary.replace(RELAY)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def relay(source):
    records = MatterDnsRecords()
    snapshots = 0
    max_packets = 0
    produced = {'commissionable': 0, 'operational': 0}
    try:
        while not STOP.is_set():
            result = Future()

            def snapshot(result=result):
                try:
                    result.set_result(records.snapshot(source))
                except Exception as exc:
                    result.set_exception(exc)

            started = time.monotonic()
            try:
                source.loop.call_soon_threadsafe(snapshot)
                document, report = result.result(timeout=5)
            except Exception as exc:
                # Do not leave a fresh-looking previous packet on an error.
                document = {'generated_at': time.time(), 'packets': []}
                report = {'status': 'error', 'error_type': type(exc).__name__,
                          'packet_count': 0}
            write_relay(document)
            snapshots += 1
            max_packets = max(max_packets, len(document['packets']))
            for packet in document['packets']:
                produced[packet['kind']] += 1
            report.update(snapshot_count=snapshots, max_packet_count=max_packets,
                          produced_packets_by_kind=dict(produced))
            with LOCK:
                REPORT['dns_relay'] = report
                save()
            STOP.wait(max(0, 2 - (time.monotonic() - started)))
    finally:
        write_relay({'generated_at': time.time(), 'packets': []})
        with LOCK:
            REPORT.setdefault('dns_relay', {}).update(status='stopped', current_packet_count=0)
            save()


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


def proxy(source):
    """Re-announce a discovered real node, retaining SRV/TXT/addresses/subtypes."""
    responders = []
    with LOCK:
        REPORT['dns_proxy'] = {'status': 'waiting_for_android_baseline'}
        save()
    try:
        while not STOP.wait(0.2):
            if Path('runtime/matter/enable-dns-proxy').exists():
                break
        if STOP.is_set():
            return
        with LOCK:
            names = [name for name, info in REPORT['services'].items() if info['port'] == 15540]
        if len(names) != 1:
            raise RuntimeError('Expected exactly one real lab node before DNS-SD proxy')
        info = source.get_service_info('_matterc._udp.local.', names[0], timeout=5000)
        if info is None:
            raise RuntimeError('Real lab node no longer resolves')
        discriminator = int(info.properties[b'D'])
        vendor = int(info.properties[b'VP'].split(b'+')[0])
        types = ['_matterc._udp.local.',
                 f'_S{discriminator >> 8}._sub._matterc._udp.local.',
                 f'_L{discriminator}._sub._matterc._udp.local.',
                 f'_V{vendor}._sub._matterc._udp.local.',
                 '_CM._sub._matterc._udp.local.']
        addresses = info.addresses_by_version(IPVersion.All)
        for service_type in types:
            responder = Zeroconf(ip_version=IPVersion.V4Only)
            copy = ServiceInfo(service_type, info.name, addresses=addresses,
                               port=info.port, weight=info.weight, priority=info.priority,
                               properties=info.properties, server=info.server)
            responders.append((responder, copy))
            responder.register_service(copy, cooperating_responders=True)
        with LOCK:
            REPORT['dns_proxy'].update(status='active', service_name=info.name,
                                      service_types=types, srv_txt_addresses_unchanged=True)
            save()
        while not STOP.wait(1):
            pass
    except Exception as exc:
        with LOCK:
            REPORT['dns_proxy'].update(status='error', error_type=type(exc).__name__)
            save()
    finally:
        for responder, info in responders:
            try:
                responder.unregister_service(info)
            finally:
                responder.close()
        with LOCK:
            if REPORT['dns_proxy']['status'] != 'error':
                REPORT['dns_proxy']['status'] = 'stopped'
            save()


def main():
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: STOP.set())
    zc = Zeroconf(ip_version=IPVersion.V4Only)
    browser = ServiceBrowser(zc, '_matterc._udp.local.', Listener())
    operational_browser = None
    workers = []
    if os.environ.get('SMARTLIFE_PAIRING_METHOD') in ('qr_guest_dns_relay', 'manual_guest_dns_relay'):
        operational_browser = ServiceBrowser(zc, OPERATIONAL, OperationalListener())
        relay_worker = threading.Thread(target=relay, args=(zc,), daemon=True)
        relay_worker.start()
        workers.append(relay_worker)
    if os.environ.get('SMARTLIFE_MDNS_REFLECTOR', '').lower() == 'true':
        worker = threading.Thread(target=reflect, daemon=True)
        worker.start()
        workers.append(worker)
    if os.environ.get('SMARTLIFE_DNS_PROXY', '').lower() == 'true':
        worker = threading.Thread(target=proxy, args=(zc,), daemon=True)
        worker.start()
        workers.append(worker)
    save()
    try:
        while not STOP.wait(1):
            pass
    finally:
        for worker in workers:
            worker.join(timeout=20)
        browser.cancel()
        if operational_browser is not None:
            operational_browser.cancel()
        zc.close()
        save()


if __name__ == '__main__':
    main()
