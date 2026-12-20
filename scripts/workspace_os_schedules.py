"""AURA tasks on the computer's own scheduler: Task Scheduler on Windows, launchd on macOS, and on Linux systemd user
timers (cron where systemd isn't running).

For AI apps without a scheduler AURA can reach, a task is an entry in the operating system's scheduler that runs one
request through that app, in the business's workspace, with the permission chosen when it was set up. The operating
system decides when it runs; AURA keeps the request (name, instructions, app, model) and the last few results on this
computer, and can list, pause, resume, change and remove each task with the system's own commands. Everything AURA
adds is named for AURA: the "AURA" folder in Task Scheduler, com.viraltrac.aura.task.* launch agents, aura-task-*
systemd units, and cron lines marked "aura-task". Tasks run while the person is signed in (on Linux with cron, while the
computer is on), and stay on the scheduler if the AURA folder is deleted, until removed. A run missed while the computer
slept or was off happens once when it is back (cron alone can't), and every run is told to check what is already done
first. A run never starts while the task's previous run is still going.

The scheduler starts programs with a minimal search path on macOS and Linux, so each task keeps the search path of the
AURA that set it up, which is where its AI app was found. When AURA moves to a new folder (an upgrade), or a Linux
computer gains systemd, its tasks move with it the next time AURA starts.

  workspace_os_schedules.py create --business-id <id> --app claude --name "Weekly check" --when "weekly mon 09:00"
                                    --prompt-file <file> [--model <id>] [--effort <level>] [--permission <mode>]
                                    [--collection <collection id>]   (keeps that collection current: adds its method and links them)
  workspace_os_schedules.py list | pause <id> | resume <id> | remove <id> | edit <id> [--when ...] [--prompt-file ...]
  workspace_os_schedules.py run <id>        (what the scheduler calls)
  workspace_os_schedules.py remove-all      (before deleting AURA: removes every AURA task from this computer's scheduler)

When: "hourly", "daily HH:MM", "weekly mon HH:MM" (mon..sun), "monthly D HH:MM" or "quarterly D HH:MM" (D 1-28; quarterly runs in
January, April, July and October), local time.
"""
import argparse,json,os,plistlib,re,subprocess,sys,time
from contextlib import contextmanager
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from _common import PRODUCT_ROOT,new_id,workspace_root,workspace_scope
from workspace_startup import VisualInstance,state_dir,takes_over,workspace_settings_path

import workspace_apps
from workspace_schedules import task_id

# The named modes also support the existing explicit --permission full shorthand.
FULL = workspace_apps.unattended()
APPS = tuple(FULL)
NAMES = {kind:workspace_apps.name(kind) for kind in APPS}
DAYS = ('mon','tue','wed','thu','fri','sat','sun')
QUARTER_MONTHS = (1,4,7,10)  # quarterly runs in these months, the same on every system
FLAGS = {'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}


def store():return state_dir()/'os-tasks'


@contextmanager
def scheduler_change():
    # The CLI and browser share one OS scheduler. Keep registration and the saved definition in step.
    guard=VisualInstance(store())
    guard.path=store().parent/'os-scheduler.json'
    if not guard.acquire():raise ValueError('Another scheduled task change is in progress. Try again in a moment.')
    try:yield
    finally:guard.close()


def definition_path(ident):
    if not re.fullmatch(r'[A-Za-z0-9_-]{6,40}',str(ident)):raise ValueError('Choose an AURA task on this computer.')
    return store()/f'{ident}.json'
def load(ident):
    try:return json.loads(definition_path(ident).read_text(encoding='utf-8'))
    except FileNotFoundError:raise ValueError('This task is no longer on this computer. Refresh the task list.') from None
def save(task):
    path=definition_path(task['id']);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(task,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
def definitions():
    rows=[]
    for path in sorted(store().glob('*.json')) if store().is_dir() else []:
        if path.name.endswith(('.runs.json','.usage.json')):continue  # a task's run history and usage, not tasks
        try:rows.append(json.loads(path.read_text(encoding='utf-8')))
        except (OSError,ValueError):continue
    return rows


def parse_when(text):
    """The small timing format this helper accepts; the AI that set the task up turns the person's words into it."""
    words=str(text or '').strip().lower().split()
    clock=lambda v:re.fullmatch(r'([01]?\d|2[0-3]):([0-5]\d)',v or '')
    if words==['hourly']:return {'every':'hourly'}
    if len(words)==2 and words[0]=='daily' and clock(words[1]):return {'every':'daily','time':words[1].zfill(5)}
    if len(words)==3 and words[0]=='weekly' and words[1][:3] in DAYS and clock(words[2]):return {'every':'weekly','day':words[1][:3],'time':words[2].zfill(5)}
    if len(words)==3 and words[0] in {'monthly','quarterly'} and words[1].isdigit() and 1<=int(words[1])<=28 and clock(words[2]):return {'every':words[0],'day':int(words[1]),'time':words[2].zfill(5)}
    raise ValueError('Use "hourly", "daily 09:00", "weekly mon 09:00", "monthly 15 09:00" or "quarterly 15 09:00" (local time).')
def when_text(when):
    """The same timing in the format parse_when reads, for editing."""
    return ' '.join(str(v) for v in (when['every'],when.get('day'),when.get('time')) if v is not None)
def rrule(when):
    """The timing as a calendar rule, the form AURA's task list already reads for grouping and next-run display."""
    if when['every']=='hourly':return 'FREQ=HOURLY'
    hour,minute=(int(v) for v in when['time'].split(':'));base=f'FREQ={when["every"].upper()};BYHOUR={hour};BYMINUTE={minute}'
    if when['every']=='weekly':base+=';BYDAY='+when['day'][:2].upper()
    if when['every']=='quarterly':base=base.replace('FREQ=QUARTERLY','FREQ=MONTHLY;INTERVAL=3')
    if when['every'] in {'monthly','quarterly'}:base+=f';BYMONTHDAY={when["day"]}'
    return base
def describe_when(when):
    if when['every']=='hourly':return 'Every hour'
    at=when['time']
    if when['every']=='daily':return f'Every day at {at}'
    if when['every']=='weekly':return f"Every {['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'][DAYS.index(when['day'])]} at {at}"
    if when['every']=='quarterly':return f"Every three months on day {when['day']} at {at} (January, April, July, October)"
    return f"Monthly on day {when['day']} at {at}"


def _runner(ident):
    python=Path(sys.executable)
    quiet=python.with_name('pythonw.exe')  # no console window flashing up on Windows
    # The scheduler starts without AURA's environment, so a separate settings folder (as previews use) is passed along.
    return [str(quiet if os.name=='nt' and quiet.is_file() else python),str(PRODUCT_ROOT/'scripts/workspace_os_schedules.py'),'run',ident,
            *(['--state',os.environ['AURA_STATE_DIR']] if os.environ.get('AURA_STATE_DIR') else [])]
def _holdings(task):
    """What the workspace already holds, read when the task runs (not saved into its text, where it would go stale)."""
    try:
        import workspace_summary
        with workspace_scope(task['workspace']):return '\n\n'+workspace_summary.note(task['business_id']).strip()
    except Exception:return ''  # an extra for the AI; the run goes ahead without it


def _call(argv,data=None,*,timeout=60):
    try:done=subprocess.run(argv,input=data,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout,**FLAGS)
    except FileNotFoundError:raise ValueError(f"This computer has no {Path(argv[0]).name} to schedule tasks with.") from None
    if done.returncode:raise ValueError((done.stderr or done.stdout).strip()[-400:] or 'The computer\'s scheduler did not accept this change.')
    return done.stdout


# Windows: the AURA folder in Task Scheduler.
def _win_create(task):
    """schtasks sets the timing (it covers hourly to monthly); PowerShell sets the action, which has no 261-character
    limit on the command the way schtasks /TR does."""
    when=task['when'];name='\\AURA\\'+task['id']
    argv=['schtasks','/Create','/F','/TN',name,'/TR','cmd.exe']
    every=when['every']
    if every=='hourly':argv+=['/SC','HOURLY']
    elif every=='quarterly':argv+=['/SC','MONTHLY','/M','JAN,APR,JUL,OCT','/D',str(when['day']),'/ST',when['time']]
    else:argv+=['/SC',every.upper(),*(['/D',str(when['day']).upper()] if every!='daily' else []),'/ST',when['time']]
    _call(argv)
    program,*rest=_runner(task['id']);quote=lambda v:"'"+str(v).replace("'","''")+"'"
    arguments=' '.join(f'"{a}"' for a in rest)
    # Task Scheduler's defaults skip a run on battery and stop one when a laptop is unplugged; a missed run happens
    # once when the computer is back, as on macOS. One run at a time is its default.
    _call(['powershell','-NoProfile','-NonInteractive','-Command',
           f"$a=New-ScheduledTaskAction -Execute {quote(program)} -Argument {quote(arguments)} -WorkingDirectory {quote(task['workspace'])}; "
           "$s=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable; "
           "Set-ScheduledTask -ErrorAction Stop -TaskPath '\\AURA\\' -TaskName "+quote(task['id'])+" -Action $a -Settings $s | Out-Null"])
    if task.get('paused'):_call(['schtasks','/Change','/TN',name,'/DISABLE'])


_STATUS={'at':0,'rows':None}
def _win_status():
    if time.time()-_STATUS['at']<15:return _STATUS['rows']  # the list refreshes often; asking Windows each time starts PowerShell
    _STATUS.update(at=time.time(),rows=_win_status_now());return _STATUS['rows']
def _win_status_now():
    # No AURA folder in Task Scheduler means no AURA tasks, not a scheduler that can't be read.
    script=("$t=try{Get-ScheduledTask -TaskPath '\\AURA\\' -ErrorAction Stop}catch{if($_.CategoryInfo.Category -eq 'ObjectNotFound'){@()}else{throw}}; "
            "$t | ForEach-Object { $i=$_|Get-ScheduledTaskInfo; "
            "[pscustomobject]@{id=$_.TaskName;state=[string]$_.State;next=if($i.NextRunTime){$i.NextRunTime.ToString('s')}else{''}} } | ConvertTo-Json -Compress")
    try:
        out=_call(['powershell','-NoProfile','-NonInteractive','-Command',script],timeout=8).strip()
        rows=json.loads(out) if out else []
    except (ValueError,OSError,subprocess.SubprocessError):return None
    return {r['id']:r for r in ([rows] if isinstance(rows,dict) else rows)}


# macOS: one launch agent per task.
def _mac_label(ident):return f'com.viraltrac.aura.task.{ident}'
def _mac_plist(ident):return Path.home()/'Library/LaunchAgents'/f'{_mac_label(ident)}.plist'
def _mac_create(task):
    # Disabled keeps a paused task from coming back when launchd loads the person's agents at the next sign-in.
    when=task['when'];plist={'Label':_mac_label(task['id']),'ProgramArguments':_runner(task['id']),'WorkingDirectory':task['workspace'],
                             'Disabled':bool(task.get('paused'))}
    if when['every']=='hourly':plist['StartInterval']=3600
    else:
        hour,minute=(int(v) for v in when['time'].split(':'));slot={'Hour':hour,'Minute':minute}
        if when['every']=='weekly':slot['Weekday']=(DAYS.index(when['day'])+1)%7
        if when['every'] in {'monthly','quarterly'}:slot['Day']=when['day']
        plist['StartCalendarInterval']=[{**slot,'Month':m} for m in QUARTER_MONTHS] if when['every']=='quarterly' else slot
    path=_mac_plist(task['id']);path.parent.mkdir(parents=True,exist_ok=True)
    _mac_unload(task['id']);path.write_bytes(plistlib.dumps(plist))
    if not task.get('paused'):_call(['launchctl','bootstrap',f'gui/{os.getuid()}',str(path)])
def _mac_unload(ident):
    try:subprocess.run(['launchctl','bootout',f'gui/{os.getuid()}/{_mac_label(ident)}'],capture_output=True,timeout=30)
    except (OSError,subprocess.SubprocessError):pass


# Linux: a systemd user timer per task, the native scheduler on most Linux desktops; where systemd isn't running, a
# line in the person's own crontab.
_SYSTEMD={}
def _systemd():
    """Whether this person's systemd is running to start timers (checked once per run of this helper)."""
    if 'ok' not in _SYSTEMD:
        try:_SYSTEMD['ok']=subprocess.run(['systemctl','--user','show-environment'],capture_output=True,timeout=15).returncode==0
        except (OSError,subprocess.SubprocessError):_SYSTEMD['ok']=False
    return _SYSTEMD['ok']
def _via():return 'taskscheduler' if os.name=='nt' else 'launchd' if sys.platform=='darwin' else 'systemd' if _systemd() else 'cron'
def runs_while():
    """When tasks on this computer's scheduler can run, in the person's words."""
    return 'the computer is on' if _via()=='cron' else "you're signed in"
def _unit_dir():return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'systemd/user'
def _unit(ident,kind):return _unit_dir()/f'aura-task-{ident}.{kind}'
def _systemctl(*argv):return _call(['systemctl','--user',*argv])
def _literal(value):return str(value).replace('%','%%')  # systemd expands %-specifiers in most settings
def _quoted(value,command=True):
    """One quoted value in a unit file, kept literal: specifiers, and in a command its $variables too."""
    value=_literal(value).replace('\\','\\\\').replace('"','\\"')
    return '"'+(value.replace('$','$$') if command else value)+'"'
def _calendar(when):
    if when['every']=='hourly':return '*-*-* *:00:00'
    at=when['time']+':00'
    if when['every']=='daily':return f'*-*-* {at}'
    if when['every']=='weekly':return f"{when['day'].capitalize()} *-*-* {at}"
    if when['every']=='quarterly':return f"*-{','.join(f'{m:02d}' for m in QUARTER_MONTHS)}-{int(when['day']):02d} {at}"
    return f"*-*-{int(when['day']):02d} {at}"
def _systemd_create(task):
    """A oneshot service that runs the task and a timer that starts it. systemd never starts a service that is still
    running, and Persistent= runs a missed time once when the computer is back."""
    folder=_unit_dir();folder.mkdir(parents=True,exist_ok=True)
    name=_literal(re.sub(r'[\r\n]',' ',task['name']))
    _unit(task['id'],'service').write_text(
        f"[Unit]\nDescription=AURA task: {name}\n\n[Service]\nType=oneshot\nWorkingDirectory={_literal(task['workspace'])}\n"
        f"Environment={_quoted('PATH='+task.get('path',''),command=False)}\nExecStart={' '.join(_quoted(a) for a in _runner(task['id']))}\n",encoding='utf-8')
    _unit(task['id'],'timer').write_text(
        f"[Unit]\nDescription=AURA task: {name}\n\n[Timer]\nOnCalendar={_calendar(task['when'])}\nPersistent=true\n\n"
        "[Install]\nWantedBy=timers.target\n",encoding='utf-8')
    _systemctl('daemon-reload')
    _systemctl('disable' if task.get('paused') else 'enable','--now',f"aura-task-{task['id']}.timer")
def _systemd_remove(ident):
    try:subprocess.run(['systemctl','--user','disable','--now',f'aura-task-{ident}.timer'],capture_output=True,timeout=30)
    except (OSError,subprocess.SubprocessError):pass
    for kind in ('timer','service'):_unit(ident,kind).unlink(missing_ok=True)
    try:subprocess.run(['systemctl','--user','daemon-reload'],capture_output=True,timeout=30)
    except (OSError,subprocess.SubprocessError):pass
def _systemd_ids():
    folder=_unit_dir()
    return {p.name[len('aura-task-'):-len('.timer')] for p in folder.glob('aura-task-*.timer')} if folder.is_dir() else set()
def _cron_lines():
    try:done=subprocess.run(['crontab','-l'],capture_output=True,text=True,timeout=30)
    except FileNotFoundError:raise ValueError('This computer has neither systemd nor cron running to schedule tasks with. Set the task up in an AI app with its own scheduler.') from None
    return done.stdout.splitlines() if done.returncode==0 else []
def _cron_ids():
    try:return {m[1] for m in (re.search(r'# aura-task:([A-Za-z0-9_-]+)$',l) for l in _cron_lines()) if m}
    except ValueError:return set()
def _cron_remove(ident):
    if ident not in _cron_ids():return
    _cron_write([l for l in _cron_lines() if not l.endswith(f'# aura-task:{ident}')])
def _sh(value):return "'"+str(value).replace("'","'\\''")+"'"
def _cron_write(lines):_call(['crontab','-'],'\n'.join(lines)+'\n')
def _cron_create(task):
    when=task['when'];mark=f"# aura-task:{task['id']}"
    hour,minute=(when.get('time') or '0:0').split(':')
    every=when['every']
    if every=='hourly':spec='0 * * * *'
    elif every=='daily':spec=f'{int(minute)} {int(hour)} * * *'
    elif every=='weekly':spec=f'{int(minute)} {int(hour)} * * {(DAYS.index(when["day"])+1)%7}'
    elif every=='quarterly':spec=f'{int(minute)} {int(hour)} {when["day"]} {",".join(map(str,QUARTER_MONTHS))} *'
    else:spec=f'{int(minute)} {int(hour)} {when["day"]} * *'
    command=' '.join(_sh(a) for a in _runner(task['id']))
    # cron turns an unescaped % into a line break, even inside quotes
    line=('#AURA-PAUSED ' if task.get('paused') else '')+f"{spec} cd {_sh(task['workspace'])} && {command}".replace('%',r'\%')+f" {mark}"
    _cron_write([l for l in _cron_lines() if not l.endswith(mark)]+[line])


def _place(task):
    task['runner']=_runner(task['id'])  # what follow() compares, so tasks move along with AURA
    via=_via()
    if task.get('via') and task['via']!=via:_remove_native(task['id'],task['via'])  # cron before systemd was running
    task['via']=via
    if os.name=='nt':_win_create(task)
    elif sys.platform=='darwin':_mac_create(task)
    elif via=='systemd':_systemd_create(task)
    else:_cron_create(task)


def _native_ids():
    """Every AURA task this computer's scheduler holds, whether or not this AURA still has its definition."""
    if os.name=='nt':
        found=_win_status_now()
        if found is None:raise ValueError("This computer's Task Scheduler could not be read.")
        return set(found)
    if sys.platform=='darwin':
        folder=Path.home()/'Library/LaunchAgents';prefix=_mac_label('')
        return {p.name[len(prefix):-len('.plist')] for p in folder.glob(prefix+'*.plist')} if folder.is_dir() else set()
    if _via()=='cron':return {m[1] for m in (re.search(r'# aura-task:([A-Za-z0-9_-]+)$',l) for l in _cron_lines()) if m}
    return _systemd_ids()|_cron_ids()


def follow():
    """When AURA runs from a different folder or Python than a task was set up with (an upgrade, a move), point the
    task at this one, so deleting the old folder doesn't quietly stop it."""
    moved=[]
    for task in definitions():
        if task.get('runner')==_runner(task['id']) and task.get('via',_via())==_via():continue
        # A task an AURA Git checkout opened beside stays with the AURA folder it was set up from (workspace_startup.takes_over).
        runner=task.get('runner') or []
        if len(runner)>1 and not takes_over(PRODUCT_ROOT,Path(runner[1]).parents[1]):continue
        try:
            task.setdefault('path',os.environ.get('PATH',''));_place(task);save(task);moved.append(task['id'])
        except (ValueError,OSError,subprocess.SubprocessError):continue  # listed as it is, so the person sees its state
    if moved:_STATUS['at']=0
    return moved


def budget_value(value):
    """An optional monthly budget in dollars: empty for none."""
    if value in (None,''):return None
    try:value=round(float(value),2)
    except (TypeError,ValueError):raise ValueError('Enter the monthly budget as an amount, such as 10 or 25.50.') from None
    if not 0<value<=100000:raise ValueError('Enter a monthly budget above $0.')
    return value


def create(bid,app,name,when,prompt,model='',effort='',permission='',workspace=None,model_name='',credential='',billing_access='',account_id='',budget_usd=None):
    """Add a task to the computer's scheduler. Nobody is there to approve anything while it runs, so it has full access
    unless the person chose a narrower setting for it."""
    import workspace_permissions
    from workspace_connections import Connections
    if app not in APPS:raise ValueError('This app keeps its own scheduler; set the task up there.')
    Connections(state_dir()).require_scheduled_key(app,credential)
    if credential:billing_access='api'
    name=str(name or '').strip()[:120];prompt=str(prompt or '').strip()
    if not name or not prompt or len(prompt)>20000:raise ValueError('Give the task a name and instructions of up to 20,000 characters.')
    root=Path(workspace or workspace_root()).resolve()
    permission=workspace_permissions.validate(app,FULL[app] if permission in {'','full'} else permission)
    if not (root/'instances'/bid).is_dir():raise ValueError('Choose a business in this workspace.')
    task={'id':new_id(9).replace('-','x'),'business_id':bid,'app':app,'name':name,'prompt':prompt,'when':parse_when(when),'model':model,'model_name':str(model_name or '')[:120],'effort':effort,
          'permission':permission,'workspace':str(root),'created':time.time(),'paused':False,'path':os.environ.get('PATH','')}
    task.update(credential=credential,billing_access=billing_access,account_id=account_id)
    if budget_value(budget_usd) is not None:task['budget_usd']=budget_value(budget_usd)
    with scheduler_change():
        try:
            _place(task)
            save(task)
        except (OSError,ValueError,subprocess.SubprocessError):
            try:_remove_native(task['id'],task.get('via'))
            except (OSError,ValueError,subprocess.SubprocessError) as rollback:
                raise ValueError('Task creation could not be confirmed. Check the computer’s scheduler before trying again.') from rollback
            raise
        _STATUS['at']=0  # the next list reads the scheduler again, so the new task shows as it is
    return task


def _remove_native(ident,via=None):
    _STATUS['at']=0
    if os.name=='nt':
        try:_call(['schtasks','/Delete','/F','/TN',f'\\AURA\\{ident}'])
        except ValueError:
            if ident in _native_ids():raise
    elif sys.platform=='darwin':_mac_unload(ident);_mac_plist(ident).unlink(missing_ok=True)
    elif via=='cron':_cron_remove(ident)
    elif via=='systemd':_systemd_remove(ident)
    else:  # either kind, so nothing is left behind
        if _systemd() or _unit(ident,'timer').exists():_systemd_remove(ident)
        _cron_remove(ident)


def change(ident,action,values=None):
    with scheduler_change():
        return _change(ident,action,values)


def _change(ident,action,values=None):
    previous=load(ident)
    task=dict(previous)
    if action in {'pause','resume'}:task['paused']=action=='pause'
    elif action=='edit':
        values=dict(values or {})
        if 'when' in values:task['when']=parse_when(values['when'])
        for key in ('name','prompt','model','model_name','effort','billing_access'):
            if key in values and str(values[key]).strip():task[key]=str(values[key]).strip()
        task.pop('billing_label',None)  # worked out when listed
        if 'credential' in values:
            task['credential']=values['credential']
            task['account_id']=values.get('account_id','')
            if 'billing_access' not in values:task.pop('billing_access',None)
        elif task.get('model')!=previous.get('model'):
            for key in ('credential','billing_access','model_name','account_id'):task.pop(key,None)
        if 'budget_usd' in values:
            budget=budget_value(values['budget_usd'])
            if budget is None:task.pop('budget_usd',None)
            else:task['budget_usd']=budget
        if values.get('permission'):
            from workspace_permissions import validate
            mode=values['permission']
            task['permission']=validate(task['app'],FULL[task['app']] if mode=='full' else mode)
        if 'credential' in values:
            from workspace_connections import Connections
            Connections(state_dir()).require_scheduled_key(task['app'],task['credential'])
    elif action=='remove':
        _remove_native(ident)
        try:_keep_usage(task)
        except OSError:pass  # its usage history is a convenience; removing the task matters more
        definition_path(ident).unlink(missing_ok=True);definition_path(ident).with_suffix('.runs.json').unlink(missing_ok=True)
        definition_path(ident).with_suffix('.usage.json').unlink(missing_ok=True)
        definition_path(ident).with_suffix('.lock').unlink(missing_ok=True)
        return {**task,'status':'removed'}
    else:raise ValueError('Choose pause, resume, edit or remove.')
    def apply_schedule(value):
        if os.name=='nt' and action in {'pause','resume'}:
            _call(['schtasks','/Change','/TN',f'\\AURA\\{ident}','/DISABLE' if value['paused'] else '/ENABLE'])
        else:
            _place(value)

    # The OS only owns timing and pause state. Editing the prompt, model, or permissions needs no re-registration.
    if action=='edit' and task['when']==previous['when']:
        save(task)
        return task
    try:
        apply_schedule(task)
        save(task)
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        try:apply_schedule(dict(previous))
        except (OSError,ValueError,subprocess.SubprocessError) as rollback:
            raise ValueError('The change could not be confirmed. Check this task in the computer’s scheduler before trying again.') from rollback
        detail=f' {error}' if isinstance(error,ValueError) else ''
        raise ValueError('Couldn’t save the change. The previous schedule was restored.'+detail) from error
    finally:
        _STATUS['at']=0
    return task


def remove_all():
    """Every AURA task on this computer's scheduler, gone: before deleting AURA. Names what was removed."""
    with scheduler_change():
        removed=[_change(t['id'],'remove')['name'] for t in definitions()]
        for ident in _native_ids():  # entries this settings folder has no definition for (another one, or deleted)
            _remove_native(ident);removed.append(f'{ident} (no saved details)')
        return removed


def runs(ident):
    try:return json.loads(definition_path(ident).with_suffix('.runs.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):return []


def paid(task):
    """A task billed per use (an API key or route), which budgets apply to."""
    return bool(task.get('credential')) or task.get('billing_access') in {'api','openrouter'}


def ledger(ident):
    """What each run of a task used (date, cost, tokens), kept for two months: budgets and Usage & spend count from it,
    while the run history itself keeps only the last 20 runs."""
    try:rows=json.loads(definition_path(ident).with_suffix('.usage.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):return []
    return rows if isinstance(rows,list) else []


def _note_usage(ident, entry):
    cutoff=time.strftime('%Y-%m-%dT%H:%M:%S',time.localtime(time.time()-62*86400))
    rows=[r for r in ledger(ident) if isinstance(r,dict) and str(r.get('at',''))>=cutoff]+[entry]
    path=definition_path(ident).with_suffix('.usage.json');tmp=path.with_suffix('.tmp-usage')
    tmp.write_text(json.dumps(rows[-5000:]),encoding='utf-8');tmp.replace(path)


def spent_this_month(task_runs):
    """What these runs cost this calendar month, from what each app reported (apps that don't report cost add nothing)."""
    month=time.strftime('%Y-%m')
    return round(sum(float(r['cost_usd']) for r in task_runs if str(r.get('at','')).startswith(month)
                     and r.get('billing')=='api' and isinstance(r.get('cost_usd'),(int,float))),4)


def _usage_row(task, run):
    """One scheduled run as a usage record, in the same shape as a chat request's. Runs aren't chats, so nothing is
    counted twice; a run done as a chat instead (Run now) is counted as that chat."""
    import workspace_usage
    usage=run.get('usage') or {}
    if not usage and not isinstance(run.get('cost_usd'),(int,float)):return None
    try:at=time.mktime(time.strptime(str(run.get('at','')),'%Y-%m-%dT%H:%M:%S'))
    except ValueError:return None
    row={k:usage[k] for k in workspace_usage.FIELDS if workspace_usage.number(usage.get(k)) is not None}
    if isinstance(run.get('cost_usd'),(int,float)):row.update(cost_usd=run['cost_usd'],cost_kind='est')
    # Older ledgers didn't record the route. An edit today says nothing about those runs.
    return {**row,**workspace_usage.account_fields(run.get('usage_account')),'id':f"task-{task['id']}-{run.get('run_id') or run.get('at')}",'chat_id':'','business_id':task.get('business_id',''),'at':at,
            'agent':NAMES.get(task.get('app'),task.get('app',''))+' · scheduled','model':run.get('model',''),
            'billing':run.get('billing','unknown'),'task':run.get('name','Scheduled task'),
            'task_id':run.get('task_id') or task_id(task['app'],'computer',task['id'])}


def _archive():return store().parent/'removed-task-usage.json'  # beside the task folder, not one of its tasks


def receipts(bid, workspace):
    """Usage of this business's scheduled runs on this computer's scheduler, including tasks since removed."""
    root=str(Path(workspace).resolve()).casefold()
    rows=[]
    for task in definitions():
        if task.get('business_id')==bid and str(Path(task.get('workspace','')).resolve()).casefold()==root:
            rows.extend(r for r in (_usage_row(task,run) for run in ledger(task['id'])) if r)
    try:kept=json.loads(_archive().read_text(encoding='utf-8'))
    except (OSError,ValueError):kept=[]
    rows.extend(r for r in kept if isinstance(r,dict) and r.get('business_id')==bid and str(r.get('workspace','')).casefold()==root)
    return rows


def _keep_usage(task):
    """A removed task's instructions and replies go; what its runs used stays in Usage & spend."""
    rows=[dict(r,workspace=str(Path(task.get('workspace','')).resolve())) for r in (_usage_row(task,run) for run in ledger(task['id'])) if r]
    if not rows:return
    try:kept=json.loads(_archive().read_text(encoding='utf-8'))
    except (OSError,ValueError):kept=[]
    tmp=_archive().with_suffix('.tmp');tmp.write_text(json.dumps((kept+rows)[-10000:]),encoding='utf-8');tmp.replace(_archive())


def budget_status(preferences, bid, workspace=None):
    """The business's monthly API budget from Usage & spend, against what its chats and scheduled tasks reported."""
    import workspace_usage
    budget=workspace_usage.number(((preferences or {}).get('usage_settings') or {}).get(bid,{}).get('budget_usd'))
    if not budget:return {'budget':None,'spent':None,'reached':False}
    shown={**(preferences or {}),'usage_receipts':[*(preferences or {}).get('usage_receipts',[]),*(receipts(bid,workspace) if workspace else [])]}
    spent=round(workspace_usage.summary(shown,bid,'','month')['budget_costs'].get('cost_usd') or 0,2)
    return {'budget':budget,'spent':spent,'reached':spent>=budget}


def listed():
    """Each AURA task with what the scheduler reports (Windows) or knows (macOS, Linux)."""
    tasks=definitions()
    if not tasks:return []
    status=_win_status() if os.name=='nt' else None
    try:present=None if os.name=='nt' else _native_ids()
    except (ValueError,OSError,subprocess.SubprocessError):present=None
    rows=[]
    for task in tasks:
        history=runs(task['id']);seen=(status or {}).get(task['id']);last=(history or [{}])[-1]
        gone=(status is not None and not seen) or (present is not None and task['id'] not in present)
        available=status is not None if os.name=='nt' else present is not None
        state='unavailable' if not available else 'missing' if gone else 'paused' if task.get('paused') or (seen or {}).get('state')=='Disabled' else 'active'
        rows.append({**task,'schedule':describe_when(task['when']),'status':state,
                     'next_run':(seen or {}).get('next',''),'last_run':last.get('at',''),'last_status':last.get('status',''),'last_error':last.get('error',''),'last_coverage':last.get('coverage',''),
                     **({'month_spend_usd':spent_this_month(ledger(task['id']))} if paid(task) else {})})
    return rows


def collection_id(task):
    block=re.search(r'\[Aura results\].*?\[/Aura results\]',task.get('prompt') or '',re.S)
    found=re.search(r'Collection: (col_[A-Za-z0-9]+)',block.group(0)) if block else None
    return found.group(1) if found else None


def run_check(task,run_id):
    """Only this invocation's check can trigger more work. External MCP servers may not inherit AURA_PRODUCER."""
    import workspace_collections
    with workspace_scope(task['workspace']):
        d=workspace_collections.read(task['business_id'],collection_id(task))
    check=next((c for c in reversed(d['checks']) if c.get('run_id')==run_id or
                (c.get('by') or {}).get('run_id')==run_id),None)
    if not check:return None,[]
    coverage=check['coverage']
    key=workspace_collections.source_key(d)
    attempted={key(ref) for k in ('checked','failed') for ref in coverage.get(k,[])}
    return check,[s['reference'] for s in d.get('source_refs',[]) if key(s['reference']) not in attempted]


def current_instructions(task):
    """The task's request with AURA's collection instructions as they are today. A task keeps the [Aura results] block
    it was given when it was made, so a better method would never reach tasks that already exist; each run gets the
    current one instead. Anything AURA can't refresh is left exactly as written."""
    text=task.get('prompt') or ''
    cid=collection_id(task)
    if not cid:return text
    block=re.search(r'\[Aura results\].*?\[/Aura results\]',text,re.S)
    try:
        import workspace_collections
        with workspace_scope(task['workspace']):fresh=workspace_collections.instructions(task['business_id'],cid).strip()
    except Exception:return text
    return text[:block.start()]+fresh+text[block.end():]


class Stopped(ValueError):
    """Do not start another app request after a change or a budget stop."""


def check_run(task,pending=0):
    current=load(task['id'])
    if current.get('paused'):raise Stopped('Paused')
    if current!=task:raise Stopped('Task settings changed. The earlier request was stopped before continuing.')
    if not (Path(task['workspace'])/'instances'/task['business_id']).is_dir():
        raise ValueError('This business is no longer in its workspace. Remove the task, or move the business back.')
    if not paid(task):return
    own=task.get('budget_usd');spent=spent_this_month(ledger(task['id']))+pending
    if isinstance(own,(int,float)) and spent>=own:
        raise Stopped(f'Skipped: this task has used its ${own:.2f} budget for the month (${spent:.2f}). '
                      'Raise it in the task’s settings, or it runs again next month.')
    try:preferences=json.loads(workspace_settings_path(Path(task['workspace']).resolve()).read_text(encoding='utf-8'))
    except FileNotFoundError:preferences={}
    overall=budget_status(preferences,task['business_id'],task['workspace'])
    if overall['budget'] and overall['spent']+pending>=overall['budget']:
        raise Stopped(f"Skipped: this month's API budget of ${overall['budget']:.2f} in Usage & spend is reached "
                      f"(${overall['spent']+pending:.2f}). Raise it there, or this task runs again next month.")


def run(ident):
    """What the scheduler calls: one request through the task's app, in its workspace, with its chosen permission."""
    import workspace_agents,workspace_codex
    from workspace_execution import Execution
    from workspace_connections import Connections, claude_environment
    task=load(ident);started=time.strftime('%Y-%m-%dT%H:%M:%S');record={'at':started,'status':'error'}
    lock=_lock(ident)
    try:
        if not lock:record.update(status='skipped',error='The previous run was still going.');return
        check_run(task)
        import workspace_guidance
        # The app reads the workspace's instruction files first, so they describe this folder before it starts, not only
        # after (a copied workspace still names the folder it came from until AURA next writes them).
        try:workspace_guidance.refresh(PRODUCT_ROOT,Path(task['workspace']))
        except Exception:pass  # the run itself also has the workspace in its environment
        # The search path of the AURA that set the task up, where its app was found; the scheduler's own comes after.
        os.environ['PATH']=os.pathsep.join(dict.fromkeys(p for p in (task.get('path','')+os.pathsep+os.environ.get('PATH','')).split(os.pathsep) if p))
        import workspace_ui
        choice=next((a for a in workspace_ui.installed_agents() if a['id']==task['app'] and a.get('argv')),None)
        if not choice:raise ValueError(f"{NAMES.get(task['app'],task['app'])} isn't installed on this computer anymore, or isn't where it was when this task was set up.")
        command=list(choice['argv'])
        from workspace_connections import TASK_API_ROUTE,MODEL_ENV
        credential=task.get('credential','')
        import workspace_accounts,workspace_usage
        connections=Connections(state_dir())
        run_id='run-'+new_id(12)
        producer={'kind':'task','id':task_id(task['app'],'computer',ident),'run_id':run_id,
                  'workspace':task['workspace'],'business_id':task['business_id']}
        cid=collection_id(task)
        record['run_id']=run_id
        if cid:record['collection_id']=cid
        account_id=task.get('account_id') if task.get('billing_access')=='signin' else None
        account=workspace_usage.selected_account(task['app'],task,account_id,workspace_accounts.load()['accounts'])
        if not account and account_id and task['app']=='claude':
            account={'id':'claude:'+account_id,'app':'claude','source':'selected','billing':'subscription'}
        def environment():
            # A resumed task uses only keys still available for this workspace.
            with workspace_scope(task['workspace']):
                keys=connections.request_environment(task['app'],credential,TASK_API_ROUTE)
            env={**os.environ,**keys,'BUSINESSOS_WORKSPACE':task['workspace'],'PYTHONUTF8':'1','AURA_PRODUCER':json.dumps(producer)}
            if task['app']=='codex' and credential:env['CODEX_API_KEY']=env[MODEL_ENV[credential]]
            if task['app']=='claude':
                claude_environment(env,credential,subscription=task.get('billing_access')=='signin')
                if account_id:env.update(workspace_accounts.claude_env(account_id))
            return env
        execution=Execution();execution.usage_account=account;execution.permission=task.get('permission','native')
        execution.connection={k:task.get(k,'') for k in ('credential','billing_access')}
        # The task's name, not the opening instructions, is what the app's own chat history shows for this run.
        execution.aura_title=(task['name']+' · scheduled')[:80]
        # Apps that title a chat by its first words (Codex here) show the task's name.
        prompt=(f"{task['name']} (scheduled run)\n\nThis is an unattended scheduled run of “{task['name']}” for AURA business {task['business_id']}, with no one watching. "
                "Check what is already done before acting, and don't repeat anything that already happened. "
                "Nobody can answer a question during it: decide what is safe and within the task yourself, and report anything "
                "you left for the person as left, not as a question.\n\n"+current_instructions(task)+_holdings(task))
        if task['app']=='codex':
            sandbox={'full':'danger-full-access','read-only':'read-only','workspace-write':'workspace-write'}.get(execution.permission)
            if sandbox:command[-1:-1]=['--sandbox',sandbox]
        seen={}  # what the app reports while it works, such as when its plan limits reset
        if cid:prompt+=f'\nFor this scheduled check use "run_id": "{run_id}" in apply. Reuse it on retries.'
        def invoke(text,native=None,pending=0):
            def once():
                reported=seen.get('usage') or {}
                check_run(task,max(pending,reported.get('session_cost_usd') or reported.get('cost_usd') or 0))
                env=environment()
                resume=native or seen.get('native_id')
                request=text
                if record.get('waited_for_limit'):
                    request='Continue after a plan limit. Verify saved progress first. Do not repeat completed actions.\n'+text
                if task['app']=='codex':
                    return workspace_codex.run(command,Path(task['workspace']),request,resume,task.get('model',''),task.get('effort',''),lambda **v:seen.update(v),env,execution)
                return workspace_agents.run(command,task['app'],Path(task['workspace']),env,request,resume,task.get('model',''),task.get('effort',''),lambda **v:seen.update(v),execution)
            return through_limit(once,seen,record)
        result=invoke(prompt)
        cost=(result.get('usage') or {}).get('session_cost_usd',(result.get('usage') or {}).get('cost_usd'))
        # Places on the collection's own map that its check never mentions get one question in the same chat. The
        # model decides what they need; a run that covered everything is never asked.
        try:check,missing=run_check(task,run_id) if cid else (None,[])
        except (OSError,ValueError):check,missing=None,[]
        if missing and result.get('native_id') and not result.get('blocked'):
            ask=('Before you finish: this check\'s coverage doesn\'t list these places on the collection\'s map of where to look: '
                 +'; '.join(missing[:20])+'. If they weren\'t swept, sweep them for the same period now and add what you find to this '
                 'check (apply with "amends": your run ID). If they were covered, add them to its checked coverage; if one no longer belongs on the map, '
                 'drop it with configure. Nobody can answer a question during this run.')
            ask+=f' Use "amends": {json.dumps(check["run_id"])} and a new run_id.'
            try:
                more=invoke(ask,result['native_id'],cost or 0)
                record['followed_up']=missing[:20]
                extra=(more.get('usage') or {}).get('session_cost_usd',(more.get('usage') or {}).get('cost_usd'))
                # Apps that report a whole session's cost report it again, larger; others report this turn only.
                if isinstance(extra,(int,float)):cost=max(cost or 0,extra) if task['app']=='claude' else (cost or 0)+extra
                first,second=result.get('usage') or {},more.get('usage') or {}
                tokens={k:(workspace_usage.number(first.get(k)) or 0)+(workspace_usage.number(second.get(k)) or 0) for k in workspace_usage.FIELDS
                        if workspace_usage.number(first.get(k)) is not None or workspace_usage.number(second.get(k)) is not None}
                result={**more,'reply':(str(result.get('reply') or '')+'\n\n'+str(more.get('reply') or '')).strip(),
                        'usage':{**tokens,**({'session_cost_usd':cost} if isinstance(cost,(int,float)) else {})},
                        'blocked':(result.get('blocked') or [])+(more.get('blocked') or [])}
                check,missing=run_check(task,run_id)
            except Exception as error:record['follow_up_error']=connections.redact(str(error))[:300]  # the first turn's work stands
        record.update(status='complete',reply=connections.redact(str(result.get('reply') or ''))[:4000])
        usage=result.get('usage') or {}
        cost=usage.get('session_cost_usd',usage.get('cost_usd'))  # what the app reported this run cost, when it does
        if isinstance(cost,(int,float)):record['cost_usd']=round(float(cost),4)
        tokens={k:usage[k] for k in workspace_usage.FIELDS if workspace_usage.number(usage.get(k)) is not None}
        if tokens:record['usage']=tokens
        if tokens or 'cost_usd' in record:
            known=workspace_usage.account_fields(seen.get('usage_account') or account)
            entry={'at':started,'run_id':run_id,'task_id':producer['id'],'name':task['name'],
                   'model':seen.get('native_model') or task.get('model',''),
                   'billing':'api' if paid(task) or usage.get('billing')=='api' else known.get('billing','subscription')}
            if known.get('account'):entry['usage_account']=known['account']
            try:
                if definition_path(ident).is_file():_note_usage(ident,{**entry,**({'cost_usd':record['cost_usd']} if 'cost_usd' in record else {}),**({'usage':tokens} if tokens else {})})
            except OSError:pass  # the run itself is recorded either way
        if cid:
            if check:
                record.update(check_id=check['run_id'],coverage=check['coverage']['status'])
                if record['coverage']=='failed':record.update(status='needs attention',error='The collection check reported failed coverage.')
            else:record.update(status='needs attention',error='The app finished without saving a check that AURA could verify for this run.')
            if record.get('follow_up_error'):
                record.update(status='needs attention',error='The check was saved, but its follow-up stopped. '+record['follow_up_error'])
        if result.get('blocked'):
            # It ran, but the app turned down actions that needed approval, so the work may be incomplete.
            names=', '.join(dict.fromkeys(result['blocked']))
            record.update(status='needs attention',error=f"{NAMES.get(task['app'],task['app'])} blocked {len(result['blocked'])} action"
                          f"{'' if len(result['blocked'])==1 else 's'} that needed approval ({names}), so this run may be incomplete. "
                          "Nobody can approve while a task runs: choose Full access in this task's settings.")
    except Stopped as error:
        record.update(status='skipped' if str(error)=='Paused' else 'needs attention',error=str(error))
    except Exception as error:  # the run's own record says what happened; nothing else is waiting on it
        record['error']=Connections(state_dir()).redact(str(error))[:600]
        from workspace_ui import setup_error,SETUP_ERRORS
        from workspace_connections import MODEL_NAMES,billing_help
        if setup_error(record['error'])==SETUP_ERRORS['billing']:
            # A pay-per-use account ran out or hit its limit: name it, with where to fix it, ahead of the app's own words.
            prefix=re.split(r'[/:]',str(task.get('model') or ''),maxsplit=1)[0]
            provider=task.get('credential') if task.get('credential') in MODEL_NAMES else \
                {'openai-api':'openai','gemini':'google'}.get(prefix,prefix) if task.get('billing_access') in {'api','openrouter'} else ''
            if provider in MODEL_NAMES:record['error']=(billing_help(provider,link=False)+' Details: '+record['error'])[:900]
    finally:
        try:
            import workspace_guidance
            workspace_guidance.refresh(PRODUCT_ROOT,Path(task['workspace']))  # the map in the apps' instruction files follows what this run saved
            __import__('workspace_everywhere').refresh_skills()
        except Exception:pass
        history=(runs(ident)+[record])[-20:]
        try:
            if definition_path(ident).is_file():  # removed while it ran: leave nothing behind
                path=definition_path(ident).with_suffix('.runs.json');tmp=path.with_suffix('.tmp-runs')
                tmp.write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
        except OSError:pass
        if hasattr(lock,'close'):lock.close()


LIMIT_PATIENCE=6*3600


def through_limit(once,seen,record,patience=LIMIT_PATIENCE,sleep=time.sleep,now=time.time):
    """A plan limit usually lifts within hours, and a run checks what is already done before acting (and saves as it
    goes), so a run stopped by one waits for the reset and goes again: until the reset the app reported, or an hour at a
    time, for up to six hours. A longer limit, such as a weekly one, is left to the next scheduled run and the bell."""
    from workspace_ui import setup_error,SETUP_ERRORS
    deadline=now()+patience
    while True:
        try:return once()
        except Exception as error:
            if setup_error(str(error))!=SETUP_ERRORS['limit']:raise
            import workspace_usage
            resets=[workspace_usage.timestamp(w.get('resets_at')) for w in seen.get('quota_windows') or []
                    if isinstance(w,dict) and ((workspace_usage.number(w.get('used_percent')) or 0)>=100 or w.get('status')=='rejected')]
            resets=[r for r in resets if r and r>now()]
            wait=(max(resets)-now()+120) if resets else 3600
            if now()+wait>deadline:raise
            record['waited_for_limit']=record.get('waited_for_limit',0)+1
            sleep(wait)


def _lock(ident):
    """Task Scheduler, launchd and systemd never start a task while its last run is still going; cron does, so lock
    there (on Linux always: a task moved from cron to systemd could overlap once)."""
    if os.name=='nt' or sys.platform=='darwin':return True
    import fcntl
    store().mkdir(parents=True,exist_ok=True);handle=open(store()/f'{ident}.lock','a')
    try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB);return handle
    except OSError:handle.close();return None


def main():
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action',choices=['create','list','pause','resume','remove','remove-all','edit','run'])
    ap.add_argument('id',nargs='?');ap.add_argument('--business-id');ap.add_argument('--app');ap.add_argument('--name');ap.add_argument('--when')
    ap.add_argument('--prompt-file');ap.add_argument('--model',default='');ap.add_argument('--effort',default='');ap.add_argument('--permission',default='');ap.add_argument('--credential',default=None);ap.add_argument('--budget',default=None,help='Monthly budget in dollars for a task on an API key; empty removes it');ap.add_argument('--state');ap.add_argument('--collection',default='',help='A collection this task keeps current: its instructions are added and the task is linked to it')
    a=ap.parse_args()
    if a.state:os.environ['AURA_STATE_DIR']=a.state
    prompt=Path(a.prompt_file).read_text(encoding='utf-8') if a.prompt_file else None
    if a.action=='run':run(a.id);return
    if a.action=='list':result=listed()
    elif a.action=='remove-all':result=remove_all()
    elif a.action=='create':
        if a.collection:
            # A check that keeps a collection current gets AURA's method for it and is linked to it, as AURA's own form
            # does, so any app can set one up in one step and the collection shows what keeps it current.
            import workspace_collections,workspace_projects
            prompt=(prompt or f'Keep “{a.name}” current.').rstrip()+workspace_collections.instructions(a.business_id,a.collection)
        result=create(a.business_id,a.app,a.name,a.when,prompt,a.model,a.effort,a.permission,credential=a.credential or '',budget_usd=a.budget)
        if a.collection:
            projects=workspace_collections.read(a.business_id,a.collection).get('project_refs',[])
            workspace_projects.bind(a.business_id,'task',task_id(a.app,'computer',result['id']),projects,a.collection)
    elif a.action=='edit':
        values={k:v for k,v in {'when':a.when,'prompt':prompt,'name':a.name,'model':a.model,'effort':a.effort,'permission':a.permission}.items() if v}
        if a.credential is not None:values['credential']=a.credential
        if a.budget is not None:values['budget_usd']=a.budget
        result=change(a.id,'edit',values)
    else:result=change(a.id,a.action)
    # The saved search path and command are bookkeeping; leave them out of what the AI reads.
    tidy=lambda row:{k:v for k,v in row.items() if k not in {'path','runner'}} if isinstance(row,dict) else row
    print(json.dumps([tidy(r) for r in result] if isinstance(result,list) else tidy(result),ensure_ascii=False,indent=2))


if __name__=='__main__':
    try:main()
    except ValueError as error:raise SystemExit(str(error))
