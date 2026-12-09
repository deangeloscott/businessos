"""The AI apps AURA works with, described once: what each is called, the command that starts it, and how it signs in,
updates, reopens a session, runs unattended and finds its own settings. Everything else in AURA reads these entries,
so supporting another app, or a new ability of one (signing in to another provider's plan, say), is a change here.

Each app keeps its own models, permissions, sessions and scheduling; these entries only say how to reach them.
"""
from pathlib import Path
import sys


def hermes_home(env, home):
    """Hermes's native platform default, or the profile explicitly selected by its environment."""
    if env.get('HERMES_HOME'):return Path(env['HERMES_HOME'])
    suffix=env.get('HERMES_DATA_DIR_SUFFIX','')
    return Path(env.get('LOCALAPPDATA') or Path(home)/'AppData/Local')/('hermes'+suffix) if sys.platform=='win32' else Path(home)/('.hermes'+suffix)

# '{id}' in a command stands for the app's own session id.
APPS = {
    'codex': {
        'name': 'Codex', 'command': 'codex', 'print': ['exec', '--skip-git-repo-check', '-'], 'npm': '@openai/codex/bin/codex.js',
        'sign_in': ['login'], 'update': ['update'], 'resume': ['resume', '{id}'],
        'unattended': 'full', 'plan_provider': 'openai', 'project_dir': '.codex',
        'user_dir': lambda env, home: env.get('CODEX_HOME') or home / '.codex'},
    'claude': {
        'name': 'Claude Code', 'short': 'Claude', 'command': 'claude', 'print': ['-p', '--output-format', 'text'],
        'npm': '@anthropic-ai/claude-code/cli.js',
        'sign_in': ['auth', 'login'], 'update': ['update'], 'resume': ['--resume', '{id}'],
        'unattended': 'bypassPermissions', 'plan_provider': 'anthropic', 'guidance': 'CLAUDE.md', 'project_dir': '.claude',
        'user_dir': lambda env, home: env.get('CLAUDE_CONFIG_DIR') or home / '.claude'},
    'pi': {
        'name': 'Pi', 'command': 'pi', 'print': ['--print'], 'npm': '@mariozechner/pi-coding-agent/dist/cli.js',
        # Pi signs in from inside itself: it opens, and the person types /login there.
        'sign_in': [], 'sign_in_hint': '(in Pi, type /login)', 'update': ['update', '--self'], 'resume': ['--session', '{id}'],
        'unattended': 'native', 'guidance': 'AGENTS.md', 'project_dir': '.pi', 'provider_sign_in': True,
        'user_dir': lambda env, home: env.get('PI_CODING_AGENT_DIR') or home / '.pi/agent'},
    'omp': {
        'name': 'OMP', 'command': 'omp', 'print': ['--print'], 'npm': '@oh-my-pi/pi-coding-agent/dist/cli.js',
        'sign_in': ['login'], 'update': ['update'], 'resume': ['--resume', '{id}'],
        'update_check': (['update', '--check'], r'New version available:\s*v?([0-9][\w.+-]*)'),
        # Plans OMP can sign in to itself, by OMP's provider ids.
        'plans': {'claude': ['login', 'anthropic'], 'chatgpt': ['login', 'openai-codex']}, 'other_providers': ['login'],
        'unattended': 'yolo', 'guidance': 'AGENTS.md', 'project_dir': '.omp', 'provider_sign_in': True,
        'user_dir': lambda env, home: env.get('PI_CODING_AGENT_DIR') or home / '.omp/agent'},
    'hermes': {
        'name': 'Hermes', 'command': 'hermes', 'print': ['chat', '--query-file', '-'],
        'user_dir': hermes_home,
        'sign_in': ['setup'], 'sign_in_label': 'Hermes setup', 'update': ['update'], 'resume': ['--resume', '{id}'],
        'update_check': (['update', '--check'], r'release available:\s*\S+\s+v?([0-9][\w.+-]*)'),
        'plans': {'claude': ['auth', 'add', 'anthropic', '--type', 'oauth'], 'chatgpt': ['auth', 'add', 'openai-codex', '--type', 'oauth']},
        'other_providers': ['model'], 'provider_sign_in': True},
    'antigravity': {
        'name': 'Google Antigravity', 'short': 'Antigravity', 'command': 'agy', 'print': ['--print'],
        # Its Sign in runs through its chat connection, in the browser, with no terminal (Workspace.browser_sign_in).
        'sign_in': [], 'update': ['update'], 'resume': ['--conversation', '{id}'], 'project_dir': '.agents', 'plan_provider': 'google',
        'user_dir': lambda env, home: home / '.gemini/config'},
}
PLAN_NAMES = {'claude': 'Claude', 'chatgpt': 'ChatGPT'}
PLAN_PROVIDERS = {'claude': 'anthropic', 'chatgpt': 'openai-codex'}


def name(kind, fallback=None):
    """The name people know an app by."""
    app = APPS.get(kind)
    return app['name'] if app else (fallback if fallback is not None else str(kind or 'another app'))


def claude_model_name(model_id):
    """Claude's own model ID as people say it: claude-sonnet-4-6 → Sonnet 4.6."""
    import re
    found = re.fullmatch(r'claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?(?:\[[^\]]*\])?', str(model_id or ''))
    return f"{found.group(1).capitalize()} {found.group(2)}{'.' + found.group(3) if found.group(3) else ''}" if found else ''


def short(kind):
    app = APPS.get(kind) or {}
    return app.get('short') or name(kind)


def kind_of(label):
    """An app's id from its id or either of its names, as other apps' records write it."""
    text = str(label or '')
    for kind, app in APPS.items():
        if text.lower() in {kind, app['name'].lower(), app.get('short', '').lower()}:return kind
    return None


def unattended():
    """Apps whose own scheduler AURA can't reach, with each one's own word for running without asking."""
    return {kind: app['unattended'] for kind, app in APPS.items() if app.get('unattended')}


def resume(kind, native_id):
    app = APPS.get(kind)
    if not app or 'resume' not in app:return []
    return [app['command'], *(native_id if part == '{id}' else part for part in app['resume'])]


def user_dir(kind, env, home):
    app = APPS.get(kind) or {}
    return Path(app['user_dir'](env, Path(home))) if 'user_dir' in app else None


def personal_skills(kind, home=None, env=None):
    """The app's documented personal discovery root; its config home need not be its skill home."""
    import os
    env = (os.environ if home is None else {}) if env is None else env
    home = Path(home or Path.home())
    if kind == 'codex':return home / '.agents/skills'
    if kind == 'antigravity':return home / '.gemini/config/skills'
    root = user_dir(kind, env, home)
    if root is None:raise ValueError('Choose an AI app that uses personal skills.')
    return root / 'skills'


def terminal_presets():
    """Named terminal commands for each app: sign in, update, and sign in to a plan or another provider."""
    presets = {}
    for kind, app in APPS.items():
        if 'sign_in' in app:presets[kind + '-login'] = (kind, app['sign_in'], app.get('sign_in_label') or name(kind) + ' sign-in', 'sign-in')
        if 'update' in app:presets[kind + '-update'] = (kind, app['update'], name(kind) + ' update', 'app-update')
        for plan, args in (app.get('plans') or {}).items():
            presets[f'{kind}-login-{plan}'] = (kind, args, f'{PLAN_NAMES[plan]} sign-in for {name(kind)}', 'sign-in')
        if app.get('other_providers'):
            presets[kind + '-providers'] = (kind, app['other_providers'], name(kind) + ' providers', 'sign-in')
    return presets


def interface():
    """What the interface needs about each app, so it holds no app table of its own."""
    presets = terminal_presets()
    return {kind: {'name': app['name'], 'short': short(kind),
                   'sign_in': kind + '-login' if kind + '-login' in presets else '',
                   'update': kind + '-update' if kind + '-update' in presets else '',
                   'plans': {plan: f'{kind}-login-{plan}' for plan in (app.get('plans') or {})},
                   'providers': kind + '-providers' if app.get('other_providers') else (kind + '-login' if app.get('provider_sign_in') else ''),
                   'provider_sign_in': bool(app.get('provider_sign_in')), 'sign_in_hint': app.get('sign_in_hint', ''),
                   'terminal': 'resume' in app and kind != 'antigravity',
                   # Apps that only use their own plan's sign-in have no use for API keys.
                   'api_keys': kind in {'claude', 'pi', 'omp', 'hermes'}}
            for kind, app in APPS.items()}


def session_store(kind, env=None, home=None):
    """Where an app keeps its own session records on this computer: a folder of logs, or Hermes's database."""
    import os
    env = os.environ if env is None else env
    home = Path(home or Path.home())
    if kind == 'codex':return Path(env.get('CODEX_HOME') or home / '.codex') / 'sessions'
    if kind == 'claude':return Path(env.get('CLAUDE_CONFIG_DIR') or home / '.claude') / 'projects'
    if kind == 'hermes':return user_dir(kind,env,home) / 'state.db'
    if kind in {'pi', 'omp'}:return user_dir(kind, env, home) / 'sessions'
    return None


def session_logs(kind, env=None, ident=None, home=None):
    """An app's session log files, all of them or the ones for one session (Claude Code's delegated agents included).
    Hermes keeps a database, returned as its one file; Antigravity's records are private and not read."""
    store = session_store(kind, env, home)
    if store is None:return []
    if kind == 'hermes':return [store] if store.is_file() else []
    if not store.is_dir():return []
    if kind == 'codex':
        archive = store.parent / 'archived_sessions'
        pattern = f'rollout-*{ident}.jsonl' if ident else 'rollout-*.jsonl'
        return [*store.glob('*/*/*/' + pattern), *(archive.glob(pattern) if archive.is_dir() else [])]
    if kind == 'claude':
        if not ident:return list(store.glob('*/*.jsonl'))
        main = list(store.glob(f'*/{ident}.jsonl'))
        return main + [p for m in main for p in (m.parent / ident / 'subagents').glob('*.jsonl')]
    return list(store.glob(f'*/*_{ident}.jsonl' if ident else '**/*.jsonl'))
