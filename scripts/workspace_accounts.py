"""Several accounts for one AI app, using each app's own sign-in.

Claude Code: the long-lived sign-in its own `claude setup-token` makes (AURA runs it and saves what it prints), supplied
per request.
Codex: its saved sign-in file. Switching swaps that file, exactly as signing out and in does,
so the same conversations stay available. OMP, Hermes and Pi manage their own accounts.

Secrets stay in OS-protected storage on this computer: never in business files, exports or logs.
What happens when a plan limit is reached is the user's choice; "Ask" is the default.
"""
import base64
import json
import os
import re
import secrets
import shutil
import subprocess
import time
from pathlib import Path

from workspace_startup import state_dir

MODES = ('ask', 'auto', 'off')
RESUME = ('off', 'open', 'closed')
POLICY = {'mode': 'ask', 'chats': '', 'goals': '', 'backup_app': '', 'backup_credential': '', 'resume': 'off'}
SWITCHABLE = {'claude', 'codex'}
NATIVE = {'omp': 'OMP keeps every account you sign in to and spreads work across them.',
          'hermes': 'Hermes keeps every account you sign in to and moves to the next when one reaches a limit.',
          'pi': 'Pi switches between accounts with pi-multi-account, a third-party extension.',
          # Google's Antigravity terms (Dec 2026) allow running agy from other apps but don't say whether switching accounts
          # automatically is allowed, so AURA only switches when the person presses Switch account.
          'antigravity': 'Antigravity uses one Google account at a time. Switch account signs Antigravity out on this computer and '
                         'opens its sign-in, where you choose the other account. AURA doesn\u2019t switch it automatically: Google\u2019s '
                         'terms don\u2019t say that\u2019s allowed.'}
CLAUDE_SIGN_IN_DAYS = 365  # how long a `claude setup-token` sign-in lasts
CLAUDE_TOKEN = re.compile(r'sk-ant-oat\d+-[A-Za-z0-9_\-]+')
PI_PACKAGE = 'npm:pi-multi-account'


def _store():
    return state_dir() / 'accounts.json'


def load():
    try:
        data = json.loads(_store().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = {}
    accounts = [a for a in data.get('accounts', []) if isinstance(a, dict) and a.get('app') in SWITCHABLE and a.get('id')]
    policy = {**POLICY, **{k: v for k, v in (data.get('policy') or {}).items() if k in POLICY}}
    # The Claude account new chats use; empty is Claude Code's own sign-in.
    default = data.get('claude_default') if any(a['id'] == data.get('claude_default') and a['app'] == 'claude' for a in accounts) else ''
    return {'accounts': accounts, 'policy': policy, 'claude_default': default}


def _save(data):
    target = _store()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, indent=2), encoding='utf-8')
    temporary.replace(target)


class Vault:
    """The same OS-protected storage AURA uses for API keys, in a separate entry."""

    def __init__(self):
        self.path = state_dir() / 'app-accounts.bin'

    def read(self):
        if os.name == 'nt':
            from workspace_connections import protect
            if not self.path.exists():
                return {}
            try:
                return json.loads(protect(self.path.read_bytes(), decrypt=True))
            except (OSError, ValueError):
                raise ValueError('Saved app accounts could not be opened on this computer.') from None
        from _native_secrets import NativeSecrets
        store = NativeSecrets(service='com.viraltrac.aura.app-accounts')
        if not store.backend:
            raise ValueError('Secure storage is unavailable here, so extra accounts cannot be saved.')
        return store.load()

    def write(self, rows):
        if os.name == 'nt':
            from workspace_connections import protect
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix('.tmp')
            temporary.write_bytes(protect(json.dumps(rows).encode()))
            temporary.replace(self.path)
            return
        from _native_secrets import NativeSecrets
        store = NativeSecrets(service='com.viraltrac.aura.app-accounts')
        if not store.backend:
            raise ValueError('Secure storage is unavailable here, so extra accounts cannot be saved.')
        store.save(rows)


def _nickname(value, fallback):
    text = ' '.join(str(value or '').split())[:40]
    return text or fallback


def public(app=None):
    """Account list without secrets."""
    data = load()
    rows = [{**{k: a.get(k) for k in ('id', 'app', 'nickname', 'email', 'plan', 'active', 'added_at', 'expires_at')},
             'renew': bool(a.get('expires_at') and a['expires_at'] - time.time() < 30 * 86400)}
            for a in data['accounts'] if app in (None, a['app'])]
    return {'accounts': rows, 'policy': data['policy'], 'native': NATIVE, 'claude_default': data['claude_default']}


def set_claude_default(account_id):
    """Which Claude account new chats use: a saved one, or '' for Claude Code's own sign-in."""
    data = load()
    if account_id and not any(a['id'] == account_id and a['app'] == 'claude' for a in data['accounts']):
        raise ValueError('That Claude account is no longer saved.')
    data['claude_default'] = account_id or ''
    _save(data)
    return public('claude')


def set_policy(changes):
    data = load()
    for key, value in (changes or {}).items():
        if key not in POLICY:
            raise ValueError('Choose a supported setting.')
        if key in {'mode'} and value not in MODES or key in {'chats', 'goals'} and value not in ('', *MODES) or \
                key == 'resume' and value not in RESUME or key == 'backup_app' and (not isinstance(value,str) or len(value)>300) or \
                key == 'backup_credential' and value not in ('', *__import__('workspace_connections').API_ROUTE.values()):
            raise ValueError('Choose one of the offered options.')
        data['policy'][key] = value
    _save(data)
    return data['policy']


def mode_for(context):
    """chats or goals: its own override, otherwise the AURA-wide choice."""
    policy = load()['policy']
    return policy.get(context) or policy['mode']


def rename(account_id, nickname):
    data = load()
    account = next((a for a in data['accounts'] if a['id'] == account_id), None)
    if not account:
        raise ValueError('That account is no longer saved.')
    account['nickname'] = _nickname(nickname, account.get('nickname') or 'Account')
    _save(data)
    return public(account['app'])


def remove(account_id):
    data = load()
    account = next((a for a in data['accounts'] if a['id'] == account_id), None)
    if not account:
        return public()
    if account['app'] == 'codex' and account.get('active'):
        raise ValueError('Switch Codex to another account before removing the one it is using.')
    data['accounts'] = [a for a in data['accounts'] if a['id'] != account_id]
    _save(data)
    vault = Vault()
    rows = vault.read()
    if rows.pop(account_id, None) is not None:
        vault.write(rows)
    return public(account['app'])


# --- Claude Code ------------------------------------------------------------

def claude_token_in(text):
    """The sign-ins `claude setup-token` printed in this text, most likely first: the token joined with the lines after
    it, in case a narrow terminal wrapped it, and the token as one line. Takes a terminal's raw output, where later
    lines are often placed by moving the cursor rather than with line breaks; those moves end a line too."""
    from workspace_terminal import plain
    lines = plain(re.sub(r'\x1b\[[0-9;]*[HfABEFGd]', '\n', str(text or ''))).split('\n')
    found = []
    for i, line in enumerate(lines):
        match = CLAUDE_TOKEN.search(line)
        if not match:continue
        joined = match.group(0)
        for following in lines[i + 1:]:
            if not re.fullmatch(r'[A-Za-z0-9_\-]+', following.strip()):break
            joined += following.strip()
        found += [joined, match.group(0)]
    return list(dict.fromkeys(found))


def claude_identity(command, env, cwd=None):
    """The account a sign-in belongs to, when Claude Code reports it."""
    try:
        result = subprocess.run([*command, 'auth', 'status', '--json'], capture_output=True, text=True, encoding='utf-8',
                                errors='replace', timeout=20, env=env, stdin=subprocess.DEVNULL, cwd=str(cwd or state_dir()),
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        status = json.loads(result.stdout or '{}')
        return status if isinstance(status, dict) else {}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def claude_own(command):
    """The account Claude Code itself is signed in to, which chats use unless they pick a saved one."""
    env = {k: v for k, v in os.environ.items() if k not in {'CLAUDE_CODE_OAUTH_TOKEN', 'ANTHROPIC_API_KEY'}}
    status = claude_identity(command, env)
    if not status:return None
    # Its sign-in lasts about four weeks; within a few days of the end, the Accounts page says when.
    from workspace_usage import timestamp
    from workspace_app_updates import SIGNIN_WARN_DAYS
    ends = timestamp(status.get('loginExpiresAt'))
    return {'signed_in': status.get('loggedIn') is True, 'email': status.get('email') or '',
            'plan': status.get('subscriptionType') or '', 'ends_at': ends,
            'ends_soon': bool(ends and ends - time.time() < SIGNIN_WARN_DAYS * 86400)}


def add_claude(command, token, nickname=''):
    """Save a sign-in made by `claude setup-token` and confirm Claude Code accepts it. Adding an account already saved
    renews that one instead of listing it twice."""
    token = ''.join(str(token or '').split())  # terminals wrap long tokens; real tokens have no spaces
    if not re.fullmatch(r'[A-Za-z0-9_\-.]{20,4096}', token):
        raise ValueError('Paste the complete token that `claude setup-token` printed.')
    env = {**os.environ, 'CLAUDE_CODE_OAUTH_TOKEN': token}
    env.pop('ANTHROPIC_API_KEY', None)
    # `auth status` doesn't prove a sign-in works; one tiny request is the real check.
    # It costs nothing when the token is wrong and a single short reply when it is right.
    try:
        result = subprocess.run([*command, '-p', 'Reply with OK', '--model', 'haiku', '--output-format', 'json'], capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=120, env=env, stdin=subprocess.DEVNULL,
                                cwd=str(state_dir()), creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        checked = json.loads(result.stdout or '{}')
    except (OSError, ValueError, subprocess.SubprocessError):
        raise ValueError('Claude Code could not check this sign-in. Try again in a moment.') from None
    if (result.returncode != 0 or not isinstance(checked, dict) or checked.get('type') != 'result'
            or checked.get('subtype') != 'success' or checked.get('is_error') is not False
            or not isinstance(checked.get('result'), str) or not checked['result'].strip()):
        raise ValueError('Claude Code did not accept this sign-in. Add the account again.')
    status = claude_identity(command, env)
    email = status.get('email') if isinstance(status.get('email'), str) else ''
    data = load()
    account = next((a for a in data['accounts'] if a['app'] == 'claude' and email and (a.get('email') or '').casefold() == email.casefold()), None)
    if not account:
        account = {'id': 'claude-' + secrets.token_hex(6), 'app': 'claude', 'added_at': time.time(),
                   'nickname': _nickname(nickname, email or f'Claude account {sum(a["app"] == "claude" for a in data["accounts"]) + 2}')}
        data['accounts'].append(account)
    elif nickname:
        account['nickname'] = _nickname(nickname, account['nickname'])
    account.update(email=email, plan=status.get('subscriptionType') or '', expires_at=time.time() + CLAUDE_SIGN_IN_DAYS * 86400)
    vault = Vault()
    rows = vault.read()
    rows[account['id']] = {'app': 'claude', 'token': token}
    vault.write(rows)
    _save(data)
    return public('claude')


def claude_env(account_id):
    """Environment that makes one Claude Code request use this account; empty means its own sign-in."""
    if not account_id:
        return {}
    record = Vault().read().get(account_id) or {}
    if record.get('app') != 'claude' or not record.get('token'):
        raise ValueError('That Claude account is no longer saved. Choose another account.')
    return {'CLAUDE_CODE_OAUTH_TOKEN': record['token']}


# --- Codex ------------------------------------------------------------------

def codex_home():
    return Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')


def _codex_identity(raw):
    tokens = raw.get('tokens') or {}
    claims = {}
    try:
        part = str(tokens.get('id_token', '')).split('.')[1]
        claims = json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))
    except (IndexError, ValueError):
        pass
    plan = (claims.get('https://api.openai.com/auth') or {}).get('chatgpt_plan_type', '')
    return {'account': tokens.get('account_id') or '', 'email': claims.get('email', ''), 'plan': plan}


def codex_keyring():
    """Codex set to keep its sign-in in the system keyring, where AURA can't save or switch it."""
    try:
        text = (codex_home() / 'config.toml').read_text(encoding='utf-8')
    except OSError:
        return False
    return bool(re.search(r'(?m)^\s*cli_auth_credentials_store\s*=\s*"(keyring|auto)"', text))


CODEX_SIGNED_OUT = 'Codex is signed out.'


def codex_supported():
    if codex_keyring():
        return False, 'Codex keeps its sign-in in your system keyring, so AURA cannot switch it. Switch accounts in Codex instead.'
    auth = codex_home() / 'auth.json'
    try:
        raw = json.loads(auth.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False, CODEX_SIGNED_OUT
    if not (raw.get('tokens') or {}).get('account_id'):
        return False, 'Codex is signed in with an API key, not a ChatGPT account.'
    return True, ''


def codex_own():
    """The ChatGPT account Codex is signed in to now (email and plan only), whether or not AURA has saved it."""
    if not codex_supported()[0]:
        return None
    raw = json.loads((codex_home() / 'auth.json').read_text(encoding='utf-8'))
    identity = _codex_identity(raw)
    saved = any(a['app'] == 'codex' and a.get('account') == identity['account'] for a in load()['accounts'])
    return {'email': identity['email'], 'plan': identity['plan'], 'saved': saved}


def codex_capture(nickname=''):
    """Remember the account Codex is signed in to now (updating its saved sign-in if already known)."""
    ok, reason = codex_supported()
    if not ok:
        raise ValueError(reason)
    text = (codex_home() / 'auth.json').read_text(encoding='utf-8')
    identity = _codex_identity(json.loads(text))
    data = load()
    account = next((a for a in data['accounts'] if a['app'] == 'codex' and a.get('account') == identity['account']), None)
    if not account:
        account = {'id': 'codex-' + secrets.token_hex(6), 'app': 'codex', 'account': identity['account'], 'added_at': time.time(),
                   'nickname': _nickname(nickname, identity['email'] or f'Codex account {sum(a["app"] == "codex" for a in data["accounts"]) + 1}')}
        data['accounts'].append(account)
    elif nickname:
        account['nickname'] = _nickname(nickname, account['nickname'])
    account.update(email=identity['email'], plan=identity['plan'])
    for other in data['accounts']:
        if other['app'] == 'codex':
            other['active'] = other is account
    vault = Vault()
    rows = vault.read()
    rows[account['id']] = {'app': 'codex', 'auth': text}
    vault.write(rows)
    _save(data)
    return account


def codex_switch(account_id):
    """Swap Codex's saved sign-in, saving the current one first so its refreshed sign-in is kept."""
    data = load()
    target = next((a for a in data['accounts'] if a['id'] == account_id and a['app'] == 'codex'), None)
    if not target:
        raise ValueError('That Codex account is no longer saved.')
    if (codex_home() / 'auth.lock').exists() and time.time() - (codex_home() / 'auth.lock').stat().st_mtime < 30:
        raise ValueError('Codex is updating its sign-in right now. Try again in a moment.')
    if codex_keyring():
        raise ValueError(codex_supported()[1])
    if (codex_home() / 'auth.json').exists():  # signed out, there's nothing current to keep
        codex_capture()
    record = Vault().read().get(account_id) or {}
    if not record.get('auth'):
        raise ValueError('That Codex account needs to be signed in again.')
    _codex_write(account_id, record['auth'])
    return public('codex')


def _codex_write(account_id, text):
    """Make a saved sign-in Codex's own, and mark it the account in use."""
    auth = codex_home() / 'auth.json'
    temporary = auth.with_suffix('.aura-tmp')
    # Readable by this person only, as Codex keeps it: the file holds their sign-in.
    temporary.unlink(missing_ok=True)
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as output:
        output.write(text)
    temporary.replace(auth)
    data = load()
    for account in data['accounts']:
        if account['app'] == 'codex':
            account['active'] = account['id'] == account_id
    _save(data)


def codex_restore(account_id):
    """Put back the account Codex was using before a sign-in that didn't finish. Codex's own sign-in removes the
    current one as it starts, so stopping partway would otherwise leave Codex signed out. Only when Codex still
    has no sign-in: one made in the meantime, here or in Codex, is kept."""
    if not account_id or (codex_home() / 'auth.json').exists():
        return False
    record = Vault().read().get(account_id) or {}
    if not record.get('auth'):
        return False
    _codex_write(account_id, record['auth'])
    return True


def antigravity_sign_in(command, folder, sign_out=False, timeout=900, started=None):
    """Antigravity's own Google sign-in, through its chat connection (ACP `authenticate`). Its screen's /login ends on
    a page with a code to copy back; this one takes the answer straight back from the browser, so the person only picks
    the account. AURA never sees the sign-in. Switching first runs Antigravity's own /logout, which only its screen
    offers, in AURA's own empty folder, so trusting that folder exposes nothing."""
    import workspace_agents
    if sign_out:
        from workspace_terminal import Terminal, plain
        screen = Terminal(list(command), str(folder), cols=120, rows=30, title='Antigravity sign-out')
        def settled():
            # It takes typed commands once its screen has settled.
            last, steady, end = '', 0, time.monotonic() + 30
            while screen.alive and time.monotonic() < end and steady < 3:
                time.sleep(.5); now = screen.screen(); steady = steady + 1 if now and now == last else 0; last = now
            return screen.alive
        try:
            if settled() and '> Yes, I trust this folder' in plain(screen.screen()):
                screen.write('\r'); settled()
            if screen.alive:
                screen.write('/logout\r'); settled()
        finally:
            screen.stop()
        check = subprocess.run([*command, 'usage'], cwd=str(folder), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=60, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if 'sign in' not in (check.stdout + check.stderr).lower():
            raise ValueError("Antigravity didn't sign out, so its account is unchanged. Switch it in Antigravity itself.")
    host = workspace_agents.Metadata(command, 'antigravity', str(folder), os.environ.copy())
    if started:
        started(host)  # so pressing Sign in again can start over
    try:
        host.call('initialize', protocolVersion=1, clientCapabilities={}, clientInfo={'name': 'aura-workspace', 'version': '1'})
        host.call('authenticate', timeout=timeout, methodId='oauth-personal')
    except ValueError:
        raise ValueError("The Antigravity sign-in didn't finish. Press Sign in to try again.") from None
    finally:
        host.close()


def codex_login(command):
    """Start Codex's own browser sign-in. The current account is saved first and returned, so it can be put back
    with codex_restore if the sign-in doesn't finish (Codex removes it as the sign-in starts)."""
    previous = None
    if (codex_home() / 'auth.json').exists():
        previous = codex_capture()['id']
    elif codex_keyring():
        raise ValueError(codex_supported()[1])
    process = subprocess.Popen([*command, 'login'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return process, previous
