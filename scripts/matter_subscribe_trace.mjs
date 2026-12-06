// Opt-in isolated-lab SubscribeRequest path trace. Never changes a request.
import { openSync, writeSync, closeSync } from 'node:fs';
import path from 'node:path';

const numeric = (v, max) => Number.isInteger(v) && v >= 0 && v <= max ? v : null;
export function sanitizeSubscription(request) {
  const paths = Array.isArray(request?.attributeRequests) ? request.attributeRequests : [];
  return { record: 'subscribe_request_paths',
    min_interval: numeric(request?.minIntervalFloorSeconds, 65535),
    max_interval: numeric(request?.maxIntervalCeilingSeconds, 65535),
    keep_subscriptions: typeof request?.keepSubscriptions === 'boolean' ? request.keepSubscriptions : null,
    fabric_filtered: typeof request?.isFabricFiltered === 'boolean' ? request.isFabricFiltered : null,
    attribute_paths: paths.slice(0, 256).map(p => ({
      endpointId: numeric(p?.endpointId, 65534), clusterId: numeric(p?.clusterId, 0xffffffff),
      attributeId: numeric(p?.attributeId, 0xffffffff) })),
    omitted_attribute_paths: Math.max(0, paths.length - 256),
    event_path_count: Array.isArray(request?.eventRequests) ? request.eventRequests.length : 0 };
}

export function createTraceWriter(file, owner, { maxBytes = 512 * 1024, maxRecords = 128 } = {}) {
  if (!path.isAbsolute(file) || !/^[0-9]{1,20}$/.test(owner) || maxBytes < 512) throw new Error('InvalidTraceDestination');
  const fd = openSync(file, 'wx', 0o600);
  let bytes = 0, records = 0, limited = false, writeErrors = 0, closed = false;
  function write(row) {
    const line = `${JSON.stringify({ ...row, owner_run: owner, at: new Date().toISOString() })}\n`;
    const size = Buffer.byteLength(line);
    if (bytes + size > maxBytes) { limited = true; return; }
    try { const n = writeSync(fd, line); bytes += n; if (n !== size) writeErrors++; }
    catch { writeErrors++; }
  }
  write({ record: 'trace_started', schema_version: 1, scope: 'numeric_attribute_paths_only' });
  return {
    record(request) {
      if (closed || limited) return;
      const row = sanitizeSubscription(request);
      const size = Buffer.byteLength(JSON.stringify(row)) + 100;
      if (records >= maxRecords || bytes + size + 256 > maxBytes) { limited = true; return; }
      if (row.omitted_attribute_paths) limited = true;
      write(row); records++;
    },
    close() {
      if (closed) return;
      closed = true;
      write({ record: 'trace_closed', request_records: records, limited, write_errors: writeErrors });
      closeSync(fd);
    },
  };
}

let writer;
if (process.env.WOOW_MATTER_SUBSCRIBE_TRACE === 'true') {
  try {
    writer = createTraceWriter(process.env.WOOW_MATTER_TRACE_FILE ?? '', process.env.WOOW_MATTER_TRACE_OWNER ?? '');
    process.once('exit', () => { try { writer.close(); } catch { /* never change server exit */ } });
  } catch { /* missing trace is an unverified diagnostic, never an empty success */ }
}
export function traceSubscribeRequest(request) {
  try { writer?.record(request); } catch { /* observational hook must not affect protocol */ }
}
