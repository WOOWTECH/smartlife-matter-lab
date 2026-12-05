// Re-emit only host-collected live lab DNS records; no node identity or setup data is invented.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import dgram from 'node:dgram';
import crypto from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {safeError} from './diagnostic_errors.mjs';
const root=path.dirname(fileURLToPath(import.meta.url));
const destination=path.join(root,'dns-relay-report.json');
const sourceUrl=process.argv[2]||'http://10.0.2.2:18888/matter-dns/v1.json';
if(!['http://10.0.2.2:18888/matter-dns/v1.json','http://127.0.0.1:18887/matter-dns/v1.json'].includes(sourceUrl))throw new Error('UnapprovedLabDnsSource');
const report={status:'starting',pid:process.pid,role:'guest_relay_of_genuine_lab_dns_records',
  source_url:sourceUrl,policy_changed:false,
  frames_sent:0,loopback_frames_received:0,source_packet_sha256:[],interfaces:[],errors:[]};
const save=()=>{fs.writeFileSync(destination+'.tmp',JSON.stringify(report,null,2),{mode:0o600});fs.renameSync(destination+'.tmp',destination);};
const sockets=[];let stopped=false;let hashes=new Set();
function shutdown(){if(stopped)return;stopped=true;clearTimeout(limit);for(const socket of sockets)try{socket.close();}catch{}if(report.status!=='failed')report.status='stopped';save();setTimeout(()=>process.exit(0),100);}
const limit=setTimeout(shutdown,15*60*1000);
process.on('SIGTERM',shutdown);process.on('SIGINT',shutdown);
save();
try{
  for(const [name,entries] of Object.entries(os.networkInterfaces())){
    const local=entries.find(x=>x.family==='IPv4'&&!x.internal);if(!local)continue;
    const record={name,address:local.address,bind:false,join:false,sent:0,loopback:0};report.interfaces.push(record);
    const socket=dgram.createSocket({type:'udp4',reuseAddr:true});sockets.push(socket);
    socket.on('error',error=>{record.error=safeError(error);save();});
    socket.on('message',buffer=>{const hash=crypto.createHash('sha256').update(buffer).digest('hex');if(hashes.has(hash)){report.loopback_frames_received++;record.loopback++;}});
    await new Promise((resolve,reject)=>{socket.once('error',reject);socket.bind(5353,'0.0.0.0',()=>{socket.removeListener('error',reject);record.bind=true;resolve();});});
    try{socket.addMembership('224.0.0.251',local.address);socket.setMulticastInterface(local.address);socket.setMulticastTTL(255);socket.setMulticastLoopback(true);record.join=true;}
    catch(error){record.error=safeError(error);}
    socket.labRecord=record;
  }
  async function pump(){
    if(stopped)return;
    try{
      const response=await fetch(report.source_url,{signal:AbortSignal.timeout(3000)});
      if(!response.ok)throw new Error('LiveDnsSourceUnavailable');
      const source=await response.json();
      if(stopped)return;
      if(!Array.isArray(source.packets)||source.packets.length>32)throw new Error('InvalidDnsPacketList');
      // Source must refresh while the true node is present; stale files never keep advertising it.
      report.source_age_seconds=Date.now()/1000-source.generated_at;
      if(typeof source.generated_at!=='number'||report.source_age_seconds>8)throw new Error('StaleDnsSource');
      const now=Date.now()/1000;
      const live=source.packets.filter(item=>typeof item.expires_at==='number'&&item.expires_at>now);
      report.expired_packets_skipped=source.packets.length-live.length;
      const packets=live.map(item=>{
        const data=Buffer.from(item.wire_base64,'base64');
        if(data.length<12||data.length>9000||!(data.readUInt16BE(2)&0x8000))throw new Error('InvalidDnsResponse');
        if(crypto.createHash('sha256').update(data).digest('hex')!==item.sha256)throw new Error('DnsPacketDigestMismatch');
        return {data,sha256:item.sha256,kind:item.kind};
      });
      hashes=new Set(packets.map(p=>p.sha256));
      report.source_packet_sha256=[...hashes];report.source_kinds=[...new Set(packets.map(p=>p.kind))];
      report.source_generated_at=source.generated_at;
      let sentThisRound=0;
      for(const socket of sockets){
        if(!socket.labRecord.join)continue;
        for(const packet of packets){
          await new Promise(resolve=>socket.send(packet.data,5353,'224.0.0.251',error=>{
            if(error)socket.labRecord.send_error=safeError(error);else{sentThisRound++;report.frames_sent++;socket.labRecord.sent++;delete socket.labRecord.send_error;}resolve();}));
        }
      }
      report.last_round_sent=sentThisRound;
      if(sentThisRound){report.status='active';delete report.last_error;}else report.status=packets.length?'send_failed':'waiting_for_records';
    }catch(error){if(!stopped){report.status='source_unavailable';report.last_error=safeError(error);}}
    if(stopped)return;save();if(!stopped)setTimeout(pump,1500);
  }
  await pump();
}catch(error){report.errors.push(safeError(error));report.status='failed';save();shutdown();}
