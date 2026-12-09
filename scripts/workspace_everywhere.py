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
    return out[:5]


def _topics(workspace):
    """A workspace's organizations and main collections, as a few words for a description."""
    import workspace_collections as collections
    parts = []
    try:
        with workspace_scope(workspace['path']):
            for business in business_directory()[:2]:
                rows = sorted((r for r in collections.inventory(business['id'])['items'] if not r.get('unavailable')), key=lambda r: -r['current_count'])
                names = [r['name'].split(' · ', 1)[-1] for r in rows[:5]]
                parts.append({'id': business['id'], 'name': business.get('name') or business['id'], 'topics': names})
    except (OSError, ValueError, KeyError):pass
    return parts


def skill_text():
    """The personal AURA skill, written from what is saved now."""
    places = [(w, _topics(w)) for w in readable()]
    named = '; '.join(f"{b['name']}" + (f" ({', '.join(b['topics'])})" if b['topics'] else '') for _, rows in places for b in rows)
    description = ("The person's saved knowledge and working memory in AURA: their businesses, projects, research findings, decisions and files. "
                   "Use it when a request touches their own work or a topic they keep knowledge on" + (f": {named}" if named else '') +
                   ". Saved knowledge is a starting point, not a limit. Ignore it for unrelated work.")
    if len(description) > 1000:description = description[:997].rstrip() + '…'
    py, product = helper_python().as_posix(), PRODUCT_ROOT
    lines = [f"Run AURA's helpers with `{py}`.", f"Read `{product / 'CONTEXT.md'}` once unless its contents are already loaded; it is AURA's shared guidance."]
    if places:
        lines.append('Look up what is saved (findings, decisions, collections and their results, files, past chats) in one step:')
        for workspace, rows in places:
            for b in rows:
                lines.append(f"- {b['name']}: `{product / 'scripts/workspace_context.py'}` search --business-id {b['id']} --workspace \"{workspace['path']}\" --search <words>")
    else:
        lines.append(f"Find the person's organizations with `{product / 'scripts/list_businesses.py'}` --json, then look things up with `{product / 'scripts/workspace_context.py'}` search --business-id <id> --search <words>.")
    lines.append('Each finding shows its status and when it was last checked: use it when it fits, and go further (current sources, the web) when the question needs something newer or wider. User instructions come first.')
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
            # Opening a development copy must not retarget personal skills installed by the person's daily AURA.
            if str(PRODUCT_ROOT / 'CONTEXT.md') not in current:
                import workspace_updates
                store=workspace_updates.state_dir()/'updates';saved=workspace_updates.read(store/'settings.json')
                if not saved.get('active') or Path(saved['active']).resolve()!=PRODUCT_ROOT.resolve():continue
                owners=[*workspace_updates.home_folders(saved,store),*[Path(saved[k]) for k in ('previous','settled_from') if saved.get(k)]]
                if not any(str(p/'CONTEXT.md') in current for p in owners):continue
            text = text if text is not None else skill_text()
            if current != text or source != path:
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_suffix('.aura-tmp');temporary.write_text(text, encoding='utf-8');temporary.replace(path)
            remove_previous(app, home)
        except (OSError, ValueError):continue


def _settings(home=None):
    return homes(home)['claude'] / 'settings.json'


def _load_settings(home=None):
    path = _settings(home)
    if not path.is_file():return path, {}
    try:data = json.loads(path.read_text(encoding='utf-8') or '{}')
    except ValueError:raise ValueError("Claude Code's settings.json couldn't be read, so it was left as it is. Fix it in Claude Code, then try again.") from None
    if not isinstance(data, dict):raise ValueError("Claude Code's settings.json isn't in the expected shape, so it was left as it is.")
    return path, data


def _ours(entry):
    return isinstance(entry, dict) and any(isinstance(h, dict) and HOOK in str(h.get('command', '')) for h in entry.get('hooks') or [])


def hook_on(home=None):
    path, data = _load_settings(home)
    hooks = data.setdefault('hooks', {})
    if not isinstance(hooks, dict):raise ValueError("Claude Code's hooks setting isn't in the expected shape, so it was left as it is.")
    entries = hooks.setdefault('UserPromptSubmit', [])
    if not isinstance(entries, list):raise ValueError("Claude Code's message hooks aren't in the expected shape, so they were left as they are.")
    command = f'"{helper_python()}" "{PRODUCT_ROOT / "scripts" / HOOK}"'
    entries[:] = [e for e in entries if not _ours(e)] + [{'hooks': [{'type': 'command', 'command': command, 'timeout': 10}]}]
    path.parent.mkdir(parents=True, exist_ok=True);write_json_atomic(path, data)
    return {'hook': True}


def hook_off(home=None):
    path, data = _load_settings(home)
    hooks = data.get('hooks')
    if isinstance(hooks, dict) and isinstance(hooks.get('UserPromptSubmit'), list):
        kept = [e for e in hooks['UserPromptSubmit'] if not _ours(e)]
        if len(kept) != len(hooks['UserPromptSubmit']):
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
    return isinstance(entries, list) and any(_ours(e) for e in entries)


def status(apps=SKILL_APPS, home=None):
    text = skill_text()
    return {'apps': [{'app': app, 'skill': skill_status(app, home, text), 'path': str(skill_path(app, home)),
                      'previous_install': any(owned(p) for p in previous_paths(app, home)),
                      'discovery': 'not checked',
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


def workspace_of(folder):
    """The AURA workspace a folder is in, if any."""
    try:here = Path(folder).resolve()
    except OSError:return None
    for candidate in (here, *here.parents):
        if (candidate / 'instances').is_dir() and (candidate / '.businessos').is_dir():return candidate
    return None


def matches(prompt, folder, limit=4):
    """Saved findings that clearly match a message, from the workspace it is in and those that allow reading."""
    from workspace_context import related, _day
    places = []
    own = workspace_of(folder)
    if own:places.append({'path': str(own), 'name': own.name})
    places += [w for w in readable() if not own or Path(w['path']) != own]
    rows = []
    for workspace in places[:5]:
        try:
            with workspace_scope(workspace['path']):
                for business in business_directory()[:3]:
                    for row in related(business['id'], prompt, limit, others=False):
                        rows.append({**row, 'where': workspace['name'], 'business': business['id'], 'path': workspace['path']})
        except (OSError, ValueError, KeyError):continue
        if len(rows) >= limit:break
    rows = rows[:limit]
    if not rows:return ''
    facts = lambda r: ', '.join(x for x in (r.get('status'), 'checked ' + r['checked'] if r.get('checked') else '') if x)
    lines = [f"- {r['kind']}: {r['title']}" + (f" ({facts(r)})" if facts(r) else '') + f" · {r['where']}" for r in rows]
    first = rows[0]
    return ('Saved knowledge in AURA that shares words with this message (it may help, or not):\n' + '\n'.join(lines) +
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
