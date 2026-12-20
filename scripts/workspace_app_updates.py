"""Keeping up with the AI apps as they update themselves.

AURA never updates an app on its own: each keeps its own way of updating, and you can still hold off. AURA reads each
app's version (no AI request), notices when it changed, checks that what AURA relies on still works, says what is new
from the lists the app reports, and, where the app can tell, says when an update is available and offers the app's own
update command. Every note is one short line; nothing is fetched from the apps' websites by AURA itself.
"""
import re
import subprocess

# How each app reports its version and updates itself. `check` reports an update without installing it, where the app
# offers that; the others install straight away, so AURA only offers their button and never claims one is available.
import workspace_apps
APPS = {kind: {'name': app['name'], 'update': app['update'],
               **({'check': app['update_check'][0], 'latest': app['update_check'][1]} if app.get('update_check') else {})}
        for kind, app in workspace_apps.APPS.items()}
VERSION = re.compile(r'(\d+\.\d+(?:\.\d+)?(?:[-+.][\w.]+)?)')
# The names the schedule reader gives each app when it cannot read something.
SCHEDULE_NAMES = {kind: workspace_apps.name(kind) for kind in ('codex', 'hermes', 'pi', 'antigravity')}


def _run(argv, args, env, timeout):
    try:
        done = subprocess.run([*argv, *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, env=env,
                              stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        return ''
    return re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', (done.stdout or '') + '\n' + (done.stderr or ''))

SIGNIN_WARN_DAYS = 5


def signin_state(kind, argv, env):
    """What an app says about its own sign-in, without an AI request: ('out', None) when it is signed out, ('ending',
    when) when it ends within a few days, otherwise (None, None), including when the app can't say. Claude Code is
    the only app that reports when its sign-in ends (about four weeks after signing in); Codex and Antigravity say only
    whether they are signed in, and Pi, OMP and Hermes give no reliable answer, so they aren't asked."""
    import json, time
    import workspace_usage
    # The app's own sign-in, not a saved account or key AURA would hand a single request.
    env = {k: v for k, v in env.items() if k not in {'CLAUDE_CODE_OAUTH_TOKEN', 'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN'}}
    if kind == 'claude':
        text = _run(argv, ['auth', 'status', '--json'], env, 30)
        try:
            status = json.loads(text[text.index('{'):text.rindex('}') + 1])
        except ValueError:
            return None, None
        if status.get('loggedIn') is False:
            return 'out', None
        ends = workspace_usage.timestamp(status.get('loginExpiresAt'))
        if ends and ends <= time.time():
            return 'out', None
        return ('ending', ends) if ends and ends - time.time() < SIGNIN_WARN_DAYS * 86400 else (None, None)
    if kind == 'codex':
        return ('out', None) if re.search(r'\bnot logged in\b', _run(argv, ['login', 'status'], env, 30), re.I) else (None, None)
    if kind == 'antigravity':
        return ('out', None) if re.search(r'please sign in', _run(argv, ['usage'], env, 60), re.I) else (None, None)
    return None, None


def version(argv, env=None):
    """The app's own version string, or None when it does not answer."""
    match = VERSION.search(_run(argv, ['--version'], env, 25))
    return match.group(1) if match else None


def latest(kind, argv, env=None):
    """A newer version the app itself reports as available, or None (up to date, unknown, or no way to ask)."""
    spec = APPS.get(kind) or {}
    if not spec.get('check'):
        return None
    match = re.search(spec['latest'], _run(argv, spec['check'], env, 90))
    return match.group(1) if match else None


def added(before, now):
    """What appeared since the last look, in a stable order."""
    seen = set(before or [])
    return [x for x in dict.fromkeys(now or []) if x not in seen]


def news(name, version_now, found):
    """One short line: "New in Codex 0.164.0: 2 commands (/review, /plan), 1 model"."""
    parts = []
    for label, items in found.items():
        if not items:
            continue
        shown = ', '.join(items[:3]) + (', …' if len(items) > 3 else '')
        parts.append(f"{len(items)} {label if len(items) > 1 else label.rstrip('s')} ({shown})")
    return f"New in {name} {version_now}: " + '; '.join(parts) if parts else ''


# Moved from the main Workspace class; `self` is that Workspace.
import copy
import subprocess
import time
import workspace_agents
import workspace_schedules
from _common import new_id, workspace_root


class AppWatch:
    """Keeping up with the AI apps: their versions, what changed after an update, and models they no longer offer."""

    def missing_app(self,kind):
        """What to say when a chat's app is no longer installed here: plainly, with the way forward."""
        known={a['id']:a['name'] for a in self.installed_apps()}
        installed=any(a['id']==kind and a.get('argv') for a in self.installed_apps())
        name=known.get(kind) or {'configured':'Your custom AI app'}.get(kind,kind or 'This app')
        return f"{name} isn't working from AURA right now. Open it once to check it, then try again." if installed else f"{name} isn't installed on this computer anymore. Reinstall it, or continue this chat in another app."

    APP_CHECK_EVERY=6*3600

    def apps_in_use(self):
        """The AI apps AURA works with here (connected and installed), each once."""
        import workspace_app_updates
        kinds=set(self.preferences.get('connected_apps',{}))|{self.connection_kind}
        return [a for a in self.installed_apps() if a['id'] in workspace_app_updates.APPS and a['id'] in kinds and a.get('argv')]

    SIGNIN_CHECK_EVERY=3600

    def check_signins(self):
        """Tell the person once when an app's own sign-in has ended, or (Claude Code, the only app that says when) is
        about to: its chats and scheduled tasks stop until they sign in again. Asked of the app itself, no AI request."""
        import workspace_app_updates as ups
        now=time.time()
        for choice in self.apps_in_use():
            kind=choice['id']
            if kind not in {'claude','codex','antigravity'}:continue
            with self.lock:
                saved=self.preferences.setdefault('app_versions',{}).setdefault(kind,{})
                if now-saved.get('signin_checked_at',0)<self.SIGNIN_CHECK_EVERY:continue
            try:state,ends=ups.signin_state(kind,self.interactive_command(kind,choice),self.agent_environment(choice))
            except ValueError:continue
            key=f"{state}:{int(ends or 0)//86400}" if state else ''
            with self.lock:
                saved=self.preferences['app_versions'][kind];told=saved.get('signin_told','')
                saved.update(signin_checked_at=now,signin_told=key);self.save_preferences()
            if not state or key==told:continue
            name=ups.APPS[kind]['name']
            self.app_note(f"{name}’s sign-in ends {time.strftime('%a %d %b',time.localtime(ends))}. Sign in again before then so its chats and scheduled tasks keep running."
                          if state=='ending' else f"{name} is signed out. Sign in so its chats and scheduled tasks can run.",'app_signin',item_id=kind)

    def app_note(self,title,kind,**refs):
        """One line in every business's bell here: app updates belong to the computer, not to one business."""
        base=workspace_root()/'instances'
        for folder in sorted(base.iterdir()) if base.is_dir() else []:
            self.notify(folder.name,None,title,kind=kind,**refs)

    def observe_app(self,kind,name,items):
        """Keep the latest list an app reports (its models, commands, skills). After the app's version changed, what
        appeared since is new in that version, said once in one line."""
        import workspace_app_updates as ups
        items=[str(x) for x in items or [] if x][:3000]
        if not items:return
        with self.lock:
            state=self.preferences.setdefault('app_versions',{}).setdefault(kind,{})
            lists=state.setdefault('lists',{});before=lists.get(name);current=state.get('version')
            lists[name]=items
            if before is None or not current or state.get('lists_version',current)==current:
                state.setdefault('lists_version',current);self.save_preferences();return
            found=ups.added(before,items)
            news=state.setdefault('news',{}).setdefault(current,{})
            if found:news[name]=list(dict.fromkeys([*news.get(name,[]),*found]))
            done=state.setdefault('news_seen',{}).setdefault(current,[])
            if name not in done:done.append(name)
            # Every list is compared once after an update; then this version is the new baseline.
            if set(done)>=set(lists):state['lists_version']=current
            text=ups.news(ups.APPS[kind]['name'],current,news)
            self.save_preferences()
        if text and found:
            ident='app-new-'+kind+'-'+current
            with self.lock:
                existing=[n for n in self.preferences['notification_items'] if n.get('app_note')==ident]
                for n in existing:n.update(title=text,read=False,delivered=False)
                if existing:self.save_preferences();return
            base=workspace_root()/'instances'
            for folder in sorted(base.iterdir()) if base.is_dir() else []:
                with self.lock:
                    self.preferences['notification_items'].append({'id':new_id(12),'business_id':folder.name,'chat_id':None,
                        'kind':'app_new','agent':'AURA','title':text,'status':'complete','at':time.time(),'read':False,'delivered':False,'app_note':ident})
                    self.trim_notifications()
            with self.lock:self.save_preferences()

    def check_apps(self,force=False):
        """Read each app's version; after an update, check what AURA relies on and note what is new; say when the app
        reports a newer version. No AI request is made, and nothing runs while another check is going."""
        import workspace_app_updates as ups
        if not self.app_check_lock.acquire(blocking=False):return
        try:
            now=time.time()
            for choice in self.apps_in_use():
                kind=choice['id'];spec=ups.APPS[kind]
                with self.lock:state=dict(self.preferences.setdefault('app_versions',{}).setdefault(kind,{}))
                if not force and now-state.get('checked_at',0)<self.APP_CHECK_EVERY:continue
                argv=self.interactive_command(kind,choice);env=self.agent_environment(choice)
                found=ups.version(argv,env)
                with self.lock:
                    saved=self.preferences['app_versions'][kind];previous=saved.get('version')
                    saved['checked_at']=now
                    if found:saved['version']=found
                    self.save_preferences()
                if found and previous and found!=previous:self.after_app_update(kind,choice,previous,found)
                elif found and not previous:
                    try:self.observe_app(kind,'models',[m['id'] for m in self.agent_options(kind)['models']])
                    except (OSError,ValueError,subprocess.SubprocessError):pass
                if spec.get('check') and (force or now-state.get('latest_at',0)>86400):
                    newer=ups.latest(kind,argv,env)
                    with self.lock:
                        saved=self.preferences['app_versions'][kind];saved.update(latest=newer,latest_at=now)
                        tell=newer and newer!=saved.get('version') and saved.get('latest_told')!=newer
                        if tell:saved['latest_told']=newer
                        self.save_preferences()
                    if tell:self.app_note(f"{spec['name']} {newer} is available.",'app_update',item_id=kind)
            self.check_retired()
            self.check_signins()
        finally:self.app_check_lock.release()

    def after_app_update(self,kind,choice,old,new):
        """An app updated itself: check, without any AI request, that AURA can still list its models, reach it and
        read its scheduled tasks. A problem is one short line; what is new is noted as it is seen."""
        import workspace_app_updates as ups,workspace_schedules
        name=ups.APPS[kind]['name'];problems=[]
        try:
            models=[m['id'] for m in self.agent_options(kind,refresh=True)['models']]
            if not models and kind!='hermes':problems.append('list its models')
            self.observe_app(kind,'models',models)
        except (OSError,ValueError,subprocess.SubprocessError):problems.append('list its models')
        model=(self.preferences.get('connected_apps',{}).get(kind) or {}).get('model','')
        try:
            if kind=='hermes':workspace_agents.check_transport(choice['argv'],kind,workspace_root(),self.agent_environment(choice))
            elif model:workspace_agents.check_signin(choice['argv'],kind,model,workspace_root(),self.agent_environment(choice))
        except (OSError,ValueError,subprocess.SubprocessError):problems.append('reach it')
        label=ups.SCHEDULE_NAMES.get(kind)
        if label:
            try:notes=workspace_schedules.inventory(workspaces=[workspace_root().resolve()])['notes']
            except (OSError,ValueError):notes=[label]
            if any(str(n).startswith(label) for n in notes):problems.append('read its scheduled tasks')
        # AURA in the app itself, where the person added it: the skill still found, AURA's tools still reached.
        import workspace_everywhere as everywhere
        try:
            env=self.agent_environment(choice)
            if everywhere.skill_status(kind) in {'current','outdated'} and everywhere.verify(kind,choice['argv'],workspace_root(),env)['discovery']=='not found':
                problems.append('find the AURA skill')
            if everywhere.tools_status(kind)=='added' and everywhere.verify_tools(kind,choice['argv'],workspace_root(),env)['tools']=='not found':
                problems.append('reach AURA’s tools')
        except (OSError,ValueError,subprocess.SubprocessError):pass
        with self.lock:self.preferences['app_versions'][kind].update(updated_from=old,problems=problems)
        if problems:self.app_note(f"{name} updated to {new}, and AURA can't {' or '.join(problems)} yet.",'app_problem',item_id=kind)

    def retired_choices(self):
        """Saved choices naming a model its app no longer offers: a chat, an agent, or an app's default. Only checked
        against a model list the app actually returned, so a failed listing never looks like a retirement."""
        out=[]
        for kind,options in list(self.option_cache.items()):
            if not isinstance(kind,str) or not isinstance(options,dict):continue
            ids={m.get('id') for m in options.get('models') or [] if isinstance(m,dict)}
            if not ids:continue
            app=next((a['name'] for a in self.installed_apps() if a['id']==kind),kind)
            gone=lambda model:bool(model) and model not in ids and model.lower() not in {'default','app default'}
            default=(self.preferences.get('connected_apps',{}).get(kind) or {}).get('model','')
            if gone(default):out.append({'where':'default','id':kind,'name':app+' default','model':default,'app':app})
            for chat in self.preferences.get('chats',[]):
                if chat.get('agent')==kind and not chat.get('archived') and gone(chat.get('model','')):
                    out.append({'where':'chat','id':chat['id'],'name':chat.get('title') or 'A chat','model':chat['model'],'app':app,'business_id':chat.get('business_id')})
            for bid,profiles in (self.preferences.get('assistants') or {}).items():
                for p in profiles or []:
                    if p.get('archived_at') or (p.get('native_agent') or {}).get('app')=='hermes':continue
                    if (p.get('app') or self.connection_kind)==kind and gone(p.get('model','')):
                        out.append({'where':'agent','id':p['id'],'name':p.get('name') or 'An agent','model':p['model'],'app':app,'business_id':bid})
        return out

    def check_retired(self):
        """Say once when a saved choice names a model its app no longer offers, with where to choose another."""
        for r in self.retired_choices():
            key=f"{r['where']}:{r['id']}:{r['model']}"
            with self.lock:
                seen=self.preferences.setdefault('retired_seen',[])
                if key in seen:continue
                self.preferences['retired_seen']=[*seen,key][-300:]
            title=f"{r['name']} uses {r['model']}, which {r['app']} no longer offers. Choose another model."
            refs={'item_id':r['id'],'item_title':r['where']}
            if r.get('business_id'):self.notify(r['business_id'],r['id'] if r['where']=='chat' else None,title,kind='retired',**refs)
            else:self.app_note(title,'retired',**refs)

    def app_status(self):
        """Each app AURA works with here: its version, a newer one when the app reports it, what the last check found,
        the command to update it, and saved choices whose model is gone."""
        import workspace_app_updates as ups
        with self.lock:versions=copy.deepcopy(self.preferences.get('app_versions',{}))
        apps=[]
        for a in self.apps_in_use():
            v=versions.get(a['id'],{})
            apps.append({'kind':a['id'],'name':a['name'],'installed':bool(a.get('argv')),'version':v.get('version'),'latest':v.get('latest') if v.get('latest')!=v.get('version') else None,
                         'checked_at':v.get('checked_at'),'problems':v.get('problems',[]),'updated_from':v.get('updated_from'),'update':a['id']+'-update'})
        # Each app's own permission setting, read side by side (OMP and Hermes are asked through their own command).
        import threading,workspace_permissions
        def read(row,choice):
            try:row['permission']=workspace_permissions.app_setting(row['kind'],str(workspace_root()),(self.option_cache.get(row['kind'],{}) or {}).get('native_modes'),
                                                                   self.interactive_command(row['kind'],choice))
            except (OSError,ValueError):pass
        readers=[threading.Thread(target=read,args=(row,a),daemon=True) for row,a in zip(apps,self.apps_in_use()) if a.get('argv')]
        for r in readers:r.start()
        for r in readers:r.join(20)
        return {'apps':apps,'retired':self.retired_choices()}

    # ---- Hermes messages: phone chats in AURA, and notices back to the phone -------------------------------------
    PHONE_AWAY=600  # no AURA window in use for this long counts as away from the computer, unless you chose otherwise
    PHONE_AFTER=(5,10,30,60)  # the minutes you can choose
