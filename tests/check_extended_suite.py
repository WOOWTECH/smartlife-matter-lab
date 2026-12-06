"""H3 extended_suite: scope, default-off, eligibility and runner logic with fakes (no device)."""
from pathlib import Path
import ast, os, re, sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import extended_suite as es

P=lambda i,e=None:{'id':i,'kind':i,'entity_id':e or ('switch.lab' if i=='switch' else 'light.'+i)}
# Default off: no scope checks, timeout unchanged, never eligible.
with patch.dict(os.environ,{}):
    os.environ.pop(es.ENV,None)
    assert es.enabled() is False and es.probe_timeout(600)==600
    assert es.validate_scope([P('climate'),P('fan')],'bridge') is False
    assert es.eligibility(P('switch'),{'checks':[]})==('skip','disabled')
with patch.dict(os.environ,{es.ENV:'false'}):
    assert es.validate_scope([P('lock')],'bridge') is False and es.probe_timeout(600)==600
with patch.dict(os.environ,{es.ENV:'maybe'}):
    try:es.enabled()
    except ValueError as e:assert str(e)=='UnknownExtendedSuiteValue'
    else:raise AssertionError
with patch.dict(os.environ,{es.ENV:'true'}):
    assert es.validate_scope([P('switch'),P('light_onoff')],'standalone') is True and es.MAX_PROFILES==2
    assert es.probe_timeout(600)==600+es.EXTRA_PROBE_SECONDS
    for profiles,topo,err in [([P('switch')],'bridge','ExtendedSuiteRequiresStandalone'),
                              ([],'standalone','ExtendedSuiteRequiresOneToTwoProfiles'),
                              ([P('switch'),P('light_onoff'),P('light_ct')],'standalone','ExtendedSuiteRequiresOneToTwoProfiles'),
                              ([P(i) for i in es.ALLOWLIST]+[P('switch')],'standalone','ExtendedSuiteRequiresOneToTwoProfiles'),
                              ([P('light_rgb')],'standalone','ExtendedSuiteProfileNotAllowListed')]:
        try:es.validate_scope(profiles,topo)
        except ValueError as e:assert str(e)==err,(str(e),err)
        else:raise AssertionError(err)
    ok={'checks':[{'name':'app_power_on','status':'PASS_HA_TRANSITION'},{'name':'app_power_off','status':'PASS_HA_TRANSITION'}]}
    assert es.eligibility(P('switch'),ok)==('run','eligible')
    assert es.eligibility(P('fan'),ok)[1]=='profile_not_allow_listed'
    bad={'checks':[{'name':'app_power_on','status':'PASS_HA_TRANSITION'},{'name':'app_power_off','status':'FAIL_TIMEOUT_30S'}]}
    assert es.eligibility(P('switch'),bad)[1]=='basic_power_control_not_passed'

class Lab:
    def __init__(s,lag=0,stuck_after=None):
        s.state='off';s.t=0.0;s.taps=0;s.ha_writes=[];s.lag=lag;s.stuck_after=stuck_after;s.n=0;s.pending=[]
    def clock(s):return s.t
    def sleep(s,x):s.t+=max(x,0.5)
    def snapshot(s):
        s.t+=0.1
        return {'ha_state':s.state,'fabric_count':1,'commissioned':True}
    def observe(s):
        s.n+=1;return None,['Dev'],{'capture':s.n,'matter_snapshot':s.snapshot()},b''
    def adb(s,*a,check=True):
        if a[:3]==('shell','input','tap'):
            s.taps+=1
            if s.stuck_after is None or s.taps<=s.stuck_after:
                s.state='off' if s.state=='on' else 'on'
            return ''
        if a[:2]==('shell','getprop'):return '1\n'
        return ''
    def ha(s,service,body):s.ha_writes.append((service,body));s.state='off'
lab=Lab()
suite=es.run(P('switch'),'Dev',lab.observe,lambda r,l,i:{'point':[1,2]},lab.adb,lab.snapshot,lab.ha,
             lambda:{'status':'restarted_preserving_identity'},lambda:{'new_pid':'2'},sleep=lab.sleep,clock=lab.clock)
assert suite['status']=='HA_SIDE_PASS_REQUIRES_VISUAL_REVIEW',suite.get('error')
assert [c['name'] for c in suite['checks']]==['repeat_10','after_app_relaunch','after_hub_restart','interleaving_6']
assert len(suite['repetition'])==10 and all(o['ha_api_write'] is False for o in suite['repetition'])
assert all(o['app_visual_state']=='requires_review' for o in suite['repetition'])
assert len(suite['interleaving'])==6 and all(w[0]=='switch.turn_off' and w[1]=={'entity_id':'switch.lab'} for w in lab.ha_writes)
# App command stops reaching HA after 3 taps -> FAIL recorded, no crash, no HA write used to mask it.
lab=Lab(stuck_after=3)
suite=es.run(P('light_onoff'),'Dev',lab.observe,lambda r,l,i:{'point':[1,2]},lab.adb,lab.snapshot,lab.ha,
             lambda:{},lambda:{},sleep=lab.sleep,clock=lab.clock)
assert suite['checks'][0]=={'name':'repeat_10','status':'FAIL_3_OF_10','passed':3,'required':10}
assert suite['status'] in ('FAIL','FAIL_OR_REVIEW_REQUIRED')
assert suite['repetition'][-1]['status']=='FAIL_TIMEOUT_30S'
# Control missing -> explicit FAIL, not guessed.
lab=Lab()
suite=es.run(P('light_ct'),'Dev',lab.observe,lambda r,l,i:None,lab.adb,lab.snapshot,lab.ha,
             lambda:{},lambda:{},sleep=lab.sleep,clock=lab.clock)
assert suite['repetition'][0]['status']=='FAIL_CONTROL_NOT_IDENTIFIED' and lab.taps==0 and suite['status']=='FAIL'
# Relaunch error is captured as FAIL_OR_REVIEW_REQUIRED.
def boom():raise RuntimeError('ExtendedRelaunchUnknownUI')
lab=Lab()
suite=es.run(P('switch'),'Dev',lab.observe,lambda r,l,i:{'point':[1,2]},lab.adb,lab.snapshot,lab.ha,
             lambda:{},boom,sleep=lab.sleep,clock=lab.clock)
assert suite['status']=='FAIL_OR_REVIEW_REQUIRED' and suite['error']=='ExtendedRelaunchUnknownUI'

# Wiring is opt-in in callers.
tc=(ROOT/'scripts/smartlife_type_control.py').read_text(); ast.parse(tc)
assert "decision, reason = extended_suite.eligibility(profile, data)" in tc and "if decision == 'run':" in tc
rb=(ROOT/'scripts/run_entity_app_batch.py').read_text(); ast.parse(rb)
assert "timeout=extended_suite.probe_timeout(600)" in rb and "if extended_suite.enabled():" in rb
assert "if selected_extended else {}" in rb
wf=(ROOT/'.github/workflows/entity-types.yml').read_text()
block=re.search(r"\n      extended_suite:\n((?:        .*\n)+)",wf)
assert block and 'type: boolean' in block.group(1) and 'default: false' in block.group(1)
assert 'SMARTLIFE_EXTENDED_SUITE: ${{ inputs.extended_suite }}' in wf
print('PASS extended_suite default-off, scope, eligibility, fake-lab runner outcomes and opt-in wiring')
