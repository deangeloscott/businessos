"""Native process/session state survives ordinary messages; no inference."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json,os,sys,tempfile,threading,time
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))

FIXTURE=r'''
import json,sys,os
kind=sys.argv[1];turn=0;approved=False;initializations=0;named=False
def emit(v):print(json.dumps(v),flush=True)
def finish():
 text=f'Turn {turn}, native PID {os.getpid()}, permission {approved}'
 if kind=='codex':
  emit({'method':'item/completed','params':{'threadId':'native','item':{'type':'agentMessage','id':str(turn),'text':text}}})
  emit({'method':'turn/completed','params':{'threadId':'native','turn':{'id':str(turn),'status':'completed'}}})
 elif kind=='claude':emit({'type':'result','session_id':'native','result':text})
 else:
  emit({'type':'message_end','message':{'role':'assistant','content':[{'type':'text','text':text}]}})
  emit({'type':'session_settled'})
for line in sys.stdin:
 m=json.loads(line);op=m.get('method');typ=m.get('type');i=m.get('id')
 if kind=='codex':
  if op=='initialize':
   initializations+=1;assert initializations==1;emit({'id':i,'result':{}})
  elif op=='account/read':emit({'id':i,'result':{'account':{'type':'chatgpt'}}})
  elif op=='config/read':emit({'id':i,'result':{'config':{'model_provider':'openai'}}})
  elif op=='thread/start':
   assert m['params']['developerInstructions']=='Fixture guidance'
   emit({'id':i,'result':{'thread':{'id':'native'}}})
  elif op=='thread/name/set':
   assert m['params']=={'threadId':'native','name':'Message 1'}
   named=True;emit({'id':i,'result':{}})
  elif op=='thread/resume':raise AssertionError('A live native thread must not be reloaded between messages')
  elif op=='turn/start':
   assert named
   turn+=1;emit({'id':i,'result':{'turn':{'id':str(turn)}}})
   if approved:finish()
   else:emit({'id':'approval','method':'item/commandExecution/requestApproval','params':{'threadId':'native','availableDecisions':['acceptForSession','decline']}})
  elif op=='thread/backgroundTerminals/list':emit({'id':i,'result':{'data':[]}})
  elif i=='approval':assert m['result']['decision']=='acceptForSession';approved=True;finish()
 elif kind=='claude':
  if typ=='control_request':
   initializations+=1;assert initializations==1;emit({'type':'control_response','response':{'subtype':'success','request_id':m['request_id'],'response':{}}})
  elif typ=='user':
   turn+=1
   if approved:finish()
   else:emit({'type':'control_request','request_id':'approval','request':{'subtype':'can_use_tool','tool_name':'Bash','input':{'command':'work'}}})
  elif typ=='control_response':assert m['response']['response']['behavior']=='allow';approved=True;finish()
 else:
  if typ=='get_state':
   emit({'type':'agent_settled'})
   emit({'type':'response','id':i,'success':True,'data':{'sessionId':'native','isStreaming':False}})
  elif typ=='prompt':
   turn+=1
   if approved:finish()
   else:emit({'type':'extension_ui_request','id':'approval','method':'confirm','message':'Continue?'})
  elif typ=='extension_ui_response':assert m['confirmed'];approved=True;finish()
  elif typ=='fixture-cache':emit({'type':'cache_warming_end','outcome':'hit','usage':{'cacheRead':100}})
  elif typ=='compact':assert m.get('customInstructions')=='Preserve decisions';emit({'type':'response','id':i,'success':True,'data':{}})
'''

def wait(check):
    end=time.monotonic()+8
    while time.monotonic()<end:
        if check():return
        time.sleep(.01)
    raise AssertionError('Native session fixture timed out')

def main():
    from workspace_native_sessions import Sessions
    from workspace_execution import Execution
    import workspace_codex,workspace_agents
    with tempfile.TemporaryDirectory(prefix='aura-live-session-') as td:
        root=Path(td);fixture=root/'native.py';fixture.write_text(FIXTURE,encoding='utf-8')
        for kind in ('codex','claude','pi','omp'):
            sessions=Sessions();key=(str(root),'studio',kind);updates=[]
            elapsed=[0]
            clock=patch('workspace_native_io.time',SimpleNamespace(monotonic=lambda:time.monotonic()+elapsed[0],time=time.time))
            clock.start()
            def request(number,native_id=None,text=None,access='signin' if kind=='codex' else ''):
                text=text or 'Message '+str(number)
                execution=Execution();execution.interactive=True;execution.connection={'billing_access':access};result={}
                execution.aura_title=text;execution.aura_instructions='Fixture guidance'
                argv=[sys.executable,'-u',str(fixture),kind,'exec' if kind=='codex' else '--print']
                def update(**v):updates.append(v)
                def launch():
                    return workspace_codex.run(argv,root,text,native_id,'fixture','',update,dict(os.environ),execution) if kind=='codex' else workspace_agents.run(argv,kind,root,dict(os.environ),text,native_id,'fixture','',update,execution)
                def run():
                    try:result.update(sessions.run(key,{'kind':kind,'billing_access':access},text,native_id,execution,update,launch,root))
                    except Exception as error:result['error']=error
                worker=threading.Thread(target=run);worker.start()
                return execution,result,worker
            try:
                first,result,worker=request(1)
                wait(lambda:first.requests.snapshot() or not worker.is_alive())
                assert worker.is_alive(),result
                assert not sessions.release_idle(key),'Pending native work was closed'
                q=next(r for r in first.requests.snapshot() if r['status']=='pending')
                answers={'decision':['Approve for this session']} if kind=='codex' else {'decision':['Approve once']} if kind=='claude' else {'answer':['Yes']}
                first.requests.answer(q['id'],answers);worker.join(8)
                assert not worker.is_alive() and 'error' not in result,result
                pid=first.process.pid;assert first.process.poll() is None and sessions.owns_idle(key)
                elapsed[0]=60  # an old connection still gets a fresh handshake deadline for a new request
                second,result2,worker2=request(2,result['native_id']);worker2.join(8)
                assert not worker2.is_alive() and 'error' not in result2,result2
                assert second.process.pid==pid and first.requests is second.requests
                assert result2['reply']==f'Turn 2, native PID {pid}, permission True'
                first.stop();assert second.process.poll() is None,'An old request stopped the reused native conversation'
                second.requests.add('late-input','Late native question',q['questions'],lambda value:None,lambda value:{})
                assert sessions.busy() and not sessions.release_idle(key),'An idle native question must keep the connection and delay updates'
                second.requests.resolve('late-input');assert not sessions.busy()
                if kind in {'pi','omp'}:
                    third,result3,worker3=request(3,result['native_id'],'/compact Preserve decisions');worker3.join(8)
                    assert not worker3.is_alive() and 'error' not in result3,result3
                    assert result3['reply']=='Conversation compacted.' and third.process.pid==pid
                    session=sessions.items[key];session.last_activity=time.monotonic()-601;old=session.last_activity
                    second.process.stdin.write(json.dumps({'type':'fixture-cache'})+'\n');second.process.stdin.flush()
                    wait(lambda:any(u.get('native_maintenance',{}).get('type')=='cache_warming_end' for u in updates))
                    assert session.last_activity==old,'Native warming reset the inactivity timer'
                assert sessions.release_idle(key) and second.process.poll() is not None and key not in sessions.items
                if kind=='codex':
                    wrong,result3,worker3=request(3,access='api');worker3.join(8)
                    assert not worker3.is_alive() and 'Codex is now signed in to ChatGPT' in str(result3.get('error'))
                    assert not wrong.requests.snapshot(), 'Codex started work on a different billing route'
            finally:sessions.close();clock.stop()
    print('Native sessions passed: two messages, one process/initialization, retained native grants, scoped stale Stop and clean shutdown across Codex/Claude/Pi/OMP.')

if __name__=='__main__':main()
