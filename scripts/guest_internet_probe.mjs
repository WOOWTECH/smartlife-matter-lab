// Two unauthenticated HTTPS observations from shell Node, never the vendor App.
import {lookup as systemLookup} from 'node:dns/promises';
import {request as httpsRequest} from 'node:https';
import {isIP} from 'node:net';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

export const TARGETS = Object.freeze([
  Object.freeze({id: 'gstatic_204', url: 'https://connectivitycheck.gstatic.com/generate_204'}),
  Object.freeze({id: 'tuya_us_root', url: 'https://openapi.tuyaus.com/'}),
]);
export const REQUEST_TIMEOUT_MS = 10000;
export const TOTAL_TIMEOUT_MS = 21000;
const ERROR_CODES = new Set([
  'EAI_AGAIN', 'EAI_FAIL', 'ENOTFOUND', 'ENETUNREACH', 'EHOSTUNREACH',
  'ECONNREFUSED', 'ECONNRESET', 'ECONNABORTED', 'ETIMEDOUT', 'EACCES', 'EPERM',
  'EADDRNOTAVAIL', 'EPIPE', 'ERR_TLS_CERT_ALTNAME_INVALID', 'CERT_HAS_EXPIRED',
  'CERT_NOT_YET_VALID', 'DEPTH_ZERO_SELF_SIGNED_CERT', 'SELF_SIGNED_CERT_IN_CHAIN',
  'UNABLE_TO_VERIFY_LEAF_SIGNATURE', 'UNABLE_TO_GET_ISSUER_CERT_LOCALLY',
  'ERR_SSL_WRONG_VERSION_NUMBER', 'ERR_SSL_SSLV3_ALERT_HANDSHAKE_FAILURE',
  'ERR_SSL_TLSV1_ALERT_PROTOCOL_VERSION', 'ERR_HTTP2_ERROR', 'HPE_HEADER_OVERFLOW',
  'DNS_NO_VALID_ADDRESS', 'DNS_HOST_MISMATCH', 'PROBE_TIMEOUT', 'OTHER_ERROR',
]);
export const safeCode = error => ERROR_CODES.has(error?.code) ? error.code : 'OTHER_ERROR';

export function probe(target, dependencies = {}) {
  if (!TARGETS.some(item => item.id === target?.id && item.url === target?.url)) {
    throw new Error('TargetNotAllowlisted');
  }
  const lookup = dependencies.lookup ?? systemLookup;
  const request = dependencies.request ?? httpsRequest;
  const timeoutMs = dependencies.timeoutMs ?? REQUEST_TIMEOUT_MS;
  if (!(timeoutMs > 0 && timeoutMs <= REQUEST_TIMEOUT_MS)) throw new Error('InvalidDeadline');
  const started = performance.now();
  const hostname = new URL(target.url).hostname;
  const result = {target: target.id, url: target.url, status: 'pending', phase: 'dns',
    dns: {status: 'pending', addresses: []}};
  return new Promise(resolveResult => {
    let settled = false;
    let req;
    const finish = values => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      Object.assign(result, values, {elapsed_ms: Math.round(performance.now() - started)});
      if (req) req.destroy();
      resolveResult(result);
    };
    const timer = setTimeout(() => {
      if (result.dns.status === 'pending') {
        result.dns.status = 'timeout';
        result.dns.elapsed_ms = Math.round(performance.now() - started);
      }
      finish({status: 'timeout', error_code: 'PROBE_TIMEOUT'});
    }, timeoutMs);
    Promise.resolve().then(() => lookup(hostname, {all: true, verbatim: true})).then(records => {
      if (settled) return;
      const valid = records.filter(item => typeof item.address === 'string'
        && [4, 6].includes(item.family) && isIP(item.address) === item.family);
      if (!valid.length) throw Object.assign(new Error(), {code: 'DNS_NO_VALID_ADDRESS'});
      const addresses = valid.slice(0, 8).map(({address, family}) => ({address, family}));
      result.dns = {status: 'resolved', addresses, truncated: valid.length > 8,
        elapsed_ms: Math.round(performance.now() - started)};
      result.phase = 'https';
      // Reuse this lookup for the connection; retain the hostname for TLS/SNI.
      const cachedLookup = (host, options, callback) => {
        if (host !== hostname) return callback(Object.assign(new Error(), {code: 'DNS_HOST_MISMATCH'}));
        if (options?.all) callback(null, addresses);
        else callback(null, addresses[0].address, addresses[0].family);
      };
      req = request(target.url, {method: 'GET', agent: false, lookup: cachedLookup,
        autoSelectFamily: false,
        maxHeaderSize: 16384}, response => {
        const httpStatus = response.statusCode;
        // No body, headers, cookies, redirect destination or error message is retained.
        response.on('error', () => {});
        response.destroy();
        finish({status: 'http_response', http_status: httpStatus});
      });
      req.once('error', error => finish({status: 'error', error_code: safeCode(error)}));
      req.end();
    }).catch(error => {
      if (settled) return;
      if (result.phase === 'dns') result.dns = {status: 'error', addresses: [],
        elapsed_ms: Math.round(performance.now() - started), error_code: safeCode(error)};
      finish({status: 'error', error_code: safeCode(error)});
    });
  });
}

async function main() {
  const started = performance.now();
  const result = {schema_version: 1, completed: false, identity: 'shellNode_notvendor',
    matter_controller_started: false, requests: []};
  let emitted = false;
  function finish(timedOut = false) {
    if (emitted) return;
    emitted = true;
    result.completed = true;
    result.guest_deadline_reached = timedOut;
    result.elapsed_ms = Math.round(performance.now() - started);
    process.stdout.write(JSON.stringify(result) + '\n', () => process.exit(timedOut ? 124 : 0));
  }
  // The host additionally wraps this process in toybox timeout -s KILL 22.
  const hardDeadline = setTimeout(() => finish(true), TOTAL_TIMEOUT_MS);
  await Promise.all(TARGETS.map(async target => {
    const observed = await probe(target);
    result.requests.push(observed);
  }));
  result.requests.sort((a, b) => TARGETS.findIndex(t => t.id === a.target)
    - TARGETS.findIndex(t => t.id === b.target));
  clearTimeout(hardDeadline);
  finish();
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  await main();
}
