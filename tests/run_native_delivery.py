"""Native steering acknowledgements, follow-up ownership and named OMP accounts without inference."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json,os,sys,tempfile,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from workspace_execution import Execution
from workspace_agents import run
from workspace_acp import run as acp_run
from unittest.mock import patch

OMP=r'''
import json,sys
queue=[];pinned=False
def emit(v):print(json.dumps(v),flush=True)
for line in sys.stdin:
 m=json.loads(line);t=m.get('type');i=m.get('id');data={}
 if t=='get_state':data={'sessionId':'native-delivery','model':{'provider':'anthropic'},'isStreaming':False}
 elif t=='get_logout_accounts':data={'accounts':[{'credentialId':7,'type':'oauth','label':'Named Claude'}]}
 elif t=='get_commands':data={'commands':[{'name':'session'}]}
 elif t=='prompt':
  if m['message'].startswith('/session pin '):
   assert m['message']=='/session pin OAuth credential #7';pinned=True
   emit({'type':'command_output','text':'Pinned Named Claude to this session for Anthropic.'});data={'agentInvoked':False}
  else:
   assert pinned,'Inference began before the native account was confirmed'
   emit({'type':'message_start','message':{'role':'assistant'}})
 elif t=='follow_up':
  queue.append(m['message']);emit({'type':'queue_update','steering':[],'followUp':queue[:]})
 elif t=='remove_queued_message':
  assert m['queue']=='followUp';queue.remove(m['message']);data={'removed':True}
  emit({'type':'queue_update','steering':[],'followUp':queue[:]})
 elif t=='steer':
  emit({'type':'response','id':i,'success':True})
  emit({'type':'message_end','message':{'role':'assistant','content':[{'type':'text','text':'Applied clarification.'}]}})
  emit({'type':'agent_settled'});continue
 emit({'type':'response','id':i,'success':True,'data':data})
'''
ACP=r'''
import json,sys
def emit(v):print(json.dumps({'jsonrpc':'2.0',**v}),flush=True)
for line in sys.stdin:
 m=json.loads(line);t=m.get('method');i=m.get('id');p=m.get('params') or {}
 if t=='initialize':emit({'id':i,'result':{'protocolVersion':1,'agentCapabilities':{}}})
 elif t=='session/new':emit({'id':i,'result':{'sessionId':'native-acp'}})
 elif t=='session/prompt':
  if i=='aura-prompt':emit({'method':'session/update','params':{'sessionId':'native-acp','update':{'sessionUpdate':'agent_message_chunk','content':{'type':'text','text':'Working. '}}}})
  else:
   emit({'id':i,'result':{'stopReason':'end_turn'}})
   emit({'method':'session/update','params':{'sessionId':'native-acp','update':{'sessionUpdate':'agent_message_chunk','content':{'type':'text','text':'Clarification received.'}}}})
 elif t=='session/cancel':emit({'id':'aura-prompt','result':{'stopReason':'cancelled'}})
'''


def wait(check):
    end=time.monotonic()+8
    while time.monotonic()<end:
        if check():return
        time.sleep(.01)
    raise AssertionError('Native delivery did not reach the expected state')


def main():
    with tempfile.TemporaryDirectory(prefix='aura-native-delivery-') as t:
        root=Path(t);script=root/'native.py';script.write_text(OMP)
        execution=Execution();execution.interactive=True;execution.connection={'native_account':'anthropic:7'};out={};updates=[]
        def work():
            try:out.update(run([sys.executable,'-u',str(script)],'omp',root,dict(os.environ),'Work',None,'','',lambda **v:updates.append(v),execution))
            except Exception as e:out['error']=type(e).__name__+': '+str(e)
        worker=threading.Thread(target=work);worker.start()
        try:
            wait(lambda:execution.follow_up and any(v.get('native_controls',{}).get('follow_up') for v in updates))
            execution.follow_up('After this reply')
            wait(lambda:any(v.get('native_queue',{}).get('followUp')==['After this reply'] for v in updates))
            execution.queue_remove('After this reply');execution.steer('Clarify the current work')
            worker.join(8);assert not worker.is_alive() and out.get('reply')=='Applied clarification.',out
            assert any(v.get('usage_account',{}).get('name')=='Named Claude' and v['usage_account']['id']=='omp:anthropic:7' for v in updates),'Native account identity was lost before usage recording'
        finally:execution._force_stop();worker.join(3)
        script.write_text(ACP);execution=Execution();out={};updates=[]
        def work_acp():
            try:out.update(acp_run([sys.executable,'-u',str(script)],'antigravity',root,dict(os.environ),'Work',None,'','',lambda **v:updates.append(v),execution))
            except Exception as e:out['error']=type(e).__name__+': '+str(e)
        worker=threading.Thread(target=work_acp);worker.start()
        try:
            wait(lambda:execution.steer is not None)
            execution.steer('Clarification')
            assert worker.is_alive(),'A steering acknowledgement ended the original request'
            execution.interrupt();worker.join(8)
            assert not worker.is_alive() and out.get('error','').startswith('Stopped:') and any('Clarification received.' in v.get('reply','') for v in updates),out
        finally:execution._force_stop();worker.join(3)
    print('Native delivery passed: OMP confirms its named account before work, owns and removes follow-ups; Antigravity steering acknowledgements do not end the original request.')
    # Dictation uses a separate native speech session, never a model turn or another window's capture.
    import workspace_voice as voice
    class Host:
        def __init__(self,*a,**kw):self.calls=[];self.closed=False
        def call(self,op,**kw):self.calls.append(op);return {'text':'Draft from native dictation'} if op=='dictation_stop' else {}
        def close(self):self.closed=True
    class App:
        lock=threading.RLock();workspace_path=ROOT
        def native_choice(self,kind):return {'argv':['omp']}
        def agent_environment(self,choice):return {}
    with patch('workspace_agents.Metadata',Host),patch('workspace_native_accounts.omp_pins',return_value=True),patch('workspace_voice.omp_status',return_value={'ready':True}):
        started=voice.action(App(),{'action':'start'});host=voice.capture['host']
        try:
            try:voice.action(App(),{'action':'stop','id':'another-window'});raise AssertionError('Another window stopped dictation')
            except ValueError:pass
            assert voice.action(App(),{'action':'stop','id':started['id']})['text']=='Draft from native dictation'
            assert host.closed and host.calls==['dictation_start','dictation_stop'] and voice.capture is None
        finally:voice.close()
    print('Native dictation passed: speech commands only, capture ownership, retained text and microphone cleanup.')


if __name__=='__main__':main()
