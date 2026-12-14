"""Continue in another app and the built-in terminal: real terminals, honest handoffs, verified imports, linked chats."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json,os,sys,tempfile,textwrap,threading,time
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from _common import workspace_scope
from setup import setup
import workspace_ui
import workspace_context
import workspace_terminal as terminals


def rejects(fn,words=''):
    try:fn()
    except ValueError as error:
        assert words in str(error),str(error);return
    raise AssertionError('An invalid request was accepted')


FAKE_IMPORTER=textwrap.dedent('''
    import json,os,sys,time
    # Stands in for an app's interactive importer: shows a list, takes the typed chat ID, writes its copy, closes on Ctrl+D.
    print("Pick a chat to import   [enter select]",flush=True)
    typed=""
    while not typed.endswith("\\n") and not typed.endswith("\\r"):
        ch=sys.stdin.read(1)
        if not ch:sys.exit(1)
        typed+=ch
    source=typed.strip()
    folder=os.environ["FAKE_SESSIONS"];os.makedirs(folder,exist_ok=True)
    ident="omp-copy-"+source[:8]
    with open(os.path.join(folder,ident+".jsonl"),"w",encoding="utf-8") as f:
        f.write(json.dumps({"type":"session","id":ident,"cwd":os.getcwd()})+"\\n")
        f.write(json.dumps({"type":"custom","customType":"foreign_session_import","data":{"source":"codex","sourceId":source}})+"\\n")
    print("Imported "+source,flush=True)
    while True:
        ch=sys.stdin.read(1)
        if not ch or ch=="\\x04":break
''')


def main():
    # A POSIX shell needs a controlling terminal for foreground job control.
    if os.name!='nt':
        probe=terminals.Terminals().start([sys.executable,'-c','import os; print(os.tcgetpgrp(0)==os.getpgrp())'],str(ROOT))
        assert terminals.wait_for(probe,r'^True$',10),probe.screen()
    # A real terminal on this computer: start, type, read, resize, exit.
    assert terminals.available(),'This computer should support built-in terminals'
    pool=terminals.Terminals()
    echo=pool.start([sys.executable,'-c','import sys;print("ready",flush=True);print("got",sys.stdin.readline().strip(),flush=True)'],str(ROOT),cols=90,rows=20)
    assert terminals.wait_for(echo,r'ready',20),echo.screen()
    echo.write('hello\r');assert terminals.wait_for(echo,r'got hello',20),echo.screen()
    echo.resize(120,40);assert (echo.cols,echo.rows)==(120,40)
    end=time.monotonic()+20
    while echo.alive and time.monotonic()<end:echo.output(echo.offset,.5)
    assert not echo.alive and echo.exit_code==0,(echo.alive,echo.exit_code)
    rejects(lambda:echo.write('more'),'ended')
    out=echo.output(0,0);assert 'got hello' in terminals.plain(out['data']) and not out['alive']
    assert terminals.plain('\x1b[31mred\x1b[0m line\r\nnext\rover')=='red line\nover',terminals.plain('\x1b[31mred\x1b[0m line\r\nnext\rover')
    rejects(lambda:pool.start(None,str(ROOT/'missing-folder')),'unavailable')
    rejects(lambda:pool.get('nope'),'no longer available')
    with patch.object(terminals,'MAX_TERMINALS',1):
        held=pool.start([sys.executable,'-c','import time;time.sleep(30)'],str(ROOT))
        rejects(lambda:pool.start([sys.executable,'-c','pass'],str(ROOT)),'Close a terminal')
        pool.remove(held.id)
    # One waiting connection serves every terminal: it returns as soon as any of them has output.
    first=pool.start([sys.executable,'-c','import sys;print("one",flush=True);sys.stdin.readline();print("later",flush=True)'],str(ROOT))
    second=pool.start([sys.executable,'-c','import time;print("second ready",flush=True);time.sleep(30)'],str(ROOT))
    assert terminals.wait_for(first,r'one',20)
    assert terminals.wait_for(second,r'second ready',20)
    offsets={first.id:first.offset,second.id:second.offset}
    threading.Timer(.8,lambda:first.write('go'+chr(13))).start()
    began=time.monotonic();woke=pool.output_many({first.id:first.offset,second.id:second.offset,'gone-id':0},10)
    by={i['id']:i for i in woke['items']}
    assert by['gone-id']=={'id':'gone-id','gone':True},woke
    first_text=''
    while time.monotonic()-began<10 and 'later' not in terminals.plain(first_text):
        woke=pool.output_many(offsets,max(0,10-(time.monotonic()-began)))
        for item in woke['items']:
            offsets[item['id']]=item['offset']
            if item['id']==first.id:
                first_text+=item['data']
    assert 'later' in terminals.plain(first_text),first_text
    assert time.monotonic()-began<10,'a change in one terminal must wake the shared wait'
    pool.stop_all()

    with tempfile.TemporaryDirectory(prefix='aura-continue-') as t,patch.dict(os.environ):
        base=Path(t);root=base/'workspace';sessions=base/'omp-sessions';project=base/'repo';project.mkdir()
        os.environ.update(BUSINESSOS_WORKSPACE=str(root),BUSINESSOS_WORKSPACE_CONFIG=str(base/'pointer.json'),AURA_STATE_DIR=str(base/'state'),
                          PI_CODING_AGENT_DIR=str(sessions.parent/'omp-home'),FAKE_SESSIONS=str(base/'omp-home'/'sessions'))
        bid=setup(organization='Continue studio')['business_id']
        importer=base/'fake_importer.py';importer.write_text(FAKE_IMPORTER,encoding='utf-8')
        agents=[{'id':'codex','argv':[sys.executable,'-c','pass']},{'id':'omp','argv':[sys.executable,str(importer)]},{'id':'claude','argv':[sys.executable,'-c','pass']}]
        with workspace_scope(root),patch('workspace_ui.installed_agents',return_value=agents):
            app=workspace_ui.Workspace()
            app.preferences['connected_apps']={k:{'kind':k,'model':'m-'+k,'effort':''} for k in ('codex','omp','claude')}
            source={'id':'chat-codex','business_id':bid,'agent':'codex','title':'Find missing projects','native_id':'01a1c14d-5a6c-74b2-b32c-55c64fde402a',
                    'workspace':str(root.resolve()),'native_workspace':str(project),'model':'gpt-x','summary':'Projects exist in the database but the sidebar is empty.','created':time.time()}
            app.preferences['chats']=[source]
            display=app.chat_display_path(source['id']);display.parent.mkdir(parents=True,exist_ok=True)
            display.write_text(json.dumps([{'role':'user','text':'Where did my projects go?'},{'role':'assistant','text':'They are in state_5.sqlite.'},
                                           {'role':'user','text':'Keep this chat’s cache warm.'},{'role':'assistant','text':'ok'},
                                           {'role':'user','text':'Did the other fix work?'},{'role':'assistant','text':'Only partly: the wrong branch was repaired.'},
                                           {'role':'user','text':'Try again'},{'role':'assistant','text':'','status':'error'}]),encoding='utf-8')

            # The handoff carries where it stands and the latest exchanges, oldest first, and asks for a check before acting.
            brief=workspace_context.handoff_brief(app,bid,source['id'])['text']
            assert 'Codex (gpt-x)' in brief and 'Where it stands: Projects exist' in brief and 'cache warm' not in brief
            assert brief.index('Where did my projects go?')<brief.index('Did the other fix work?')<brief.index('Try again')
            assert '(no finished reply)' in brief and 'check the current state yourself' in brief
            resolved=workspace_context.resolve(app,bid,[{'kind':'handoff','id':source['id']}])
            assert resolved['references'][0]['label']=='Continued from Find missing projects' and 'Only partly' in resolved['text']
            rejects(lambda:workspace_context.references([{'kind':'terminal','id':'x'}]),'context reference')

            # Options: OMP can take the full conversation from Codex; other apps get a handoff.
            codex_home=base/'codex-home'/'sessions'/'2026'/'11'/'10';codex_home.mkdir(parents=True)
            (codex_home/f'rollout-x-{source["native_id"]}.jsonl').write_text('x'*40000,encoding='utf-8')
            os.environ['CODEX_HOME']=str(base/'codex-home')
            options=app.continue_options(bid,source['id'])
            by={a['id']:a for a in options['apps']}
            assert set(by)=={'omp','claude'} and by['omp']['method']=='import' and by['claude']['method']=='handoff'
            assert 'About 10,000 tokens' in by['omp']['cost'] and 'Private reasoning stays with Codex' in by['omp']['carries'] and by['claude']['cost']=='Nothing extra.'
            assert options['apps'][0]['id']=='omp' and 'copied into the other app' in options['privacy'] and not options['busy']

            # Handoff: a new chat with the carried context, the original folder, and links both ways. Same app and busy chats are refused.
            captured={}
            def fake_start(bid_,text,history,**kw):
                captured.update(kw,text=text);chat={'id':'chat-new','business_id':bid,'agent':kw['connection']['kind'],'title':'New','workspace':str(root.resolve())}
                app.preferences['chats'].append(chat);return {'chat_id':'chat-new'}
            with patch.object(app,'start_chat',side_effect=fake_start):
                rejects(lambda:app.continue_elsewhere(bid,source['id'],'Go','codex'),'already in that app')
                source['status']='working';rejects(lambda:app.continue_elsewhere(bid,source['id'],'Go','claude'),'still working');source['status']='complete'
                started=app.continue_elsewhere(bid,source['id'],'Continue this work.','claude')
            assert started['chat_id']=='chat-new' and captured['references']==[{'kind':'handoff','id':source['id']}] and captured['native_workspace']==str(project)
            new=next(c for c in app.preferences['chats'] if c['id']=='chat-new')
            assert source['continued_to']['chat_id']=='chat-new' and source['continued_to']['method']=='handoff'
            assert new['continued_from']=={**new['continued_from'],'chat_id':source['id'],'agent':'codex','title':'Find missing projects'}

            # Full conversation: the importer runs in a real terminal, AURA types the exact ID, verifies the copy and links it.
            linked={}
            def fake_add(bid_,kind,ident=None,add=False):
                assert add and kind=='omp';linked['ident']=ident
                chat={'id':'chat-omp','business_id':bid,'agent':'omp','native_id':ident,'title':'Imported','workspace':str(root.resolve())}
                app.preferences['chats'].append(chat);return {'id':'chat-omp'}
            with patch.object(app,'native_chats',side_effect=fake_add):
                job=app.import_continue(bid,source['id'],'omp')
                assert job['status']=='working' and terminals.TERMINALS.get(job['terminal_id']).cwd==str(project)
                end=time.monotonic()+60
                while workspace_ui.CONTINUE_JOBS[job['id']]['status']=='working' and time.monotonic()<end:time.sleep(.3)
                done=workspace_ui.CONTINUE_JOBS[job['id']]
            assert done['status']=='done' and done['new_chat_id']=='chat-omp',done
            assert linked['ident']=='omp-copy-01a1c14d' and source['continued_to']['chat_id']=='chat-omp' and source['continued_to']['method']=='import'
            assert not terminals.TERMINALS.get(job['terminal_id']).alive,'the importer must be closed before AURA continues the chat'
            # The copy is recognized only by the source ID the importer recorded.
            assert workspace_ui.imported_session('omp',dict(os.environ),source['native_id'],time.time()-60)=='omp-copy-01a1c14d'
            assert workspace_ui.imported_session('omp',dict(os.environ),'some-other-chat',time.time()-60) is None
            rejects(lambda:app.import_continue(bid,'chat-new','omp'),'cannot import')

            # Terminal output reaches the AI only when the person adds it to a chat, as plain text.
            shared=terminals.TERMINALS.start([sys.executable,'-c','print("\x1b[32mbuild failed: missing module\x1b[0m",flush=True)'],str(project))
            assert terminals.wait_for(shared,r'build failed',20)
            given=workspace_context.resolve(app,bid,[{'kind':'terminal','id':shared.id}])
            assert given['references'][0]['label']=='Terminal output' and 'build failed: missing module' in given['text'] and '' not in given['text'] and str(project) in given['text']
            attachment={'kind':'terminal','id':shared.id,'snapshot':'selected output'}
            terminals.TERMINALS.remove(shared.id)
            frozen=workspace_context.resolve(app,bid,[attachment])
            assert frozen['references'][0]['snapshot']=='selected output' and 'selected output' in frozen['text']
            rejects(lambda:workspace_context.resolve(app,bid,[{'kind':'terminal','id':shared.id}]),'no longer available')

            # Catch-up: the linked chat gets what happened since, as an update to a conversation it already has; no new copy.
            options=app.continue_options(bid,'chat-omp')
            assert [l['chat_id'] for l in options['linked']]==[source['id']] and options['linked'][0]['method']=='catch_up'
            sent={}
            def fake_send(bid_,text,history,**kw):sent.update(kw,text=text);return {'chat_id':kw['chat_id']}
            with patch.object(app,'start_chat',side_effect=fake_send):
                rejects(lambda:app.catch_up(bid,'chat-omp','chat-unlinked','x'),'Choose a chat')
                display2=app.chat_display_path('chat-omp');display2.write_text(json.dumps([{'role':'user','text':'Move the catalog'},{'role':'assistant','text':'Moved; six projects show.'}]),encoding='utf-8')
                app.catch_up(bid,'chat-omp',source['id'],'Catch up.')
            assert sent['chat_id']==source['id'] and sent['references']==[{'kind':'handoff','id':'chat-omp','variant':'catch_up'}]
            assert 'caught_up_from' not in source
            caught=workspace_context.resolve(app,bid,sent['references'])
            receipt={'references':caught['references'],'catch_up_from':'chat-omp'}
            app.record_handoff(bid,source,{**receipt,'status':'error'})
            assert 'caught_up_from' not in source
            app.record_handoff(bid,source,{**receipt,'status':'complete'})
            rejects(lambda:workspace_context.handoff_brief(app,bid,'chat-omp',True,source['handoff_cursors']['chat-omp']),'already has')
            old=json.loads(display2.read_text(encoding='utf-8'))
            later=[{'role':'user','text':'New request'},{'role':'assistant','text':'x'*3600+' Verified outcome.'}]
            display2.write_text(json.dumps(old+later),encoding='utf-8')
            delta=workspace_context.handoff_brief(app,bid,'chat-omp',True,source['handoff_cursors']['chat-omp'])['text']
            assert 'New request' in delta and 'Verified outcome.' in delta and 'Move the catalog' not in delta
            assert source['caught_up_from']['chat_id']=='chat-omp' and 'continued_to' not in source
            omp_chat=next(c for c in app.preferences['chats'] if c['id']=='chat-omp')
            assert omp_chat['continued_to']=={**omp_chat['continued_to'],'chat_id':source['id'],'method':'catch_up'}
            caught=workspace_context.resolve(app,bid,[{'kind':'handoff','id':'chat-omp','variant':'catch_up'}])
            assert caught['references'][0]['label'].startswith('Catch-up from') and 'Earlier coverage is unknown' in caught['text'] and 'Moved; six projects show.' in caught['text']
            assert app.terminal_command('claude-login')[0][-2:]==['auth','login'] and app.terminal_command('codex-login')[0][-1]=='login'
            with patch('workspace_ui.installed_agents',return_value=[{'id':'codex','argv':['node','codex.js','exec','--skip-git-repo-check','-']}]):
                assert app.terminal_command('codex-login')[0]==['node','codex.js','login'],'Codex signs in with its own command, not its noninteractive one'

            # Continue in terminal: the same chat in its app's own screen, resumed by its exact session in its folder. While it is
            # open AURA does not send to that chat, so two never write to one session; closing it gives the chat back.
            resumer={'id':'codex','name':'Codex','argv':[sys.executable,'-c','import sys,time;print("resumed",*sys.argv[1:],flush=True);time.sleep(30)']}
            with patch.object(app,'native_choice',return_value=resumer):
                opened=app.open_in_terminal(bid,source['id']);held=terminals.TERMINALS.get(opened['id'])
                assert terminals.wait_for(held,'resumed resume '+source['native_id'],20) and held.cwd==str(project),held.screen()
                assert app.open_in_terminal(bid,source['id'])['id']==opened['id'],'opening it again returns to the same terminal'
                assert app.chat_busy(bid,source)
                rejects(lambda:app.start_chat(bid,'Hello',None,chat_id=source['id']),'open in the terminal')
                rejects(lambda:app.open_in_terminal(bid,'chat-new'),'no saved app session')
                terminals.TERMINALS.remove(held.id)
                assert not app.chat_busy(bid,source),'closing the terminal gives the chat back'

            # Plain terminals never receive AURA's saved keys; only named app commands run with that app's environment.
            assert app.terminal_command('shell')==(None,None)
            argv,env=app.terminal_command('omp-login');assert argv[-1]=='login' and env['BUSINESSOS_WORKSPACE']
            rejects(lambda:app.terminal_command('rm -rf /'),'offers')
        terminals.TERMINALS.stop_all()
    print('Continue and terminal passed: real terminals, handoff brief, options, links both ways, verified import through a real importer, safe environments.')


if __name__=='__main__':main()
