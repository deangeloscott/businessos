"""Dictation through OMP's own speech settings, without starting a model turn."""
import threading
import time
import atexit
import json
import os
from pathlib import Path
import subprocess
from _common import new_id

lock=threading.RLock()
capture=None


def close(expected=None):
    global capture
    with lock:
        if expected is not None and capture is not expected:return
        row=capture;capture=None
    if row:row['host'].close()


atexit.register(close)


def hermes(app,mode='status',data=None):
    from workspace_hermes import connection
    with app.lock:
        choice=app.native_choice('hermes');root=app.workspace_path
        env=app.agent_environment(choice) if choice else None
    launch=connection(choice['argv'],choice.get('native_options')) if choice else None
    if not launch or not launch[1]:return {'ready':False}
    argv,native_root=launch
    profile=((choice.get('native_options') or {}).get('session') or {}).get('profile','')
    if mode=='transcribe' and (data or {}).get('profile','')!=profile:raise ValueError('The speech profile changed. Your recording was not sent to another service.')
    command=[argv[0],'-P','-u',str(Path(__file__).with_name('workspace_hermes_voice.py')),native_root,mode,profile]
    env={**env,'HERMES_DISABLE_LAZY_INSTALLS':'1','HF_HUB_OFFLINE':'1','TRANSFORMERS_OFFLINE':'1'}
    flags={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
    done=subprocess.run(command,input=json.dumps(data or {}),cwd=root,env=env,capture_output=True,text=True,encoding='utf-8',timeout=180 if mode=='transcribe' else 25,**flags)
    try:result=json.loads(done.stdout.strip().splitlines()[-1])
    except (ValueError,IndexError):raise ValueError('Hermes speech could not be checked. Open Hermes to check its speech settings.')
    if result.get('error'):raise ValueError(result['error'])
    return {**result,'profile':profile}


def omp_status(choice,root,env):
    if not choice:return {'ready':False}
    from workspace_context_settings import run
    from workspace_agents import base_command
    command=base_command(choice['argv'])
    config=json.loads(run(command,['config','list','--json'],root,env))
    def value(key):
        row=config.get(key)
        return row.get('value') if isinstance(row,dict) else row
    role=value('modelRoles.dictation')
    if value('stt.enabled') is False:return {'ready':False}
    # Native local dictation can download on first use. Until its RPC exposes a
    # no-download preflight, only an explicitly configured cloud role is safe.
    if not isinstance(role,str) or role.startswith('local/'):
        return {'ready':False,'note':'OMP’s speech selection uses local models. Use an already available speech service or set up speech in OMP first.'}
    from workspace_agents import Metadata
    host=Metadata(command,'omp',root,env)
    try:models=host.call('get_available_models').get('models',[])
    finally:host.close()
    if not any(m.get('provider','')+'/'+m.get('id','')==role and m.get('api')=='openai-transcriptions' for m in models):
        return {'ready':False,'note':'OMP could not confirm a cloud dictation model. Nothing has been downloaded.'}
    return {'ready':True,'backend':'omp','capture':'host','label':'OMP · configured speech service',
            'cost_note':'Uses OMP’s configured speech service. Speech charges are not reported by OMP.'}


def action(app,data):
    global capture
    op=data.get('action')
    if op=='status':
        notes=[]
        try:
            status=hermes(app)
            if status.get('ready'):return status
            if status.get('note'):notes.append(status['note'])
        except (OSError,ValueError,subprocess.SubprocessError):pass
        with app.lock:
            choice=app.native_choice('omp');root=app.workspace_path;env=app.agent_environment(choice) if choice else None
        try:
            status=omp_status(choice,root,env)
            if status.get('ready'):return status
            if status.get('note'):notes.append(status['note'])
        except (OSError,ValueError,subprocess.SubprocessError):pass
        return {'ready':False,'note':' '.join(notes) or 'Use your system’s dictation shortcut in the message box. No speech downloads are required by Aura.'}
    if op=='transcribe':return hermes(app,'transcribe',data)
    if op=='start':
        from workspace_agents import Metadata
        from workspace_native_accounts import omp_pins
        with app.lock:
            choice=app.native_choice('omp');root=app.workspace_path
            env=app.agent_environment(choice) if choice else None
        if not choice or not omp_pins(tuple(choice['argv'])):raise ValueError('Native dictation needs a current OMP connection. You can also use your system’s dictation shortcut in the message box.')
        status=omp_status(choice,root,env)
        if not status.get('ready'):raise ValueError(status.get('note') or 'Set up speech in OMP first. Nothing has been downloaded.')
        with lock:
            if capture:raise ValueError('Dictation is already open. Stop it in its original window first.')
            host=Metadata(choice['argv'],'omp',root,env)
            row=capture={'id':new_id(24),'host':host,'touched':time.monotonic(),'starting':True}
        try:host.call('dictation_start',captureId=row['id'],timeout=25)
        except Exception:
            close(row);raise
        row['starting']=False
        def watchdog():
            with lock:
                if capture is not row:return
                expired=time.monotonic()-row['touched']>20
            if expired:close(row)
            else:
                timer=threading.Timer(10,watchdog);timer.daemon=True;timer.start()
        watchdog()
        return {'id':row['id'],'status':'recording'}
    with lock:
        row=capture
        if not row or row['id']!=data.get('id'):raise ValueError('This dictation session ended. No message was sent.')
        if row['starting']:raise ValueError('Dictation is still starting.')
        if op=='heartbeat':row['touched']=time.monotonic();return {'status':'recording'}
        if op not in {'stop','cancel'}:raise ValueError('Choose a dictation action.')
        row['starting']=True;row['touched']=time.monotonic()+30  # allow the native stop call to flush its transcript
    try:return {'text':row['host'].call('dictation_stop',timeout=30).get('text','') if op=='stop' else ''}
    finally:close(row)
