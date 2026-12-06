// Bounded native diagnostic, not an App test. No Matter actuator writes.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {ServerNode, ControllerBehavior, Environment, Seconds, Logger} from '@matter/main';
import {DescriptorClient} from '@matter/main/behaviors/descriptor';
import {BasicInformationClient} from '@matter/main/behaviors/basic-information';
import {FanControlClient} from '@matter/main/behaviors/fan-control';
import {OnOffClient} from '@matter/main/behaviors/on-off';

const input = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const output = process.argv[3];
assert(['fan', 'humidifier'].includes(input.profile.id));
const token = fs.readFileSync(input.token_path, 'utf8').trim();
const report = {profile:input.profile.id, entity_id:input.profile.entity_id, status:'running',
 scope:'independent_native_mode_diagnostic_only', smartlife_app_tested:false,
 physical_device_tested:false, topology:'standalone_single_entity', matter_actuator_commands_sent:0,
 ha_service_writes:0, samples:[], service_actions:[], started_at:new Date().toISOString(),
 read_method:'Fresh endpoint.getStateOf calls, not cached stateOf values',
 status_definition:'PASS means diagnostic reads and cleanup completed; mode coherence has a separate RED/GREEN signal.'};
const save = () => {fs.writeFileSync(output+'.tmp', JSON.stringify(report,(_,x)=>typeof x==='bigint'?x.toString():x,2));fs.renameSync(output+'.tmp',output);};
const pause = ms => new Promise(resolve=>setTimeout(resolve,ms));
const safeError = e => ({name:String(e?.name||'Error'),code:/^[A-Z0-9_]{1,50}$/.test(String(e?.code))?String(e.code):'UNCLASSIFIED'});
const privateError = e => fs.appendFileSync(path.join(input.private_dir,'errors.log'),String(e?.stack||e)+'\n',{mode:0o600});
async function ha(pathname, body) {
 const response=await fetch(input.ha_url+pathname,{method:body?'POST':'GET',
  headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
  body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(10000)});
 if(!response.ok)throw new Error('HA_REQUEST_FAILED');
 return response.json();
}
async function state() {
 const s=await ha('/api/states/'+input.profile.entity_id);
 const allow=['percentage','preset_mode','humidity','current_humidity','mode','supported_features'];
 return {state:s.state,attributes:Object.fromEntries(allow.filter(k=>k in s.attributes).map(k=>[k,s.attributes[k]]))};
}
async function service(name,body,expected) {
 const before=await state();const at=Date.now();
 await ha('/api/services/'+input.profile.id+'/'+name,{entity_id:input.profile.entity_id,...body});
 report.ha_service_writes++;
 const deadline=Date.now()+10000;let current;
 while(Date.now()<deadline){current=await state();if(expected(current))break;await pause(100);}
 assert(expected(current),'HA_SERVICE_TARGET_NOT_OBSERVED');
 report.service_actions.push({service:input.profile.id+'.'+name,body,before,after:current,at_ms:at});
 save();return Date.now();
}
function coherence(haState, onOff, fan) {
 const mode=fan.fanMode?.value;const percent=fan.percentSetting?.value;
 if(haState.state==='on' && onOff===true && typeof percent==='number' && percent>0 && mode===0)
  return 'RED_HA_ON_PERCENT_POSITIVE_MATTER_FANMODE_OFF';
 if(fan.fanMode?.status!=='READ'||fan.percentSetting?.status!=='READ'||typeof onOff!=='boolean')return 'INCONCLUSIVE_MISSING_ATTRIBUTE';
 return 'NO_OFF_WITH_ON_CONTRADICTION_IN_THIS_SAMPLE';
}
Environment.default.vars.set('storage.path',path.join(input.private_dir,'controller-data'));
Environment.default.vars.set('mdns.networkInterface',input.interface);Logger.level='error';
let controller,endpoint;
async function sample(stage, stableAt) {
 const before=await state();const fan={};
 for(const key of ['fanMode','fanModeSequence','percentSetting','percentCurrent','speedMax','speedSetting','speedCurrent']) {
  try {const v=await endpoint.getStateOf(FanControlClient,[key]);fan[key]=key in v?{status:'READ',value:v[key]}:{status:'ABSENT'};}
  catch(e){privateError(e);fan[key]={status:'READ_ERROR',error:safeError(e)};}
 }
 const onoff=await endpoint.getStateOf(OnOffClient,['onOff']);const after=await state();
 assert.deepEqual(before,after,'HA_CHANGED_DURING_ATTRIBUTE_SAMPLE');
 for(const key of ['fanMode','percentSetting','percentCurrent'])assert.equal(fan[key].status,'READ','REQUIRED_FAN_ATTRIBUTE_UNREADABLE');
 const row={stage,at:new Date().toISOString(),seconds_after_ha_stable:Number(((Date.now()-stableAt)/1000).toFixed(3)),ha:after,on_off:onoff.onOff,fan_control:fan};
 row.coherence_signal=coherence(after,onoff.onOff,fan);report.samples.push(row);
 if(row.coherence_signal.startsWith('RED_'))report.mode_off_with_ha_on=true;
 save();
 console.log(JSON.stringify({profile:input.profile.id,stage,on_off:row.on_off,ha:after.state,
  fan_mode:fan.fanMode.value,percent:fan.percentSetting.value,signal:row.coherence_signal}));
}
async function observe(stage,stableAt,offsets=[0.25,2,10]) {
 for(const seconds of offsets){await pause(Math.max(0,stableAt+seconds*1000-Date.now()));await sample(stage+'_'+seconds+'s',stableAt);}
}
try {
 report.initial_ha=await state();
 await service('turn_off',{},s=>s.state==='off');
 // Align the humidifier target to the App's retained Low-derived target33 while off.
 if(input.profile.id==='humidifier')await service('set_humidity',{humidity:33},s=>s.state==='off'&&s.attributes.humidity===33);
 controller=await ServerNode.create(ServerNode.RootEndpointWithoutGroupcast,{id:'mode-diagnostic-'+input.profile.id,network:{port:input.controller_port}});
 await controller.start();controller.behaviors.require(ControllerBehavior);await controller.act(agent=>agent.load(ControllerBehavior));
 const peer=await controller.peers.commission({id:input.profile.id,pairingCode:input.manual_code,timeout:Seconds(40)});
 report.commissioning_completed=true;
 report.identity=await peer.getStateOf(BasicInformationClient,['vendorId','productId','vendorName','productName','nodeLabel']);
 assert.equal(report.identity.vendorId,65521);assert.equal(report.identity.productId,32768);
 const descriptors=[],parts=[];
 async function visit(p){const d=await p.getStateOf(DescriptorClient,['deviceTypeList','serverList','partsList']);descriptors.push({endpoint:Number(p.number),device_types:d.deviceTypeList,server_list:d.serverList,parts_list:d.partsList});if(Number(p.number)!==0)parts.push(p);for(const c of p.parts)await visit(c);}
 await visit(peer);report.descriptor=descriptors;assert.equal(parts.length,1);endpoint=parts[0];
 assert(!descriptors.some(d=>d.device_types.some(t=>Number(t.deviceType)===14)));
 assert(descriptors.some(d=>d.endpoint===Number(endpoint.number)&&d.device_types.some(t=>Number(t.deviceType)===43)));
 assert(endpoint.behaviors.has(FanControlClient)&&endpoint.behaviors.has(OnOffClient));
 report.fan_control_metadata=await endpoint.getStateOf(FanControlClient,['featureMap','attributeList','clusterRevision']);
 await sample('initial_off',Date.now());
 if(input.profile.id==='fan') {
  const at=await service('turn_on',{percentage:75},s=>s.state==='on'&&s.attributes.percentage===75);
  await observe('ha_on_percentage75',at);
 } else {
  let at=await service('turn_on',{},s=>s.state==='on'&&s.attributes.humidity===33);
  await observe('ha_on_target33',at);
  at=await service('set_humidity',{humidity:60},s=>s.state==='on'&&s.attributes.humidity===60);
  await observe('ha_target60',at);
 }
 const offAt=await service('turn_off',{},s=>s.state==='off');await observe('ha_off',offAt,[0.25,2]);
 report.final_ha=await state();report.status='PASS';
 report.mode_off_with_ha_on=report.samples.some(s=>s.coherence_signal.startsWith('RED_'));
 report.red_signal_samples=report.samples.filter(s=>s.coherence_signal.startsWith('RED_')).length;
} catch(e){privateError(e);report.status='FAIL';report.error=safeError(e);}
finally {
 try{if(controller)await controller.close();report.controller_closed=true;}
 catch(e){privateError(e);report.controller_closed=false;report.status='FAIL';report.cleanup_error=safeError(e);}
 report.finished_at=new Date().toISOString();save();
 console.log(JSON.stringify({profile:report.profile,status:report.status,mode_off_with_ha_on:report.mode_off_with_ha_on,red_samples:report.red_signal_samples,controller_closed:report.controller_closed}));
}
process.exitCode=report.status==='PASS'?0:1;
