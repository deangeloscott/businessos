#!/usr/bin/env python3
"""Team secrets by reference: the workspace names where a key lives, never the key.

A shared workspace can list, for each service the team uses, a reference such as op://Team/Stripe/credential. When AURA
starts an AI app it reads the value through that password manager's own command-line tool, signed in as this person,
so the team's existing vault decides who may read what, and keeps its own audit trail. Nothing secret is written to
the workspace, a prompt or a log. A reference that can't be read is left out with a plain reason; the person's own
saved keys and everything else keep working.

    python scripts/secret_refs.py list     what the workspace references and whether each can be read here (no values)
"""
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

FILE = '.businessos/secret-refs.json'
TIMEOUT = 20  # an unlock prompt nobody answers (a scheduled run) must not hold the app up

# scheme -> (password manager, its command, how to read one reference)
SCHEMES = {
    'op': ('1Password', 'op', lambda r: ['read', r]),
    'bw': ('Bitwarden', 'bw', lambda r: ['get', 'password', r[len('bw://'):]]),
    'bws': ('Bitwarden Secrets Manager', 'bws', lambda r: ['secret', 'get', r[len('bws://'):], '--output', 'json']),
    'doppler': ('Doppler', 'doppler', lambda r: (lambda p: ['secrets', 'get', p[2], '--plain', '--project', p[0], '--config', p[1]])(r[len('doppler://'):].split('/'))),
    'aws-sm': ('AWS Secrets Manager', 'aws', lambda r: ['secretsmanager', 'get-secret-value', '--secret-id', r[len('aws-sm://'):], '--query', 'SecretString', '--output', 'text']),
    'aws-ssm': ('AWS Parameter Store', 'aws', lambda r: ['ssm', 'get-parameter', '--name', r[len('aws-ssm://'):], '--with-decryption', '--query', 'Parameter.Value', '--output', 'text']),
    'gcp-sm': ('Google Secret Manager', 'gcloud', lambda r: (lambda p: ['secrets', 'versions', 'access', p[2] if len(p) > 2 else 'latest', '--secret', p[1], '--project', p[0]])(r[len('gcp-sm://'):].split('/'))),
    'azure-kv': ('Azure Key Vault', 'az', lambda r: (lambda p: ['keyvault', 'secret', 'show', '--vault-name', p[0], '--name', p[1], '--query', 'value', '-o', 'tsv'])(r[len('azure-kv://'):].split('/'))),
}
SHAPES = {'op': r'op://[^/\s]+/[^/\s]+(?:/[^/\s]+){1,2}', 'bw': r'bw://[^\s]+', 'bws': r'bws://[0-9a-fA-F-]{36}',
          'doppler': r'doppler://[^/\s]+/[^/\s]+/[A-Z][A-Z0-9_]*', 'aws-sm': r'aws-sm://[^\s]+', 'aws-ssm': r'aws-ssm://[^\s]+',
          'gcp-sm': r'gcp-sm://[^/\s]+/[^/\s]+(?:/[^/\s]+)?', 'azure-kv': r'azure-kv://[^/\s]+/[^/\s]+'}
_CACHE = {}  # this process only: a reference is read once, then reused until AURA closes


def scheme(ref):
    found = re.match(r'([a-z][a-z0-9-]*)://', str(ref or ''))
    return found.group(1) if found else ''


def manager(ref):
    return SCHEMES.get(scheme(ref), ('',))[0]


def check(ref):
    """A reference AURA can read, in the shape its password manager uses. It never contains the secret itself."""
    kind = scheme(ref)
    if kind not in SHAPES or not re.fullmatch(SHAPES[kind], str(ref)):
        raise ValueError('Use a reference to your team’s password manager, such as op://Team/Service/credential '
                         '(1Password), doppler://project/config/NAME, aws-sm://name or azure-kv://vault/name.')
    return str(ref)


def path(workspace):
    return Path(workspace) / FILE


def load(workspace):
    try:data = json.loads(path(workspace).read_text(encoding='utf-8'))
    except (OSError, ValueError):return {}
    items = data.get('items') if isinstance(data, dict) else None
    return {k: v for k, v in (items or {}).items() if isinstance(v, dict) and isinstance(v.get('ref'), str) and isinstance(v.get('env'), str)}


def save(workspace, items):
    target = path(workspace);target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps({'format_version': '1.0', 'note': 'References only: each person reads the values through '
                                     'their own password manager sign-in. Never put a key in this file.', 'items': items},
                                    indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    temporary.replace(target)


def resolve(ref, timeout=TIMEOUT):
    """The secret's value, read through the password manager as this person, or ValueError with what to do."""
    if ref in _CACHE:return _CACHE[ref]
    kind = scheme(ref)
    if kind not in SCHEMES:raise ValueError('AURA doesn’t know this kind of reference.')
    name, command, argv = SCHEMES[kind]
    found = shutil.which(command)
    if not found:raise ValueError(f'{name}’s command-line tool ({command}) isn’t installed on this computer.')
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    try:
        done = subprocess.run([found, *argv(ref)], capture_output=True, text=True, encoding='utf-8', errors='replace',
                              timeout=timeout, stdin=subprocess.DEVNULL, **flags)
    except subprocess.TimeoutExpired:
        raise ValueError(f'{name} didn’t answer in time. It may be waiting to be unlocked.') from None
    except OSError as error:
        raise ValueError(f'{name} couldn’t be started: {error.strerror or error}.') from None
    if done.returncode:
        # Its own words, which say "not signed in" or "no such item"; never the value, which a failed read doesn't have.
        reason = ' '.join((done.stderr or done.stdout or '').split())
        # The tool's own words often name the signed-in account; the reason is shown in AURA and may reach an AI app.
        reason = re.sub(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', 'your account', reason)[:200]
        raise ValueError(f'{name} couldn’t read it' + (f': {reason}' if reason else '. Check that you’re signed in and can open that item.'))
    value = done.stdout.strip('\r\n')
    if kind == 'bws':
        try:value = json.loads(value)['value']
        except (ValueError, KeyError, TypeError):raise ValueError(f'{name} gave an answer AURA couldn’t read.') from None
    if not value:raise ValueError(f'{name} returned an empty value for this reference.')
    _CACHE[ref] = value
    return value


def environment(workspace, skip=()):
    """Values for every reference in this workspace this person can read, and a reason for each they can't."""
    values, problems = {}, {}
    for ident, item in load(workspace).items():
        if item['env'] in skip:continue
        try:values[item['env']] = resolve(item['ref'])
        except ValueError as error:problems[ident] = str(error)
    return values, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=['list'])
    parser.add_argument('--workspace', default=None, help='Workspace folder; defaults to the current one.')
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _common import workspace_root
    workspace = Path(args.workspace) if args.workspace else Path(workspace_root())
    rows = []
    for ident, item in load(workspace).items():
        try:resolve(item['ref']);state = 'readable here'
        except ValueError as error:state = str(error)
        rows.append({'id': ident, 'name': item.get('name', ''), 'env': item['env'], 'manager': manager(item['ref']), 'state': state})
    print(json.dumps({'workspace': str(workspace), 'references': rows}, indent=2, ensure_ascii=False))


if __name__ == '__main__':main()
