"""Archive/recovery parity and chat-scoped native permissions, without a model request."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def main():
    from setup import setup
    from workspace_ui import Workspace, handler_for
    import workspace_ui, workspace_goals as goals, workspace_organization as organization, workspace_permissions as permissions
    with tempfile.TemporaryDirectory(prefix='aura-archive-') as temp, patch.dict(os.environ):
        base = Path(temp); root = base / 'workspace'
        os.environ.update(BUSINESSOS_WORKSPACE=str(root), BUSINESSOS_WORKSPACE_CONFIG=str(base/'pointer.json'), AURA_STATE_DIR=str(base/'state'))
        bid = setup(organization='Archive studio')['business_id']
        app = Workspace(agent={'name':'Fixture','argv':[sys.executable]})
        app.preferences['chats'].append({'id':'archived','business_id':bid,'title':'Earlier work','agent':'configured','status':'complete','archived':True,'updated':10})
        app.preferences['chats'].append({'id':'other','business_id':'other','title':'Private elsewhere','archived':True,'updated':50})
        app.preferences['chats'].append({'id':'other-workspace','business_id':bid,'workspace':str(base/'another-workspace'),'title':'Same business ID elsewhere','archived':True,'updated':50})
        goal = goals.save(bid, {'name':'Return to this goal','target':'Useful work','horizon':'This quarter','status':'active'})
        goals.remove(bid, goal['id']); app.save_preferences()
        ident = 'a'*32; recovery_root=base/'AURA Recovery'; copy=recovery_root/('Original-'+ident[:8]);copy.mkdir(parents=True);(copy/'kept.txt').write_text('Keep this work')
        record=organization._root(app.settings_file.parent)/'recovery'/(ident+'.json');record.parent.mkdir(parents=True,exist_ok=True)
        record.write_text(json.dumps({'id':ident,'original':str(base/'Original'),'path':str(copy),'recovery_root':str(recovery_root),'destination':str(root),'status':'available','retired':20,'days':0,'expires':None}))
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(app));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
        def call(path,data=None,status=200):
            try:
                with urlopen(Request(url+path,data=json.dumps(data).encode() if data is not None else None,headers={'X-Aura-Token':app.token,'X-Aura-Workspace':str(root),'Content-Type':'application/json'})) as response:
                    assert response.status==status;return json.load(response)
            except HTTPError as error:
                assert error.code==status,(error.code,error.read());return json.load(error)
        try:
            favorite_keys=['workflow:fixture','file:attachments/'+bid+'/work/日本語.md','file:asset/ast_stable']
            call('/api/preferences',{'business':bid,'library':{'favorites':favorite_keys,'recent':[]}})
            assert call('/api/state?business='+bid)['library_preferences']['favorites']==favorite_keys
            call('/api/preferences',{'business':bid,'library':{'favorites':['file:bad\npath'],'recent':[]}},400)
            assert call('/api/state?business='+bid)['library_preferences']['favorites']==favorite_keys
            listed=call('/api/archive?business='+bid)['items'];assert {i['kind'] for i in listed}=={'chat','goal','recovery'} and 'other' not in {i['id'] for i in listed}
            with patch('workspace_history.inventory',side_effect=PermissionError('Unreadable history')):
                partial=call('/api/archive?business='+bid)
                assert partial['items']==listed and partial['notes'],'A history read failure must not hide the available archive'
            def cli(*args):
                args=list(args)
                if '--id' in args:
                    at=args.index('--id');args[at:at+2]=['--id='+args[at+1]]
                result=subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts/workspace_archive.py'),*args,'--workspace',str(root),'--business-id',bid,'--url',url,'--json'],capture_output=True,text=True,encoding='utf-8')
                assert result.returncode==0,result.stderr
                return json.loads(result.stdout)
            assert cli('list')['items']==listed
            call('/api/archive',{'business':bid,'kind':'chat','id':'other-workspace','action':'restore'},400)
            cli('restore','--kind','chat','--id','archived');assert not app.preferences['chats'][0]['archived']
            cli('restore','--kind','goal','--id',goal['id']);assert not goals.deleted(goals.find(bid,goal['id']))
            finished=goals.save(bid,{'name':'Delivered outcome','status':'completed'});goals.remove(bid,finished['id'])
            trashed=next(i for i in cli('list')['items'] if i['id']==finished['id']);assert trashed['state']=='deleted' and trashed['previous_status']=='completed' and trashed['action']=='Restore as completed'
            cli('restore','--kind','goal','--id',finished['id']);assert goals.find(bid,finished['id'])['status']=='completed'
            cli('restore','--kind','recovery','--id',ident);assert (base/'Original'/'kept.txt').read_text()=='Keep this work' and not copy.exists()
            assert call('/api/archive?business='+bid)['items']==[]
            # One lifecycle across UI/API and CLI; archiving keeps native links and files.
            import workspace_assistants as agents,workspace_collections as collections
            from _common import object_index
            from remember import remember
            from forget import forget
            agent=app.assistants(bid,{'name':'Research partner','instructions':'Use the actual sources','task_ids':['native-task']})['items'][0]
            cli('archive','--kind','agent','--id',agent['id'])
            assert not app.assistants(bid)['items']
            app.assistants(bid,{'name':'Another partner'})
            assert agents.profiles(app.preferences,bid,True)[0]['task_ids']==['native-task']
            cli('restore','--kind','agent','--id',agent['id'])
            assert agents.find(app.preferences,bid,agent['id'])['instructions']=='Use the actual sources'
            saved=root/'attachments'/bid/'work'/'useful.md';saved.parent.mkdir(parents=True,exist_ok=True);saved.write_text('Useful output',encoding='utf-8')
            relative=saved.relative_to(root).as_posix()
            import workspace_projects as projects
            project=projects.change(bid,{'name':'Launch','folder':str(saved.parent)})['project']
            projects.change(bid,{'id':project['id'],'action':'link','reference':{'kind':'file','id':relative}})
            cli('archive','--kind','file','--id',relative)
            archived=next(i for i in cli('list')['items'] if i['kind']=='file')
            assert saved.read_text()=='Useful output' and all(f['name']!='useful.md' for f in workspace_ui.files(bid)['items'])
            assert all(r['ref']!=archived['id'] for r in workspace_ui.records(bid)[0])
            assert not app.file_inventory(bid,{'project':project['id']})['items'],'Linked project folders must not reintroduce archived files'
            assert not projects.resources(app,bid,project['id'])['items'],'Archive preserves links without showing them as current work'
            from workspace_context import resolve
            assert resolve(app,bid,[{'kind':'record','id':archived['id']}])['references'], 'Explicit selected references remain readable'
            cli('restore','--kind','file','--id',archived['id'])
            assert any(f['name']=='useful.md' for f in workspace_ui.files(bid)['items'])
            assert projects.resources(app,bid,project['id'])['items'],'Restore returns the same project association'
            collection=collections.create(bid,{'key':'shortlist','name':'Shortlist','purpose':'Keep useful findings current'})
            cli('archive','--kind','collection','--id',collection['id'])
            assert not collections.inventory(bid)['items']
            collections.configure(bid,collection['id'],{'name':'Useful shortlist','revision':collections.revision(collections.read(bid,collection['id']))})
            assert not collections.inventory(bid)['items'],'A producer must not silently unarchive a collection'
            cli('restore','--kind','collection','--id',collection['asset_id'])
            assert collections.inventory(bid)['items'][0]['name']=='Useful shortlist'
            source=remember(bid,{'objects':[{'object_type':'SourceRecord','content':{'source_type':'user','source_reference':'A useful note','retrieved_at':'2026-11-07T12:00:00Z','access_scope':'organization'}}]})['objects'][0]['id']
            original=object_index(bid)[source][0]
            with patch.object(app,'running_jobs',return_value=[{'id':'busy','business_id':bid,'chat_id':'working'}]):
                cli('archive','--kind','record','--id',source)
            from workspace_goals import discoverable
            assert not discoverable(object_index(bid)[source][0])
            cli('restore','--kind','record','--id',source)
            original=object_index(bid)[source][0]
            deleted=forget(bid,source);assert source not in object_index(bid)
            cli('restore','--kind','deleted-file','--id',deleted['recovery_id'])
            assert object_index(bid)[source][0]==original,'Restoration preserves canonical identity and original meaning'
            assert not cli('list')['items']
            import workspace_history
            draft=root/'attachments'/bid/'work'/'notes.md';draft.write_text('Useful working notes',encoding='utf-8')
            workspace_history.capture(draft,bid,'Observed native work');draft.unlink()
            recovery=next(i for i in cli('list')['items'] if i['kind']=='file-version')
            assert recovery['state']=='recovery','Missing does not establish why a native file disappeared'
            cli('restore','--kind','file-version','--id',recovery['id'])
            assert draft.read_text()=='Useful working notes'
            call('/api/archive',{'business':bid,'kind':'record','id':next(o['id'] for o,p in object_index(bid).values() if o['object_type']=='Business'),'action':'archive'},400)
            assert permissions.arguments('antigravity','native')==[]
            assert permissions.arguments('antigravity','full')==['--dangerously-skip-permissions']
            assert json.loads(permissions.arguments('antigravity','review')[1])['toolPermission']=='request-review'
            assert permissions.describe('pi')['choices'][0]['id']=='native' and len(permissions.choices('pi'))==1
            assert all(c['description'] and c['unrestricted']==(c['id'] in permissions.FULL_ACCESS_MODES) for kind in permissions.MODES for c in permissions.choices(kind))
            app.connection_kind='antigravity';app.preferences['connection']={'kind':'antigravity','model':'fixture','effort':''};app.preferences['harness_permissions']={'antigravity':'plan'}
            observed=[]
            def run(command,kind,cwd,env,prompt,native_id,model,effort,update,execution):
                observed.append(execution.permission);return {'reply':'Useful result','usage':{}}
            with patch.object(workspace_ui.workspace_agents,'run',side_effect=run):
                for override,expected in [('full','full'),(None,'plan')]:
                    payload={'business':bid,'chat_id':'','text':'Do useful work'}
                    if override is not None:payload['permission_mode']=override
                    job=call('/api/chat',payload,202);deadline=time.monotonic()+10
                    while app.jobs[job['id']]['status']=='working' and time.monotonic()<deadline:time.sleep(.02)
                    assert app.jobs[job['id']]['status']=='complete',app.jobs[job['id']]
                    assert observed[-1]==expected and app.preferences['harness_permissions']['antigravity']=='plan'
                def permission_cli(*args):
                    result=subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts/workspace_permissions.py'),'--app','antigravity','--business-id',bid,'--workspace',str(root),'--url',url,'--chat',job['chat_id'],*args],capture_output=True,text=True,encoding='utf-8',check=True)
                    return json.loads(result.stdout)
                permission_cli('--save','--mode','review')
                assert permission_cli('--current')['override']=='review' and app.preferences['harness_permissions']['antigravity']=='plan'
                permission_cli('--save','--mode','inherit');assert permission_cli('--current')['mode']=='plan'
                before=len(app.preferences['chats']);call('/api/chat',{'business':bid,'chat_id':'','text':'Do work','permission_mode':'invented'},400);assert len(app.preferences['chats'])==before
            native=base/'antigravity_fixture.py'
            native.write_text("import sys,json;assert '--input-format' in sys.argv and 'stream-json' in sys.argv;assert '--print' not in sys.argv;assert '--mode' in sys.argv and 'plan' in sys.argv;sys.stdin.read();print('Permission required for tool command(git): denied in headless mode',file=sys.stderr);print(json.dumps({'event':'result','result':{'conversation_id':'native-fixture','status':'SUCCESS','response':'Read-only findings'}}))",encoding='utf-8')
            updates=[]
            from workspace_execution import Execution
            execution=Execution();execution.permission='plan';execution.interactive=False
            result=workspace_ui.workspace_agents.run([sys.executable,str(native),'--print'],'antigravity',root,dict(os.environ),'Read useful context',None,'fixture','',lambda **values:updates.append(values),execution)
            assert result['reply']=='Read-only findings' and any('permission_warning' in values for values in updates),'A successful reply must not hide native approval denials'
            print('Archive and permissions passed: shared API/CLI restore, business isolation, recovery contents, draft-only overrides, inherited defaults, and native Antigravity flags.')
        finally:
            server.shutdown();server.server_close()


if __name__=='__main__':main()
