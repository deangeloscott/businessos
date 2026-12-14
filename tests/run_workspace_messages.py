"""Busy messages remain explicit, durable and scoped to the destination the person chose. No model calls."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json,os,sys,tempfile,threading,time
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))


def wait(check):
    end=time.monotonic()+12
    while time.monotonic()<end:
        if check():return
        time.sleep(.02)
    raise AssertionError('The queued conversation did not settle')


def main():
    with tempfile.TemporaryDirectory(prefix='aura-message-test-') as t,patch.dict(os.environ):
        base=Path(t);root=base/'workspace';home=base/'home';home.mkdir()
        os.environ.update(BUSINESSOS_WORKSPACE=str(root),BUSINESSOS_WORKSPACE_CONFIG=str(base/'pointer.json'),AURA_STATE_DIR=str(base/'state'),USERPROFILE=str(home),HOME=str(home))
        from setup import setup
        from workspace_ui import Workspace,handler_for
        from workspace_interactions import Requests,question,answers_for
        import workspace_messages as messages
        from workspace_execution import Execution
        bid=setup(organization='Message test')['business_id']
        program="import sys,time;from pathlib import Path;p=sys.stdin.read();f=Path('received.txt');f.open('a',encoding='utf-8').write(p+'\\n');\nwhile not Path('release').exists():time.sleep(.03)\nprint('Finished selected work.')"
        app=Workspace(agent={'name':'Fixture','argv':[sys.executable,'-u','-c',program]})
        app.preferences['connection']={'kind':'configured','model':'fixture','effort':''}
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(app));threading.Thread(target=server.serve_forever,daemon=True).start()
        def call(path,data=None,expected=200):
            req=Request(f'http://127.0.0.1:{server.server_port}'+path,data=json.dumps(data).encode() if data is not None else None,
                headers={'Content-Type':'application/json','X-Aura-Token':app.token,'X-Aura-Workspace':str(root)})
            try:
                with urlopen(req,timeout=15) as response:code=response.status;value=json.load(response)
            except HTTPError as error:code=error.code;value=json.load(error)
            assert code==expected,(path,code,value);return value
        try:
            first=call('/api/chat',{'business':bid,'chat_id':'','text':'First request'},202)
            wait(lambda:(root/'received.txt').exists())
            data={'business':bid,'job_id':first['id'],'chat_id':first['chat_id'],'text':'Follow-up with explicit scope','delivery':'queue','client_id':'queued-message-1'}
            receipt=call('/api/chat/steer',data);assert receipt['status']=='queued'
            assert len(call('/api/chat/steer',data)['queue'])==1,'Double Enter queued the same message twice'
            # Independent settings can change while a request is waiting on native work.
            call('/api/preferences',{'business':bid,'model_picker':{'kind':'all','view':'all','favorites':[],'providers':[]}})
            call('/api/profile',{'text_size':15})
            (root/'release').touch()
            wait(lambda:len(app.jobs)>=2 and all(j['status']=='complete' and not j.get('queue_dispatch_pending') for j in app.jobs.values()))
            assert (root/'received.txt').read_text(encoding='utf-8').count('Follow-up with explicit scope')==1
            chat=next(c for c in app.preferences['chats'] if c['id']==first['chat_id']);assert not chat['queued_messages']
            # A changed destination or a failed request keeps the message for review, without automatic replay.
            done=max(app.jobs.values(),key=lambda j:j['created'])
            messages.enqueue(app,bid,chat,done,'Review before a different model',[],[],'changed-model-1')
            chat['model']='different';messages.flush(app,bid,chat['id'],done)
            assert chat['queued_messages'][0]['status']=='paused' and len(app.jobs)==2
            messages.change(app,bid,chat['id'],chat['queued_messages'][0]['id'],'remove')
            messages.enqueue(app,bid,chat,done,'Keep after failure',[],[],'failed-request-1')
            messages.flush(app,bid,chat['id'],{**done,'status':'error'})
            assert chat['queued_messages'][0]['status']=='paused' and len(app.jobs)==2
            messages.change(app,bid,chat['id'],chat['queued_messages'][0]['id'],'remove')
            # An unknown native acknowledgement stays uncertain; the same receipt never sends again.
            execution=Execution();execution.native_kind='configured';execution.protocol_ready=True;calls=[]
            def uncertain(text,images):calls.append(text);raise ValueError('ack lost')
            execution.steer=uncertain;app.executions[done['id']]=execution;done['status']='working'
            update={**data,'job_id':done['id'],'delivery':'now','client_id':'uncertain-native-1'}
            assert call('/api/chat/steer',update)['status']=='unconfirmed'
            assert call('/api/chat/steer',update)['status']=='unconfirmed' and len(calls)==1
            done['status']='complete'
            # Public form answers are retained; password answers never enter the display snapshot.
            requests=Requests();qs=[question('purpose','What outcome?'),{**question('secret','Native secret'),'secret':True}]
            ident=requests.add('native-question','Context',qs,lambda payload:None,lambda a:answers_for(qs,a))
            requests.answer(ident,{'purpose':['A comprehensive research library'],'secret':['do-not-store']})
            saved=json.dumps(requests.snapshot());assert 'comprehensive research library' in saved and 'do-not-store' not in saved
        finally:app.native_sessions.close();server.shutdown();server.server_close()
    print('Message delivery passed: duplicate receipts, automatic continuation once, changed destinations and errors held, unrelated settings available, unknown native sends not repeated, public answers retained without secrets.')


if __name__=='__main__':main()
