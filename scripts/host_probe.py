"""Task-local host responder; exposes no user data or credentials."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress, json, os, socket, subprocess, threading
from pathlib import Path
from zeroconf import Zeroconf, ServiceInfo, IPVersion
OUT=Path('artifacts');OUT.mkdir(exist_ok=True)
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path=='/matter-dns/v1.json':
   path=Path('runtime/matter/dns-relay.json')
   if not path.exists():self.send_error(503);return
   body=path.read_bytes()
   if len(body)>256*1024:self.send_error(503);return
   self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body);return
  body=b'WOOW_MATTER_LAB_HOST_OK';self.send_response(200);self.end_headers();self.wfile.write(body)
 def log_message(self,*a):pass
v4=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);v4.connect(('8.8.8.8',53));addr=v4.getsockname()[0];v4.close()
zc=Zeroconf(ip_version=IPVersion.V4Only)
info=ServiceInfo('_matterlab._tcp.local.','WOOW-Matter-Lab._matterlab._tcp.local.',addresses=[socket.inet_aton(addr)],port=18888,properties={'probe':'not-a-matter-device'},server='woow-matter-lab.local.')
zc.register_service(info)
udp_info=ServiceInfo('_matterlab._udp.local.','WOOW-UDP-Lab._matterlab._udp.local.',addresses=[socket.inet_aton(addr)],port=18889,properties={'probe':'not-a-matter-device'},server='woow-matter-lab.local.')
zc.register_service(udp_info)
udp=socket.socket(socket.AF_INET6,socket.SOCK_DGRAM);udp.bind(('::',18889))
def echo_udp():
 while True:
  try:
   data,peer=udp.recvfrom(128)
   if data==b'WOOW_IPV6_UDP':udp.sendto(data,peer)
  except OSError:return
threading.Thread(target=echo_udp,daemon=True).start()
(OUT/'host-probe.json').write_text(json.dumps({'pid':os.getpid(),'http_port':18888,'ipv6_udp_port':18889,'mdns_service':info.name,'host_ipv4':addr,'ipv6':subprocess.run(['ip','-6','addr'],capture_output=True,text=True).stdout,'note':'Generic mDNS transport probe, not a Matter commissioner'},indent=2))
try:ThreadingHTTPServer(('0.0.0.0',18888),Handler).serve_forever()
finally:udp.close();zc.unregister_service(udp_info);zc.unregister_service(info);zc.close()
