// Bounded error descriptions, never library logs or arbitrary object serialization.
export function safeError(error, secrets=[]) {
  const redact=value=>{
    let text=String(value??'').slice(0,4000);
    for(const secret of secrets.filter(Boolean))text=text.split(String(secret)).join('[redacted]');
    return text.replace(/-----BEGIN[^-]*-----[\s\S]*?-----END[^-]*-----/g,'[redacted-pem]')
      .replace(/\b[0-9a-f]{16,}\b/gi,'[redacted-hex]')
      .replace(/[A-Za-z0-9+/]{22,}={1,2}/g,'[redacted-base64]')
      .replace(/MT:[0-9A-Z.\-]+/gi,'[redacted-qr]')
      .replace(/Bearer\s+\S+/gi,'Bearer [redacted]')
      .replace(/\b\d{8,}\b/g,'[redacted-number]')
      .replace(/[A-Za-z0-9_+/=-]{40,}/g,'[redacted-long-value]').slice(0,1200);
  };
  const seen=new Set();
  function visit(value,depth){
    if(depth>3||!value||seen.has(value))return undefined;
    seen.add(value);
    const result={name:redact(value.name??typeof value),message:redact(value.message??value)};
    for(const key of ['code','syscall','errno'])if(['number','string'].includes(typeof value[key]))result[key]=redact(value[key]);
    const cause=visit(value.cause,depth+1);if(cause)result.cause=cause;
    if(Array.isArray(value.errors))result.errors=value.errors.slice(0,4).map(e=>visit(e,depth+1));
    return result;
  }
  return visit(error,0);
}
