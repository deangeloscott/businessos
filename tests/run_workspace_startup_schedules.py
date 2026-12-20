"""Verify opt-in login launch and read-only discovery of real scheduler formats."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
from pathlib import Path
from http.server import ThreadingHTTPServer
import json
import os
import plistlib
import sys
import tempfile
import threading
import subprocess
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))


def check_unattended(bid,app,execute):
    """The scheduler and app are stubbed by the caller. Saves and edits use the real helpers."""
    import workspace_os_schedules as computer,workspace_schedules as schedules
    import workspace_collections as collections,workspace_projects as projects,workspace_views as views
    from _common import workspace_root
    import io,contextlib
    first,other='https://example.org/first','https://example.org/other'
    cid=collections.create(bid,{'key':'watch','name':'Watch','source_refs':[first,other]})['id']
    with patch.object(sys,'argv',['scheduler','create','--business-id',bid,'--app','claude','--collection',cid,
                                  '--name','Watch','--when','daily 08:00']),contextlib.redirect_stdout(io.StringIO()):
        computer.main()
    task=next(t for t in computer.definitions() if t['name']=='Watch')
    ident=task['id'];key=schedules.task_id('claude','computer',ident)
    assert projects.binding(bid,'task',key)['collection_id']==cid
    projects.bind(bid,'task',ident,collection=cid)  # an older CLI link alongside a UI link
    assert [r['id'] for r in views.running(app,bid,collection_id=cid)['items']]==[key]
    row=next(t for t in schedules.inventory()['items'] if t['id']==key)
    app.sync_task_links(bid,[row])
    assert not projects.binding(bid,'task',ident)
    foreign=dict(row,id='wrong',workspace=[str(workspace_root().parent/'other')])
    app.sync_task_links(bid,[foreign])
    assert not projects.binding(bid,'task','wrong')
    for status in ('delivery_failed','blocked_config','interrupted'):
        assert views._health(dict(row,status='active',last_run=time.time(),last_status=status))[0]=='failed'

    def check(*args):
        if args[5]:raise RuntimeError('Follow-up failed')
        producer=json.loads(args[3]['AURA_PRODUCER'])
        collections.apply(bid,cid,{'revision':collections.revision(collections.read(bid,cid)),
            'run_id':producer['run_id'],'coverage':{'checked':[first]}})
        return {'reply':'First part','native_id':'session','usage':{'cost_usd':0.42}}
    execute.side_effect=check
    computer.run(ident)
    last=computer.runs(ident)[-1]
    assert last['status']=='needs attention' and 'Follow-up failed' in last['error'] and last['coverage']=='partial'
    execute.reset_mock();execute.side_effect=None;execute.return_value={'native_id':'other','reply':'Done'}
    computer.run(ident)
    assert execute.call_count==1 and 'without saving a check' in computer.runs(ident)[-1]['error']

    computer.change(ident,'edit',{'credential':'anthropic','billing_access':'api','model':'new','name':'Paid','budget_usd':0.30})
    execute.reset_mock();execute.side_effect=check
    computer.run(ident)
    assert execute.call_count==1 and 'budget' in computer.runs(ident)[-1]['error']  # count first turn before asking again
    computer.change(ident,'edit',{'credential':'','billing_access':'signin','name':'Renamed'})
    assert computer.spent_this_month(computer.ledger(ident))==0.42
    computer.change(ident,'remove')
    usage=[r for r in computer.receipts(bid,workspace_root()) if r['task_id']==key]
    assert [(r['task'],r['billing']) for r in usage]==[('Watch','subscription'),('Paid','api')]
    assert usage[1]['account']['id']=='key:anthropic' and usage[1]['model']=='new'

    wait=computer.through_limit
    for changes in ({'paused':True},{'permission':'default'},None,{}):
        execute.reset_mock()
        execute.side_effect=[RuntimeError('You have reached your usage limit. Please try again later.'),{'reply':'Done'}]
        plain={**task,'prompt':'Ordinary task'}
        computer.save(plain)
        def edit(seconds):
            if changes is None:computer.change(ident,'remove')
            else:computer.save({**plain,**changes})
        with patch.object(computer,'through_limit',lambda *args:wait(*args,sleep=edit)):
            computer.run(ident)
        assert execute.call_count==(2 if changes=={} else 1)
    assert computer.runs(ident)[-1]['status']=='complete'
    computer.change(ident,'remove')
    execute.reset_mock();execute.side_effect=None;execute.return_value={'reply':'Test run'}


def main():
    import workspace_startup as startup
    import workspace_schedules as schedules
    from workspace_ui import Workspace, handler_for
    from setup import setup
    with tempfile.TemporaryDirectory(prefix='aura-startup-schedules-') as tmp, patch.dict(os.environ):
        base = Path(tmp)
        os.environ.update(LOCALAPPDATA=str(base / 'local'), APPDATA=str(base / 'roaming'),
                          XDG_CONFIG_HOME=str(base / 'config'), BUSINESSOS_WORKSPACE=str(base / 'Café workspace'),
                          BUSINESSOS_WORKSPACE_CONFIG=str(base / 'pointer.json'))
        workspace = Path(os.environ['BUSINESSOS_WORKSPACE'])
        bid = setup(organization='Schedule café')['business_id']
        codex, hermes, gemini = base / 'codex', base / 'hermes', base / 'gemini'
        os.environ['CODEX_HOME'], os.environ['HERMES_HOME'] = str(codex), str(hermes)
        # Merely opening/checking settings never installs a login item.
        with patch.object(Path, 'home', return_value=base):
            assert startup.status()['enabled'] is False
            assert not startup.registration().exists()
            assert startup.configure(True, ROOT, workspace, bid)['enabled']
            target = startup.registration()
            if sys.platform == 'win32':
                assert target.suffix == '.lnk' and target.stat().st_size > 0
            assert startup.configure(False, ROOT, workspace)['enabled'] is False
            assert not target.exists()
            # Generate the other desktop formats without touching system startup.
            for platform in ('darwin', 'linux'):
                with patch.object(sys, 'platform', platform):
                    assert startup.configure(True, ROOT, workspace, bid)['enabled']
                    target = startup.registration()
                    if platform == 'darwin':
                        argv = plistlib.loads(target.read_bytes())['ProgramArguments']
                        assert '--no-open' in argv and str(workspace) in argv
                    else:
                        assert 'Terminal=false' in target.read_text() and '--no-open' in target.read_text()
                    target.write_bytes(target.read_bytes() + b'\nchanged elsewhere\n')
                    try:
                        startup.configure(False, ROOT, workspace)
                        raise AssertionError('Modified startup entry was removed')
                    except ValueError:
                        pass
                    # With AURA's record of it lost (a cleared settings folder), its own entry can still be turned off.
                    (startup.state_dir() / 'startup.json').unlink()
                    startup.configure(False, ROOT, workspace)
                    assert not target.exists()
                    if platform == 'darwin':assert startup.configure(True, ROOT, workspace, bid)['enabled'] and 'PATH' in plistlib.loads(target.read_bytes())['EnvironmentVariables']
                    else:assert startup.configure(True, ROOT, workspace, bid)['enabled'] and 'Exec="env" "PATH=' in target.read_text()
                    startup.configure(False, ROOT, workspace)
        pi = workspace / '.pi/schedule-prompts.json'
        pi.parent.mkdir()
        pi.write_text(json.dumps({'version':1,'jobs':[{'id':'pi-1','name':'Weekly research',
            'enabled':True,'schedule':'0 0 9 * * 1','session':'original-session'}]}))
        sidecar = gemini / 'plugins/research/sidecars/daily/sidecar.json'
        sidecar.parent.mkdir(parents=True)
        sidecar.write_text(json.dumps({'builtin':'schedule','args':['0 9 * * *','agentapi','new-conversation','Research']}))
        (gemini / 'config.json').write_text(json.dumps({'sidecars':{'research/daily':{'enabled':True}}}))
        snapshot = {p:p.read_bytes() for p in (pi,sidecar,gemini / 'config.json')}
        result = schedules.inventory(codex,hermes,[workspace,workspace],gemini)
        assert len(result['items']) == 2 and not result['notes']
        assert all(not t['editable'] for t in result['items'])
        assert {t['owner'] for t in result['items']} == {'pi','antigravity'}
        assert next(t for t in result['items'] if t['owner']=='pi')['session'] == 'original-session'
        assert all(p.read_bytes() == data for p,data in snapshot.items()), 'Discovery modified native data'
        # An enabled configuration does not claim that its scheduler is alive.
        assert all(t['status']=='enabled' and t['runtime'].startswith('Requires') for t in result['items'])
        # Native instruction edits preserve multiline text and require read-back
        # confirmation, without touching a user's actual scheduler.
        instructions = 'Review our saved goals.\nSummarize what needs attention.'
        native = dict(id='test-edit', owner='hermes', editable=True, native_id='job-1', profile='default', description='Old instructions')
        revised = dict(native, description=instructions)
        with patch.object(schedules, 'inventory', side_effect=[{'items':[native]}, {'items':[revised]}]), \
             patch.object(schedules.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')) as command:
            saved = schedules.update('test-edit', {'description':instructions}, ['hermes'], {})
            assert saved['description'] == instructions
            assert command.call_args.args[0] == ['hermes','cron','edit','job-1','--prompt',instructions]
        with patch.object(schedules, 'inventory', return_value={'items':[native]}), \
             patch.object(schedules.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')):
            try:
                schedules.update('test-edit', {'description':instructions}, ['hermes'], {})
                raise AssertionError('Unconfirmed task instruction edit was reported as saved')
            except ValueError as exc:
                assert 'could not be confirmed' in str(exc)
        app = Workspace(settings_file=base / 'prefs.json')
        with patch.object(schedules, 'inventory', return_value=result):
            task = result['items'][0]
            prompt = app.request_text(bid,'Move this to Tuesday.',schedule_id=task['id'])
            assert 'original-session' in prompt and 'Move this to Tuesday.' in prompt
            try:
                app.request_text(bid,'Pause it.',schedule_id='removed-task')
                raise AssertionError('Stale schedule ID was accepted')
            except ValueError:
                pass
        # The normal launcher discovers the authenticated existing interface;
        # repeated launch does not create another server or run a model.
        server = ThreadingHTTPServer(('127.0.0.1',0), handler_for(app))
        worker = threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        first, second = startup.RunningAura(ROOT), startup.RunningAura(ROOT / 'another-aura-folder')
        try:
            # Both settings use the original install even if this process runs from a different copy.
            home = base / "Original AURA's folder"
            runtime = home / '.aura-runtime'
            runtime.mkdir(parents=True)
            (runtime / 'python.exe').touch()
            (home / 'BUNDLED-RUNTIME.json').write_text(json.dumps({'interpreter':'.aura-runtime/python.exe'}))
            def save_startup(**changes):
                req = Request(f'http://127.0.0.1:{server.server_port}/api/startup',
                    data=json.dumps(dict(changes,business=bid)).encode(),
                    headers={'Content-Type':'application/json','X-Aura-Token':app.token})
                with urlopen(req,timeout=20) as response:
                    return json.load(response)
            with patch.object(app, 'launcher_root', return_value=home):
                result = save_startup(enabled=True)
                assert result['enabled'] and result['uses_launcher_root'] and Path(result['product']) == home
                startup_before = startup.registration().read_bytes()
                with patch.object(startup, 'configure', side_effect=AssertionError('Do not rewrite sign-in')) as untouched:
                    assert save_startup(shortcut=True)['shortcut']['enabled']
                    result = save_startup(shortcut=False)
                    assert not result['shortcut']['enabled'] and result['enabled']
                    untouched.assert_not_called()
                assert startup.registration().read_bytes() == startup_before
                assert save_startup(shortcut=True)['shortcut']['enabled']
                with patch.object(startup, 'configure_shortcut', side_effect=AssertionError('Do not rewrite the menu')) as untouched:
                    result = save_startup(enabled=False)
                    assert not result['enabled'] and result['shortcut']['enabled']
                    untouched.assert_not_called()
                assert not save_startup(shortcut=False)['shortcut']['enabled']
            assert first.acquire()
            first.publish(server.server_port,app.token)
            assert not second.acquire(), 'one AURA at a time for these settings, from whichever folder'
            assert second.running()['url'] == f'http://127.0.0.1:{server.server_port}/'
            # A separate task operation may run while a real chat is busy. It
            # must not select a connection, replace that job, or add a chat.
            from workspace_execution import Execution
            import workspace_ui as view
            jobs_path = hermes / 'cron/jobs.json'
            jobs_path.parent.mkdir(parents=True, exist_ok=True)
            jobs_path.write_text('{"jobs":[]}', encoding='utf-8')
            main_job = {'id':'main','business_id':bid,'status':'working'}
            app.job, app.execution = main_job, Execution()
            original_connection = dict(app.preferences['connection'])
            original_chats = list(app.preferences['chats'])
            original_active = dict(app.preferences['active_chats'])
            gate, started = threading.Event(), threading.Event()
            def post_task(data):
                req = Request(f'http://127.0.0.1:{server.server_port}/api/schedules/action',
                    data=json.dumps(dict(data,business=bid)).encode(),
                    headers={'Content-Type':'application/json','X-Aura-Token':app.token})
                with urlopen(req,timeout=5) as response:return json.load(response)
            def done():
                for _ in range(100):
                    if app.schedule_job['status']!='working':return app.schedule_state(bid)
                    time.sleep(.02)
                raise AssertionError('Task operation did not finish')
            def save_fake_task(name):
                jobs=json.loads(jobs_path.read_text())['jobs']
                native_id='task-'+str(len(jobs)+1)
                jobs.append({'id':native_id,'name':name,'prompt':'Check prices.',
                    'schedule':{'expr':'0 9 * * 1'},'model':'fixture','model_provider':'openai',
                    'reasoning_effort':'high','enabled':True})
                jobs_path.write_text(json.dumps({'jobs':jobs}),encoding='utf-8')
                return native_id
            def native_command(argv,env,execution=None,cwd=None):
                assert argv[:3]==['hermes','cron','create'] and '--workdir' in argv
                started.set();gate.wait(5);execution.check()
                save_fake_task(argv[argv.index('--name')+1]);return ''
            payload={'action':'create','app':'hermes','name':'Direct task','description':'Check prices.',
                     'when':'0 9 * * 1','model':'openai:fixture','effort':'high'}
            choice={'id':'hermes','name':'Hermes','argv':['hermes','chat']}
            with patch.object(view,'installed_agents',return_value=[choice]), \
                 patch.object(app,'agent_options',return_value={'models':[{'id':'openai:fixture'}]}), \
                 patch.object(app,'agent_efforts',return_value={'efforts':['high']}), \
                 patch.object(schedules,'invoke',side_effect=native_command), \
                 patch.object(view.workspace_agents,'run') as ai:
                job=post_task(payload)
                assert started.wait(2) and job['status']=='working'
                assert app.job is main_job and not app.execution.stopped.is_set()
                assert not app.update_idle(), 'An update could restart a task operation'
                gate.set();assert done()['status']=='complete'
                ai.assert_not_called()
                # Saving an output destination changes the real native prompt,
                # and only binds after the edited prompt is read back.
                import workspace_collections as collections
                import workspace_projects as projects
                destination=collections.create(bid,{'key':'scheduled-results','name':'Scheduled results'})
                task_id=app.schedule_job['task_id']
                def edit_native(ident,changes,*args,**kwargs):
                    jobs=json.loads(jobs_path.read_text())['jobs']
                    native_id=next(t for t in schedules.inventory()['items'] if t['id']==ident)['native_id']
                    job=next(j for j in jobs if j['id']==native_id)
                    job['prompt']=changes['description'];jobs_path.write_text(json.dumps({'jobs':jobs}),encoding='utf-8')
                    return next(t for t in schedules.inventory()['items'] if t['id']==ident)
                with patch.object(schedules,'update',side_effect=edit_native):
                    post_task({'id':task_id,'app':'hermes','action':'edit','collection_id':destination['id']})
                    assert done()['status']=='complete',app.schedule_job
                    assert projects.binding(bid,'task',task_id)['collection_id']==destination['id']
                    assert '[Aura results]' in next(t for t in schedules.inventory()['items'] if t['id']==task_id)['description']
                    post_task({'id':task_id,'app':'hermes','action':'edit','collection_id':''})
                    assert done()['status']=='complete',app.schedule_job
                    assert not projects.binding(bid,'task',task_id).get('collection_id')
                assert app.preferences['connection']==original_connection
                assert app.preferences['chats']==original_chats and app.preferences['active_chats']==original_active
                # Anything that needs an AI becomes an ordinary chat with that app: no hidden job, no usage,
                # and the person's chats and connection are untouched until they send it.
                answer=post_task(dict(payload,name='AI-assisted task',when='Every Monday at 9am'))
                assert answer['status']=='chat' and answer['chat']['kind']=='hermes' and answer['chat']['model']=='openai:fixture'
                assert all(part in answer['chat']['text'] for part in ('AI-assisted task','Every Monday at 9am',"Hermes's own scheduling"))
                change=post_task({'id':task_id,'app':'hermes','action':'request','request':'Run it at 10am instead'})
                assert change['status']=='chat' and '10am' in change['chat']['text']
                ai.assert_not_called();assert not app.preferences.get('usage_receipts')
                assert app.preferences['chats']==original_chats and app.preferences['active_chats']==original_active
                # A task set up in a chat, or directly in its app, is linked by what its own instructions say.
                jobs=json.loads(jobs_path.read_text())['jobs'];native=next(t for t in schedules.inventory()['items'] if t['id']==task_id)['native_id']
                next(j for j in jobs if j['id']==native)['prompt']+=collections.instructions(bid,destination['id'])
                jobs_path.write_text(json.dumps({'jobs':jobs}),encoding='utf-8')
                app.sync_task_links(bid,schedules.inventory()['items'])
                assert projects.binding(bid,'task',task_id)['collection_id']==destination['id']
                # Stop reaches a direct scheduler change of its own.
                started.clear();gate.clear()
                stopping=post_task(dict(payload,name='Cancelled task'))
                assert started.wait(2)
                req=Request(f'http://127.0.0.1:{server.server_port}/api/schedules/stop',
                    data=json.dumps({'business':bid,'operation_id':stopping['id']}).encode(),
                    headers={'Content-Type':'application/json','X-Aura-Token':app.token})
                with urlopen(req,timeout=5) as response:assert response.status==200
                gate.set();assert done()['status']=='stopped' and not app.execution.stopped.is_set()
                # Hermes tasks are deleted directly, and only reported once Hermes no longer lists them.
                def remove_native(argv,env,execution=None,cwd=None):
                    assert argv[1:3]==['cron','remove']
                    jobs=json.loads(jobs_path.read_text())['jobs'];jobs_path.write_text(json.dumps({'jobs':[j for j in jobs if j['id']!=argv[3]]}),encoding='utf-8');return ''
                with patch.object(schedules,'invoke',side_effect=remove_native):
                    post_task({'id':task_id,'app':'hermes','action':'remove'})
                    assert done()['status']=='complete' and app.schedule_job['message']=='Task removed.'
                assert not any(t['id']==task_id for t in schedules.inventory()['items'])
                # Apps whose scheduler AURA can't reach run on the computer's own one, and are changed here directly
                # (the system scheduler is stubbed: a test never adds real tasks to the computer).
                import workspace_os_schedules as computer
                placed=[]
                with patch.object(computer,'_place',side_effect=placed.append),patch.object(computer,'_win_status',return_value=None), \
                     patch.object(computer,'_call',return_value=''),patch.object(computer,'_cron_lines',return_value=[]),patch.object(computer,'_mac_unload'):
                    made=computer.create(bid,'claude','Weekly digest','weekly mon 9:00','Summarise the week.',model='haiku')
                    # Nobody can approve anything while a task runs, so it has full access unless a narrower setting is chosen.
                    assert made['permission']=='bypassPermissions' and placed[-1]['when']=={'every':'weekly','day':'mon','time':'09:00'},'new tasks run with full access'
                    narrower=computer.create(bid,'claude','Narrower mode','daily 09:00','Check notes.',permission='acceptEdits')
                    assert narrower['permission']=='acceptEdits'
                    computer.change(narrower['id'],'edit',{'permission':'default'})
                    assert computer.load(narrower['id'])['permission']=='default','a task keeps the setting chosen for it'
                    computer.change(narrower['id'],'remove')
                    app.preferences.setdefault('harness_permissions',{})['claude']='bypassPermissions'
                    with patch.object(view,'installed_agents',return_value=[choice,{'id':'claude','name':'Claude Code','argv':['claude']}]):
                        post_task(dict(payload,app='claude',name='From the browser',when='daily 08:30',permission='acceptEdits'))
                    from_browser=next(t for t in computer.definitions() if t['name']=='From the browser')
                    assert from_browser['permission']=='acceptEdits','the schedule form passes the explicit native mode'
                    computer.change(from_browser['id'],'remove')
                    import workspace_codex
                    codex_fixture={'id':'codex','name':'Codex','argv':['codex','exec','-']}
                    with patch.object(view,'installed_agents',return_value=[codex_fixture]), \
                         patch.object(workspace_codex,'run',return_value={'reply':'Test run'}) as execute:
                        for mode,sandbox in [('native',None),('full','danger-full-access')]:
                            fixture=computer.create(bid,'codex','Native permission check','daily 10:00','Check notes.',permission=mode)
                            computer.run(fixture['id'])
                            argv=execute.call_args.args[0]
                            assert ('--sandbox' not in argv) if sandbox is None else argv[argv.index('--sandbox')+1]==sandbox
                            computer.change(fixture['id'],'remove')
                    from workspace_connections import Connections
                    import workspace_agents
                    credentials={
                        'anthropic':{'env':'ANTHROPIC_API_KEY','key':'fixture-anthropic'},
                        'openrouter':{'env':'OPENROUTER_API_KEY','key':'fixture-openrouter'},
                        'fal':{'env':'FAL_KEY','key':'fixture-tool'}}
                    claude_fixture={'id':'claude','name':'Claude Code','argv':['not-a-real-command']}
                    with patch.object(Connections,'stored',return_value=credentials), \
                         patch.object(view,'installed_agents',return_value=[claude_fixture]), \
                         patch.object(workspace_agents,'run',return_value={'reply':'Test run'}) as execute:
                        check_unattended(bid,app,execute)
                        paid=computer.create(bid,'claude','Paid digest','daily 10:00','Check notes.',model='haiku',credential='anthropic')
                        assert 'fixture-anthropic' not in computer.definition_path(paid['id']).read_text()
                        computer.run(paid['id'])
                        env=execute.call_args.args[3]
                        # Every saved key goes to the app for its tools; Claude Code gets the Anthropic key on its API route only.
                        assert env['ANTHROPIC_API_KEY']=='fixture-anthropic' and env['FAL_KEY']=='fixture-tool' and env['OPENROUTER_API_KEY']=='fixture-openrouter'
                        plan=computer.create(bid,'claude','Plan digest','daily 10:00','Check notes.',model='haiku')
                        execute.return_value={'reply':'Test run','blocked':['Write','Write']}
                        computer.run(plan['id'])
                        env=execute.call_args.args[3]
                        assert 'ANTHROPIC_API_KEY' not in env and env['OPENROUTER_API_KEY']=='fixture-openrouter'
                        last=computer.runs(plan['id'])[-1]
                        assert last['status']=='needs attention' and 'blocked 2 actions' in last['error'], 'a run whose actions were turned down says so'
                        computer.change(plan['id'],'remove')
                        execute.return_value={'reply':'Test run'}
                        credentials.pop('anthropic')
                        computer.run(paid['id'])
                        assert execute.call_count==2 and computer.runs(paid['id'])[-1]['status']=='error'
                        assert 'Add your Anthropic key' in computer.runs(paid['id'])[-1]['error']
                        computer.change(paid['id'],'remove')
                    try:computer.create(bid,'claude','Bad','every monday morning','x');raise AssertionError('expected the timing format')
                    except ValueError as error:assert 'weekly mon 09:00' in str(error)
                    row=next(t for t in schedules.inventory()['items'] if t.get('scheduler')=='computer')
                    assert row['schedule']=='weekly mon 09:00' and row['schedule_raw']=='FREQ=WEEKLY;BYHOUR=9;BYMINUTE=0;BYDAY=MO' and row['editable']
                    post_task({'id':row['id'],'action':'pause'});assert app.schedule_job['status']=='complete' and computer.load(made['id'])['paused']
                    post_task({'id':row['id'],'action':'edit','schedule':'daily 07:30'});assert computer.load(made['id'])['when']=={'every':'daily','time':'07:30'}
                    before=computer.load(made['id'])
                    with patch.object(computer,'_place',side_effect=[ValueError('Scheduler rejected the change'),None]) as scheduling:
                        try:computer.change(made['id'],'edit',{'when':'daily 13:15'})
                        except ValueError as error:assert 'rejected' in str(error)
                        else:raise AssertionError('A rejected change was reported as saved')
                    assert computer.load(made['id'])==before and scheduling.call_args.args[0]['when']==before['when']
                    with patch.object(computer,'_place',side_effect=ValueError('Scheduler unavailable')):
                        try:computer.change(made['id'],'edit',{'when':'daily 13:15'})
                        except ValueError as error:assert 'could not be confirmed' in str(error)
                        else:raise AssertionError('An uncertain change was reported as saved')
                    assert computer.load(made['id'])==before
                    # Where its results go is part of its own instructions, changed here; a change in words is a chat with its app.
                    post_task({'id':row['id'],'app':'claude','action':'edit','collection_id':destination['id']})
                    assert '[Aura results]' in computer.load(made['id'])['prompt'] and projects.binding(bid,'task',row['id'])['collection_id']==destination['id']
                    with patch.object(view,'installed_agents',return_value=[choice,{'id':'claude','name':'Claude Code','argv':['claude']}]):
                        asked=post_task({'id':row['id'],'app':'claude','action':'request','request':'Make it Tuesdays'})
                    assert asked['status']=='chat' and f"edit {made['id']}" in asked['chat']['text'] and 'Make it Tuesdays' in asked['chat']['text']
                    computer.definition_path(made['id']).with_suffix('.runs.json').write_text(json.dumps([{'at':'2026-11-16T08:30:02','status':'complete','reply':'Two new reviews.'}]),encoding='utf-8')
                    assert schedules.history(row['id'])['items'][0]['status']=='Finished' and schedules.result(row['id'])['text']=='Two new reviews.','its runs, as AURA recorded them'
                    post_task({'id':row['id'],'action':'remove'});assert app.schedule_job['message']=='Task removed.'
                    assert not computer.definitions() and not any(t.get('scheduler')=='computer' for t in schedules.inventory()['items'])
                calls=[]  # each system's entry, built for every kind of timing (a monthly day is not a weekday)
                with patch.object(computer,'_call',side_effect=lambda argv,data=None:calls.append((argv,data)) or ''), \
                     patch.object(computer,'_cron_lines',return_value=['0 5 * * * backup.sh']):
                    for when in ('hourly','daily 07:00','weekly sun 18:30','monthly 15 09:05'):
                        sample={'id':'abcDEF123456','workspace':'/workspace','when':computer.parse_when(when),'paused':False}
                        computer._win_create(sample);computer._cron_create(sample)
                    assert calls[-1][1].splitlines()[0]=='0 5 * * * backup.sh' and calls[-1][1].splitlines()[-1].startswith('5 9 15 * *'),'cron keeps the person\'s own lines'
                    assert ['/SC','MONTHLY','/D','15','/ST','09:05']==[a for a in calls[-3][0] if a in {'/SC','MONTHLY','/D','15','/ST','09:05'}]
                    assert '-AllowStartIfOnBatteries' in calls[-2][0][-1],'a laptop on battery still runs its tasks'
                    computer._cron_create({**sample,'workspace':"/home/me/Sam's shop"})
                    assert "cd '/home/me/Sam'\\''s shop' &&" in calls[-1][1],'a folder name with an apostrophe stays one word'
                    computer._cron_create({**sample,'workspace':'/home/me/100% shop'})
                    assert "'/home/me/100\\% shop'" in calls[-1][1],'cron reads a bare % as a line break'
                # Linux with systemd: a timer and a oneshot service per task (systemd itself is stubbed here; the real
                # thing was checked on Ubuntu).
                units=Path(tmp)/'systemd-units';calls.clear()
                with patch.object(computer,'_call',side_effect=lambda argv,data=None:calls.append(argv) or ''),patch.object(computer,'_unit_dir',return_value=units):
                    for when,calendar in (('hourly','*-*-* *:00:00'),('daily 07:00','*-*-* 07:00:00'),('weekly sun 18:30','Sun *-*-* 18:30:00'),('monthly 5 09:05','*-*-05 09:05:00')):
                        computer._systemd_create({**sample,'when':computer.parse_when(when),'workspace':'/home/me/50% "best" $shop','path':'/opt/apps:/usr/bin','name':'Weekly %u'})
                        timer=(units/'aura-task-abcDEF123456.timer').read_text()
                        assert f'OnCalendar={calendar}' in timer and 'Persistent=true' in timer,'a missed run happens once when the computer is back'
                    service=(units/'aura-task-abcDEF123456.service').read_text()
                    assert 'WorkingDirectory=/home/me/50%% "best" $shop' in service and 'Environment="PATH=/opt/apps:/usr/bin"' in service and 'Type=oneshot' in service
                    assert 'Description=AURA task: Weekly %%u' in service,'systemd would expand %u'
                    assert calls[-1][-3:]==['enable','--now','aura-task-abcDEF123456.timer']
                    computer._systemd_create({**sample,'paused':True,'workspace':'/w','name':'x'});assert calls[-1][-3]=='disable','a paused timer stays off'
                for via,words in (('systemd',"you're signed in"),('cron','the computer is on')):
                    with patch.object(computer,'_via',return_value=via):assert computer.runs_while()==words
                with patch.object(computer,'_mac_unload'),patch.object(computer,'_call',return_value=''),patch.object(computer,'_mac_plist',return_value=Path(tmp)/'task.plist'):
                    computer._mac_create({**sample,'paused':True})
                    assert plistlib.loads((Path(tmp)/'task.plist').read_bytes())['Disabled'],'a paused macOS task stays paused at the next sign-in'
                # A task follows AURA to a new folder, keeps the search path its app was found on, and checks its business first.
                with patch.object(computer,'_place',side_effect=lambda t:t.update(runner=computer._runner(t['id']))) as placing:
                    moved=computer.create(bid,'claude','Moved','daily 06:00','x');assert moved['path']==os.environ.get('PATH','')
                    computer.save({**computer.load(moved['id']),'runner':['old-python','old-folder/workspace_os_schedules.py']})
                    assert computer.follow()==[moved['id']] and computer.follow()==[] and placing.call_count==2
                    computer.save({**computer.load(moved['id']),'business_id':'gone-business'})
                    with patch.object(view,'installed_agents',side_effect=AssertionError('no app runs for a business that is gone')):computer.run(moved['id'])
                    assert 'no longer in its workspace' in computer.runs(moved['id'])[-1]['error']
                    with patch.object(computer,'_remove_native'):computer.change(moved['id'],'remove')
                    with patch.object(view,'installed_agents',return_value=[choice,{'id':'claude','name':'Claude Code','argv':['claude']}]):
                        asked=post_task(dict(payload,app='claude',name='Morning brief',when='Every weekday at 8am'))
                    assert asked['status']=='chat' and 'workspace_os_schedules.py' in asked['chat']['text'] and 'Every weekday at 8am' in asked['chat']['text']
            app.job = {'status':'working'}
            req = Request(f'http://127.0.0.1:{server.server_port}/api/lifecycle',
                data=b'{"action":"quit"}',
                headers={'Content-Type':'application/json','X-Aura-Token':app.token})
            try:
                urlopen(req,timeout=3)
                raise AssertionError('Quit interrupted an active request')
            except HTTPError as exc:
                assert exc.code == 400 and worker.is_alive()
            finally:
                app.job = None
        finally:
            first.close();second.close();server.shutdown();server.server_close();worker.join()
        assert not first.path.exists()
        # Exercise the actual launcher/replacement process, with private state,
        # no browser and no AI request. Restart must release the old launch lock.
        process = subprocess.Popen([sys.executable, str(ROOT / 'scripts/open_aura.py'),
            '--workspace', str(workspace), '--business-id', bid, '--no-open'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            **({'creationflags':subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}))
        def current_instance(previous=None):
            for _ in range(100):
                try:
                    record = json.loads(first.path.read_text(encoding='utf-8'))
                    if record['token'] != previous:
                        return record
                except (OSError, ValueError, KeyError):
                    pass
                time.sleep(.1)
            raise AssertionError('The launcher did not publish a ready replacement')
        def lifecycle(record, action):
            req = Request(f"http://127.0.0.1:{record['port']}/api/lifecycle",
                data=json.dumps({'action':action,'business':bid}).encode(),
                headers={'Content-Type':'application/json','X-Aura-Token':record['token']})
            with urlopen(req,timeout=5) as response:
                return json.load(response)
        running = None
        try:
            running = current_instance()
            # A second server on the same settings would overwrite this one's: it is refused, with where AURA is open.
            again = subprocess.run([sys.executable, str(ROOT / 'scripts/workspace_ui.py'), '--workspace', str(workspace), '--no-open'],
                                   capture_output=True, text=True, encoding='utf-8', timeout=60)
            assert again.returncode == 1 and f"127.0.0.1:{running['port']}" in again.stdout, again.stdout
            assert lifecycle(running,'restart')['status'] == 'restart'
            assert process.wait(timeout=10) == 0
            replacement = current_instance(running['token'])
            assert replacement['port'] == running['port']
            running = replacement
            assert lifecycle(running,'quit')['status'] == 'quit'
            for _ in range(100):
                if not first.path.exists():
                    break
                time.sleep(.1)
            assert not first.path.exists(), 'Quit left the interface running'
            # Windows releases the final output handle just after the server
            # lock. Wait for that real condition before TemporaryDirectory exits.
            output_log=startup.state_dir()/'interface.log'
            for _ in range(50):
                try:
                    output_log.unlink(missing_ok=True)
                    break
                except PermissionError:
                    time.sleep(.1)
            else:
                raise AssertionError('Quit kept its output log open')
        finally:
            if first.path.exists() and running:
                try:
                    lifecycle(current_instance(),'quit')
                except (OSError, ValueError, AssertionError):
                    pass
            if process.poll() is None:
                process.terminate(); process.wait(timeout=5)
        print('Workspace startup and schedule discovery checks passed.')


if __name__ == '__main__':
    main()
