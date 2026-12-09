"""Hermes messages: conversations people start with Hermes from their phone (Telegram, Discord, WhatsApp and other
platforms Hermes's own gateway connects), shown in AURA, and short notices sent back to the phone.

Hermes owns the gateway, the bot and its sign-in. AURA only reads Hermes's own records on this computer (read-only,
no AI request) and sends notices through Hermes's own `hermes send`, which reuses the gateway's credentials. AURA never
holds a bot token.
"""
import json
import os
import re
import sqlite3
import subprocess
import time
from pathlib import Path

# Sessions started on this computer rather than through the messaging gateway.
LOCAL = {'cli', 'tui', 'desktop', 'acp', 'oneshot', 'cron', 'api', 'mcp', 'batch', 'subagent', 'delegate', 'kanban', ''}
NAMES = {'telegram': 'Telegram', 'discord': 'Discord', 'whatsapp': 'WhatsApp', 'slack': 'Slack', 'signal': 'Signal',
         'teams': 'Teams', 'google_chat': 'Google Chat', 'email': 'Email', 'sms': 'SMS', 'matrix': 'Matrix',
         'homeassistant': 'Home Assistant', 'weixin': 'Weixin', 'qqbot': 'QQ', 'yuanbao': 'Yuanbao'}
# A message from the phone that Hermes has not answered for this long is no longer "being answered".
ANSWERING = 600


def home(env=None):
    env = os.environ if env is None else env
    from workspace_apps import user_dir
    return user_dir('hermes',env,Path.home())


def platform_name(source):
    return NAMES.get(str(source or '').lower()) or str(source or '').replace('_', ' ').title()


def _db(env):
    path = home(env) / 'state.db'
    if not path.is_file():
        return None
    return sqlite3.connect(f'file:{path.as_posix()}?mode=ro', uri=True, timeout=2)


def _config(env):
    path = home(env) / 'config.yaml'
    try:
        import yaml
    except ImportError:
        return {}
    try:
        if path.is_file() and path.stat().st_size <= 2 * 1024 * 1024:
            data = yaml.safe_load(path.read_text(encoding='utf-8'))
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError, yaml.YAMLError):
        pass  # an unreadable config reads as "not set up"
    return {}


def owners(env=None):
    """Who "you" are on each platform: the home channel Hermes's own setup recorded, {platform: {ids}}."""
    found = {}
    for platform, settings in ((_config(env).get('platforms') or {}).items()):
        channel = (settings or {}).get('home_channel') if isinstance(settings, dict) else None
        if isinstance(channel, dict):
            ids = {str(channel[k]) for k in ('user_id', 'chat_id') if channel.get(k) not in (None, '')}
            if ids:
                found[str(platform).lower()] = ids
    return found


def gateway(env=None):
    """The gateway as Hermes reports it: running or not, and each platform's connection."""
    import workspace_recovery
    state = {}
    try:
        state = json.loads((home(env) / 'gateway_state.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        pass
    pid = state.get('pid')
    alive = workspace_recovery.process_mark(pid) if isinstance(pid, int) else False
    running = state.get('gateway_state') == 'running' and alive is not False
    platforms = [{'id': k, 'name': platform_name(k), 'state': (v or {}).get('state') or 'unknown',
                  'problem': bool((v or {}).get('needs_attention') or (v or {}).get('error_message'))}
                 for k, v in (state.get('platforms') or {}).items() if isinstance(v, dict)]
    homes = owners(env)
    return {'set_up': bool(state or homes), 'running': running, 'platforms': platforms,
            'home': next(iter(homes), '')}


def _tip(db, ident):
    """Hermes continues a long conversation under a new session when it compresses it; follow it to the latest."""
    for _ in range(50):
        row = db.execute("select c.id from sessions c join sessions p on p.id=c.parent_session_id "
                         "where p.id=? and p.end_reason='compression' order by c.started_at desc limit 1", (ident,)).fetchone()
        if not row:
            return ident
        ident = row[0]
    return ident


def conversations(env=None, since=0):
    """Gateway conversations with activity since `since`, newest first. Continuations of a compressed conversation are
    part of the conversation they continue, not new ones."""
    db = _db(env)
    if db is None:
        return []
    mine = owners(env)
    out = []
    try:
        rows = db.execute(
            "select s.id, s.source, s.user_id, s.chat_id, s.chat_type, s.display_name, s.title, s.started_at, "
            "coalesce(s.last_activity_at, s.started_at), s.thread_id from sessions s "
            "left join sessions p on p.id=s.parent_session_id "
            "where coalesce(s.last_activity_at, s.started_at)>=? and coalesce(s.hidden,0)=0 and coalesce(s.archived,0)=0 "
            "and (p.id is null or p.end_reason is not 'compression') "
            "order by coalesce(s.last_activity_at, s.started_at) desc limit 200", (since,)).fetchall()
    except sqlite3.Error:
        rows = []
    finally:
        db.close()
    for ident, source, user, chat, chat_type, name, title, started, last, thread in rows:
        if str(source or '').lower() in LOCAL:
            continue
        ids = mine.get(str(source).lower(), set())
        out.append({'id': ident, 'platform': str(source).lower(), 'from': platform_name(source),
                    'yours': bool(ids) and (str(user) in ids or (chat_type == 'dm' and str(chat) in ids)),
                    'sender': name or '', 'title': title or '', 'started': started or 0, 'last': last or 0,
                    'thread': thread or ''})
    return out


def marker(env, ident):
    """A cheap change mark for one conversation: its latest session and latest message."""
    db = _db(env)
    if db is None:
        return None
    try:
        tip = _tip(db, ident)
        row = db.execute('select max(id) from messages where session_id=?', (tip,)).fetchone()
        return [tip, row[0] if row else None]
    except sqlite3.Error:
        return None
    finally:
        db.close()


def answering(env, ident):
    """True while Hermes is still answering a message that came from the phone in this conversation."""
    db = _db(env)
    if db is None:
        return False
    try:
        tip = _tip(db, ident)
        row = db.execute("select role, timestamp from messages where session_id=? and role in ('user','assistant') "
                         "order by id desc limit 1", (tip,)).fetchone()
    except sqlite3.Error:
        return False
    finally:
        db.close()
    return bool(row) and row[0] == 'user' and time.time() - float(row[1] or 0) < ANSWERING


TIMED_OUT = "Hermes took too long to confirm a notice, so it may have arrived. Check your phone."


def send(argv, env, platform, text):
    """One line to your own chat on `platform`, through Hermes's own send command (no AI, no running gateway needed
    for bot-token platforms). Returns '' when sent, otherwise a short reason; TIMED_OUT when the send started but never
    finished, so it may already have arrived."""
    text = re.sub(r'\s+', ' ', str(text)).strip()[:600]
    try:
        done = subprocess.run([*argv, 'send', '-t', platform, '-q', text], capture_output=True, text=True,
                              encoding='utf-8', errors='replace', timeout=45, env=env, stdin=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        return TIMED_OUT
    except (OSError, subprocess.SubprocessError):
        return "Hermes didn't answer."
    return '' if done.returncode == 0 else "Hermes couldn't send it. Check Hermes messages."


# Moved from the main Workspace class; `self` is that Workspace.
import json
import subprocess
import threading
import time
from _common import workspace_root


class PhoneMessages:
    """Chatting with Hermes from the phone, and notices sent back there."""

    def hermes_messages_status(self):
        """Hermes's gateway as Hermes reports it, and the two opt-in settings."""
        import workspace_hermes_messages as hm
        choice=self.native_choice('hermes')
        with self.lock:chats=dict(self.preferences.get('hermes_messages') or {});phone=dict(self.preferences.get('phone_notices') or {})
        if not choice:return {'installed':False,'chats':chats,'phone':phone}
        return {'installed':True,'gateway':hm.gateway(self.agent_environment(choice)),'chats':chats,'phone':phone,'workspace':self.workspace_path}

    def hermes_messages_settings(self,data):
        """Turn phone chats (into one business) and phone notices on or off. Turning chats on brings in the past week."""
        import workspace_hermes_messages as hm
        choice=self.native_choice('hermes')
        if not choice:raise ValueError('Install Hermes to use it from your phone.')
        with self.lock:
            if 'chats' in data:
                bid=data['chats']
                if bid:
                    if not (workspace_root()/'instances'/str(bid)).is_dir():raise ValueError('Choose a business in this workspace.')
                    old=self.preferences.get('hermes_messages') or {}
                    self.preferences['hermes_messages']={'business':bid,'workspace':self.workspace_path,'since':old.get('since') if old.get('business') else time.time()-7*86400}
                else:self.preferences.pop('hermes_messages',None)
            after=data.get('phone_after')
            if after is not None and (isinstance(after,bool) or after not in self.PHONE_AFTER):raise ValueError('Choose 5, 10, 30 or 60 minutes.')
            if 'phone' in data:
                if data['phone'] is True:
                    home=hm.gateway(self.agent_environment(choice))['home']
                    if not home:raise ValueError("Set up Hermes messages first, so Hermes knows your chat.")
                    self.preferences['phone_notices']={'on':True,'platform':home,'since':time.time()}
                else:self.preferences.pop('phone_notices',None)
            if after is not None and self.preferences.get('phone_notices'):self.preferences['phone_notices']['after']=after*60
            self.save_preferences()
        if data.get('chats'):threading.Thread(target=self.check_hermes_messages,daemon=True,name='aura-hermes-messages').start()
        return self.hermes_messages_status()

    def check_hermes_messages(self):
        """Bring your new phone conversations into the chosen business, each once, with one bell note. Conversations
        from anyone else stay in Add existing, named by sender. Reads Hermes's records only; no AI request."""
        import workspace_hermes_messages as hm
        if not self.hermes_check_lock.acquire(blocking=False):return
        try:
            with self.lock:setting=dict(self.preferences.get('hermes_messages') or {})
            bid=setting.get('business');choice=self.native_choice('hermes')
            if not bid or not choice or setting.get('workspace')!=self.workspace_path:return
            found=hm.conversations(self.agent_environment(choice),setting.get('since',0))
            with self.lock:
                chats={c.get('native_id'):c for c in self.preferences['chats'] if c.get('agent')=='hermes'}
                seen=set(self.preferences.get('hermes_seen',[]));tries=self.preferences.setdefault('hermes_tries',{})
                for c in found:  # chats added by hand earlier also say where they came from
                    if c['id'] in chats and not chats[c['id']].get('gateway'):chats[c['id']]['gateway']=c['from'];self.save_preferences()
            for c in reversed(found):
                if c['id'] in chats or c['id'] in seen:continue
                if c['yours']:
                    try:added=self.native_chats(bid,'hermes',c['id'],add=True)
                    except (OSError,ValueError,subprocess.SubprocessError):
                        with self.lock:
                            tries[c['id']]=tries.get(c['id'],0)+1  # a conversation Hermes can't export is left to Add existing
                            if tries[c['id']]<3:self.save_preferences();continue
                        added=None
                    with self.lock:
                        chat=next((x for x in self.preferences['chats'] if added and x['id']==added['id']),None)
                        if chat:chat.update(gateway=c['from'],gateway_marker=hm.marker(self.agent_environment(choice),c['id']))
                with self.lock:
                    self.preferences['hermes_seen']=[*self.preferences.get('hermes_seen',[]),c['id']][-500:];tries.pop(c['id'],None);self.save_preferences()
                if c['yours'] and chat:self.notify(bid,chat['id'],f"New chat from {c['from']}: {chat.get('title') or 'Hermes conversation'}",kind='phone_chat')
        finally:self.hermes_check_lock.release()

    def phone_line(self,item):
        """The one line a bell item becomes on the phone, or '' when it isn't one of the three kinds worth it."""
        kind=item.get('kind');chat=next((c for c in self.preferences['chats'] if c['id']==item.get('chat_id')),None) if item.get('chat_id') else None
        title=(chat or {}).get('title') or item.get('title') or ''
        if not kind and item.get('status')=='complete':label='Finished'
        elif not kind and item.get('status')=='error':label='Stopped with a problem'
        elif kind=='input':label='Waiting for you'
        elif kind in {'app_problem','service','task_problem'}:label='Problem';title=item.get('title') or title
        elif kind=='app_signin':label='Sign in needed';title=item.get('title') or title
        elif kind in {'limit','task_limit'}:label='Plan limit';title=item.get('title') or title  # says what happened and what's next
        else:return ''
        try:name=json.loads((workspace_root()/'instances'/item['business_id']/'context/business.json').read_text(encoding='utf-8')).get('name')
        except (OSError,ValueError,KeyError,TypeError):name=''
        return f"AURA{' · '+name if name else ''}: {label}{' · '+title if title else ''}"

    def send_phone_notices(self):
        """While you're away from AURA, send what finished, is waiting for you or hit a problem after you left, to your
        own chat, once each. A few at a time, the rest as one line. A send that fails is tried again a few minutes later."""
        import workspace_hermes_messages as hm
        if not self.phone_lock.acquire(blocking=False):return  # a slow send is still going
        try:
            with self.lock:setting=dict(self.preferences.get('phone_notices') or {})
            left=getattr(self,'ui_active_at',0)
            if not setting.get('on') or time.time()-left<setting.get('after',self.PHONE_AWAY):return
            if time.time()<getattr(self,'phone_retry_at',0):return  # after a failed send, wait a few minutes, not 15 seconds
            choice=self.native_choice('hermes')
            if not choice:return
            now=time.time()
            with self.lock:
                due=[([n],line) for n in self.preferences['notification_items'] if not n.get('phone') and not n.get('read') and max(setting.get('since',now),left)<n.get('at',0)<=now-30
                     and now-n.get('at',0)<6*3600 for line in [self.phone_line(n)] if line]
            if len(due)>3:due=[*due[:2],([n for items,_ in due[2:] for n in items],f'AURA: {len(due)-2} more updates. Open AURA to see them.')]
            argv=self.interactive_command('hermes',choice);env=self.agent_environment(choice)
            for items,line in due:
                problem=hm.send(argv,env,setting.get('platform','telegram'),line)
                with self.lock:
                    # A send that ran out of time may have arrived: try once more, then stop, so at worst it comes twice.
                    retrying=problem==hm.TIMED_OUT and not all(n.get('phone_timed_out') for n in items)
                    if not problem or problem==hm.TIMED_OUT and not retrying:
                        for n in items:n['phone']=True
                    elif retrying:
                        for n in items:n['phone_timed_out']=True
                    saved=self.preferences.get('phone_notices')
                    if saved:saved['problem']='' if retrying else problem  # "check your phone" only once AURA stops trying
                    self.save_preferences()
                if problem:self.phone_retry_at=time.time()+300;break
        finally:self.phone_lock.release()

    def hermes_answering(self,chat):
        """A phone conversation Hermes is answering right now takes one message at a time."""
        import workspace_hermes_messages as hm
        choice=self.native_choice('hermes')
        return bool(choice and chat.get('gateway') and hm.answering(self.agent_environment(choice),chat.get('native_id')))
