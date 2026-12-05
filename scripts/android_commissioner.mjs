// Runs inside the disposable Android guest; never a Smart Life replacement result.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import dgram from 'node:dgram';
import {safeError} from './diagnostic_errors.mjs';
import { fileURLToPath } from 'node:url';
import { ServerNode, ControllerBehavior, Environment, Seconds, Logger } from '@matter/main';
import { OnOffClient } from '@matter/main/behaviors/on-off';
const root=path.dirname(fileURLToPath(import.meta.url));
process.chdir(root);
const mode=process.argv[2];
if (!['mdns','known_address'].includes(mode)) throw new Error('Invalid control mode');
const input=JSON.parse(fs.readFileSync(path.join(root,'input.json'),'utf8'));
const resultFile=path.join(root,`result-${mode}.json`);
const report={commissioning_source:'independent_android_matterjs_controller',controller:'matter.js 0.18.0',mode,
  status:'starting',commissioning_completed:false,checks:[],
  limitations:['Android adb shell identity differs from Smart Life app sandbox.',
    'This controller is native x86_64; the tested Smart Life CHIP library is ARM via native bridge.',
    'Default development controller attestation policy; this does not test Smart Life certificate acceptance.',
    'Known-address mode bypasses mDNS discovery only; PASE and commissioning remain real.',
    'Home Assistant DemoLight is software; physical hardware is not tested.']};
const save=()=>fs.writeFileSync(resultFile,JSON.stringify(report,null,2),{mode:0o600});
const stage=name=>{report.stage=name;save();};
const watchdog=setTimeout(()=>{report.status='timeout';save();process.exit(2);},150000);
Environment.default.vars.set('storage.path',path.join(root,`storage-${mode}`));
Logger.level='warn';
let controller;
const ha=async(endpoint,body)=>{
  const response=await fetch('http://10.0.2.2:18123/api/'+endpoint,{method:body?'POST':'GET',
    headers:{Authorization:'Bearer '+input.ha_token,'Content-Type':'application/json'},
    ...(body?{body:JSON.stringify(body)}:{}),signal:AbortSignal.timeout(10000)});
  if(!response.ok) throw new Error('HaApiFailure');
  return response.json();
};
const state=()=>ha('states/light.matter_lab');
const call=service=>ha('services/light/'+service,{entity_id:'light.matter_lab'});
async function until(check){const deadline=Date.now()+10000;while(Date.now()<deadline){if(await check()) return;await new Promise(r=>setTimeout(r,100));}throw new Error('StateTimeout');}
async function check(name,fn){stage(name);await fn();report.checks.push({name,status:'PASS'});save();await new Promise(r=>setTimeout(r,2000));}
async function networkPreflight(){
  const result={};
  try{const interfaces=os.networkInterfaces();result.interface_inventory=Object.fromEntries(Object.entries(interfaces).map(([name,values])=>[name,values.map(({address,netmask,family,internal})=>({address,netmask,family,internal}))]));result.os_network_interfaces='PASS';}
  catch(error){result.os_network_interfaces='FAIL';result.interface_error=safeError(error);}
  result.udp_echo=[];
  for(const address of input.addresses){
    const probe={address,echo:false};
    await new Promise(resolve=>{
      const socket=dgram.createSocket(address.includes(':')?'udp6':'udp4');let done=false;
      const finish=()=>{if(done)return;done=true;clearTimeout(timer);try{socket.close();}catch{}resolve();};
      const timer=setTimeout(finish,2000);
      socket.on('error',error=>{probe.error=safeError(error);finish();});
      socket.on('message',buffer=>{probe.echo=buffer.toString()==='WOOW_IPV6_UDP';finish();});
      socket.send(Buffer.from('WOOW_IPV6_UDP'),18889,address,error=>{if(error){probe.error=safeError(error);finish();}});
    });
    result.udp_echo.push(probe);
  }
  result.multicast={bind:false,join:false};
  await new Promise(resolve=>{
    const socket=dgram.createSocket({type:'udp4',reuseAddr:true});let done=false;
    const finish=()=>{if(done)return;done=true;clearTimeout(timer);try{socket.close();}catch{}resolve();};
    const timer=setTimeout(finish,2000);
    socket.on('error',error=>{result.multicast.error=safeError(error);finish();});
    socket.bind(5353,'0.0.0.0',()=>{
      result.multicast.bind=true;
      try{socket.addMembership('224.0.0.251');socket.setMulticastTTL(255);socket.setMulticastLoopback(true);result.multicast.join=true;}
      catch(error){result.multicast.error=safeError(error);}
      finish();
    });
  });
  return result;
}
save();
try {
  stage('network_preflight');
  report.network_preflight=await networkPreflight();save();
  stage('create_controller');
  controller=await ServerNode.create(ServerNode.RootEndpointWithoutGroupcast,{id:'android-control-'+mode,network:{port:15542}});
  stage('start_controller');
  await controller.start();
  stage('initialize_controller');
  controller.behaviors.require(ControllerBehavior);
  await controller.act(agent=>agent.load(ControllerBehavior));
  let peer;
  stage('commission');
  if(mode==='mdns'){
    peer=await controller.peers.commission({id:'lab',pairingCode:input.manual_code,timeout:Seconds(40)});
  }else{
    peer=await controller.peers.forDescriptor({addresses:input.addresses.map(ip=>({type:'udp',ip,port:15540})),
      deviceIdentifier:input.device_identifier,D:input.discriminator,CM:1,VP:input.vendor_product});
    await peer.commission({pairingCode:input.manual_code,timeout:Seconds(40)});
    await peer.start();
  }
  report.commissioning_completed=true;
  stage('find_light');
  const lights=[];
  const visit=ep=>{if(ep.behaviors.has(OnOffClient))lights.push(ep);for(const child of ep.parts)visit(child);};
  visit(peer);
  if(lights.length!==1)throw new Error('ExpectedOneLight');
  const lamp=lights[0];
  report.light_endpoint=lamp.number;
  await check('baseline_ha_off',async()=>{await call('turn_off');await until(()=>lamp.stateOf(OnOffClient).onOff===false);});
  await check('android_matter_on_updates_ha',async()=>{await lamp.commandsOf(OnOffClient).on();await until(async()=>(await state()).state==='on');});
  await check('android_matter_off_updates_ha',async()=>{await lamp.commandsOf(OnOffClient).off();await until(async()=>(await state()).state==='off');});
  await check('ha_on_reports_to_android_matter',async()=>{await call('turn_on');await until(()=>lamp.stateOf(OnOffClient).onOff===true);});
  await check('ha_off_reports_to_android_matter',async()=>{await call('turn_off');await until(()=>lamp.stateOf(OnOffClient).onOff===false);});
  report.status='passed';
}catch(error){report.status='failed';report.error_type=/^[A-Za-z][A-Za-z0-9_]{0,80}$/.test(error.name)?error.name:'Error';
  // Full errors may contain setup material: stdout/stderr are private runtime only.
  report.error_details=safeError(error,[input.manual_code,input.ha_token]);
  console.error(error);
}finally{
  save();
  try{if(controller)await controller.close();report.controller_closed=true;}catch{report.controller_closed=false;}
  clearTimeout(watchdog);save();
}
process.exit(report.status==='passed'?0:1);
