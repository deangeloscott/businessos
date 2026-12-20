#!/usr/bin/env python3
"""AURA in your AI apps everywhere, not only in AURA's chat or the workspace folder.

The AURA skill goes in each app's own personal skills folder, where the app keeps it in view and loads it only when a
request fits its description: that is the app's native way to learn a tool exists, and the app decides. Its description
names the person's topics (only from workspaces that allow reading), so a question on one of them is recognised from any
folder. For Claude Code there is also an optional message hook, Claude Code's own mechanism: when a message clearly shares
words with saved findings, it names up to four with their dates; otherwise it adds nothing. Everything here is opt-in,
shown in AI apps, removable, and touches only AURA's own entries.
"""
from pathlib import Path
import argparse
import json
import os
import re
import time
import subprocess

from _common import PRODUCT_ROOT, helper_python, workspace_scope, business_directory, write_json_atomic
from workspace_startup import gone

NAME = 'viraltrac-aura'
MARK = '<!-- AURA personal skill: written and kept current by AURA. Remove it in AURA > AI apps. -->'
HOOK = 'aura_prompt_hook.py'
SKILL_APPS = ('claude', 'codex', 'pi', 'omp', 'hermes', 'antigravity')


def homes(home=None):
    import workspace_library
    return workspace_library.app_homes(Path(home or Path.home()))


def skill_path(app, home=None):
    from workspace_apps import personal_skills
    return personal_skills(app, home) / NAME / 'SKILL.md'


def previous_paths(app, home=None):
    """Only locations earlier AURA versions wrote. Foreign files there are never migrated or removed."""
    old = homes(home)[app] / 'skills' / NAME / 'SKILL.md'
    paths=[old]
    if app=='hermes':paths.append(Path(home or Path.home())/'.hermes/skills'/NAME/'SKILL.md')
    return list(dict.fromkeys(p for p in paths if p!=skill_path(app,home)))


def owned(path):
    try:return not path.is_symlink() and MARK in path.read_text(encoding='utf-8')
    except OSError:return False


def remove_previous(app, home=None):
    for path in previous_paths(app, home):
        if not owned(path) or path.parent.is_symlink():continue
        path.unlink()
        try:path.parent.rmdir()
        except OSError:pass


def readable():
    """Workspaces opened on this computer that allow reading by the person's other AI work. Others stay private."""
    import workspace_reading
    out = []
    for row in workspace_reading._recent():
        try:root = Path(row['path']).resolve()
        except OSError:continue
        if root.is_dir() and workspace_reading.allowed(root) and all(o['path'] != str(root) for o in out):
            out.append({'path': str(root), 'name': str(row.get('name') or root.name)[:80]})
    return out


LEAD = ("The person's own knowledge in AURA: researched, sourced, dated findings (often newer than your training) plus their "
        "work, decisions and files. Check it before answering from memory or the web when a request is about their work or "
        "something they keep knowledge on")
TAIL = ". A starting point, not a limit. A request that only mentions one of these in passing, or is unrelated, doesn't need it."
BARE = ". A starting point, not a limit. An unrelated request doesn't need it."  # when no topics can be named
LIMIT = 1000  # apps cut or reject longer skill descriptions


def _organizations(workspace):
    """A workspace's organizations, each with its id and name."""
    try:
        with workspace_scope(workspace['path']):
            return [{'id': b['id'], 'name': b.get('name') or b['id']} for b in business_directory()]
    except (OSError, ValueError, KeyError):return []


def _named(places):
    """Each organization with every topic it keeps, sharing the description's room evenly. The topics come from what each
    person saved and follow it as it changes, so the app can recognise a question on any of them."""
    import workspace_summary
    rows = [(w, b) for w, orgs in places for b in orgs]
    if not rows:return ''
    room = LIMIT - len(LEAD) - len(TAIL) - 2
    share = max(0, room // len(rows) - 4)
    parts = []
    for workspace, b in rows:
        with workspace_scope(workspace['path']):
            kept = workspace_summary.topics(b['id'], max(0, share - len(b['name'])))
        parts.append(b['name'] + (f' ({kept})' if kept else ''))
    text = ' | '.join(parts)
    while len(text) > room and parts:  # many organizations: names only, then as many as fit
        parts = [p.split(' (', 1)[0] for p in parts] if any(' (' in p for p in parts) else parts[:-1]
        text = ' | '.join(parts)
    return text


def skill_text():
    """The personal AURA skill, written from what is saved now."""
    places = [(w, _organizations(w)) for w in readable()[:5]]
    named = _named(places)
    description = LEAD + (f": {named}" + TAIL if named else BARE)
    if len(description) > LIMIT:description = description[:LIMIT - 3].rstrip() + '…'
    py, product = helper_python().as_posix(), PRODUCT_ROOT
    lines = ["When this app has AURA's tools (aura_map, aura_search, aura_open, aura_save, aura_collection), use them; the commands below do the same.",
             f"Run AURA's helpers with `{py}`.", f"Read `{product / 'CONTEXT.md'}` once unless its contents are already loaded; it is AURA's shared guidance."]
    if places:
        lines.append('Look up what is saved (findings, decisions, collections and their results, files, past chats) in one step:')
        for workspace, rows in places:
            for b in rows:
                lines.append(f"- {b['name']}: `{product / 'scripts/workspace_context.py'}` search --business-id {b['id']} --workspace \"{workspace['path']}\" --search <words>")
    else:
        lines.append(f"Find the person's organizations with `{product / 'scripts/list_businesses.py'}` --json, then look things up with `{product / 'scripts/workspace_context.py'}` search --business-id <id> --search <words>.")
    lines.append('Check the finding’s status and review date. An edit alone is not a review. Go further when the question needs newer or wider evidence. User instructions come first.')
    return ('---\nname: ' + NAME + '\ndescription: ' + json.dumps(description, ensure_ascii=False) + '\n---\n' + MARK + '\n\n# AURA\n\n' + '\n'.join(lines) + '\n')


def skill_status(app, home=None, text=None):
    path = skill_path(app, home)
    if not path.is_file():
        if any(p.is_file() and not owned(p) for p in previous_paths(app, home)):return 'other'
        return 'not added'
    try:current = path.read_text(encoding='utf-8')
    except OSError:return 'unreadable'
    if MARK not in current:return 'other'  # a skill of the same name that AURA didn't write: left alone
    return 'current' if current == (text if text is not None else skill_text()) else 'outdated'


def add_skill(app, home=None):
    if app not in SKILL_APPS:raise ValueError('Choose an AI app that uses skills.')
    path = skill_path(app, home)
    if skill_status(app, home) == 'other':raise ValueError(f'A skill named {NAME} already exists that AURA did not write. It was left as it is.')
    if path.is_symlink() or path.parent.is_symlink():raise ValueError('That skills folder is linked elsewhere. It was left as it is.')
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.aura-tmp');temporary.write_text(skill_text(), encoding='utf-8');temporary.replace(path)
    remove_previous(app, home)
    return {'app': app, 'status': 'current', 'path': str(path)}


def remove_skill(app, home=None):
    path = skill_path(app, home)
    if skill_status(app, home) not in {'current', 'outdated'}:
        remove_previous(app, home)
        return {'app': app, 'status': skill_status(app, home)}
    path.unlink()
    try:path.parent.rmdir()
    except OSError:pass  # something else was put in the folder; it stays
    remove_previous(app, home)
    return {'app': app, 'status': 'not added'}


def refresh_skills(home=None):
    """Keep every AURA skill AURA added current; written only when its text changed."""
    text = None
    for app in SKILL_APPS:
        path = skill_path(app, home)
        try:
            previous = next((p for p in previous_paths(app, home) if owned(p)), None)
            source = path if path.is_file() else previous
            current = source.read_text(encoding='utf-8') if source else ''
            if MARK not in current:continue  # not added, or not AURA's
            # Opening a development copy must not retarget personal skills installed by the person's daily AURA, but a
            # skill naming an AURA folder that was deleted or moved can never work again, so the AURA in use takes it over.
            named = re.search(r'`([^`]*CONTEXT\.md)`', current)
            if (str(PRODUCT_ROOT / 'CONTEXT.md') not in current and not any(str(p/'CONTEXT.md') in current for p in daily_owners())
                    and not (named and gone(named.group(1)))):continue
            text = text if text is not None else skill_text()
            if current != text or source != path:
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_suffix('.aura-tmp');temporary.write_text(text, encoding='utf-8');temporary.replace(path)
            remove_previous(app, home)
        except (OSError, ValueError):continue


def daily_owners():
    """When this AURA is the person's daily copy: the folders earlier versions of it ran from, whose skills and tools it
    may retarget. Empty for a development or preview copy, which must never retarget what the daily AURA installed."""
    try:
        import workspace_updates
        store=workspace_updates.state_dir()/'updates';saved=workspace_updates.read(store/'settings.json')
        if not saved.get('active') or Path(saved['active']).resolve()!=PRODUCT_ROOT.resolve():return []
        return [*workspace_updates.home_folders(saved,store),*[Path(saved[k]) for k in ('previous','settled_from') if saved.get(k)]]
    except (OSError,ValueError):return []


def refresh_tools(native, home=None):
    """Point AURA's tools at this AURA where the daily copy added them from an earlier folder. native(app) gives the
    app's command, working folder and environment, or None when the app isn't available now."""
    owners=None
    for app in SKILL_APPS:
        if tools_status(app, home)!='outdated':continue
        if owners is None:owners=daily_owners()
        try:
            entry=_tools_entry(app, home) or {}
            words=' '.join([str(entry.get('command','')),*map(str,entry.get('args') or [])])
            if not any(str(p/'scripts'/'aura_mcp.py') in words or (p/'scripts'/'aura_mcp.py').as_posix() in words for p in owners):continue
            choice=native(app)
            if choice:add_tools(app,*choice,home=home)
        except (OSError,ValueError,subprocess.SubprocessError):continue


def _settings(home=None):
    return homes(home)['claude'] / 'settings.json'


def _load_settings(home=None):
    path = _settings(home)
    if not path.is_file():return path, {}
    try:data = json.loads(path.read_text(encoding='utf-8') or '{}')
    except ValueError:raise ValueError("Claude Code's settings.json couldn't be read, so it was left as it is. Fix it in Claude Code, then try again.") from None
    if not isinstance(data, dict):raise ValueError("Claude Code's settings.json isn't in the expected shape, so it was left as it is.")
    return path, data


def _ours(hook):
    return (isinstance(hook, dict) and hook.get('type') == 'command' and
            re.fullmatch(r'"[^"]+" "[^"]*[\\/]scripts[\\/]' + re.escape(HOOK) + '"', str(hook.get('command'))) is not None)


def _without_ours(entries):
    kept = []
    for entry in entries:
        hooks = entry.get('hooks') if isinstance(entry, dict) else None
        if not isinstance(hooks, list) or not any(map(_ours, hooks)):
            kept.append(entry)
        elif others := [h for h in hooks if not _ours(h)]:
            kept.append({**entry, 'hooks': others})
    return kept


def hook_on(home=None):
    path, data = _load_settings(home)
    hooks = data.setdefault('hooks', {})
    if not isinstance(hooks, dict):raise ValueError("Claude Code's hooks setting isn't in the expected shape, so it was left as it is.")
    entries = hooks.setdefault('UserPromptSubmit', [])
    if not isinstance(entries, list):raise ValueError("Claude Code's message hooks aren't in the expected shape, so they were left as they are.")
    command = f'"{helper_python()}" "{PRODUCT_ROOT / "scripts" / HOOK}"'
    entries[:] = _without_ours(entries) + [{'hooks': [{'type': 'command', 'command': command, 'timeout': 10}]}]
    path.parent.mkdir(parents=True, exist_ok=True);write_json_atomic(path, data)
    return {'hook': True}


def hook_off(home=None):
    path, data = _load_settings(home)
    hooks = data.get('hooks')
    if isinstance(hooks, dict) and isinstance(hooks.get('UserPromptSubmit'), list):
        kept = _without_ours(hooks['UserPromptSubmit'])
        if kept != hooks['UserPromptSubmit']:
            if kept:hooks['UserPromptSubmit'] = kept
            else:hooks.pop('UserPromptSubmit')
            if not hooks:data.pop('hooks')
            write_json_atomic(path, data)
    return {'hook': False}


def hook_status(home=None):
    try:_, data = _load_settings(home)
    except ValueError:return False
    hooks = data.get('hooks')
    entries = hooks.get('UserPromptSubmit') if isinstance(hooks, dict) else None
    return isinstance(entries, list) and _without_ours(entries) != entries


def status(apps=SKILL_APPS, home=None):
    text = skill_text()
    return {'apps': [{'app': app, 'skill': skill_status(app, home, text), 'path': str(skill_path(app, home)),
                      'previous_install': any(owned(p) for p in previous_paths(app, home)),
                      'discovery': 'not checked', 'tools': tools_status(app, home),
                      **({'hook': hook_status(home)} if app == 'claude' else {})} for app in apps if app in SKILL_APPS],
            'readable': [w['name'] for w in readable()]}


def verify(app, command, cwd, env=None):
    """Ask a fresh native connection what it discovers. Never send a model prompt or infer loading from a file."""
    from workspace_agents import Metadata
    result = {'app':app,'discovery':'not checked','checked_at':time.time(),
              'note':'Installed files apply to new sessions; an existing session may need its app\'s reload.'}
    try:
        rows=None
        if app=='omp':
            from workspace_agents import base_command
            flags={'stdin':subprocess.DEVNULL,'cwd':cwd,'env':env,'capture_output':True,'text':True,'encoding':'utf-8','errors':'replace',
                   'timeout':20,'creationflags':subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0}
            help_text=subprocess.run([*base_command(command),'--help'],**flags)
            if re.search(r'(?m)^\s*skill\s',help_text.stdout):
                listed=subprocess.run([*base_command(command),'skill','list','--json'],**flags)
                if not listed.returncode:
                    try:catalogue=json.loads(listed.stdout)
                    except ValueError:catalogue={}
                    if isinstance(catalogue,dict) and isinstance(catalogue.get('skills'),list) and 'warnings' in catalogue:rows=catalogue['skills']
        if rows is not None:pass
        elif app=='hermes':
            import workspace_hermes
            from workspace_apps import user_dir
            profile_home=user_dir('hermes',os.environ if env is None else env,Path.home())
            profile=profile_home.name if profile_home.parent.name=='profiles' else 'default'
            catalogue=workspace_hermes.metadata(command,None,cwd,env,'profiles.describe',name=profile)
            if not isinstance(catalogue,dict) or not isinstance(catalogue.get('skills'),list):raise ValueError('Hermes did not return its skills.')
            rows=catalogue['skills']
            result['scope']='Hermes profile: '+profile
        elif app == 'codex':
            from workspace_codex import rpc
            reply = rpc(command,[('skills/list',{'cwds':[str(cwd)],'forceReload':True})],cwd,env)[0]
            rows = [s for block in reply.get('data',[]) for s in block.get('skills',[])]
        elif app in {'claude','pi','omp','antigravity'}:
            updates = [];session={}
            host = Metadata(command,app,cwd,env,on_update=lambda v:updates.extend((v.get('update') or {}).get('availableCommands') or []))
            try:
                if app == 'claude':
                    reply=host.call('initialize',timeout=20);rows=reply.get('commands') or reply.get('slash_commands') or []
                elif app in {'pi','omp'}:
                    try:reply=host.call('get_commands' if app=='pi' else 'get_available_commands',timeout=20)
                    except ValueError:reply=host.call('get_commands',timeout=20)
                    rows=reply.get('commands',[])
                else:
                    host.call('initialize',timeout=20,protocolVersion=1,clientInfo={'name':'AURA skill check','version':'1'},clientCapabilities={})
                    session=host.call('session/new',timeout=20,cwd=str(cwd),mcpServers=[])
                    # Commands can arrive just after the session response. Only read notifications; no prompt is sent.
                    import queue
                    end=time.monotonic()+3
                    while time.monotonic()<end and not updates:
                        try:event=host.events.get(timeout=max(.01,end-time.monotonic()))
                        except queue.Empty:break
                        if event and event.get('method')=='session/update':updates.extend((event.get('params',{}).get('update') or {}).get('availableCommands') or [])
                    rows=updates
                    if session.get('sessionId'):
                        try:host.call('session/close',timeout=3,sessionId=session['sessionId'])
                        except ValueError:pass
            finally:
                host.close()
                if app=='antigravity' and session.get('sessionId'):
                    from workspace_agents import base_command
                    cleanup=subprocess.run([*base_command(command),'conversations','clean','--yes',session['sessionId']],cwd=cwd,env=env,
                        capture_output=True,text=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                    if cleanup.returncode:result['note']='Discovery checked in a fresh session; its empty check chat could not be removed. Remove it in Antigravity.'
        else:
            result['note']='This app could not confirm whether AURA is available. Check its skill settings.'
            return result
        match=next((r for r in rows if str((r.get('name') or '') if isinstance(r,dict) else r).lstrip('/').removeprefix('skill:')==NAME),None)
        result['discovery']='found' if match else 'not found'
        if isinstance(match,dict):
            result['path']=match.get('filePath') or match.get('path') or (match.get('sourceInfo') or {}).get('path') or ''
            if match.get('enabled') is False:result.update(discovery='disabled',note='AURA is installed but turned off. In Hermes, use /skills config to enable it.' if app=='hermes' else 'AURA is installed but turned off in this app’s skill settings.')
            elif match.get('hide') is True:result.update(discovery='manual',note='AURA is available when you choose its skill command. Automatic use is turned off in this app.')
        if result['discovery']=='not found':result['note']='The app did not find AURA. Check its skill settings, then reload or start a new chat.'
    except (OSError,ValueError,subprocess.SubprocessError):
        result['note']='The app could not confirm skill discovery. The installation is kept; retry the check or inspect the app\'s skills.'
    return result


# ---- AURA's tools (MCP) in each app, added and removed through the app's own command ----

TOOLS = 'aura'
SERVER = PRODUCT_ROOT / 'scripts' / 'aura_mcp.py'


def tools_config(app, home=None):
    """Where the app keeps its user-level MCP servers, and the field that holds them."""
    home = Path(home or Path.home());bases = homes(home)
    return {'claude': (home / '.claude.json', 'mcpServers'), 'codex': (bases['codex'] / 'config.toml', 'mcp_servers'),
            'hermes': (bases['hermes'] / 'config.yaml', 'mcp_servers'), 'antigravity': (bases['antigravity'] / 'config' / 'mcp_config.json', 'mcpServers'),
            'pi': (bases['pi'] / 'mcp.json', 'mcpServers'), 'omp': (bases['omp'] / 'mcp.json', 'mcpServers')}[app]


def _tools_entry(app, home=None):
    path, field = tools_config(app, home)
    if not path.is_file():return None
    text = path.read_text(encoding='utf-8')
    if path.suffix == '.toml':
        import tomllib;data = tomllib.loads(text)
    elif path.suffix == '.yaml':
        import yaml;data = yaml.safe_load(text) or {}
    else:data = json.loads(text or '{}')
    entry = (data.get(field) or {}).get(TOOLS) if isinstance(data, dict) else None
    return entry if isinstance(entry, dict) else None


def tools_status(app, home=None):
    """added (AURA's entry, pointing at this AURA), outdated (AURA's, elsewhere), other (a server of that name AURA didn't add) or not added."""
    try:entry = _tools_entry(app, home)
    except (OSError, ValueError, ImportError):return 'unreadable'
    if entry is None:return 'not added'
    words = ' '.join([str(entry.get('command', '')), *map(str, entry.get('args') or [])])
    if 'aura_mcp.py' not in words:return 'other'
    return 'added' if str(SERVER) in words or SERVER.as_posix() in words else 'outdated'


def _program(app, command):
    """The app's own command-line program, from the command AURA uses to run it."""
    from workspace_agents import base_command
    command = list(command)
    return command[:command.index('exec')] if app == 'codex' and 'exec' in command else base_command(command)


def _native(app, command, argv, cwd, env, timeout=60, answer=None):
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    feed = {'input': answer} if answer is not None else {'stdin': subprocess.DEVNULL}
    return subprocess.run([*_program(app, command), *argv], **feed, capture_output=True, text=True, encoding='utf-8',
                          errors='replace', timeout=timeout, cwd=cwd, env=env, **flags)


def _omp_write(change, home=None):
    path, field = tools_config('omp', home)
    data = json.loads(path.read_text(encoding='utf-8') or '{}') if path.is_file() else {}
    if not isinstance(data, dict) or not isinstance(data.setdefault(field, {}), dict):raise ValueError("OMP's MCP settings aren't in the expected shape, so they were left as they are.")
    change(data[field])
    if data == {field: {}}:path.unlink(missing_ok=True);return  # nothing left but AURA's own, now removed
    path.parent.mkdir(parents=True, exist_ok=True);write_json_atomic(path, data)


def add_tools(app, command, cwd, env=None, home=None):
    if app not in SKILL_APPS:raise ValueError('Choose an AI app that can use tools.')
    state = tools_status(app, home)
    if state == 'other':raise ValueError(f'This app already has a tool server named {TOOLS} that AURA did not add. It was left as it is.')
    if state == 'unreadable':raise ValueError("This app's MCP settings couldn't be read, so they were left as they are.")
    python, server = str(helper_python()), str(SERVER)
    if app == 'omp':_omp_write(lambda servers: servers.__setitem__(TOOLS, {'command': python, 'args': [server]}), home)
    else:
        if state == 'outdated':remove_tools(app, command, cwd, env, home)
        argv = {'claude': ['mcp', 'add', '--scope', 'user', TOOLS, '--', python, server], 'codex': ['mcp', 'add', TOOLS, '--', python, server],
                'hermes': ['mcp', 'add', TOOLS, '--command', python, '--args', server], 'antigravity': ['mcp', 'add', TOOLS, python, server],
                'pi': ['mcp', 'add', TOOLS, '--', python, server]}[app]
        # Hermes connects first, then asks whether to turn on the tools it found: the person chose Add, so yes.
        done = _native(app, command, argv, cwd, env, answer='y\n' if app == 'hermes' else None)
        if tools_status(app, home) != 'added':
            detail = (done.stderr or done.stdout).strip().splitlines()
            raise ValueError('The app did not add AURA’s tools' + (f': {detail[-1][:200]}' if detail else '.'))
    return {'app': app, 'tools': 'added'}


def remove_tools(app, command, cwd, env=None, home=None):
    if tools_status(app, home) not in {'added', 'outdated'}:return {'app': app, 'tools': tools_status(app, home)}
    if app == 'omp':_omp_write(lambda servers: servers.pop(TOOLS, None), home)
    else:
        argv = ['mcp', 'remove', *(['--scope', 'user'] if app == 'claude' else []), TOOLS]
        done = _native(app, command, argv, cwd, env)
        if tools_status(app, home) in {'added', 'outdated'}:
            detail = (done.stderr or done.stdout).strip().splitlines()
            raise ValueError('The app did not remove AURA’s tools' + (f': {detail[-1][:200]}' if detail else '.'))
    return {'app': app, 'tools': 'not added'}


def verify_tools(app, command, cwd, env=None):
    """Ask the app itself whether it reaches AURA's tools. Nothing is sent to a model."""
    result = {'app': app, 'tools': 'not checked'}
    try:
        if app == 'claude':
            done = _native(app, command, ['mcp', 'get', TOOLS], cwd, env)
            line = next((l for l in done.stdout.splitlines() if l.strip().lower().startswith('status')), '')
            result['tools'] = 'found' if 'connected' in line.lower() and 'not' not in line.lower() and 'fail' not in line.lower() else 'not found'
        elif app == 'hermes':
            done = _native(app, command, ['mcp', 'test', TOOLS], cwd, env)
            result['tools'] = 'found' if not done.returncode and 'aura_search' in done.stdout else 'not found'
        elif app == 'pi':
            done = _native(app, command, ['mcp', 'list', '--json'], cwd, env)
            row = next((r for r in json.loads(done.stdout or '{}').get('servers', []) if isinstance(r, dict) and r.get('name') == TOOLS), None)
            result['tools'] = 'found' if row and 'aura_search' in json.dumps(row) else 'not found'
        elif app == 'antigravity':
            done = _native(app, command, ['mcp', 'list'], cwd, env)
            result['tools'] = 'found' if re.search(rf'(?m)^{TOOLS}\s+\S+\s+enabled', done.stdout) else 'not found'
        elif app == 'codex':
            from workspace_codex import rpc
            rows = rpc(command, [('mcpServerStatus/list', {})], cwd, env)[0].get('data') or []
            row = next((r for r in rows if isinstance(r, dict) and r.get('name') == TOOLS), None)
            result['tools'] = 'found' if row and 'aura_search' in json.dumps(row.get('tools')) else 'not found'
        else:result['note'] = 'This app has no command to confirm its tools. Ask it in a new chat whether AURA’s tools are available.'
    except (OSError, ValueError, subprocess.SubprocessError):result['note'] = 'The app could not confirm AURA’s tools. Retry the check, or look in the app’s MCP settings.'
    if result['tools'] == 'not found':result['note'] = 'The app did not reach AURA’s tools. Add them again, or check the app’s MCP settings.'
    result['checked_at'] = time.time()
    return result


def workspace_of(folder):
    """The AURA workspace a folder is in, if any."""
    try:here = Path(folder).resolve()
    except OSError:return None
    for candidate in (here, *here.parents):
        if (candidate / 'instances').is_dir() and (candidate / '.businessos').is_dir():return candidate
    return None


def matches(prompt, folder, limit=4):
    """Saved findings that clearly match a message, from the workspace it is in and those that allow reading."""
    from workspace_context import topical,context_facts
    places = []
    own = workspace_of(folder)
    if own:places.append({'path': str(own), 'name': own.name})
    places += [w for w in readable() if not own or Path(w['path']) != own]
    rows = []
    for workspace in places[:5]:
        try:
            with workspace_scope(workspace['path']):
                for business in business_directory()[:3]:
                    for row in topical(business['id'], prompt, limit):
                        rows.append({**row, 'where': workspace['name'], 'business': business['id'], 'path': workspace['path']})
        except (OSError, ValueError, KeyError):continue
        if len(rows) >= limit:break
    rows = rows[:limit]
    if not rows:return ''
    lines = [f"- {r['kind']}: {r['title']}" + (f" ({facts})" if (facts:=context_facts(r)) else '') + f" · {r['where']}" for r in rows]
    first = rows[0]
    return ('Saved findings in AURA on this message\'s topic (it may help, or not):\n' + '\n'.join(lines) +
            f"\nOpen it with `{helper_python().as_posix()}` `{PRODUCT_ROOT / 'scripts/workspace_context.py'}` search --business-id {first['business']} --workspace \"{first['path']}\" --search <words>.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['status', 'add', 'remove', 'hook-on', 'hook-off', 'refresh'])
    p.add_argument('--app', default='')
    a = p.parse_args()
    result = (status() if a.action == 'status' else add_skill(a.app) if a.action == 'add' else remove_skill(a.app) if a.action == 'remove'
              else hook_on() if a.action == 'hook-on' else hook_off() if a.action == 'hook-off' else (refresh_skills() or status()))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    try:main()
    except (ValueError, OSError) as error:raise SystemExit(str(error))
