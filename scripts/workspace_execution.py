"""Control only the process tree started for one interface request."""
import os
import signal
import subprocess
import threading
import secrets


class Stopped(Exception):
    pass


class Execution:
    def __init__(self):
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.process = None
        self.interactive = False
        self.permission = 'native'
        self.native_goal = None
        self.goal_control = None
        self.goal_cancelled = False
        self.retry_check_at = None
        self.retry_check = None
        self.on_started = None
        self.interrupt = None
        self.steer = None
        self.follow_up = None
        self.queue_remove = None
        self.set_permission = None  # a running chat that can change its permission mode in place (Claude Code)
        self.interrupt_requested = False
        self.native_options = {}
        self.child_model = ''
        self.native_handler = None
        self.native_cwd = None
        self.native_env = None
        self.attachments = []
        self.notices = []
        self.helpers = set()
        self.controls = {}
        self.queued_inputs = []  # Native-owned follow-ups awaiting their next turn.
        self.consumed_inputs = set()
        self.wake = lambda: None
        self.native_session = None
        self.native_client_tools = None
        self.trace = None
        from workspace_interactions import Requests
        self.requests = Requests()

    def check(self):
        if self.stopped.is_set():
            raise Stopped()

    def control(self,send,value,queued=None):
        ident='aura-control-'+secrets.token_hex(8);ready=threading.Event();result={}
        with self.lock:
            if queued is not None:self.queued_inputs.append(queued);result['queued']=queued
            self.controls[ident]=(ready,result)
        try:
            send({**value,'id':ident})
            if not ready.wait(15):raise ValueError('The native app has not confirmed this update. Check the chat before sending it again.')
            if result.get('error'):raise ValueError(result['error'])
            return result.get('data')
        except Exception:
            with self.lock:
                if queued is not None and queued in self.queued_inputs:self.queued_inputs.remove(queued)
            self.wake()
            raise
        finally:
            with self.lock:self.controls.pop(ident,None)
            self.wake()

    def resolve_control(self,ident,error=None,data=None):
        with self.lock:
            row=self.controls.get(ident)
            if not row:return False
            ready,result=row
            if error:result['error']=str(error)
            if result.get('queued') is not None:
                entry=result['queued']
                if error:
                    if entry in self.queued_inputs:self.queued_inputs.remove(entry)
                else:
                    native=(data or {}).get('queuedSubmission') or {'id':(data or {}).get('admission_id')}
                    if not native.get('id'):
                        result['error']='The native app did not confirm a queued message. Check the chat before sending it again.'
                        if entry in self.queued_inputs:self.queued_inputs.remove(entry)
                    if native.get('id'):entry['id']=native['id']
                    entry['accepted']=True
                    if entry['id'] in self.consumed_inputs and entry in self.queued_inputs:self.queued_inputs.remove(entry)
            result['data']=data
            ready.set();return True

    def consume_queued_input(self,ident):
        if not ident:return
        with self.lock:
            self.consumed_inputs.add(ident)
            entry=next((r for r in self.queued_inputs if ident in {r.get('id'),r.get('client_id')}),None)
            if entry:self.queued_inputs.remove(entry)
            return entry

    def close_controls(self):
        with self.lock:
            for ready,result in self.controls.values():
                if ready.is_set():continue  # a fast final reply must not erase an acknowledgement already received
                result.setdefault('error','The native connection ended before confirming this update. Check the chat before sending it again.')
                ready.set()

    def popen(self, *args, **kwargs):
        with self.lock:
            self.check()
            if os.name == 'nt':
                kwargs['creationflags'] = kwargs.get('creationflags', 0) | subprocess.CREATE_NO_WINDOW
            else:
                kwargs['start_new_session'] = True
            self.process = subprocess.Popen(*args, **kwargs)
            self.native_cwd=kwargs.get('cwd');self.native_env=kwargs.get('env')
            process=self.process
            if self.native_session:
                self.native_session.process=process
                self.native_session.cwd=self.native_cwd;self.native_session.env=self.native_env
        if self.on_started:self.on_started(process)
        return process

    def stop(self):
        if self.native_session and (not self.native_session.active or self.native_session.active.execution is not self):return
        # Native cancellation gets the first chance to settle tools and children; after 5 seconds the process tree is
        # closed. The polite cancel is written to the app's input, which waits if the app has stopped reading it (a
        # hung app), so it goes out on its own thread with the force-close already set: Stop never waits on the app.
        with self.lock:
            interrupt=self.interrupt if self.interrupt and not self.interrupt_requested and self.process and self.process.poll() is None else None
            if interrupt:self.interrupt_requested=True
        if interrupt:
            timer=threading.Timer(5,self._force_if_running);timer.daemon=True;timer.start()
            failed=[]
            def ask():
                try:interrupt()
                except (OSError,ValueError) as error:failed.append(error)
            sender=threading.Thread(target=ask,daemon=True,name='aura-stop');sender.start();sender.join(1)
            if not failed:return  # sent, or still waiting on the app: the timer closes it
            timer.cancel()
        self._force_stop()

    def _force_if_running(self):
        # A kept-open app settles a stopped turn and stays open; by now it may be running the person's next request.
        if self.native_session and (not self.native_session.active or self.native_session.active.execution is not self):return
        with self.lock:
            if not self.process or self.process.poll() is not None:return
        self._force_stop()

    def _force_stop(self):
        with self.lock:
            if self.native_client_tools:self.native_client_tools.close()
            process = self.process
            self.stopped.set()
            for helper in list(self.helpers):
                if helper.poll() is None:helper.terminate()
            if process is None or process.poll() is not None:
                self.requests.close()
                return
            if os.name == 'nt':
                try:
                    result = subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=20)
                except subprocess.TimeoutExpired:
                    process.kill();result = subprocess.CompletedProcess([], 0 if process.poll() is not None else 1)
                if result.returncode and process.poll() is None:
                    self.stopped.clear()
                    raise ValueError('The request could not be stopped. Open your AI app to stop it there.')
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            self.requests.close()
