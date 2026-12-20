#!/usr/bin/env python3
"""AURA as a tool in the person's AI apps: a small MCP server over stdio, in plain Python with no extra library.

Each app starts it with its own MCP settings (AURA > AI apps adds and removes the entry through the app's own command).
Its tools call the same helpers as the command line, each in a fresh process, so the app's model gets typed tools
instead of composing long commands, and nothing here keeps state between calls. It reads the workspace the app is
working in and the workspaces that allow reading by the person's other AI work; other workspaces stay private.
"""
from pathlib import Path
import contextlib
import io
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import threading

SCRIPTS = Path(__file__).resolve().parent
PROTOCOLS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')
LIMIT = 60000
# The name each app gives itself when it connects (MCP clientInfo), confirmed in the apps' own builds. Add one only once
# confirmed; an app not listed is credited as before, from the session variables in its environment.
CLIENTS = {'claude-code': 'Claude Code', 'codex-mcp-client': 'Codex'}
WHERE = {'business': {'type': 'string', 'description': 'Organization ID from aura_map; optional with only one.'},
         'workspace': {'type': 'string', 'description': 'Workspace name or full path from aura_map.'}}
TOOLS = [
    {'name': 'aura_map',
     'description': "What the person keeps in AURA: their workspaces and organizations, the collections and fields saved there, "
                    "and their current direction in their own words. Use it first when a request touches their own work or a topic they keep knowledge on.",
     'inputSchema': {'type': 'object', 'properties': {**WHERE,
         'changed_days': {'type': 'integer', 'description': 'Instead of the map: what changed in the last N days (1-90), with decisions, facts and what needs the person.'}}}},
    {'name': 'aura_search',
     'description': "Search saved findings, decisions, facts, collections, results, files, methods, readable workspaces and past chats by shared words. "
                    "Judge relevance and look further as needed. Link a result's ref in a finding's subject_refs or an Asset's basis_refs.",
     'inputSchema': {'type': 'object', 'properties': {'words': {'type': 'string', 'description': 'A few words to look up.'}, **WHERE},
                     'required': ['words']}},
    {'name': 'aura_open',
     'description': "Open a record, finding with related work, collection, result ref, past chat (pass its open value), or file in another workspace. Use native tools for local files.",
     'inputSchema': {'type': 'object', 'properties': {
         'ref': {'type': 'string', 'description': "The item's ID, or its open value from aura_search."},
         'item': {'type': 'string', 'description': 'In a collection, one result or finding to open in full.'},
         'search': {'type': 'string', 'description': 'In a collection, only the results matching these words.'},
         'offset': {'type': 'integer', 'description': 'Continue a long file or collection from here.'},
         'finding_offset': {'type':'integer'}, 'chunk': {'type':'integer','description':'Continue an oversized response with its next_chunk.'}, **WHERE},
         'required': ['ref']}},
    {'name': 'aura_save',
     'description': "Save durable knowledge a future model would materially benefit from. Save only in this app's working workspace. "
                    "objects create (object_type + content) or update (object_ref + content) records as in AURA's shared guidance, e.g. "
                    "{\"object_type\":\"Insight\",\"content\":{\"title\":\"One line\",\"statement\":\"...\",\"domain\":\"industry-intelligence\",\"status\":\"supported\",\"evidence_links\":[\"<source or observation ID>\"]}} "
                    "(status candidate when the evidence is thin). Facts the person told you: their message as said, plus a BusinessClaim in their words. "
                    "New sources go in research_bundle (its shape: scripts/persist_research_bundle.py --help). AURA validates and says where it saved.",
     'inputSchema': {'type': 'object', 'properties': {
         'objects': {'type': 'array', 'items': {'type': 'object'}, 'description': 'Records to create or update.'},
         'said': {'type': 'string', 'description': "The person's own message, when saving facts they stated."},
         'research_bundle': {'type': 'object', 'description': 'New sources, observations and findings with their evidence.'},
         'change': {'type': 'object', 'description': 'An update kept through its own helper: {"helper": "upsert_attention" (needs the person), "set_attention_status", '
                                                     '"upsert_preference_profile", "record_platform_change", "forget" (an unreferenced record) or "asset_view" (a saved file shown natively in an app: '
                                                     'its artifact, canvas or published page, kept in step with the file), "options": {...}}; "help": true returns its instructions.'}, **WHERE}}},
    {'name': 'aura_collection',
     'description': "Work with a maintained collection: list them, show one (its outline, results and checks), read its instructions, "
                    "or apply results, create, configure or give feedback with input in the collection's own shape (instructions shows it). "
                    "Its outline is its readable page: keep it current; suggest new or removed sections.",
     'inputSchema': {'type': 'object', 'properties': {
         'action': {'type': 'string', 'enum': ['list', 'show', 'instructions', 'apply', 'create', 'configure', 'feedback']},
         'id': {'type': 'string', 'description': 'Collection ID (col_...).'},
         'search': {'type': 'string'}, 'item': {'type': 'string'}, 'offset': {'type': 'integer'}, 'finding_offset': {'type':'integer'}, 'chunk': {'type':'integer'},
         'input': {'type': 'object', 'description': 'For apply, create, configure and feedback.'}, **WHERE},
         'required': ['action']}},
]


# ---- the server: stdio JSON-RPC, one line per message ----

def serve():
    out = sys.stdout
    lock = threading.Lock()
    cwd = os.getcwd()
    # The folders the app says it is working in (MCP roots). An app may start this server from elsewhere (a background
    # service), so its roots, when it offers them, name the workspace better than this process's own folder.
    roots = {'folders': [], 'asked': None, 'offered': False}

    def send(message):
        with lock:
            out.write(json.dumps(message, ensure_ascii=False) + '\n');out.flush()

    def answer(ident, method, params):
        try:
            if method == 'initialize':
                roots['offered'] = isinstance((params.get('capabilities') or {}).get('roots'), dict)
                roots['app'] = CLIENTS.get(str((params.get('clientInfo') or {}).get('name') or ''), '')
                asked = params.get('protocolVersion')
                result = {'protocolVersion': asked if asked in PROTOCOLS else PROTOCOLS[0], 'capabilities': {'tools': {}},
                          'serverInfo': {'name': 'aura', 'version': version()},
                          'instructions': "AURA holds the person's saved knowledge and working memory; your own tools still do files, the web and everything else. Start with aura_map or aura_search "
                                          "when a request touches their work or a topic they keep knowledge on; ignore AURA for unrelated work."}
            elif method == 'tools/list':result = {'tools': TOOLS}
            elif method == 'tools/call':
                if roots['asked']:roots['asked'].wait(3)
                result = call(params.get('name'), params.get('arguments') or {}, cwd, roots['folders'], roots.get('app', ''))
            elif method == 'ping':result = {}
            else:
                send({'jsonrpc': '2.0', 'id': ident, 'error': {'code': -32601, 'message': 'Method not found'}});return
            send({'jsonrpc': '2.0', 'id': ident, 'result': result})
        except Exception as error:  # a broken request must never stop the server
            send({'jsonrpc': '2.0', 'id': ident, 'error': {'code': -32603, 'message': str(error)[:500]}})

    def ask_roots():
        roots['asked'] = threading.Event()
        send({'jsonrpc': '2.0', 'id': 'aura-roots', 'method': 'roots/list'})

    for line in sys.stdin:
        try:message = json.loads(line)
        except ValueError:continue
        if not isinstance(message, dict):continue
        if message.get('id') == 'aura-roots' and 'method' not in message:  # the app's answer to roots/list
            rows = (message.get('result') or {}).get('roots') or []
            roots['folders'] = [folder(r.get('uri')) for r in rows if isinstance(r, dict) and folder(r.get('uri'))]
            if roots['asked']:roots['asked'].set()
            continue
        if message.get('method') in {'notifications/initialized', 'notifications/roots/list_changed'} and roots['offered']:
            ask_roots();continue
        if 'id' not in message or 'method' not in message:continue  # other notifications and replies
        threading.Thread(target=answer, args=(message['id'], message['method'], message.get('params') or {}), daemon=True).start()


def version():
    try:return (SCRIPTS.parent / 'VERSION').read_text(encoding='utf-8').strip()
    except OSError:return ''


def folder(uri):
    from urllib.parse import urlparse
    from urllib.request import url2pathname
    if not isinstance(uri, str) or not uri.startswith('file:'):return ''
    parsed = urlparse(uri)
    path = url2pathname(parsed.path)
    if os.name == 'nt' and parsed.netloc and parsed.netloc != 'localhost':path = '\\\\' + parsed.netloc + path
    return path


def call(name, arguments, cwd, roots=(), app=''):
    if name not in {t['name'] for t in TOOLS}:return text_result('Unknown AURA tool.', True)
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    env = {**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}
    # Saves name the app that called, from its own session variable only: an app started from another app's terminal
    # inherits that app's variable, which would otherwise credit its work to the wrong app.
    if app:env['AURA_HOST_APP'] = app
    try:
        done = subprocess.run([sys.executable, str(Path(__file__).resolve()), 'call'], input=json.dumps({'tool': name, 'args': arguments, 'cwd': cwd, 'roots': list(roots)}),
                              capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, env=env, cwd=cwd, **flags)
    except subprocess.TimeoutExpired:return text_result('AURA took too long to answer. Try a narrower request.', True)
    if done.returncode:
        reason = '\n'.join(l for l in done.stderr.strip().splitlines() if not l.startswith('WARNING '))
        return text_result(reason or 'AURA could not complete this.', True)
    # Long single records and very large maps can still exceed one tool response.
    # Preserve the serialized text, with an independent cursor. Never repeat a write.
    if name=='aura_open' or name=='aura_collection' and arguments.get('action') in {'show','list','instructions'}:
        text=done.stdout.strip()
        chunk=max(0,int(arguments.get('chunk') or 0))
        if chunk or len(text)>LIMIT:
            width=(LIMIT-500)//2
            start=chunk*width
            data={'chunk':chunk,'fragment':text[start:start+width]}
            if start+width<len(text):
                data.update(next_chunk=chunk+1,note='Repeat the same read with chunk set to next_chunk. Join fragments in order.')
            return text_result(json.dumps(data,ensure_ascii=False))
    return text_result(done.stdout)


def text_result(text, error=False):
    text = text.strip()
    if len(text) > LIMIT:text = text[:LIMIT] + '\n… (cut here; narrow the request, or pass offset to continue)'
    return {'content': [{'type': 'text', 'text': text}], 'isError': error}


# ---- one tool call, in its own process ----

ROOTS = []


def places(cwd):
    from workspace_everywhere import workspace_of, readable
    found = []
    # Client roots supersede the server's launch directory and environment.
    for raw in ROOTS or [workspace_of(cwd) or os.environ.get('BUSINESSOS_WORKSPACE')]:
        own = workspace_of(raw) if raw else None
        if own and all(Path(p['path']) != own for p in found):found.append({'path': str(own), 'name': own.name, 'here': True})
    found += [w for w in readable() if all(Path(p['path']) != Path(w['path']) for p in found)]
    return found


def organizations(cwd, workspace=''):
    from _common import workspace_scope, business_directory
    wanted = str(workspace or '').strip()
    rows = []
    for place in places(cwd):
        if wanted and wanted.lower() != place['name'].lower() and Path(wanted).expanduser() != Path(place['path']):continue
        try:
            with workspace_scope(place['path']):
                rows += [{'id': b['id'], 'name': b.get('name') or b['id'], 'workspace': place['name'], 'path': place['path'], 'here': bool(place.get('here'))}
                         for b in business_directory()]
        except (OSError, ValueError, KeyError):continue
    return rows


def choose(cwd, args, change=False):
    rows = organizations(cwd, args.get('workspace'))
    bid = str(args.get('business') or '').strip()
    if bid:rows = [r for r in rows if r['id'] == bid]
    if not str(args.get('workspace') or '').strip():
        here = [r for r in rows if r['here']]
        if here:rows = here
    if not rows:raise ValueError('No matching organization here. Use aura_map to see available workspaces.')
    if len(rows) > 1:
        raise ValueError('Choose a business and workspace path: ' + '; '.join(f"{r['id']} ({r['path']})" for r in rows))
    if change and not rows[0]['here']:
        raise ValueError('Read only from here. Open that workspace in your app before saving there.')
    return rows[0]


def cli(script, argv, stdin=''):
    """Run an AURA helper's own command line in this process and return what it printed."""
    out, old = io.StringIO(), (sys.argv, sys.stdin)
    sys.argv, sys.stdin = [str(SCRIPTS / script), *argv], io.TextIOWrapper(io.BytesIO(stdin.encode('utf-8')), encoding='utf-8')
    try:
        with contextlib.redirect_stdout(out):runpy.run_path(str(SCRIPTS / script), run_name='__main__')
    except SystemExit as stop:
        if stop.code not in (None, 0):raise ValueError(str(stop.code)) from None
    finally:sys.argv, sys.stdin = old
    return out.getvalue()


def tool_map(cwd, args):
    import workspace_summary
    from _common import workspace_scope, object_index
    if args.get('changed_days'):
        where = choose(cwd, args)
        with workspace_scope(where['path']):
            return workspace_summary.text(workspace_summary.summary(where['id'], days=max(1, min(90, int(args['changed_days'])))))
    rows = organizations(cwd, args.get('workspace'))
    if args.get('business') or len([r for r in rows if r['here']]) == 1:rows = [choose(cwd, args)]
    if not rows:raise ValueError('No AURA workspace is available from this folder. Open AURA, or allow reading in its workspace settings.')
    if len(rows) > 3:
        return 'Saved organizations (pass one as business to see its map):\n' + '\n'.join(f"- {r['id']}: {r['name']} ({r['path']})" for r in rows)
    parts = []
    for r in rows:
        with workspace_scope(r['path']):
            index = object_index(r['id'])
            held = workspace_summary.holdings(r['id'], index=index)  # carries the person's direction too
        parts.append(f"Business {r['id']} in workspace {r['workspace']} ({r['path']})" + (' (the folder this app is working in)' if r['here'] else ' (read only from here)') + ':\n' + held)
    return '\n\n'.join(parts) + '\n\nLook anything up with aura_search; open items with aura_open.'


def tool_search(cwd, args):
    words = str(args.get('words') or '').strip()
    if not words:raise ValueError('Give a few words to look up.')
    where = choose(cwd, args)
    result = json.loads(cli('workspace_context.py', ['search', '--business-id', where['id'], '--workspace', where['path'], '--search', words]))
    # Keep open values tied to the search even if the app changes its working folder.
    for row in result.get('saved', []) + result.get('files', []):
        if row.get('open'):row['open'] = str(Path(where['path']) / row['open'])
    for key in ('collections', 'results', 'past_chats'):
        for row in result.get(key, []):
            row['open'] += ' --workspace ' + json.dumps(where['path'], ensure_ascii=False)
    result['note'] = (result.get('note', '') + ' Pass the open value to aura_open to keep the workspace.').strip()
    return json.dumps(result, ensure_ascii=False)


def flags(ref):
    found={}
    for k,v in re.findall(r'''--([a-z][a-z-]*)\s+("(?:\\.|[^"\\])*"|'[^']*'|\S+)''',ref):
        try:found[k]=json.loads(v) if v.startswith('"') else v.strip("'")
        except ValueError:found[k]=v.strip('"')
    return found


def tool_open(cwd, args):
    from _common import workspace_scope, object_index
    ref = str(args.get('ref') or '').strip()
    # A search result's path identifies its source even when a copy has the same record ID.
    given = flags(ref) if ref.startswith(('workspace_collections.py ', 'workspace_context.py ')) else {}
    for key, flag in (('business', 'business-id'), ('workspace', 'workspace')):
        if given.get(flag):
            if args.get(key) and args[key] != given[flag]:
                if key == 'business' or choose(cwd, args)['path'] != given[flag]:
                    raise ValueError('That result belongs to another ' + key + '.')
            args = {**args, key: given[flag]}
    absolute = Path(ref).is_absolute()
    if absolute:
        from workspace_everywhere import workspace_of
        path = Path(ref).resolve()
        source = workspace_of(path)
        if not source or not path.is_file():raise ValueError('That result moved or is no longer available.')
        parts = path.relative_to(source).parts
        if len(parts) > 2 and parts[0] in {'instances', 'attachments', 'knowledge'}:
            if args.get('business') and args['business'] != parts[1]:raise ValueError('That result belongs to another organization.')
            args = {**args, 'business': parts[1]}
        where = choose(cwd, {**args, 'workspace': args.get('workspace') or str(source)})
        if Path(where['path']) != source:raise ValueError('That result belongs to another workspace.')
    else:
        where = choose(cwd, args)
    if not ref:raise ValueError('Give the ID or open value to open.')
    base = ['--business-id', where['id'], '--workspace', where['path']]
    # Item IDs can contain slashes, spaces and even text resembling CLI flags.
    if re.match(r'^col_[0-9a-f]{20}/',ref):
        cid,item=ref.split('/',1)
        if not item:raise ValueError('Give the complete result ref.')
        return cli('workspace_collections.py',['show',*base,'--id',cid,'--item='+item])
    if given.get('chat'):
        return cli('workspace_context.py', ['result', *base, '--chat', given['chat'], *(['--variant', given['variant']] if given.get('variant') else []),
                                            *(['--request-id', given['request-id']] if given.get('request-id') else [])])
    ident = given.get('id', ref)
    if re.fullmatch(r'col_[A-Za-z0-9]+', ident):
        extra = collection_options({**given,**args})
        return cli('workspace_collections.py', ['show', *base, '--id', ident, *extra])
    root = Path(where['path']).resolve()
    with workspace_scope(where['path']):
        index = object_index(where['id'])
        record_id = ident
        if ident.endswith('.json'):
            file = (root / ident).resolve()
            if file.stem in index and Path(index[file.stem][1]).resolve() == file:record_id = file.stem
        if record_id in index:
            obj = index[record_id][0]
            out = {'record': obj}
            if obj.get('object_type') == 'Insight':
                try:out['where'] = json.loads(cli('workspace_collections.py', ['context', *base, '--item', record_id]))
                except (ValueError, OSError):pass
            return json.dumps(out, ensure_ascii=False)
    path = Path(ident)
    path = (path if path.is_absolute() else root / path).resolve()
    if path.is_file() and (path == root or root in path.parents):
        offset = max(0, int(args.get('offset') or 0))
        try:data = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:return f'{path} is not a text file. Open it in its own app.'
        views = ''
        try:
            import asset_views
            with workspace_scope(where['path']):shown = asset_views.status(where['id'], str(path))
            if shown['views']:views = '\n\nFile revision: ' + shown['revision'] + '. Shown natively in: ' + json.dumps(shown['views'], ensure_ascii=False) + '\n' + shown['note']
        except (ValueError, OSError):pass
        piece = data[offset:offset + LIMIT - 200 - len(views)]
        more = f'\n… continues; pass offset {offset + len(piece)}' if offset + len(piece) < len(data) else ''
        return piece + more + views
    raise ValueError('Nothing saved matches that reference. Use aura_search, then pass an item\'s open value.')


HELPERS = {'upsert_attention': 'upsert_attention.py', 'set_attention_status': 'set_attention_status.py',
           'upsert_preference_profile': 'upsert_preference_profile.py', 'record_platform_change': 'record_platform_change.py', 'forget': 'forget.py',
           'asset_view': 'asset_views.py'}
POSITIONAL = {'set_attention_status': ['attention_id', 'status'], 'forget': ['object_ref'], 'asset_view': ['action']}


def governed(where, change):
    """One of AURA's governed updates, through its own helper: options become its command-line options."""
    helper = change.get('helper') if isinstance(change, dict) else None
    if helper not in HELPERS:raise ValueError('Choose a helper: ' + ', '.join(HELPERS) + '.')
    if change.get('help'):return cli(HELPERS[helper], ['--help'])
    options = dict(change.get('options') or {});argv = [where['id']]
    for name in POSITIONAL.get(helper, []):
        if name not in options:raise ValueError(f'{helper} needs {name}.')
        argv.append(str(options.pop(name)))
    with tempfile.TemporaryDirectory() as folder:
        if helper == 'upsert_preference_profile' and isinstance(options.get('preferences'), (dict, list)):
            path = Path(folder) / 'preferences.json';path.write_text(json.dumps(options.pop('preferences'), ensure_ascii=False), encoding='utf-8')
            options['preferences_file'] = str(path)
        for name, value in options.items():
            flag = '--' + str(name).replace('_', '-')
            for one in (value if isinstance(value, list) else [value]):
                if one is True:argv.append(flag)
                elif one not in (None, False):argv += [flag, str(one)]
        from _common import workspace_scope
        with workspace_scope(where['path']):return cli(HELPERS[helper], argv)


def tool_save(cwd, args):
    change = args.get('change') if isinstance(args.get('change'), dict) else {}
    if change.get('help'):return governed(choose(cwd, args), change)
    # A view's status only reads; everything else here saves.
    reading = change.get('helper') == 'asset_view' and (change.get('options') or {}).get('action') == 'status'
    where = choose(cwd, args, change=not reading)
    return (f"In {where['workspace']} (business {where['id']}):\n" if reading else f"Saved in {where['workspace']} (business {where['id']}):\n") + _save(where, args)


def _save(where, args):
    if args.get('change'):return governed(where, args['change'])
    if args.get('research_bundle'):
        if args.get('objects'):raise ValueError('Save a research bundle and other records in separate calls.')
        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder) / 'bundle.json';bundle.write_text(json.dumps(args['research_bundle'], ensure_ascii=False), encoding='utf-8')
            from _common import workspace_scope
            with workspace_scope(where['path']):return cli('persist_research_bundle.py', [where['id'], '--bundle-file', str(bundle)])
    if not args.get('objects'):raise ValueError('Give objects to save, a research_bundle, or a change.')
    payload = {'provenance': {'method': 'ad_hoc'}, 'objects': args['objects'], **({'said': args['said']} if args.get('said') else {})}
    from _common import workspace_scope
    with workspace_scope(where['path']):return cli('remember.py', [where['id'], '--input', '-'], json.dumps(payload, ensure_ascii=False))


def collection_options(args):
    argv = []
    for key in ('search','item','offset','finding_offset'):
        if args.get(key) is not None:
            argv.append('--'+key.replace('_','-')+'='+str(args[key]))
    return argv


def tool_collection(cwd, args):
    action = args.get('action')
    if action not in {'list', 'show', 'instructions', 'apply', 'create', 'configure', 'feedback'}:raise ValueError('Choose an action.')
    where = choose(cwd, args, change=action in {'apply', 'create', 'configure', 'feedback'})
    argv = [action, '--business-id', where['id'], '--workspace', where['path']]
    if args.get('id'):argv += ['--id', str(args['id'])]
    argv += collection_options(args)
    if action in {'apply', 'create', 'configure', 'feedback'}:
        if not isinstance(args.get('input'), dict):raise ValueError('Give input for this action; instructions shows its shape.')
        argv += ['--input', '-']
    return cli('workspace_collections.py', argv, json.dumps(args.get('input') or {}, ensure_ascii=False))


def run_call():
    request = json.loads(sys.stdin.read())
    sys.path.insert(0, str(SCRIPTS))
    tool = {'aura_map': tool_map, 'aura_search': tool_search, 'aura_open': tool_open, 'aura_save': tool_save, 'aura_collection': tool_collection}[request['tool']]
    args = request.get('args') if isinstance(request.get('args'), dict) else {}
    ROOTS[:] = [r for r in request.get('roots') or [] if isinstance(r, str)]
    print(tool(request.get('cwd') or os.getcwd(), args))


if __name__ == '__main__':
    if sys.argv[1:2] == ['call']:
        try:run_call()
        except Exception as error:
            print(str(error) or 'AURA could not complete this.', file=sys.stderr);sys.exit(1)
    else:
        for stream in (sys.stdin, sys.stdout):
            stream.reconfigure(encoding='utf-8', newline='\n') if hasattr(stream, 'reconfigure') else None
        serve()
