"""Native queue ownership, removal, turn races and aggregate usage; no inference."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json,os,sys,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))

FIXTURE=r'''
import json,sys
kind=sys.argv[1];queue=[];turn=1
def emit(v):print(json.dumps(v),flush=True)
def event(method,params):emit({'jsonrpc':'2.0','method':method,'params':params})
def hevent(typ,p):event('event',{'session_id':'native','type':typ,'execution_generation':turn,'payload':p})
def complete():
 if kind=='codex':
  event('item/completed',{'threadId':'native','item':{'id':'reply-'+str(turn),'type':'agentMessage','text':'Reply '+str(turn)}})
  event('thread/tokenUsage/updated',{'threadId':'native','tokenUsage':{'last':{'inputTokens':10*turn,'outputTokens':3*turn},'total':{'inputTokens':10 if turn==1 else 30,'outputTokens':3 if turn==1 else 9}}})
  event('turn/completed',{'threadId':'native','turn':{'id':'turn-'+str(turn),'status':'completed'}})
 else:hevent('message.complete',{'status':'complete','text':'Reply '+str(turn),'usage':{'input':10 if turn==1 else 30,'output':3 if turn==1 else 9}})
def drain():
 global turn
 complete()
 while queue:
  row=queue.pop(0);turn+=1
  if kind=='codex':
   event('turn/started',{'threadId':'native','turn':{'id':'turn-'+str(turn)}})
   event('item/started',{'threadId':'native','item':{'type':'userMessage','id':'native-user','clientId':row['client_id']}})
  else:event('event',{'session_id':'native','type':'message.start','execution_generation':turn,'admission_id':row['id'],'payload':{'turn_id':'turn-'+str(turn)}})
  complete()
 if kind=='hermes':hevent('session.info',{'pending':[],'execution_generation':turn})
if kind=='hermes':hevent('gateway.ready',{})
for line in sys.stdin:
 m=json.loads(line);op=m.get('method');p=m.get('params') or {};i=m.get('id')
 def reply(v):emit({'id':i,'result':v})
 if op in {'initialize','client.capabilities'}:reply({})
 elif op=='runtime.describe':reply({'capabilities':['durable-admission-v1']})
 elif op=='model.options':reply({})
 elif op in {'thread/start','session.create'}:reply({'thread':{'id':'native'}} if kind=='codex' else {'session_id':'native','stored_session_id':'native','execution_generation':0})
 elif op=='thread/queue/list':reply({'data':queue,'nextCursor':None})
 elif op=='commands.catalog':reply({'pairs':[]})
 elif op=='session.control.read':reply({'control':{'goal':None}})
 elif op in {'turn/start','prompt.submit'} and not p.get('queued'):
  reply({'turn':{'id':'turn-1'}} if kind=='codex' else {})
  if kind=='codex':event('turn/started',{'threadId':'native','turn':{'id':'turn-1'}})
  else:hevent('message.start',{'turn_id':'turn-1'})
 elif op=='thread/queue/add' or op=='prompt.submit' and p.get('queued'):
  ident='native-'+str(len(queue)+1)
  row={'id':ident,'input':p['input'],'client_id':p['clientUserMessageId']} if kind=='codex' else {'id':ident,'text':p['text']}
  queue.append(row)
  reply({'queuedSubmission':row} if kind=='codex' else {'admission_id':ident,'status':'queued'})
  if kind=='hermes':hevent('session.info',{'pending':[{'admission_id':r['id'],'status':'queued','text':r['text']} for r in queue]})
 elif op in {'thread/queue/delete','prompt.cancel'}:
  ident=p.get('queuedSubmissionId') or p.get('admission_id');queue[:]=[r for r in queue if r['id']!=ident]
  reply({'deleted':True} if kind=='codex' else {'outcome':'cancelled'})
 elif op in {'turn/steer','session.steer'}:
  if kind=='hermes':assert p['execution_generation']==1
  reply({} if kind=='codex' else {'status':'queued'});drain()
 elif op=='thread/backgroundTerminals/list':reply({'data':[]})
'''


def main():
 from workspace_execution import Execution
 import workspace_hermes,workspace_native_io
 for kind in ('codex','hermes'):
  with tempfile.TemporaryDirectory(prefix='aura-native-queue-') as td:
   root=Path(td);script=root/'fixture.py';script.write_text(FIXTURE,encoding='utf-8');execution=Execution();execution.interactive=True;updates=[];result={}
   command=[sys.executable,'-u',str(script),kind]
   if kind=='hermes':execution.native_options={'gateway_argv':command}
   def run():
    try:
     fn=(lambda:workspace_hermes.run([],root,dict(os.environ),'Work',None,'','',lambda **v:updates.append(v),execution)) if kind=='hermes' else (lambda:workspace_native_io.codex_run(command,root,'Work',None,'','',lambda **v:updates.append(v),dict(os.environ),execution))
     with patch('workspace_codex.base_command',side_effect=lambda c:c):result.update(fn())
    except Exception as error:result['error']=error
   worker=threading.Thread(target=run);worker.start();end=time.monotonic()+8
   while not execution.follow_up and worker.is_alive() and time.monotonic()<end:time.sleep(.01)
   assert execution.follow_up,(kind,result)
   assert execution.follow_up('Next',client_id='receipt-one')['queue_id']=='native-1'
   assert execution.follow_up('Remove',client_id='receipt-two')['queue_id']=='native-2'
   execution.queue_remove('native-2')
   assert len(execution.queued_inputs)==1
   execution.steer('Release')
   worker.join(10)
   if worker.is_alive():execution.stop();worker.join(6)
   assert not worker.is_alive() and 'error' not in result,(kind,result)
   assert result['reply']=='Reply 2',(kind,result)
   assert result['usage']['input_tokens']==30 and result['usage']['output_tokens']==9,(kind,result)
   assert any(r.get('native_reply',{}).get('text')=='Reply 1' for r in updates),('First reply lost',kind,updates)
   assert not execution.queued_inputs,(kind,execution.queued_inputs)
 print('Native queues passed: one native owner, exact receipt IDs, removal, queued turn continuation, retained replies and usage across turns for Codex/Hermes.')


if __name__=='__main__':main()
