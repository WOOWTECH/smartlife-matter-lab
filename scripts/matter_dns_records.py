"""Encode a bounded, private relay snapshot of genuine cached Matter DNS records.

No ServiceInfo reconstruction: TXT RDATA, SRV and address records come directly
from the source cache.  DNS names compare case-insensitively; binary RDATA does
not.  TTLs age from the source's receipt time, never from publication time.

Private APIs checked against python-zeroconf tag 0.148.0: DNSCache.names /
entries_with_name, DNSRecord.get_remaining_ttl, DNSOutgoing.add_answer_at_time /
packets, DNSIncoming.answers and Zeroconf.async_send.  Cache access, encoding
and queries must run together on the source Zeroconf event loop.
"""
import base64
import hashlib
import time
from collections import Counter

from zeroconf._dns import DNSQuestion
from zeroconf._protocol.incoming import DNSIncoming
from zeroconf._protocol.outgoing import DNSOutgoing
from zeroconf._utils.time import current_time_millis
from zeroconf.const import (
    _CLASS_IN, _FLAGS_AA, _FLAGS_QR_QUERY, _FLAGS_QR_RESPONSE,
    _TYPE_A, _TYPE_AAAA, _TYPE_PTR, _TYPE_SRV, _TYPE_TXT,
)

COMMISSIONABLE = '_matterc._udp.local.'
OPERATIONAL = '_matter._tcp.local.'
ENUMERATION = '_services._dns-sd._udp.local.'
SERVICE_KINDS = {COMMISSIONABLE: 'commissionable', OPERATIONAL: 'operational'}
RECORD_TYPES = {_TYPE_PTR: 'PTR', _TYPE_SRV: 'SRV', _TYPE_TXT: 'TXT',
                _TYPE_A: 'A', _TYPE_AAAA: 'AAAA'}
LAB_PORT = 15540
MAX_PACKETS = 32
MAX_PACKET_BYTES = 9000
SNAPSHOT_LIFETIME = 8


class RelayEncodingError(RuntimeError):
    """A snapshot could not be encoded without changing or dropping records."""


def service_type(name):
    name = name.lower()
    for base in SERVICE_KINDS:
        if name.endswith('.' + base) and '._sub.' not in name:
            return base
    return None


def pointer_type(name, base):
    name = name.lower()
    return name == base or name.endswith('._sub.' + base)


def record_value(record):
    """Compare every relayed field except the deliberately aged TTL."""
    head = (record.name.lower(), record.type, record.class_, record.unique)
    if record.type == _TYPE_PTR:
        return head + (record.alias.lower(),)
    if record.type == _TYPE_SRV:
        return head + (record.priority, record.weight, record.port, record.server.lower())
    if record.type == _TYPE_TXT:
        return head + (record.text,)
    if record.type in (_TYPE_A, _TYPE_AAAA):
        return head + (record.address,)
    raise RelayEncodingError()


class MatterDnsRecords:
    def __init__(self):
        self.server = None

    def snapshot(self, source):
        """Called on source.loop, never from the publishing worker directly."""
        now = current_time_millis()
        records = [record for name in source.cache.names()
                   for record in source.cache.entries_with_name(name)
                   if record.type in RECORD_TYPES and record.class_ == _CLASS_IN
                   and int(record.get_remaining_ttl(now)) > 0]
        document, report = self.encode(records, now, time.time())
        self.query(source, records)
        return document, report

    def query(self, source, records):
        """Ask for genuine records; never infer an answer or synthesize a PTR.

        Matter.js enumerates its subtype names through the DNS-SD enumeration
        PTR. Query those names as well as already observed subtype owners.
        SRV/TXT/address questions fill partial announcements on later ticks.
        """
        questions = {(ENUMERATION, _TYPE_PTR), (COMMISSIONABLE, _TYPE_PTR),
                     (OPERATIONAL, _TYPE_PTR)}
        for record in records:
            if record.type == _TYPE_PTR:
                if record.name.lower() == ENUMERATION:
                    if any(pointer_type(record.alias, base) for base in SERVICE_KINDS):
                        questions.add((record.alias, _TYPE_PTR))
                elif service_type(record.alias):
                    questions.add((record.name, _TYPE_PTR))
                    questions.add((record.alias, _TYPE_SRV))
                    questions.add((record.alias, _TYPE_TXT))
            elif (record.type == _TYPE_SRV and record.port == LAB_PORT
                  and service_type(record.name)
                  and (self.server is None or record.server.lower() == self.server.lower())):
                questions.add((record.name, _TYPE_SRV))
                questions.add((record.name, _TYPE_TXT))
                questions.add((record.server, _TYPE_A))
                questions.add((record.server, _TYPE_AAAA))
        # A noisy LAN must not turn this single-node diagnostic into a flood.
        if len(questions) > 256:
            raise RelayEncodingError()
        query = DNSOutgoing(_FLAGS_QR_QUERY)
        for name, type_ in sorted(questions):
            query.add_question(DNSQuestion(name, type_, _CLASS_IN))
        source.async_send(query)

    def encode(self, records, now, generated_at):
        """Pure encoding entry point, also used by socket-free unit checks."""
        records = [r for r in records if r.type in RECORD_TYPES
                   and r.class_ == _CLASS_IN and int(r.get_remaining_ttl(now)) > 0]
        groups = []
        for srv in records:
            base = service_type(srv.name)
            if srv.type != _TYPE_SRV or not base or srv.port != LAB_PORT:
                continue
            instance = srv.name.lower()
            # Reject conflicting SRVs rather than choosing an identity/port.
            srvs = [r for r in records if r.type == _TYPE_SRV and r.name.lower() == instance]
            if len({record_value(r) for r in srvs}) != 1:
                continue
            pointers = [r for r in records if r.type == _TYPE_PTR
                        and r.alias.lower() == instance and pointer_type(r.name, base)]
            texts = [r for r in records if r.type == _TYPE_TXT and r.name.lower() == instance]
            addresses = [r for r in records if r.type in (_TYPE_A, _TYPE_AAAA)
                         and r.name.lower() == srv.server.lower()]
            if (not any(r.name.lower() == base for r in pointers)
                    or len({record_value(r) for r in texts}) != 1 or not addresses):
                continue
            # Include only enumeration PTRs that point to this service's
            # observed base/subtype owners, never another instance's subtype.
            owners = {r.name.lower() for r in pointers}
            enumeration = [r for r in records if r.type == _TYPE_PTR
                           and r.name.lower() == ENUMERATION and r.alias.lower() in owners]
            selected = {record_value(r): r for r in pointers + [srv] + texts + addresses + enumeration}
            groups.append((base, srv, list(selected.values())))

        status = 'active'
        if self.server is None:
            candidates = {(srv.name.lower(), srv.server.lower()): srv.server
                          for base, srv, _ in groups if base == COMMISSIONABLE}
            if len(candidates) == 1:
                self.server = next(iter(candidates.values()))
            else:
                status = 'ambiguous_commissionable' if candidates else 'waiting_for_commissionable'
        groups = [(base, srv, selected) for base, srv, selected in groups
                  if self.server is not None and srv.server.lower() == self.server.lower()]
        if self.server is not None and not groups:
            status = 'waiting_for_live_records'

        packets = []
        record_counts = Counter()
        service_counts = Counter()
        for base, srv, selected in groups:
            service_counts[SERVICE_KINDS[base]] += 1
            outgoing = DNSOutgoing(_FLAGS_QR_RESPONSE | _FLAGS_AA, multicast=True)
            # Keep PTRs before dependent records and make packet order stable.
            selected.sort(key=lambda r: (r.type != _TYPE_PTR, r.name.lower(), r.type,
                                         repr(record_value(r))))
            expected = {record_value(r): int(r.get_remaining_ttl(now)) for r in selected}
            for record in selected:
                if record.type == _TYPE_TXT and len(record.text) > 8500:
                    raise RelayEncodingError()
                outgoing.add_answer_at_time(record, now)
                record_counts[RECORD_TYPES[record.type]] += 1
            decoded_values = {}
            for wire in outgoing.packets():
                if len(wire) > MAX_PACKET_BYTES or len(packets) >= MAX_PACKETS:
                    raise RelayEncodingError()
                incoming = DNSIncoming(wire)
                decoded = incoming.answers()
                if (not incoming.valid or not decoded
                        or incoming.flags & (_FLAGS_QR_RESPONSE | _FLAGS_AA)
                        != (_FLAGS_QR_RESPONSE | _FLAGS_AA)):
                    raise RelayEncodingError()
                for record in decoded:
                    key = record_value(record)
                    if key not in expected or record.ttl != expected[key] or record.ttl <= 0:
                        raise RelayEncodingError()
                    decoded_values[key] = record.ttl
                ttl_min = min(r.ttl for r in decoded)
                ttl_max = max(r.ttl for r in decoded)
                packets.append({
                    'wire_base64': base64.b64encode(wire).decode('ascii'),
                    'sha256': hashlib.sha256(wire).hexdigest(),
                    'kind': SERVICE_KINDS[base],
                    'record_count': len(decoded),
                    'ttl_min_seconds': ttl_min, 'ttl_max_seconds': ttl_max,
                    'lifetime_seconds': min(SNAPSHOT_LIFETIME, ttl_min),
                    'expires_at': generated_at + min(SNAPSHOT_LIFETIME, ttl_min),
                })
            if decoded_values != expected:
                raise RelayEncodingError()

        document = {'generated_at': generated_at, 'packets': packets,
                    'schema_version': 1, 'refresh_interval_seconds': 2,
                    'lifetime_seconds': SNAPSHOT_LIFETIME,
                    'expires_at': generated_at + SNAPSHOT_LIFETIME}
        report = {'status': status, 'packet_count': len(packets),
                  'service_counts': dict(service_counts), 'record_counts': dict(record_counts),
                  'packet_sha256': [p['sha256'] for p in packets],
                  'server_sha256': (hashlib.sha256(self.server.lower().encode()).hexdigest()
                                    if self.server else None),
                  'source_fields_match': True if packets else None,
                  'full_txt_rdata_match': True if packets else None,
                  'subtype_ptr_values_match': True if packets else None,
                  'source_ttls_aged': True if packets else None}
        return document, report
