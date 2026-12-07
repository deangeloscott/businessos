"""Session-scoped native permission choices; never portable permission grants."""
import argparse
import json

# Values are the native app's own modes. Similar names do not imply equal isolation.
MODES = {
    'codex': [('read-only','Read only','read-only · on-request'),
              ('workspace-write','Workspace access','workspace-write · on-request'),
              ('full','Full access','danger-full-access · never')],
    'claude': [('default','Ask for approval','default'),('acceptEdits','Allow file edits','acceptEdits'),
               ('auto','Auto review','auto'),('plan','Plan only','plan'),('dontAsk','Deny when approval is needed','dontAsk'),
               ('bypassPermissions','Full access','bypassPermissions')],
    'omp': [('always-ask','Ask for approval','always-ask'),('always-ask-cached','Ask and remember','always-ask-cached'),
            ('write','Allow file edits','write'),('yolo','Full access','yolo')],
    'hermes': [('yolo','Full access','--yolo')],
    'antigravity': [('review','Require approval','request-review'),
                    ('accept-edits','Allow file edits','accept-edits'),
                    ('auto','Auto review','auto'),
                    ('plan','Plan only','plan'),
                    ('full','Full access','--dangerously-skip-permissions')],
}
FULL_ACCESS_MODES = ('full', 'bypassPermissions', 'yolo')
DESCRIPTIONS = {
    'native':'Use the permission settings already configured in your AI app.',
    'read-only':'Read files and ask before actions that need approval.',
    'workspace-write':'Allow changes in this workspace; ask before broader access.',
    'full':'Allow actions without asking for approval.',
    'default':'Ask before actions that need approval.',
    'review':'Ask before edits, commands, and web actions.',
    'acceptEdits':'Allow file edits; keep other approval checks.',
    'accept-edits':'Allow workspace file edits; keep other approval checks.',
    'auto':'Let the app review actions automatically where supported. Otherwise it uses its default approval mode.',
    'plan':'Investigate and plan before making changes.',
    'dontAsk':'Decline actions that would require approval.',
    'bypassPermissions':'Allow actions without asking for approval.',
    'always-ask':'Ask before tool actions.',
    'always-ask-cached':'Ask and remember approvals supported by the app.',
    'write':'Allow file edits; keep other approval checks.',
    'yolo':'Allow actions without asking for approval.',
}


CLAUDE_SETTING_NAMES = {'default':'Ask for approval','manual':'Ask for approval','acceptEdits':'Allow file edits','plan':'Plan only',
                        'dontAsk':'Deny when approval is needed','bypassPermissions':'Full access','auto':'Auto review'}


def app_setting(kind, cwd=None, reported=None, command=None):
    """What "Use AI app settings" means right now, where the app keeps it somewhere AURA can read: {'name': short
    name, 'built_in': True when it's the app's own default because nothing was set}, or None when AURA can't tell.
    Read from Claude Code's settings files (managed, this workspace's, the person's), Codex's config.toml, OMP's and
    Hermes's own config commands, or the mode an app reports over its connection. A desktop app's choice for one of
    its own sessions isn't stored in any of these, so it can't be read."""
    import os, subprocess, sys
    from pathlib import Path
    def ask(*args):
        try:
            done = subprocess.run([*command, *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15,
                                  stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.SubprocessError):
            return ''
        import re
        text = re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', done.stdout or '').strip()  # some apps colour their answer
        return text.splitlines()[0].strip() if done.returncode == 0 and text else ''
    if kind == 'claude':
        home = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
        managed = {'win32': Path(os.environ.get('ProgramData', 'C:/ProgramData')) / 'ClaudeCode/managed-settings.json',
                   'darwin': Path('/Library/Application Support/ClaudeCode/managed-settings.json')}.get(sys.platform, Path('/etc/claude-code/managed-settings.json'))
        for path in [managed, *([Path(cwd) / '.claude/settings.local.json', Path(cwd) / '.claude/settings.json'] if cwd else []), home / 'settings.json']:
            try:
                mode = (json.loads(path.read_text(encoding='utf-8')).get('permissions') or {}).get('defaultMode')
            except (OSError, ValueError, AttributeError):
                continue
            if mode:
                return {'name': CLAUDE_SETTING_NAMES.get(mode, mode), 'built_in': False}
        return {'name': 'Ask for approval', 'built_in': True}
    if kind == 'codex':
        import tomllib
        try:
            config = tomllib.loads((Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'config.toml').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            config = {}
        policy, sandbox = config.get('approval_policy') or 'on-request', config.get('sandbox_mode') or ''
        name = ('Full access' if policy == 'never' and sandbox == 'danger-full-access' else
                {'never': 'Never ask', 'on-request': 'Ask when needed', 'on-failure': 'Ask after a failure', 'untrusted': 'Ask for most commands'}.get(policy, policy))
        return {'name': name, 'built_in': 'approval_policy' not in config}
    if kind == 'omp' and command:
        value = ask('config', 'get', 'tools.approvalMode')
        return {'name': dict((i, n) for i, n, _ in MODES['omp']).get(value, value), 'built_in': False} if value else None
    if kind == 'hermes' and command:
        value = ask('config', 'get', 'approvals.mode')
        return {'name': {'off': 'Full access', 'smart': 'Ask about risky commands', 'manual': 'Ask for approval'}.get(value, value), 'built_in': False} if value else None
    if kind == 'pi':
        return {'name': 'Acts without asking', 'built_in': True}  # Pi has no approval step of its own
    current = (reported or {}).get('currentModeId')
    if current:
        name = next((m.get('name') for m in (reported or {}).get('availableModes') or [] if m.get('id') == current), current)
        return {'name': name, 'built_in': False}
    return None


def app_default(preferences, kind):
    return preferences.get('harness_permissions', {}).get(kind, 'native')


def choices(kind,reported=None):
    rows=[dict(id=ident,name=name,native=native,description=DESCRIPTIONS[ident],unrestricted=ident in FULL_ACCESS_MODES)
            for ident,name,native in [('native','Use AI app settings','No permission override'),*MODES.get(kind,[])]]
    if reported:
        rows=[rows[0],*[dict(id=r['id'],name=r.get('name') or r['id'],native=r['id'],description=r.get('description',''),unrestricted=r['id'] in FULL_ACCESS_MODES) for r in reported]]
        rows.extend(r for r in choices(kind) if r['id'] in FULL_ACCESS_MODES or kind=='antigravity' and r['id']=='auto')
    return list({r['id']:r for r in rows}.values())


def validate(kind, mode,reported=None):
    if mode not in {row['id'] for row in choices(kind)}|{row['id'] for row in choices(kind,reported)}:
        raise ValueError('This AI app does not support that permission choice in AURA.')
    return mode


def describe(kind, mode='native',reported=None):
    validate(kind,mode,reported)
    rows=choices(kind,reported)
    if kind=='antigravity' and mode=='review' and reported:mode='default'
    if mode not in {r['id'] for r in rows}:rows+= [r for r in choices(kind) if r['id']==mode]
    return {'app':kind,'mode':mode,'choices':rows,'scope':'New requests launched through AURA on this computer',
            'native':next(row['native'] for row in rows if row['id']==mode),
            'interactive':kind in {'codex','claude','pi','omp','hermes','antigravity','acp'},
            'unrestricted':mode in FULL_ACCESS_MODES,
            'note':('Pi has no built-in permission mode to change here. Approval extensions keep their own settings.' if kind=='pi' else
                    'Applies to the next request in AURA. An already running request keeps its current permissions.')}


def arguments(kind, mode):
    validate(kind,mode)
    if mode=='native' or kind=='codex':return []
    if kind=='claude':return ['--permission-mode',mode]
    if kind=='omp':return ['--approval-mode',mode]
    if kind=='hermes':return ['--yolo']
    if kind=='antigravity':
        if mode=='full':return ['--dangerously-skip-permissions']
        if mode=='review':return ['--settings',json.dumps({'agentMode':'','toolPermission':'request-review'},separators=(',',':'))]
        return ['--mode',mode]
    return []


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app',required=True);parser.add_argument('--mode',default='native');parser.add_argument('--json',action='store_true')
    action=parser.add_mutually_exclusive_group();action.add_argument('--current',action='store_true');action.add_argument('--save',action='store_true')
    parser.add_argument('--business-id');parser.add_argument('--chat');parser.add_argument('--url',default='')
    parser.add_argument('--workspace')
    from _common import parse_args_with_ids
    args=parse_args_with_ids(parser)
    if args.current or args.save:
        if not args.business_id:parser.error('--current and --save need --business-id')
        from _common import workspace_root,workspace_scope
        from workspace_goals import live_change
        from urllib.parse import urlencode
        with workspace_scope(args.workspace or workspace_root()):
            payload={'kind':args.app,**({'chat_id':args.chat} if args.chat else {})}
            result=live_change(args.url,args.business_id,{**payload,'mode':args.mode},'/api/permissions') if args.save else live_change(args.url,args.business_id,None,'/api/permissions?'+urlencode({'business':args.business_id,**payload}))
    else:result=describe(args.app,args.mode)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    import sys
    from urllib.error import HTTPError,URLError
    try:main()
    except HTTPError as error:
        try:message=json.load(error).get('error','AURA could not complete this action.')
        except (ValueError,OSError):message='AURA could not complete this action.'
        print('Error: '+str(message),file=sys.stderr);sys.exit(1)
    except URLError:
        print('Error: AURA is not reachable. Start the local AURA service and check --url.',file=sys.stderr);sys.exit(1)
    except (OSError,ValueError) as error:
        print('Error: '+str(error),file=sys.stderr);sys.exit(1)
