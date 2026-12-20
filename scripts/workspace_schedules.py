"""Read native schedule inventories; leave execution and edits with their owner."""
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sqlite3
from contextlib import closing

try:
    import tomllib
except ImportError:
    tomllib = None


def roots():
    return (Path(os.environ.get('CODEX_HOME', Path.home() / '.codex')),
            Path(os.environ.get('HERMES_HOME', Path.home() / '.hermes')))


def codex_rows(home, table, native_id=None):
    """Read known local desktop metadata only. Never migrate or write native databases."""
    path = Path(home) / 'sqlite/codex.db'
    if not path.is_file():
        return []
    columns = {'automations':'id,name,prompt,status,next_run_at,last_run_at,cwds,rrule,model,reasoning_effort',
               'automation_runs':'thread_id,status,thread_title,inbox_title,inbox_summary,created_at,archived_assistant_message'}[table]
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=.5)) as db:
            db.row_factory = sqlite3.Row
            query = f'SELECT {columns} FROM {table}'
            if table == 'automation_runs':
                query += ' WHERE automation_id=? ORDER BY created_at DESC LIMIT 20'
                return [dict(r) for r in db.execute(query, (str(native_id),))]
            return [dict(r) for r in db.execute(query + ' ORDER BY updated_at DESC LIMIT 200')]
    except (sqlite3.Error, OSError):
        raise ValueError('Could not read Codex’s local task database. Check Codex or try again.') from None


def codex_latest_runs(home):
    """Latest run per Codex automation: its status and summary, read-only."""
    path = Path(home) / 'sqlite/codex.db'
    if not path.is_file():
        return {}
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=.5)) as db:
            rows = db.execute('SELECT automation_id,status,coalesce(inbox_summary,archived_assistant_message,"") FROM automation_runs '
                              'WHERE created_at=(SELECT max(created_at) FROM automation_runs r WHERE r.automation_id=automation_runs.automation_id)')
            return {str(a): {'status': str(st or '').lower(), 'summary': str(text or '')[:500]} for a, st, text in rows}
    except (sqlite3.Error, OSError):
        return {}


# The apps whose saved schedules inventory() reads back; others keep theirs to themselves.
LISTED_APPS = ('codex', 'hermes', 'pi', 'antigravity')
# Apps that set up and change scheduled tasks only in their own desktop app: no command or protocol method, and their
# chats run from AURA cannot reach it. AURA lists their tasks; changes happen in the app.
IN_APP_ONLY = ('codex',)


FAILURES = {'error', 'failed', 'failure', 'delivery_failed', 'interrupted', 'blocked_config', 'needs attention'}


def task_id(owner, profile, native_id):
    return hashlib.sha256(f'{owner}:{profile}:{native_id}'.encode()).hexdigest()[:24]


def belongs(task, bid):
    """A task's working folder takes precedence over matching names or copied collection IDs."""
    from _common import workspace_root
    from workspace_everywhere import workspace_of
    if task.get('business_id') and task['business_id'] != bid:return False
    folders = task.get('workspace') or []
    if isinstance(folders, str):folders = [folders]
    root = workspace_root().resolve()
    if task.get('scheduler') == 'computer':
        return any(Path(p).resolve() == root for p in folders)
    # Native apps may work in subfolders or external project folders, or expose no folder.
    roots = {workspace_of(p) for p in folders if isinstance(p, str) and p}
    roots.discard(None)
    return not roots or root in roots


def inventory(codex_home=None, hermes_home=None, workspaces=(), antigravity_home=None):
    defaults = roots()
    codex_home, hermes_home = Path(codex_home or defaults[0]), Path(hermes_home or defaults[1])
    items, notes = [], []
    def append(owner, profile, native_id, **values):
        key = task_id(owner, profile, native_id)
        items.append({'id':key, 'owner':owner, 'profile':profile, 'native_id':str(native_id), **values})
    try:
        native_tasks=codex_rows(codex_home,'automations')
    except ValueError as exc:
        notes.append(str(exc));native_tasks=[]
    latest=codex_latest_runs(codex_home)
    for data in native_tasks:
        try:
            append('codex', 'default', data['id'], app='Codex', name=data['name'],
                   description=data['prompt'], schedule=data['rrule'], model=data['model'] or '',
                   effort=data['reasoning_effort'] or '', status=data['status'].lower(),
                   next_run=data['next_run_at'] or '', last_run=data['last_run_at'] or '',
                   last_status=(latest.get(data['id']) or {}).get('status',''),last_error=(latest.get(data['id']) or {}).get('summary',''),
                   workspace=json.loads(data['cwds']), editable=False, runtime='Requires the Codex desktop app')
        except (ValueError, TypeError, AttributeError):
            notes.append('Codex: a local task could not be read. Check it in Codex.')
    for path in sorted((codex_home / 'automations').glob('*/automation.toml'))[:200]:
        try:
            if not tomllib:
                raise ValueError('Reading Codex schedules needs Python 3.11 or newer.')
            data = tomllib.loads(path.read_text(encoding='utf-8'))
            if any(t['owner']=='codex' and t['native_id']==str(data.get('id', path.parent.name)) for t in items):
                continue
            append('codex', 'default', data.get('id', path.parent.name),
                   app='Codex', name=data.get('name') or path.parent.name,
                   schedule=data.get('rrule', ''), model=data.get('model', ''),
                   description=str(data.get('prompt') or ''),
                   effort=data.get('reasoning_effort', data.get('reasoningEffort', '')),
                   status=str(data.get('status', 'unknown')).lower(),
                   next_run=data.get('next_run_at', ''), editable=False,
                   runtime='Requires the Codex desktop app',
                   workspace=data.get('cwds', []))
        except (OSError, ValueError, TypeError) as exc:
            notes.append(f'Codex: {exc}')
    profiles = [('default', hermes_home)]
    profiles += [(p.name, p) for p in sorted((hermes_home / 'profiles').glob('*')) if p.is_dir()]
    for profile, home in profiles[:50]:
        path = home / 'cron' / 'jobs.json'
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            jobs = data.get('jobs', [])
            if not isinstance(jobs, list):
                raise ValueError('The native schedule list has an unsupported format.')
            for job in jobs[:200]:
                schedule = job.get('schedule') or {}
                raw = schedule.get('expr') or schedule.get('value') or (f"every {schedule['minutes']}m" if schedule.get('minutes') else '')
                append('hermes', profile, job['id'], app='Hermes' + (f' · {profile}' if profile != 'default' else ''),
                       name=job.get('name') or 'Scheduled task',
                       description=str(job.get('prompt') or ''),
                       schedule=job.get('schedule_display') or raw, schedule_raw=raw,
                       model=job.get('model') or '', effort=job.get('reasoning_effort') or '',
                       provider=job.get('provider') or job.get('model_provider') or '',  # Hermes saves 'provider'
                       last_run=job.get('last_run_at') or '', last_status=job.get('last_status') or '',
                       last_error=str(job.get('last_error') or '')[:500],
                       has_result=bool(result_path(home,job['id'])),
                       status=job.get('state') or ('active' if job.get('enabled', True) else 'paused'),
                       next_run=job.get('next_run_at') or '', workspace=job.get('workdir') or '', editable=True,
                       runtime='Requires the Hermes gateway')
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            notes.append(f'Hermes ({profile}): could not read schedules. {exc}')
    # pi-schedule-prompt documents project-local storage. Read only workspaces
    # the user opened; do not crawl the computer or rewrite a live scheduler.
    seen = set()
    for folder in list(workspaces)[:13]:
        root = Path(folder).expanduser().resolve()
        if root in seen:
            continue
        seen.add(root)
        path = root / '.pi/schedule-prompts.json'
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            if data.get('version') != 1 or not isinstance(data.get('jobs'), list):
                raise ValueError('Unsupported Pi schedule format')
            for job in data['jobs'][:200]:
                append('pi', str(root), job['id'], app='Pi', name=job.get('name') or 'Scheduled prompt',
                       description=str(job.get('prompt') or ''),
                       schedule=job.get('schedule', ''), model=job.get('model', ''), effort='', provider='',
                       status='enabled' if job.get('enabled') else 'paused', next_run=job.get('nextRun', ''),
                       editable=False, workspace=str(root), session=job.get('session', ''), source_path=str(path),
                       runtime='Requires the original Pi session' if job.get('session') else 'Requires Pi open in this workspace')
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            notes.append('Pi: a saved schedule list could not be read. Check it in Pi.')
    # Antigravity's documented persistent schedule sidecars, not conversation
    # timers or a guess at its private desktop database.
    home = Path(antigravity_home or Path.home() / '.gemini/config')
    paths = sorted((home / 'sidecars').glob('*/sidecar.json'))
    paths += sorted((home / 'plugins').glob('*/sidecars/*/sidecar.json'))
    try:
        config = json.loads((home / 'config.json').read_text(encoding='utf-8')) if (home / 'config.json').exists() else {}
        enabled = config.get('sidecars', {})
        if not isinstance(enabled, dict):
            raise ValueError('Unsupported sidecar configuration')
        for path in paths[:200]:
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
                if data.get('builtin') != 'schedule':
                    continue
                args = data.get('args', [])
                if not isinstance(args, list) or not args or not all(isinstance(a, str) for a in args):
                    raise ValueError('Unsupported sidecar schedule')
                ident = path.parent.name
                if path.is_relative_to(home / 'plugins'):
                    ident = path.relative_to(home / 'plugins').parts[0] + '/' + ident
                settings = enabled.get(ident, {})
                append('antigravity', 'sidecars', ident, app='Google Antigravity',
                       name=data.get('display_name') or data.get('description') or ident,
                       description=str(data.get('description') or ''),
                       schedule=args[0], model='', effort='', provider='',
                       status='enabled' if settings.get('enabled') is True else 'paused', next_run='',
                       editable=False, workspace='', source_path=str(path),
                       runtime='Requires the Antigravity app')
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                notes.append('Google Antigravity: a schedule could not be read. Check it in the app.')
    except (OSError, ValueError, TypeError, AttributeError):
        notes.append('Google Antigravity: schedule settings could not be read. Check them in the app.')
    try:  # AURA's tasks on the computer's own scheduler, for apps without one AURA can reach
        import workspace_os_schedules as computer
        for t in computer.listed():
            append(t['app'],'computer',t['id'],app=computer.NAMES.get(t['app'],t['app']),name=t['name'],description=t['prompt'],schedule=computer.when_text(t['when']),
                   schedule_raw=computer.rrule(t['when']),model=t.get('model',''),model_name=t.get('model_name',''),effort=t.get('effort',''),status=t['status'],next_run=t['next_run'],
                   credential=t.get('credential',''),billing_access=t.get('billing_access',''),
                   billing_label=__import__('workspace_connections').billing_label(t['billing_access'],t.get('credential',''),computer.NAMES.get(t['app'],t['app'])) if t.get('billing_access') else '',
                   account_id=t.get('account_id',''),budget_usd=t.get('budget_usd'),month_spend_usd=t.get('month_spend_usd'),
                   last_run=t['last_run'],last_status=t['last_status'],last_error=t['last_error'],last_coverage=t.get('last_coverage',''),workspace=[t['workspace']],business_id=t['business_id'],editable=True,scheduler='computer',
                   permission=t.get('permission','native'),
                   runtime="Runs on this computer's own scheduler while "+computer.runs_while()+
                           # Codex's sign-in is one for the whole app: a task on the subscription uses whichever account is active.
                           (". It uses the Codex account that's active when it runs, so switching accounts for your chats switches it too."
                            if t['app']=='codex' and not t.get('credential') else ''))
    except (ValueError,OSError) as exc:notes.append('This computer’s scheduler could not be read: '+str(exc)[:200])
    return {'items':items, 'notes':notes,
            'support':'Shows local Codex and Hermes schedules, Pi schedule-prompt jobs in opened workspaces, and Google Antigravity schedule sidecars. Live-chat timers, Claude schedules and cloud-only jobs are not automatically listed. Enabled means configured; the owning app must still be running.'}


def result_path(home, native_id, strict=False):
    # Only Hermes-owned output, never a path supplied by the browser or job.
    ident=str(native_id)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,199}',ident):return None
    root=Path(home)/'cron/output';folder=root/ident
    try:
        folder.stat()
        if root.is_symlink() or folder.is_symlink() or not folder.is_dir():return None
        paths=[p for p in folder.glob('*.md') if re.fullmatch(r'\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.md',p.name)
               and p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve())]
        return max(paths,key=lambda p:p.name) if paths else None
    except FileNotFoundError:return None
    except OSError:
        if strict:raise ValueError('Could not read this task’s saved results. Check Hermes or try again.') from None
        return None


def history(ident, workspaces=()):
    snapshot=inventory(workspaces=workspaces)
    task=next((t for t in snapshot['items'] if t['id']==ident),None)
    if not task:
        if snapshot['notes']:raise ValueError('This task could not be read. '+ ' '.join(snapshot['notes']))
        raise ValueError('This task is no longer available. Refresh recurring tasks.')
    runs=[]
    note='Results are kept by '+task['app']+'. This app has not exposed a result here.'
    if task.get('scheduler')=='computer':
        import workspace_os_schedules as computer
        labels={'complete':'Finished','error':'Failed','skipped':'Skipped','needs attention':'Needs attention'}
        for row in reversed(computer.runs(task['native_id'])):
            runs.append({'id':row.get('run_id') or row.get('at',''),'name':row.get('at','').replace('T',' ')[:16],
                         'status':labels.get(row.get('status'),row.get('status','')),'summary':(('Coverage: '+row['coverage']+'. ' if row.get('coverage') else '')+(row.get('error') or row.get('reply') or ''))[:300]})
        note='No run yet. AURA keeps the last 20 runs of this task here.'
    elif task['owner']=='hermes':
        home=roots()[1]
        if task['profile']!='default':home=home/'profiles'/task['profile']
        latest=result_path(home,task['native_id'],strict=True)
        if latest:
            paths=sorted(latest.parent.glob('*.md'),key=lambda p:p.name,reverse=True)
            for path in paths:
                if (not re.fullmatch(r'\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.md',path.name)
                    or path.is_symlink() or not path.is_file()):continue
                runs.append({'id':path.name,'name':path.stem.replace('_',' '),'status':'Saved result'})
                if len(runs)==20:break
    elif task['owner']=='codex':
        for row in codex_rows(roots()[0],'automation_runs',task['native_id']):
            runs.append({'id':row['thread_id'],'native_id':row['thread_id'], 'name':row['inbox_title'] or row['thread_title'] or task['name'],
                         'at':row['created_at'], 'status':row['status'], 'summary':row['inbox_summary'] or ''})
    elif task['owner']=='pi' and task.get('session'):
        runs=[{'id':task['session'],'native_id':task['session'],'name':'Task conversation','status':'Native session'}]
        note='Pi keeps this task’s runs in its original conversation.'
    return {'task':task,'items':runs,'note':note if not runs or task['owner']=='pi' else '', 'limit':20}


def result(ident, workspaces=(), run_id=None):
    found=history(ident,workspaces)
    task=found['task']
    run=next((r for r in found['items'] if r['id']==run_id),None) if run_id else next(iter(found['items']),None)
    if not run:raise ValueError('This saved result is no longer available. Refresh the task.')
    if task.get('scheduler')=='computer':
        import workspace_os_schedules as computer
        row=next((r for r in computer.runs(task['native_id']) if (r.get('run_id') or r.get('at'))==run['id']),{})
        return {'text':'\n\n'.join(filter(None,(row.get('error'),row.get('reply'))))[:100000],'name':task['name'],'file':run['name'],'native_id':'','owner':task['owner'],
                'note':'' if row.get('reply') else 'This run did not finish with a reply.'}
    if task['owner']=='codex':
        row=next((r for r in codex_rows(roots()[0],'automation_runs',task['native_id']) if r['thread_id']==run['id']),None)
        if not row:raise ValueError('This result is no longer available in Codex.')
        text=row['archived_assistant_message'] or row['inbox_summary'] or ''
        return {'text':text[:100000], 'name':task['name'], 'file':run['name'], 'native_id':run['id'], 'owner':'codex',
                'note':'Open the conversation for its full history and files.'}
    if task['owner']=='pi':
        return {'text':'', 'name':task['name'], 'file':run['name'], 'native_id':run['id'], 'owner':'pi', 'note':found['note']}
    if not task or task['owner']!='hermes':raise ValueError('This app has not provided a saved result here.')
    home=roots()[1]
    if task['profile']!='default':home=home/'profiles'/task['profile']
    path=result_path(home,task['native_id'])
    if path:path=path.parent/run['id']
    if not path:raise ValueError('This result is no longer available. Check it in Hermes.')
    if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to((home/'cron/output').resolve()):
        raise ValueError('This result is no longer available. Check it in Hermes.')
    if path.stat().st_size>2*1024*1024:raise ValueError('This result is too large to preview. Open it in Hermes.')
    return {'text':path.read_text(encoding='utf-8',errors='replace'),'name':task['name'],'file':path.name}


def invoke(argv, env, execution=None, cwd=None):
    """Run a native scheduling command, never a shell-built command string."""
    flags = {'creationflags':subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    if execution:
        with execution.popen(argv, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding='utf-8', errors='replace', **flags) as process:
            try:
                output, error = process.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                execution.stop()
                raise ValueError('The scheduler timed out. Check the task list before trying again.')
            execution.check()
            result = subprocess.CompletedProcess(argv, process.returncode, output, error)
    else:
        result = subprocess.run(argv, env=env, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=30, **flags)
    if result.returncode:
        raise ValueError((result.stderr or result.stdout).strip()[-1500:] or 'The scheduler could not save this change.')
    return result.stdout


def create(data, hermes_command, env, workspace, execution=None):
    if not hermes_command:
        raise ValueError('Hermes is not installed. Choose another app or connect Hermes first.')
    before = inventory()['items']
    if any(t['owner']=='hermes' and t['profile']=='default' and t['name']==data['name'] for t in before):
        raise ValueError('A Hermes task already has this name. Open it to make changes or use a different name.')
    argv = [*hermes_command, 'cron', 'create', data['schedule'], data['description'],
            '--name', data['name'], '--workdir', str(workspace), '--deliver', 'local']
    for field, flag in [('model','--model'), ('provider','--provider'), ('effort','--reasoning-effort')]:
        if data.get(field):
            argv += [flag, data[field]]
    native_env = dict(env, HERMES_HOME=str(roots()[1]))
    invoke(argv, native_env, execution, workspace)
    old = {t['id'] for t in before}
    found = [t for t in inventory()['items'] if t['id'] not in old and t['owner']=='hermes'
             and t['profile']=='default' and t['name']==data['name']]
    if len(found)!=1 or found[0].get('description')!=data['description']:
        raise ValueError('The scheduler replied, but the new task could not be confirmed. Check Hermes before trying again.')
    task=found[0]
    if any(str(task.get(k) or '') != str(data[k]) for k in ('model','provider','effort') if k in data):
        raise ValueError('The task was saved, but its model settings could not be confirmed. Check Hermes before trying again.')
    return task


def update(ident, data, hermes_command, env, execution=None):
    # Resolve the opaque ID again instead of accepting a client-supplied command,
    # profile path, or native task ID. Never move a job by rewriting its store.
    task = next((t for t in inventory()['items'] if t['id'] == ident), None)
    if not task:
        raise ValueError('This task is no longer available. Refresh the task list.')
    if not task['editable'] or task['owner'] != 'hermes' or not hermes_command:
        raise ValueError('This app does not expose direct schedule controls. Adjust it in its native app.')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,199}', task['native_id']):
        raise ValueError('This native task ID is unsupported. Manage it in Hermes.')
    action = data.get('action', 'edit')
    if action not in {'edit', 'pause', 'resume', 'remove'}:
        raise ValueError('Choose Edit, Pause, Resume or Remove.')
    argv = [*hermes_command, 'cron', action, task['native_id']]
    changes = []
    if action == 'edit':
        for field, flag in [('name','--name'), ('description','--prompt'), ('schedule','--schedule'), ('model','--model'), ('provider','--provider'), ('effort','--reasoning-effort')]:
            if field not in data:
                continue
            value = str(data[field]).strip()
            if field == 'description':
                if not value or len(value) > 20000 or '\x00' in value:
                    raise ValueError('Enter task instructions of up to 20,000 characters.')
            elif len(value) > 500 or '\n' in value or '\r' in value or (field in {'name','schedule'} and not value):
                raise ValueError('Enter a short name and a valid schedule.')
            if field == 'effort' and value not in {'','none','minimal','low','medium','high','xhigh','max','ultra'}:
                raise ValueError('Choose a supported effort level.')
            argv += [flag, value]
            changes.append(field)
        if not changes:
            return task
    native_env = dict(env)
    home = roots()[1]
    native_env['HERMES_HOME'] = str(home if task['profile'] == 'default' else home / 'profiles' / task['profile'])
    invoke(argv, native_env, execution)
    refreshed = next((t for t in inventory()['items'] if t['id'] == ident), None)
    if action == 'remove':
        if refreshed:raise ValueError('Hermes replied, but the task is still listed. Refresh or check Hermes.')
        return {**task, 'status': 'removed'}
    if not refreshed:
        raise ValueError('The scheduler replied, but the task could not be read back. Check Hermes before retrying.')
    if action in {'pause','resume'} and (refreshed['status'] == 'paused') != (action == 'pause'):
        raise ValueError('The requested status could not be confirmed. Refresh or check Hermes.')
    for field in changes:
        if field != 'schedule' and refreshed[field] != str(data[field]).strip():
            raise ValueError('The requested change could not be confirmed. Refresh or check Hermes.')
    return refreshed


def main():
    import argparse
    from _common import workspace_root, workspace_scope
    parser=argparse.ArgumentParser(description='Read native recurring tasks and their saved results.')
    parser.add_argument('action',choices=['list','history','result'])
    parser.add_argument('--id')
    parser.add_argument('--run-id')
    parser.add_argument('--workspace')
    args=parser.parse_args()
    if args.action!='list' and not args.id:parser.error('--id is required for a task result or history')
    with workspace_scope(Path(args.workspace).resolve() if args.workspace else workspace_root()):
        workspaces=[workspace_root()]
        response=(inventory(workspaces=workspaces) if args.action=='list' else
                  history(args.id,workspaces) if args.action=='history' else result(args.id,workspaces,args.run_id))
    print(json.dumps(response,ensure_ascii=False))


if __name__=='__main__':
    main()
