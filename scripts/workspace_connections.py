"""Optional machine-local API keys, and team references to keys in a password manager. Business files never contain
credentials: a shared workspace may name where a key lives (secret_refs), and each person reads it with their own sign-in."""
from pathlib import Path
import ctypes
import json
import os
import re
from _native_secrets import NativeSecrets
from _process_errors import redact
import secret_refs


PRESETS = [
    ('openai', 'OpenAI', 'OPENAI_API_KEY', 'https://platform.openai.com/api-keys'),
    ('anthropic', 'Anthropic', 'ANTHROPIC_API_KEY', 'https://console.anthropic.com/settings/keys'),
    ('google', 'Google Gemini', 'GEMINI_API_KEY', 'https://aistudio.google.com/apikey'),
    ('xai', 'xAI / Grok', 'XAI_API_KEY', 'https://console.x.ai/'),
    ('openrouter', 'OpenRouter', 'OPENROUTER_API_KEY', 'https://openrouter.ai/settings/keys'),
    ('kie', 'Kie AI', 'KIE_API_KEY', 'https://kie.ai/api-key'),
    ('fal', 'fal.ai', 'FAL_KEY', 'https://fal.ai/dashboard/keys'),
    ('higgsfield', 'Higgsfield', 'HF_API_KEY', 'https://open.higgsfield.ai/api-keys'),
    ('elevenlabs', 'ElevenLabs', 'ELEVENLABS_API_KEY', 'https://elevenlabs.io/app/settings/api-keys'),
]
WINDOWS = os.name == 'nt'
MODEL_PROVIDERS = {'openai', 'anthropic', 'google', 'xai', 'openrouter'}
MODEL_ENV = {ident: env for ident, _, env, _ in PRESETS if ident in MODEL_PROVIDERS}
MODEL_NAMES = {ident: name for ident, name, _, _ in PRESETS if ident in MODEL_PROVIDERS}
# Saved keys go to every AI app AURA starts, for the AI and its tools. Claude Code is the one app that bills its own
# requests to a key in its environment instead of the person's subscription, so it gets that key only on its API route.
# (Codex and Antigravity keep their own sign-in when given a key; Pi, OMP and Hermes name the provider in each model.)
# Antigravity runs one request on the Gemini API when told to for that run (workspace_agents.gemini_settings).
API_ROUTE = {'claude': 'anthropic', 'antigravity': 'google'}
# A scheduled task runs Codex as a one-off command, which can use an OpenAI key for that run only, while Codex's own
# sign-in (shared by every chat) stays as it is.
TASK_API_ROUTE = {**API_ROUTE, 'codex': 'openai'}
OWN_KEY_ENV = {'claude': {'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN'}}


def claude_environment(env, credential='', subscription=False):
    """Apply the explicit choice within this process. Leave native credentials to Claude Code."""
    if credential or subscription:
        if any(env.get('CLAUDE_CODE_USE_'+provider,'').lower() in {'1','true','yes'} for provider in ('BEDROCK','VERTEX','FOUNDRY')):
            raise ValueError('Claude Code is using a native cloud provider. Choose its managed route.')
        env.pop('ANTHROPIC_AUTH_TOKEN',None)
        if credential:
            if env.get('ANTHROPIC_BASE_URL','').rstrip('/') not in {'','https://api.anthropic.com'}:
                raise ValueError('Claude Code is using a custom endpoint. Use its managed route for that endpoint.')
            env.pop('CLAUDE_CODE_OAUTH_TOKEN',None)
        else:env.pop('ANTHROPIC_API_KEY',None)
    return env


def billing_help(provider, link=True):
    """What to do when a pay-per-use account has run out of credits or reached a spending limit set with the provider.
    AURA can't change those limits; the provider's own account page can."""
    name = MODEL_NAMES[provider]
    url = next(row[3] for row in PRESETS if row[0] == provider)
    account = f'[your {name} account]({url})' if link else f'your {name} account ({url})'
    return (f'{name} needs credits, or this key has reached a spending limit set with {name}. Add credits or raise the '
            f'limit in {account}, then try again, or choose another model.')


def billing_label(access, provider='', app='your AI app'):
    """How a model is paid for, in the person's words."""
    if access == 'signin':
        return 'Subscription'
    if access == 'local':
        return 'Local'
    if access == 'openrouter':
        return 'OpenRouter API'
    if access == 'api':
        return MODEL_NAMES[provider] + ' API' if provider in MODEL_NAMES else 'API'
    if access == 'google-app':
        return 'Google account'
    return 'Set in ' + app


def catalog_source(app, model):
    raw=model.get('provider') or app
    bare=model['id']
    for separator in ('/', ':'):
        if bare.startswith(raw+separator):
            bare=bare[len(raw)+1:]
            break
    family={'openai-codex':'openai','openai-api':'openai','gemini':'google','anthropic-oauth':'anthropic',
            'google-gemini-cli':'google','google-vertex':'google','google-antigravity':'google','xai-oauth':'xai'}.get(raw,raw)
    if raw=='openrouter':
        maker=bare.split('/',1)[0]
        family={'openai':'openai','anthropic':'anthropic','google':'google','x-ai':'xai','xai':'xai'}.get(maker,'other')
        return raw,bare,family,'openrouter'
    if re.fullmatch(r'\d*local',raw,re.I) or raw.lower() in {'ollama','lmstudio','llama.cpp','llamacpp'}:
        return raw,bare,'local','local'
    access=model.get('access') or {'openai-codex':'signin','anthropic-oauth':'signin','openai-api':'api'}.get(raw)
    if not access and (app in {'pi','omp'} and raw in {'openai','google','xai'} or app=='hermes' and raw in {'gemini','xai'}):
        access='api'
    access=access or ('google-app' if app=='antigravity' else 'provider' if raw in MODEL_PROVIDERS else 'app-'+app)
    return raw,bare,family,access


def protect(data, decrypt=False):
    """Windows CurrentUser DPAPI, with no plaintext fallback."""
    from ctypes import wintypes
    class Blob(ctypes.Structure):
        _fields_ = [('length', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]
    raw = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(raw, ctypes.POINTER(ctypes.c_ubyte)))
    target = Blob()
    api = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    fn = api.CryptUnprotectData if decrypt else api.CryptProtectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise ValueError('Windows could not open the protected API keys for this user. No keys were overwritten.')
    try:
        return ctypes.string_at(target.data, target.length)
    finally:
        kernel.LocalFree(target.data)


class Connections:
    def __init__(self, folder):
        self.path = Path(folder) / 'api-keys.bin'
        self.session = {}
        self.native = NativeSecrets()
        self.session_only = False
        self.reference_problems = {}  # the latest reason each team reference couldn't be read here

    @staticmethod
    def workspace():
        from _common import workspace_root
        return workspace_root()

    def references(self):
        try:return secret_refs.load(self.workspace())
        except (OSError, ValueError):return {}

    @property
    def persistent(self):
        return WINDOWS or bool(self.native.backend)

    @property
    def storage_name(self):
        return 'Windows encrypted storage' if WINDOWS else self.native.backend

    def stored(self):
        if self.session_only:
            return {}
        if not WINDOWS:
            return self.native.load()
        if not self.path.exists():
            return {}
        if not self.persistent:
            raise ValueError('Saved API keys belong to another operating system. Enter them for this session.')
        try:
            rows = json.loads(protect(self.path.read_bytes(), decrypt=True))
            if not isinstance(rows, dict) or not all(isinstance(v, dict) and isinstance(v.get('key'), str) for v in rows.values()):
                raise ValueError()
            return rows
        except (OSError, ValueError):
            raise ValueError('Saved API keys could not be opened. No keys were overwritten.') from None

    def write(self, rows):
        if not self.persistent:
            raise ValueError('Secure persistent storage is unavailable here. Choose this session only.')
        if not WINDOWS:
            self.native.save(rows)
            return
        encrypted = protect(json.dumps(rows).encode())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_bytes(encrypted)
        temporary.replace(self.path)

    def all(self):
        return {**self.stored(), **self.session}

    def rows(self):
        storage_note = ''
        try:
            saved = self.all()
        except ValueError as exc:
            saved, storage_note = dict(self.session), str(exc)
        rows = [{'id': p, 'name': name, 'env': env, 'url': url} for p, name, env, url in PRESETS]
        for ident, record in saved.items():
            if ident not in {p[0] for p in PRESETS}:
                rows.append({k: record[k] for k in ('name', 'env')} | {'id': ident, 'url': ''})
        team = self.references()
        for ident, record in team.items():
            if ident not in {r['id'] for r in rows}:
                rows.append({'id': ident, 'name': record.get('name') or ident, 'env': record['env'], 'url': ''})
        for row in rows:
            row['category'] = ('models' if row['id'] in MODEL_PROVIDERS else 'tools') if row['id'] in {p[0] for p in PRESETS} else (saved.get(row['id']) or team.get(row['id']) or {}).get('category', 'tools')
            row['status'] = ('This session' if row['id'] in self.session else 'Saved on this computer') if row['id'] in saved else ('Available in environment' if os.environ.get(row['env']) else 'Not added')
            row['saved'] = row['id'] in saved
            if row['id'] in team and row['id'] not in saved:
                # The person's own key wins; a team reference is read with their password manager sign-in when an app starts.
                manager = secret_refs.manager(team[row['id']]['ref']) or 'password manager'
                problem = self.reference_problems.get(row['id'])
                row.update(status=f'Team reference · {manager}' + (f' · {problem}' if problem else ''), reference=team[row['id']]['ref'], team=True)
        return {'items': rows, 'persistent': self.persistent, 'storage_name': self.storage_name, 'storage_note': storage_note}

    def save(self, ident, key, storage='session', name='', env='', category='tools'):
        preset = next((p for p in PRESETS if p[0] == ident), None)
        if preset:
            _, name, env, _ = preset
        elif ident == 'other':
            if not re.fullmatch(r'[A-Z][A-Z0-9_]{1,70}_(?:API_KEY|TOKEN|SECRET)', env) or not 1 <= len(name.strip()) <= 80:
                raise ValueError('Enter a service name and its documented API key variable, such as SERVICE_API_KEY.')
            ident, name = 'custom-' + env, name.strip()
        else:
            raise ValueError('Choose an API service.')
        if storage == 'reference':
            # Only where the key lives, for everyone who shares this workspace; each person reads it with their own sign-in.
            team = self.references()
            team[ident] = {'name': name, 'env': env, 'ref': secret_refs.check(key.strip()),
                           'category': 'models' if ident in MODEL_PROVIDERS else category if category in {'models', 'tools'} else 'tools'}
            secret_refs.save(self.workspace(), team)
            self.reference_problems.pop(ident, None)
            return
        if not isinstance(key, str) or not key.strip() or len(key) > 8192 or any(c.isspace() for c in key):
            raise ValueError('Paste the complete API key without spaces or line breaks.')
        if storage not in {'session', 'computer'}:
            raise ValueError('Choose where to keep this key.')
        if storage == 'computer':
            self.session_only = False
        try:
            rows = self.stored()
        except ValueError:
            if storage != 'session':
                raise
            # Explicit session choice remains usable if the OS keyring is locked.
            # Leave unknown saved keys untouched.
            self.session_only = True
            rows = {}
        if category not in {'models', 'tools'}:
            raise ValueError('Choose a model provider or a tool service.')
        record = {'name': name, 'env': env, 'key': key, 'category': 'models' if ident in MODEL_PROVIDERS else category}
        if storage == 'computer':
            rows[ident] = record
            self.write(rows)
            self.session.pop(ident, None)
        else:
            if ident in rows:
                del rows[ident]
                self.write(rows)
            self.session[ident] = record

    def remove(self, ident, team=False):
        """This person's own key; with team, the workspace's shared reference instead (it stays for others otherwise)."""
        if team:
            references = self.references()
            if references.pop(ident, None) is not None:secret_refs.save(self.workspace(), references)
            self.reference_problems.pop(ident, None)
            return
        rows = self.stored()
        if ident in rows:
            del rows[ident]
            self.write(rows)
        self.session.pop(ident, None)

    def environment(self, app='', credential=''):
        """Every saved key, except the one this app would bill its own requests to, unless its API route was chosen."""
        held = set() if credential else OWN_KEY_ENV.get(app, set())
        own = {r['env']: r['key'] for r in self.all().values() if r['env'] not in held}
        team, problems = secret_refs.environment(self.workspace(), skip={*own, *held})
        self.reference_problems = problems
        return {**team, **own}

    def request_environment(self, app, credential='', routes=API_ROUTE):
        if credential and credential != routes.get(app):
            raise ValueError('This AI app can’t use an API key for one chat. Choose another model.')
        env = self.environment(app, credential)
        if credential and not env.get(MODEL_ENV[credential]):
            raise ValueError(f'Add your {MODEL_NAMES[credential]} key in Settings → API keys, or switch back to your subscription.')
        return env

    def require_scheduled_key(self, app, credential):
        if credential:
            self.request_environment(app, credential, TASK_API_ROUTE)
            if credential not in self.stored() or credential in self.session:
                raise ValueError('Save this key on this computer in Settings → API keys so the task can use it when AURA is closed.')

    def guidance(self, app='', credential=''):
        held = set() if credential else OWN_KEY_ENV.get(app, set())
        rows = [r for r in self.rows()['items'] if r['status'] != 'Not added' and r['env'] not in held
                and not (r.get('team') and r['id'] in self.reference_problems)]
        if not rows:
            return ''
        # Each service's account page goes with it: when one runs out of credits or reaches a spending limit, the AI can say
        # which service and where the person fixes it (AURA only sees failures of the chat itself, not of tools).
        return ('\nAPI credentials available to tools in this process (not verified accounts): ' +
                ', '.join(r['name'] + ' via ' + r['env'] + (f" (account: {r['url']})" if r.get('url') else '') for r in rows) + '. '
                'Use these when helpful through documented provider APIs and your actual tools. '
                'Read secrets from environment variables; never print, echo, quote, persist, or include them in tool arguments or replies. '
                'A saved key does not prove balance, permissions, available models or successful generation. '
                'If a service says it is out of credits or at a spending limit, tell the person which service and link its account page, '
                'where they can add credits or raise the limit.\n')

    def redact(self, text):
        text = redact(text)
        try:
            values = self.environment().values()
        except ValueError:
            values = [r['key'] for r in self.session.values()]
        for value in values:
            text = text.replace(value, '[API key hidden]')
        return text
