"""Task-local host responder; exposes no user data or credentials."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress, json, os, socket, subprocess, threading
from pathlib import Path
from zeroconf import Zeroconf, ServiceInfo, IPVersion
OUT=Path('artifacts');OUT.mkdir(exist_ok=True)
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  body=b'WOOW_MATTER_LAB_HOST_OK';self.send_response(200);self.end_headers();self.wfile.write(body)
 def log_message(self,*a):pass
v4=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);v4.connect(('8.8.8.8',53));addr=v4.getsockname()[0];v4.close()
zc=Zeroconf(ip_version=IPVersion.V4Only)
info=ServiceInfo('_matterlab._tcp.local.','WOOW-Matter-Lab._matterlab._tcp.local.',addresses=[socket.inet_aton(addr)],port=18888,properties={'probe':'not-a-matter-device'},server='woow-matter-lab.local.')
zc.register_service(info)
(OUT/'host-probe.json').write_text(json.dumps({'pid':os.getpid(),'http_port':18888,'mdns_service':info.name,'host_ipv4':addr,'ipv6':subprocess.run(['ip','-6','addr'],capture_output=True,text=True).stdout,'note':'Generic mDNS transport probe, not a Matter commissioner'},indent=2))
try:ThreadingHTTPServer(('0.0.0.0',18888),Handler).serve_forever()
finally:zc.unregister_service(info);zc.close()
