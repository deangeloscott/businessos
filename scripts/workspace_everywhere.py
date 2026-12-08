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

from _common import PRODUCT_ROOT, helper_python, workspace_scope, business_directory, write_json_atomic

NAME = 'viraltrac-aura'
MARK = '<!-- AURA personal skill: written and kept current by AURA. Remove it in AURA > AI apps. -->'
HOOK = 'aura_prompt_hook.py'
SKILL_APPS = ('claude', 'codex', 'pi', 'omp', 'hermes', 'antigravity')


def homes(home=None):
    import workspace_library
    return workspace_library.app_homes(Path(home or Path.home()))


def skill_path(app, home=None):
    return homes(home)[app] / 'skills' / NAME / 'SKILL.md'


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
    if not path.is_file():return 'not added'
    try:current = path.read_text(encoding='utf-8')
    except OSError:return 'unreadable'
    if MARK not in current:return 'other'  # a skill of the same name that AURA didn't write: left alone
    return 'current' if current == (text if text is not None else skill_text()) else 'outdated'


def add_skill(app, home=None):
    if app not in SKILL_APPS:raise ValueError('Choose an AI app that uses skills.')
    path = skill_path(app, home)
    if skill_status(app, home) == 'other':raise ValueError(f'{path.parent} already holds a skill AURA did not write. It was left as it is.')
    if path.parent.is_symlink():raise ValueError('That skills folder is linked elsewhere. It was left as it is.')
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.aura-tmp');temporary.write_text(skill_text(), encoding='utf-8');temporary.replace(path)
    return {'app': app, 'status': 'current', 'path': str(path)}


def remove_skill(app, home=None):
    path = skill_path(app, home)
    if skill_status(app, home) not in {'current', 'outdated'}:return {'app': app, 'status': skill_status(app, home)}
    path.unlink()
    try:path.parent.rmdir()
    except OSError:pass  # something else was put in the folder; it stays
    return {'app': app, 'status': 'not added'}


def refresh_skills(home=None):
    """Keep every AURA skill AURA added current; written only when its text changed."""
    text = None
    for app in SKILL_APPS:
        path = skill_path(app, home)
        try:
            current = path.read_text(encoding='utf-8') if path.is_file() else ''
            if MARK not in current:continue  # not added, or not AURA's
            text = text if text is not None else skill_text()
            if current != text:
                temporary = path.with_suffix('.aura-tmp');temporary.write_text(text, encoding='utf-8');temporary.replace(path)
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
                      **({'hook': hook_status(home)} if app == 'claude' else {})} for app in apps if app in SKILL_APPS],
            'readable': [w['name'] for w in readable()]}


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
