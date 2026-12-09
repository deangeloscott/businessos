"""Dictation through OMP's own speech settings, without starting a model turn."""
import threading
import time
import atexit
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


def action(app,data):
    global capture
    op=data.get('action')
    if op=='start':
        from workspace_agents import Metadata
        from workspace_native_accounts import omp_pins
        with app.lock:
            choice=app.native_choice('omp');root=app.workspace_path
            env=app.agent_environment(choice) if choice else None
        if not choice or not omp_pins(tuple(choice['argv'])):raise ValueError('Native dictation needs a current OMP connection. You can also use your system’s dictation shortcut in the message box.')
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
