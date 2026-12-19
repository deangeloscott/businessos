"""Read installed harness catalogues; execution and provider routing stay host-owned."""
import json
import queue
import functools
import subprocess
import threading
import time
import os
from functools import lru_cache
from pathlib import Path
import re
from _process_errors import ErrorTail
import workspace_usage
import workspace_chats


def gemini_settings(kind, execution):
    """Antigravity on the Gemini API for this run only: its own session setting, never saved, with the saved key.
    (Its chat connection's API sign-in would be saved for every later chat, so these runs use its print mode.)"""
    if kind=='antigravity' and ((getattr(execution,'connection',None) or {}).get('credential'))=='google':
        return ['--settings',json.dumps({'modelProvider':'gemini'})]
    return []


def run_permission(kind, execution):
    """The Gemini API can't stop to ask for approval, so those runs use Antigravity's Auto review unless Full access is chosen."""
    mode=getattr(execution,'permission','native')
    return 'auto' if gemini_settings(kind,execution) and mode!='full' else mode


def antigravity_print(kind, execution):
    """Antigravity runs in print mode, not over its chat connection, in its auto mode and on the Gemini API."""
    return kind=='antigravity' and (getattr(execution,'permission','')=='auto' or bool(gemini_settings(kind,execution)))


def base_command(command):
    # Built-in adapters put their print flag after the complete launcher prefix.
    if 'chat' in command:
        return command[:command.index('chat')]
    for flag in ('--print', '-p'):
        if flag in command:
            return command[:command.index(flag)]
    return list(command)


@lru_cache(maxsize=16)
@functools.lru_cache(maxsize=8)
def claude_shows_thinking(command):
    """Whether this Claude Code can include a summary of its thinking in what it sends (--thinking-display summarized),
    as its own app shows it. Asked once with a value it must reject: one that has the option lists its choices."""
    try:
        result=subprocess.run([*command,'--thinking-display','aura-check','--version'],stdin=subprocess.DEVNULL,capture_output=True,
                              text=True,encoding='utf-8',errors='replace',timeout=10,
                              **({'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}))
    except (OSError,subprocess.TimeoutExpired):return False
    return 'summarized' in (result.stdout+result.stderr)


def claude_can_name(command):
    try:
        result=subprocess.run([*command,'--help'],stdin=subprocess.DEVNULL,capture_output=True,
                              text=True,encoding='utf-8',errors='replace',timeout=5,
                              **({'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}))
    except (OSError,subprocess.TimeoutExpired):return False
    return result.returncode==0 and bool(re.search(r'(?m)^\s*(?:-n,\s*)?--name\s+<',result.stdout))


class Metadata:
    def __init__(self, command, kind, cwd, env, model='', native_id='', fork_from='', execution=None, on_update=None, profile=None):
        args = ['--mode', 'rpc', '--no-session'] if kind in {'pi', 'omp'} else ['-p', '--input-format', 'stream-json', '--output-format', 'stream-json', '--verbose', '--no-session-persistence']
        if kind in {'hermes','antigravity'}:
            args = ['acp']
        elif kind=='acp':args=[]
        if native_id:
            args = ['--mode', 'rpc', '--session' if kind == 'pi' else '--resume', native_id]
        if fork_from:
            if kind!='pi':raise ValueError('This app does not expose this session relocation operation.')
            args = ['--mode','rpc','--fork',fork_from]
        if model:
            args += ['--model', model]
        if kind=='omp':args+=['--cwd',str(cwd)]
        if kind=='hermes' and profile:args=['--profile',profile,*args]
        self.kind, self.number, self.events = kind, 0, queue.Queue()
        self.on_update=on_update
        self.process = (execution.popen if execution else subprocess.Popen)([*base_command(command), *args], cwd=cwd, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                        encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        self.errors = ErrorTail(self.process, env)
        def read():
            for line in self.process.stdout:
                try:
                    self.events.put(json.loads(line))
                except ValueError:
                    pass
            self.events.put(None)
        threading.Thread(target=read, daemon=True).start()

    def call(self, kind, timeout=40, **params):
        self.number += 1
        ident = str(self.number)
        value = {'id': ident, 'type': kind, **params} if self.kind != 'claude' else {'type': 'control_request', 'request_id': ident, 'request': {'subtype': kind, **params}}
        if self.kind in {'hermes','antigravity','acp'}:
            value = {'jsonrpc':'2.0', 'id':ident, 'method':kind, 'params':params}
        self.errors.send(self.process, json.dumps(value) + '\n')
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                event = self.events.get(timeout=max(.01, deadline-time.monotonic()))
            except queue.Empty:
                break
            if event is None:
                break
            if self.on_update and event.get('method')=='session/update':self.on_update(event.get('params') or {})
            response = event.get('response', {}) if self.kind == 'claude' else event
            if response.get('request_id' if self.kind == 'claude' else 'id') != ident:
                continue
            if response.get('success') is False or response.get('subtype') == 'error' or 'error' in response:
                detail=response.get('error') or response.get('message') or 'This app version could not return that setting. Update it or use its own settings.'
                raise ValueError(str(detail.get('message',detail) if isinstance(detail,dict) else detail))
            return response.get('result', {}) if self.kind in {'hermes','antigravity','acp'} else response.get('response', {}) if self.kind == 'claude' else response.get('data', {})
        raise ValueError(self.errors.message('The AI app did not return its catalogue. Open it to check sign-in or update it, then refresh the choices.'))

    def close(self):
        ErrorTail.close_input(self.process)
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            # Only this metadata subprocess and its launcher children; no prompt was sent.
            if __import__('os').name == 'nt':
                subprocess.run(['taskkill', '/PID', str(self.process.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                self.process.terminate()
            self.process.wait(timeout=5)


def _omp_models(command, cwd, env):
    """Every chat model OMP can use with its current sign-ins, from its own `models` command; None when it can't say."""
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    try:
        done = subprocess.run([*base_command(command), 'models', '--json'], cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60, **flags)
        rows = json.loads(done.stdout).get('models') if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if not isinstance(rows, list):return None
    return {'models': [{'provider': m['provider'], 'id': m['id'], 'name': m.get('name') or m['id']} for m in rows
                       if isinstance(m, dict) and m.get('kind', 'chat') == 'chat' and m.get('provider') and m.get('id')]}


def omp_plan_signins(command, cwd, env):
    """Where OMP's Claude and ChatGPT sign-ins stand, from its own usage report: signed in, stopped working (to sign in
    to again), or none. Nothing is changed."""
    import workspace_apps
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    done = subprocess.run([*base_command(command), 'usage', '--json', '--no-extensions'], cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=25, **flags)
    if done.returncode:raise ValueError('OMP did not answer: ' + (done.stderr or done.stdout).strip()[:200])
    usage = json.loads(done.stdout)
    active = {r.get('provider') for r in usage.get('reports') or [] if isinstance(r, dict)}
    broken = {r.get('provider') for r in usage.get('disabledCredentials') or [] if isinstance(r, dict)}
    return {plan: {'state': 'signed_in' if provider in active else 'stopped' if provider in broken else 'none'}
            for plan, provider in workspace_apps.PLAN_PROVIDERS.items()}


def options(command, kind, cwd, env, profile=None):
    if kind in {'hermes','antigravity','acp'}:return acp_options(command,kind,cwd,env,**({'profile':profile} if profile else {}))
    host = Metadata(command, kind, cwd, env)
    try:
        if kind == 'claude':
            result = host.call('initialize')
            rows = [{'id': m['value'], 'name': m.get('displayName', m['value']), 'provider': 'anthropic',
                     'efforts': m.get('supportedEffortLevels', []), 'default_effort': ''}
                    for m in result.get('models', [])]
            return {'models': rows, 'model': '', 'effort': '', 'sessions': True,
                    'note': 'Choices come from Claude Code. Effort stays at app default when this version does not report supported levels.'}
        state = host.call('get_state')
        # OMP's RPC list follows its own quick-switch filter (enabledModels); its `models` command lists every model
        # it can use, and a chat can use any of them. People narrow the list with AURA's own favorites and providers.
        result = _omp_models(command, cwd, env) if kind == 'omp' else None
        if result is None:result = host.call('get_available_models')
        current = state.get('model') or {}
        rows = [{'id': m['provider'] + '/' + m['id'], 'name': m.get('name', m['id']) + ' · ' + m['provider'], 'provider': m['provider'],
                 'efforts': [], 'default_effort': '', 'discover_efforts': True} for m in result.get('models', [])]
        return {'models': rows, 'model': current.get('provider', '') + '/' + current.get('id', ''),
                'effort': state.get('thinkingLevel', ''), 'sessions': True,
                'note': 'Models and supported thinking levels come from your AI app. Your app owns permissions and saved conversations.'}
    finally:
        host.close()


def efforts(command, kind, cwd, env, model, profile=None):
    if kind in {'hermes','antigravity','acp'}:
        host=Metadata(command,kind,cwd,env,**({'profile':profile} if profile else {}))
        try:
            host.call('initialize',protocolVersion=1,clientCapabilities={},clientInfo={'name':'aura-workspace','version':'1'})
            state=host.call('session/new',cwd=str(cwd),mcpServers=[])
            entry=next((r for r in state.get('configOptions',[]) if r.get('category')=='model'),None)
            if entry:result=host.call('session/set_config_option',sessionId=state['sessionId'],configId=entry['id'],value=model)
            else:result=host.call('session/set_model',sessionId=state['sessionId'],modelId=model)
            thought=next((r for r in result.get('configOptions',[]) if r.get('category')=='thought_level'),None)
            return {'efforts':[r['value'] for r in thought.get('options',[]) if 'value' in r] if thought else [],'default_effort':thought.get('currentValue','') if thought else ''}
        finally:host.close()
    host = Metadata(command, kind, cwd, env, model)
    try:
        result = host.call('get_available_thinking_levels')
        state = host.call('get_state')
        return {'efforts': result.get('levels', []), 'default_effort': state.get('thinkingLevel', '')}
    finally:
        host.close()


def check_signin(command, kind, model, cwd, env):
    """Use a native credential check where one is exposed; never send a prompt."""
    if kind in {'claude', 'codex'}:
        return _own_signin_status(command, kind, cwd, env)
    if kind != 'pi':
        return
    provider = model.split('/', 1)[0]
    if provider.lower() in {'ollama','lmstudio','llama.cpp','llamacpp'} or re.fullmatch(r'\d*local',provider,re.I):
        return
    flags = {'creationflags':subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    # Older Pi versions may interpret positional words as a user prompt.
    # Only call this subcommand when its non-inference help advertises it.
    help_result = subprocess.run([*base_command(command), '--help'], cwd=cwd, env=env,
                                stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=40, **flags)
    if help_result.returncode or not re.search(r'\bauth\s+check\b',help_result.stdout,re.I):
        return
    result = subprocess.run([*base_command(command), 'auth', 'check', '--provider', provider, '--json'],
                            cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, encoding='utf-8', errors='replace', timeout=40, **flags)
    try:
        status = json.loads(result.stdout).get('status')
    except ValueError:
        status = None
    if result.returncode or status != 'ready':
        raise ValueError('Your AI app needs you to sign in. Open it, sign in, and try again.')
    return True


def _own_signin_status(command, kind, cwd, env):
    """Claude Code (`claude auth status`) and Codex (`codex login status`) report their own sign-in without a request.
    True when signed in; raises the sign-in message when the app says it isn't; None when the app can't say
    (an older version without the command), so AURA falls back to checking on the first request."""
    flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    argv = [*base_command(command), *(['auth', 'status', '--json'] if kind == 'claude' else ['login', 'status'])]
    try:
        result = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                encoding='utf-8', errors='replace', timeout=20, **flags)
    except (OSError, subprocess.SubprocessError):
        return None
    if kind == 'claude':
        try:
            signed_in = json.loads(result.stdout).get('loggedIn')
        except (ValueError, AttributeError):
            return None
    else:
        text = result.stdout + result.stderr
        signed_in = True if re.search(r'\blogged in\b', text, re.I) and not re.search(r'\bnot logged in\b', text, re.I) else \
            False if re.search(r'\bnot logged in\b', text, re.I) else None
    if signed_in is False:
        raise ValueError('Your AI app needs you to sign in. Open it, sign in, and try again.')
    return True if signed_in else None


def check_transport(command, kind, cwd, env):
    # ACP initialize is a handshake only. Avoid session/new (and empty chats)
    # merely to repeat a connection check.
    host = Metadata(command, kind, cwd, env)
    try:
        host.call('initialize', protocolVersion=1, clientCapabilities={}, clientInfo={'name':'aura-workspace','version':'1'})
    finally:
        host.close()


def execution_command(command, kind, model, effort):
    argv = list(command)
    if kind in {'pi', 'omp', 'claude'} and model:
        argv += ['--model', model]
        if effort:
            argv += ['--effort' if kind == 'claude' else '--thinking', effort]
    return argv


def acp_options(command,kind,cwd,env,profile=None):
    host = Metadata(command,kind,cwd,env,**({'profile':profile} if profile else {}))
    try:
        host.call('initialize', protocolVersion=1, clientCapabilities={}, clientInfo={'name':'aura-workspace','version':'1'})
        state = host.call('session/new', cwd=str(cwd), mcpServers=[])
        catalog = state.get('models') or {}
        config=state.get('configOptions') or []
        models=next((c for c in config if c.get('category')=='model'),None)
        values=models.get('options',[]) if models else [{'value':m['modelId'],'name':m['name']} for m in catalog.get('availableModels',[])]
        def flatten(values):
            for value in values:
                if 'options' in value:yield from flatten(value['options'])
                else:yield value
        thought=next((c for c in config if c.get('category')=='thought_level'),None)
        rows=[{'id':m['value'],'name':m.get('name',m['value']),'provider':m['value'].split(':',1)[0] if ':' in m['value'] else kind,
               'efforts':[],'default_effort':'','discover_efforts':bool(thought)} for m in flatten(values)]
        return {'models':rows, 'model':models.get('currentValue','') if models else catalog.get('currentModelId',''), 'effort':thought.get('currentValue','') if thought else '', 'sessions':True,
                'native_modes':state.get('modes') or {},'native_config':config,
                'note':'Choices come from your AI app. Its native settings and available tools remain authoritative.'}
    finally:
        host.close()


def message_text(value):
    if isinstance(value, list):
        value = '\n'.join(p.get('text','') for p in value if isinstance(p,dict) and p.get('type') in {'text','input_text','output_text'})
    if not isinstance(value, str):
        return ''
    return value.replace('\r\n','\n')


def display_text(value):
    value=message_text(value)
    value=workspace_chats.request_parts(value)[0]
    value=workspace_chats.person_words(value)  # the button's words, not the instructions behind it
    return workspace_chats.clean(re.sub(r'(?m)^\s*AURA_SETUP[^\n]*','',value)).strip()


def resume_command(kind, native_id):
    import workspace_apps
    return workspace_apps.resume(kind, native_id)


def session_reference(kind, native_id, env, source_file=''):
    """Keep the native ID as identity, but reopen its exact local session file."""
    import workspace_native_chats
    source=source_file or workspace_native_chats.source_hint(kind,env,native_id)
    if not source or not Path(source).is_file():return native_id
    info=workspace_native_chats.inspect_file(Path(source),kind)
    if not info or info.get('native_id')!=native_id:
        raise ValueError('The saved session file belongs to a different chat. Reopen the original chat in its AI app.')
    return source


def history(command, kind, cwd, env, native_id, source_file=''):
    from workspace_delegation import Tracker
    delegation=Tracker(None)
    native_workspace='';native_stats=None
    model, effort, window = '', '', None
    native_title=native_summary='';summary_updated=None
    if kind in {'pi','omp'}:
        # IDs are searched relative to cwd, which may change after setup or a move.
        source=session_reference(kind,native_id,env,source_file)
        host=Metadata(command,kind,cwd,env,native_id=source)
        try:
            state=host.call('get_state',timeout=15)
            if state.get('sessionId')!=native_id:
                raise ValueError('The AI app did not reopen the exact saved chat. No request was sent.')
            messages=host.call('get_messages',timeout=15).get('messages',[])
            try:native_stats=host.call('get_session_stats',timeout=15)
            except ValueError:pass
            source_file=state.get('sessionFile') or '';native_workspace=state.get('cwd') or ''
            current=state.get('model') or {}
            model=(current.get('provider','')+'/'+current.get('id','')).strip('/')
            effort=state.get('thinkingLevel','')
            window=current.get('contextWindow')
            native_title=state.get('sessionName','');native_summary=state.get('sessionSummary','')
            summary_updated=state.get('summaryUpdatedAt')
        finally:host.close()
    elif kind=='hermes':
        result=subprocess.run([*base_command(command),'sessions','export','--session-id',native_id,'--format','jsonl','--redact','-'],
                              cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',timeout=40,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        sessions=[json.loads(line) for line in result.stdout.splitlines() if line.strip().startswith('{')]
        session=next((s for s in sessions if s.get('id',s.get('session_id'))==native_id),None)
        if result.returncode or not session:
            raise ValueError('Hermes did not return this saved chat. Open its native session before retrying.')
        messages=session.get('messages',[]);native_workspace=session.get('cwd') or '';model=session.get('model') or '';effort=session.get('reasoning') or ''
        native_title=session.get('title','');native_summary=session.get('summary','');summary_updated=session.get('summary_updated_at')
    elif kind=='claude':
        root=Path(env.get('CLAUDE_CONFIG_DIR') or Path.home()/'.claude')/'projects'
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',native_id):
            raise ValueError('The saved Claude chat ID is invalid.')
        matches=list(root.glob('*/'+native_id+'.jsonl'))
        if len(matches)!=1:
            raise ValueError('Claude Code has not exposed this native transcript locally.')
        source_file=str(matches[0]);messages=[]
        for line in matches[0].read_text(encoding='utf-8').splitlines():
            row=json.loads(line)
            if delegation.observe('claude',row,workspace_usage.timestamp(row.get('timestamp'))):continue
            if row.get('type')=='summary' and isinstance(row.get('summary'),str):
                native_summary=row['summary'];summary_updated=row.get('timestamp')
            if row.get('type')=='custom-title':native_title=row.get('customTitle','')
            if row.get('type') in {'user','assistant'} and isinstance(row.get('message'),dict):
                messages.append({**row['message'],'timestamp':row.get('timestamp')})
    elif kind in {'antigravity','acp'}:
        messages=[]
        def replay(params):
            if params.get('sessionId')!=native_id:return
            update=params.get('update') or {};content=update.get('content') or {}
            role={'user_message_chunk':'user','agent_message_chunk':'assistant'}.get(update.get('sessionUpdate'))
            if not role or content.get('type') not in {'text','image'}:return
            if not messages or messages[-1]['role']!=role:messages.append({'role':role,'content':''})
            if content.get('type')=='text':messages[-1]['content']+=content.get('text','')
            elif role=='assistant':messages[-1].setdefault('native_images',[]).append(content)
        host=Metadata(command,kind,cwd,env,on_update=replay)
        try:
            info=host.call('initialize',protocolVersion=1,clientCapabilities={},clientInfo={'name':'aura-workspace','version':'1'})
            capabilities=info.get('agentCapabilities') or {}
            if not capabilities.get('loadSession',capabilities.get('load_session')):
                raise ValueError('This AI app cannot read saved chats through this connection. Update it or view the chat in its native app.')
            state=host.call('session/load',sessionId=native_id,cwd=str(cwd),mcpServers=[])
            if state.get('sessionId',native_id)!=native_id:raise ValueError('The AI app returned a different chat. Your saved messages have been kept.')
            if not messages:raise ValueError('The AI app returned no messages for this chat. Your saved messages have been kept; check its original conversation.')
            # The same list the model choices come from: the app's settings first, its older model list only without them.
            model=next((c.get('currentValue','') for c in state.get('configOptions',[]) if c.get('category')=='model'),None)
            if model is None:model=(state.get('models') or {}).get('currentModelId','')
            effort=next((c.get('currentValue','') for c in state.get('configOptions',[]) if c.get('category')=='thought_level'),'')
        finally:host.close()
    else:
        raise ValueError('This AI app does not expose saved chat history through AURA.')
    out=[];brief=None
    from workspace_recovery import native_observation
    observation=native_observation(messages,kind)
    for message in messages:
        if kind in {'pi','omp'} and message.get('role')=='toolResult' and (message.get('toolName') in {'task','subagent'} or kind=='omp' and (message.get('details') or {}).get('jobs')):
            ident=message.get('toolCallId')
            if message.get('toolName') in {'task','subagent'}:delegation.put(ident,name='Delegated work')
            delegation.observe(kind,{'type':'tool_execution_end','toolCallId':ident,'result':message,'isError':message.get('isError')},workspace_usage.timestamp(message.get('timestamp')))
        if message.get('role') not in {'user','assistant'}:continue
        candidate=workspace_chats.brief(message_text(message.get('content',''))) if message['role']=='assistant' else None
        from workspace_context import message_ref
        aura_ref=message_ref(message_text(message.get('content',''))) if message['role']=='user' else ''
        text=display_text(message.get('content',''))
        images=message.get('native_images') or []
        if images and not text:text='Image ready.'
        at=message.get('timestamp') or message.get('created_at')
        if isinstance(at,(int,float)) and at>1e11:at/=1000
        if text:out.append({'role':message['role'],'text':text,'at':at,**({'request_id':aura_ref} if aura_ref else {}),
                        'agent':{'pi':'Pi','omp':'OMP','claude':'Claude Code','hermes':'Hermes','antigravity':'Google Antigravity'}.get(kind,'AI app'),**({'native_images':images} if images else {})})
        if candidate:brief=dict(candidate,through=len(out),at=workspace_usage.timestamp(at))
    usage=workspace_usage.messages_usage(messages,kind,window)
    if native_stats and isinstance(native_stats.get('tokens'),dict):
        # Includes off-transcript native warming/compaction. Replace totals, never add them twice.
        total=workspace_usage.measure({**native_stats['tokens'],'cost':{'total':native_stats.get('cost')}},kind)
        usage={**usage,**{k:v for k,v in total.items() if k!='at'}}
        context=native_stats.get('contextUsage') or {}
        if workspace_usage.number(context.get('tokens')) is not None and workspace_usage.number(context.get('contextWindow')):
            usage['context']={'tokens':context['tokens'],'window':context['contextWindow'],'est':True}
    return {**({'subagents':list(delegation.items.values())} if delegation.items else {}),
            'messages':out,'model':model,'effort':effort,'usage':usage,'native_id':native_id,'native_observation':observation,
            'chat_brief':brief,'title':native_title,'summary':native_summary,'summary_updated':summary_updated,
            'source_file':source_file,'native_workspace':native_workspace,'resume':subprocess.list2cmdline(resume_command(kind,native_id))}


QUIET_STEPS = {'reasoning', 'usermessage', 'agentmessage', 'hookprompt', 'agentthoughtchunk', 'usermessagechunk', 'agentmessagechunk',
               'collabagenttoolcall', 'subagentactivity', 'error', 'functioncalloutput'}
# Steps the apps define today that AURA has no special view for, in plain words (Codex, ACP apps such as Antigravity).
STEP_WORDS = {'plan': 'Updating the plan', 'todolist': 'Updating the plan', 'imageview': 'Looking at an image', 'imagegeneration': 'Making an image',
              'sleep': 'Waiting', 'enteredreviewmode': 'Reviewing'}


def unfamiliar(kind):
    """A native step AURA has no special view for, as one plain activity line in the app's own word for it, so a
    feature an app adds shows up instead of vanishing. Echoes, thinking and steps shown elsewhere stay quiet."""
    key = kind.replace('_', '').replace('.', '').lower() if isinstance(kind, str) else ''
    if not key or key in QUIET_STEPS:return ''
    if key in STEP_WORDS:return STEP_WORDS[key]
    # A kind of step that doesn't exist yet: the app's own word for it, so it shows instead of vanishing.
    words = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', kind).replace('_', ' ').replace('.', ' ').strip().lower()
    return (words[:1].upper() + words[1:])[:80]


def tool_activity(name):
    if workspace_chats.uses_screen(name):
        return 'Using your screen'
    name = str(name or '').lower()
    if 'aura_' in name:  # AURA's own tools, added to the app in AI apps
        return 'Saving to AURA' if 'aura_save' in name else 'Updating a collection' if 'aura_collection' in name else 'Looking up your saved knowledge'
    if any(word in name for word in ('search', 'browse', 'fetch', 'web')):
        return 'Researching with a connected tool'
    if any(word in name for word in ('edit', 'write', 'patch')):
        return 'Updating a file'
    if any(word in name for word in ('read', 'list', 'find', 'glob', 'grep')):
        return 'Reading files and context'
    if any(word in name for word in ('bash', 'shell', 'exec', 'terminal')):
        return 'Running a command'
    return 'Using a connected tool'


def relocate_pi(command, cwd, env, native_id, execution=None, source_file=''):
    """Ask Pi to preserve history in a session owned by the new project; no prompt."""
    reference=native_id
    if source_file and Path(source_file).is_file():
        with Path(source_file).open(encoding='utf-8') as source:header=json.loads(source.readline())
        if header.get('type')!='session' or header.get('id')!=native_id:
            raise ValueError('The saved Pi session does not match this chat. No AI request was sent.')
        reference=source_file
    host=Metadata(command,'pi',cwd,env,fork_from=reference,execution=execution)
    try:
        state=host.call('get_state')
        ident=state.get('sessionId');path=Path(state.get('sessionFile') or '')
        if not ident or ident==native_id or not path.is_file():
            raise ValueError('Pi could not confirm a continued session in the new workspace. No AI request was sent.')
        with path.open(encoding='utf-8') as source:
            header=json.loads(source.readline())
        if header.get('id')!=ident or Path(header.get('cwd','')).resolve()!=Path(cwd).resolve():
            raise ValueError('Pi did not use the new workspace folder. No AI request was sent.')
        return {'native_id':ident,'source_file':str(path),'native_workspace':str(Path(cwd).resolve())}
    finally:host.close()


def run(command, kind, cwd, env, prompt, native_id, model, effort, update, execution=None):
    import tempfile
    child=getattr(execution,'child_model','')
    if kind=='claude' and child:env={**env,'CLAUDE_CODE_SUBAGENT_MODEL':child}
    if kind=='omp' and child:
        # OMP's task model role supplies its general delegated-worker default.
        # Specialized agents retain their own native selections and overrides.
        with tempfile.TemporaryDirectory(prefix='aura-native-model-') as folder:
            config=Path(folder)/'models.json'
            config.write_text(json.dumps({'modelRoles':{'task':child}}),encoding='utf-8')
            return _native_run([*base_command(command),'--config',str(config)],kind,cwd,env,prompt,native_id,model,effort,update,execution)
    return _native_run(command,kind,cwd,env,prompt,native_id,model,effort,update,execution)


def _native_run(command, kind, cwd, env, prompt, native_id, model, effort, update, execution=None):
    if execution and execution.interactive and kind=='hermes':
        import workspace_hermes
        if workspace_hermes.enabled(command,execution.native_options,execution.permission):
            return workspace_hermes.run(command,cwd,env,prompt,native_id,model,effort,update,execution)
        if execution.native_goal and execution.native_goal['protocol']=='hermes-gateway':
            raise ValueError('This Hermes permission or extra setting uses its ACP connection, which does not expose native goals. Use the AI app settings for a native goal, or keep this goal as chat context.')
    if execution and execution.interactive and kind in {'hermes','antigravity','acp'} and not antigravity_print(kind,execution):
        from workspace_acp import run as acp_run
        if execution.native_goal:prompt='/goal '+execution.native_goal['objective']+'\n\n'+prompt
        return acp_run(command,kind,cwd,env,prompt,native_id,model,effort,update,execution)
    import tempfile
    goal=getattr(execution,'native_goal',None)
    if not goal:return _run(command,kind,cwd,env,prompt,native_id,model,effort,update,execution)
    with tempfile.TemporaryDirectory(prefix='aura-native-goal-') as folder:
        extra=[]
        if kind=='omp':
            config=Path(folder)/'goal.json';config.write_text(json.dumps({'goal':{'enabled':True,'continuationModes':['rpc']}}),encoding='utf-8')
            extra=['--config',str(config)]
        elif kind=='claude':
            context=Path(folder)/'context.txt';context.write_text(prompt,encoding='utf-8')
            extra=['--append-system-prompt-file',str(context),'--system-prompt-snapshot','off']
            prompt='/goal '+goal['objective']
        elif kind=='antigravity':prompt='/goal '+goal['objective']+'\n\n'+prompt
        result=_run(command,kind,cwd,env,prompt,native_id,model,effort,update,execution,extra)
        if kind=='claude' and not goal.get('verdict_received'):
            from workspace_native_goals import claude_transcript_status
            observed=claude_transcript_status((result or {}).get('native_id') or native_id,goal['objective'],env.get('CLAUDE_CONFIG_DIR'))
            if observed:goal['verdict_received']=True;update(native_goal=observed)
        if kind in {'claude','antigravity'} and not goal.get('verdict_received'):update(native_goal={'status':'needs_review','reason':'The native goal request ended without a recognized completion verdict. Review the result before marking this goal complete.'})
        return result


def _run(command, kind, cwd, env, prompt, native_id, model, effort, update, execution=None, extra=None):
    from workspace_delegation import Tracker
    delegation = Tracker(update)
    argv=base_command(command)
    blocked=[]
    interactive=bool(execution and execution.interactive and kind in {'pi','omp','claude'})
    if kind in {'pi','omp'}:
        argv += ['--mode','rpc'] if interactive else ['--print','--mode','json']
        if not native_id and getattr(execution,'temporary_chat',False):argv+=['--no-session']
        if native_id:argv += ['--session' if kind=='pi' else '--resume',session_reference(kind,native_id,env)]
        if kind=='omp':argv+=['--cwd',str(cwd)]
        argv=execution_command(argv,kind,model,effort)
    elif kind=='claude':
        argv += ['-p','--output-format','stream-json','--verbose']
        if getattr(execution,'native_agent',''):argv+=['--agent',execution.native_agent]
        # The last flag only allows a running chat to be switched to Full access when the person chooses it there.
        if interactive:argv += ['--input-format','stream-json','--permission-prompt-tool','stdio','--allow-dangerously-skip-permissions']
        # Its thinking, summarised, as Claude Code's own app shows it, so the chat's activity can show it too.
        if claude_shows_thinking(tuple(base_command(command))):argv += ['--thinking-display','summarized']
        if native_id:argv += ['--resume',native_id]
        elif getattr(execution,'temporary_chat',False):argv+=['--no-session-persistence']
        elif getattr(execution,'aura_title','') and claude_can_name(tuple(base_command(command))):
            argv+=['--name',execution.aura_title]
        if getattr(execution,'aura_instructions','') and not extra:
            argv+=['--append-system-prompt',execution.aura_instructions]
        # AURA's guidance and helpers live in the product folder. Claude Code otherwise asks to read
        # them at the start of every chat; its own option makes that folder reachable. Commands and
        # edits still follow Claude Code's permission mode.
        from _common import PRODUCT_ROOT
        if not Path(cwd).resolve().is_relative_to(PRODUCT_ROOT.resolve()):argv += ['--add-dir',str(PRODUCT_ROOT)]
        argv=execution_command(argv,kind,model,effort)
    elif kind=='hermes':
        argv += ['chat','--query-file','-','--format','stream-json','--no-restore-cwd','--in',str(cwd)]
        if native_id:argv += ['--resume',native_id]
        if model.startswith('custom:'):
            # Hermes names its current endpoint "custom:<model>". Name the real provider, as chats do, so that
            # provider's own key and address go with the request.
            from workspace_hermes import metadata,model_route
            route=model_route(metadata(command,None,str(cwd),env,'model.options',profile='default',explicit_only=True),model)
            argv += ['--provider',route['provider'],'--model',route['model']]
        else:argv += ['--model',model]
        if effort:argv += ['--reasoning',effort]
    else:
        argv += ['--input-format','stream-json','--output-format','stream-json','--model',model]
        if kind=='antigravity' and getattr(execution,'native_agent',''):argv+=['--agent',execution.native_agent]
        # Before its print flag, which would take the next word as the prompt.
        argv[len(base_command(command)):len(base_command(command))]=gemini_settings(kind,execution)
        if native_id:argv += ['--conversation',native_id]
        if effort:argv += ['--effort',effort]
        prompt=json.dumps({'event':'user','message':{'content':prompt}})+'\n'
    if kind=='claude':env={**env,'CLAUDE_CODE_SDK_READS_SESSION_STATE':'1'}
    argv+=extra or []
    if execution:
        from workspace_permissions import arguments
        argv += arguments(kind,run_permission(kind,execution))
    final, ident, error='',native_id,''
    request_started=time.time()
    measures, seen_usage, session_cost, context_seen = [], {}, None, None
    def observe(message):
        ident = workspace_usage.message_id(message)
        raw=message.get('usage') or {}
        row = workspace_usage.measure({**raw,'_provider':message.get('provider'),'_cache_started_at':request_started} if isinstance(raw,dict) else {}, kind, message.get('timestamp') or time.time())
        if row:
            if ident and ident in seen_usage:measures[seen_usage[ident]]={**measures[seen_usage[ident]],**row}
            else:
                if ident:seen_usage[ident]=len(measures)
                measures.append(row)
            update(usage={**workspace_usage.combine(measures),'last':row})
    if kind=='claude' and execution and not getattr(execution,'usage_account',None):
        from workspace_accounts import claude_identity
        report=claude_identity(base_command(command),env,cwd) or {}
        if report.get('accountId') and report.get('authMethod') in {'claude.ai','oauth_token'}:
            quota=workspace_usage.account('anthropic',report['accountId'],report.get('email',''),report.get('subscriptionType',''),'Claude Code')
            update(usage_account=workspace_usage.native_selection('claude',quota))
    with (execution.popen if execution else subprocess.Popen)(argv,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          text=True,encoding='utf-8',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0) as process:
        errors = ErrorTail(process, env)
        if interactive:
            from workspace_native_io import agent_lines
            lines=agent_lines(process,kind,prompt,native_id,execution,errors)
        else:
            errors.send(process, prompt);ErrorTail.close_input(process);lines=process.stdout
        try:
            for line in lines:
                from workspace_native_sessions import Call
                if isinstance(line,Call):
                    execution=line.execution;update=line.update;prompt=line.prompt;native_id=line.native_id or execution.native_session.native_id
                    ident=native_id;final='';error='';measures=[];seen_usage={};session_cost=None;context_seen=None;request_started=time.time();delegation=Tracker(update)
                    update(native_id=ident,native_controls={'steer':True,'interrupt':True})
                    if getattr(execution.native_session,'usage_account',None):update(usage_account=execution.native_session.usage_account)
                    continue
                try:event=json.loads(line)
                except ValueError:continue
                if not isinstance(event, dict):continue
                if getattr(execution,'trace',None):execution.trace.observe(kind,event)
                if delegation.observe(kind, event):continue
                event_type=event.get('type',event.get('event'))
                if event_type=='aura_turn_end':
                    if error or not ident or not final.strip():
                        lines.close()
                        raise ValueError(error or errors.message('The AI app ended without a saved reply. Check its native conversation before retrying.'))
                    value={**workspace_usage.combine(measures),'last':measures[-1],**({'context':context_seen} if context_seen else {})} if measures else {}
                    if session_cost is not None:value.update(session_cost_usd=session_cost,cost_kind='est')
                    execution.native_session.turn_result={'reply':final,'native_id':ident,'usage':value}
                    continue
                new_id=event.get('session_id') or (event.get('id') if event_type=='session' else None) or event.get('conversation_id')
                if new_id:
                    if native_id and new_id!=native_id:
                        error='The app returned a different chat ID. Check the native app before continuing.'
                    else:
                        ident=new_id;update(native_id=ident)
                if kind=='claude' and event_type=='system' and event.get('subtype')=='init':
                    # Claude Code says which credential it will use. A subscription chat that would bill an API key
                    # (one set in Claude Code itself, which AURA doesn't control) stops here instead.
                    source=event.get('apiKeySource')
                    if (getattr(execution,'connection',None) or {}).get('billing_access')=='signin' and source not in (None,'none'):
                        error=(f'Claude Code is set to use an API key ({source}), so this message would be billed to your Anthropic API '
                               'account, not your subscription. AURA stopped it. Remove that key from Claude Code, or choose the Anthropic API for this chat.')
                        process.kill()
                        if lines is not process.stdout:lines.close()
                        break
                if event_type=='aura_notice':
                    from workspace_native_requests import notice
                    notice(execution,update,event.get('text',''),event.get('url'),event.get('key'));continue
                if event_type=='aura_controls':update(native_controls={k:bool(event.get(k)) for k in ('steer','interrupt','follow_up')});continue
                if event_type=='aura_native_queue':update(native_queue=event.get('items') or {});continue
                if event_type=='aura_usage_account':update(usage_account=event.get('account'));continue
                if event_type=='aura_editor_text':update(native_editor={'id':event.get('id') or str(time.time_ns()),'text':event.get('text','')});continue
                if event_type=='aura_native_title':update(native_title=event.get('title',''));continue
                if event_type=='aura_native_commands':
                    update(native_commands=[{'name':v,'description':''} if isinstance(v,str) else v for v in event.get('commands',[])])
                    continue
                if event_type=='aura_compact_done':
                    final='Conversation compacted.';update(reply=final);continue
                if event_type=='aura_reply_ready':update(reply_ready=True,background_work=event.get('background',False),progress='Background work is running' if event.get('background') else 'Finishing your request');continue
                if event_type=='aura_native_goal':
                    value=event.get('goal') or {}
                    if execution.native_goal and value.get('status') in {'complete','completed','paused','blocked','cleared','needs_review'}:execution.native_goal['verdict_received']=True
                    update(native_goal=value)
                elif event_type=='message_end':
                    message=event.get('message',{})
                    if message.get('role')=='assistant':
                        observe(message)
                        if message.get('stopReason') in {'error','aborted'}:error=message.get('errorMessage') or 'The AI request did not complete.'
                        text=message_text(message.get('content',[]))
                        if text:final=text;update(reply=final,progress='Preparing a reply')
                elif event_type=='message_start' and event.get('message',{}).get('role')=='assistant':
                    error=''
                    request_started=time.time()
                    final=''
                    update(reply='',progress='Preparing a reply')
                elif event_type=='message_update':
                    delta=event.get('assistantMessageEvent') or {}
                    if delta.get('type')=='text_delta':
                        final+=str(delta.get('delta',''))
                        update(reply=final)
                elif event_type=='text' and kind=='hermes':
                    final+=str(event.get('text',''))
                    update(reply=final,progress='Preparing a reply')
                elif event_type in {'error','turn.failed'}:
                    detail=event.get('error',event.get('message','The AI request failed.'))
                    error=str(detail.get('message',detail) if isinstance(detail,dict) else detail)
                elif event_type=='assistant':
                    observe(event.get('message') or {})
                    if kind=='claude' and (event.get('message') or {}).get('model'):update(native_model=event['message']['model'])
                    content=(event.get('message') or {}).get('content',[])
                    text=message_text(content)
                    if text:final=text;update(reply=final,progress='Preparing a reply')
                    for block in content if isinstance(content,list) else []:
                        if block.get('type')=='tool_use':update(progress=tool_activity(block.get('name')))
                elif event_type=='result':
                    result=event.get('result') if isinstance(event.get('result'),dict) else event
                    if isinstance(result.get('usage'),dict) and (not measures or kind=='claude'):
                        # Claude Code's per-message usage is an early snapshot (output is a few tokens);
                        # its result carries the turn's final totals.
                        if kind=='claude':measures.clear();seen_usage.clear()
                        observe({'usage':result['usage'],'timestamp':time.time()})
                        if kind=='claude':
                            # The last model call's input is what the conversation now occupies.
                            calls=result['usage'].get('iterations') or [result['usage']]
                            last_call=calls[-1] if isinstance(calls[-1],dict) else {}
                            windows=[m.get('contextWindow') for m in (result.get('modelUsage') or {}).values() if isinstance(m,dict)]
                            used=sum(workspace_usage.number(last_call.get(k)) or 0 for k in ('input_tokens','cache_read_input_tokens','cache_creation_input_tokens','output_tokens'))
                            if used and windows and workspace_usage.number(max(windows)):context_seen={'tokens':used,'window':max(windows)}
                    if kind=='claude':blocked=[str(d.get('tool_name') or 'An action') for d in result.get('permission_denials') or [] if isinstance(d,dict)]
                    session_cost=workspace_usage.number(result.get('total_cost_usd'))
                    if session_cost is not None:
                        update(usage={**workspace_usage.combine(measures),'last':measures[-1] if measures else {},**({'context':context_seen} if context_seen else {}),
                                      'session_cost_usd':session_cost,'cost_kind':'est'})
                    result_id=result.get('conversation_id') or result.get('session_id') or ident
                    if native_id and result_id!=native_id:
                        error='The app returned a different chat ID. Check the native app before continuing.'
                    elif result_id:
                        ident=result_id;update(native_id=ident)
                    final=result.get('response') or result.get('text') or (event.get('result') if isinstance(event.get('result'),str) else '') or final
                    if result.get('is_error') or result.get('exit_code') or (result.get('status') and result['status']!='SUCCESS'):
                        # Claude Code says why in "errors"; a conversation it no longer has gets plain words.
                        said='; '.join(str(e) for e in result.get('errors') or [] if e)
                        if 'No conversation found' in said:said='The app no longer has this conversation (it was deleted or never saved), so it can\'t continue. Start a new chat; what was saved in AURA is kept.'
                        error=str(result.get('error') or said or final or 'The host did not complete this request. Check its native chat.')
                elif event_type in {'tool_execution_start','tool_use','step_update','tool_start'}:
                    update(progress=tool_activity(event.get('toolName') or event.get('name') or event.get('tool')))
                elif event_type in {'tool_execution_end','tool_end','tool_result'}:
                    update(progress='Tool finished. Continuing the request')
                elif event_type=='rate_limit_event' and kind=='claude':
                    rate_limit=event.get('rate_limit_info') or {}
                    if isinstance(rate_limit,dict):update(quota_windows=workspace_usage.claude_limits(rate_limit))
            code=process.wait()
        except BaseException:
            # End the app before the with-block closes its output: on Windows that close waits on the reader
            # thread, so an unexpected error here would otherwise leave the request hanging instead of reporting.
            if process.poll() is None:process.kill()
            if lines is not process.stdout:lines.close()
            raise
    if execution:execution.check()
    if code or error or not ident or not final.strip():
        raise ValueError(error or errors.message('The AI app did not complete a saved reply. Open its native chat to check authentication or approvals; no automatic retry was made.'))
    if kind=='antigravity':
        diagnostic=errors.message('')
        if re.search(r'(?is)(?:permission|approval|confirmation|tool).{0,160}(?:denied|declined|requires? approval)|(?:denied|declined).{0,160}(?:permission|approval|tool)',diagnostic):
            update(permission_warning='Antigravity blocked an action that needs approval. Review Chat permissions before continuing.',permission_detail=diagnostic)
    usage={**workspace_usage.combine(measures),'last':measures[-1],**({'context':context_seen} if context_seen else {})} if measures else {}
    if session_cost is not None:usage.update(session_cost_usd=session_cost,cost_kind='est')
    return {'reply':final,'native_id':ident,'usage':usage,**({'blocked':blocked} if blocked else {})}
