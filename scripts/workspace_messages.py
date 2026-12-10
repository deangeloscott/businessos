"""Explicit follow-up messages for connections without their own exposed queue. Machine-local chat state only."""
import copy
import time
import json
import re
import hashlib
from _common import new_id,workspace_scope


def submit(app,bid,data):
    """A durable receipt prevents an uncertain native acknowledgement from becoming a duplicate send."""
    text=data.get('text');delivery=data.get('delivery','now');client_id=data.get('client_id')
    if not isinstance(text,str) or not text.strip() or len(text)>1024*1024:raise ValueError('Enter a message of up to 1 million characters.')
    if delivery not in {'now','queue','interrupt'}:raise ValueError('Choose when to send this message.')
    if not isinstance(client_id,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{8,80}',client_id):raise ValueError('This message needs a delivery receipt. Refresh AURA and try again.')
    with app.lock:
        job=app.find_job(data.get('job_id'),bid)
        if job.get('chat_id')!=data.get('chat_id'):raise ValueError('Choose the current chat.')
        chat=next(c for c in app.preferences['chats'] if c['id']==job['chat_id'] and c['business_id']==bid)
        receipts=chat.setdefault('message_receipts',{})
        if client_id in receipts:
            prior=dict(receipts[client_id]);message=next((m for m in job.get('messages',[]) if m.get('client_id')==client_id),None)
            if message:prior['message']=message
            if prior.get('queue_id'):prior['queue']=[{k:v for k,v in r.items() if k!='basis'} for r in chat.get('queued_messages',[])]
            return prior
        for key in list(receipts)[:-99]:receipts.pop(key,None)
        if job['status']!='working':raise ValueError('This request has ended. Send a new message instead.')
        execution=app.executions.get(job['id'])
        if not execution or execution.interrupt_requested:raise ValueError('This request is stopping. Wait for it to finish.')
        files=data.get('files') or [];refs=data.get('references') or []
        if not isinstance(files,list) or any(not isinstance(p,str) for p in files) or not isinstance(refs,list):raise ValueError('Choose valid context references.')
        import workspace_context
        from workspace_native_requests import attachments
        context=workspace_context.resolve(app,bid,[*refs,*[{'kind':'file','id':p} for p in files]])
        images=attachments(context['references'],execution.native_kind)
        wire=(context['text']+'\n\n' if context['text'] and not text.lstrip().startswith('/') else '')+text
        send=execution.follow_up if delivery=='queue' else execution.steer
        if not getattr(execution,'protocol_ready',False):send=None
        if delivery=='interrupt' or delivery=='queue' and not send:
            row=enqueue(app,bid,chat,job,app.connections.redact(text),[],context['references'],client_id,delivery=='interrupt')
            result={'status':'queued','queue':[{k:v for k,v in r.items() if k!='basis'} for r in chat['queued_messages']]}
            receipts[client_id]={'status':'queued','queue_id':row['id']};app.save_preferences()
            if delivery!='interrupt':return result
        elif not send:raise ValueError('This app cannot accept an immediate update. Choose After reply.')
        else:
            message={'role':'user','text':app.connections.redact(text),'at':time.time(),'request_id':job['id'],'native_update':True,
                     'delivery':delivery,'delivery_status':'unconfirmed','files':files,'references':json.loads(app.connections.redact(json.dumps(context['references']))),'client_id':client_id}
            if delivery=='queue':message['native_queue_id']=hashlib.sha256(wire.encode()).hexdigest()
            result={'status':'unconfirmed','message':message};receipts[client_id]={'status':'unconfirmed'}
            job.setdefault('messages',[]).append(message)
            path=app.chat_display_path(chat['id']);shown=json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
            insert=next((i for i,r in enumerate(shown) if r.get('request_id')==job['id'] and r.get('role')=='assistant'),len(shown))
            shown.insert(insert,message)
            from _common import write_json_atomic
            write_json_atomic(path,shown);app.save_preferences()
        for key in list(receipts)[:-100]:receipts.pop(key,None)
    if delivery=='interrupt':
        app.stop_chat(bid,job['id']);return result
    try:
        if delivery=='queue':ack=send(wire,images,client_id=client_id)
        else:ack=send(wire,images)
    except (OSError,ValueError):
        result['note']='Delivery was not confirmed. Check the native conversation before sending this message again.'
    else:
        result['status']='queued' if delivery=='queue' else 'sent';message['delivery_status']=result['status']
        if isinstance(ack,dict) and ack.get('queue_id'):message['native_queue_id']=ack['queue_id']
    with app.lock:
        shown=json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
        for row in shown:
            if row.get('client_id')==client_id:row.update(message)
        receipts[client_id]={k:v for k,v in result.items() if k!='message'}
        write_json_atomic(path,shown);app.save_preferences()
    return result


def basis(app,chat):
    value={k:copy.deepcopy(chat.get(k)) for k in ('agent','connection','model','effort','account_id','permission_mode','project','goal_id','context_refs','workspace')}
    value['permission_default']=app.preferences.get('harness_permissions',{}).get(chat.get('agent'),'native')
    if chat.get('agent')=='codex':
        import workspace_accounts
        value['codex_account']=next((a['id'] for a in workspace_accounts.load()['accounts'] if a['app']=='codex' and a.get('active')),None)
    return value


def enqueue(app,bid,chat,job,text,files,references,client_id,interrupt=False):
    rows=chat.setdefault('queued_messages',[])
    prior=next((r for r in rows if r.get('client_id')==client_id),None) if client_id else None
    if prior:return prior
    if len(rows)>=20:raise ValueError('This chat already has 20 queued messages. Send or remove one first.')
    row={'id':new_id(18),'client_id':client_id,'text':text,'files':files,'references':references,
         'created':time.time(),'after':job['id'],'status':'waiting','interrupt':interrupt,'basis':basis(app,chat)}
    rows.append(row);app.save_preferences();job['queued_messages']=copy.deepcopy(rows);job['queue_dispatch_pending']=True
    return row


def flush(app,bid,chat_id,finished=None,manual=False):
    """Dispatch once after confirmed completion. Errors, restarts, stops and changed destinations retain the draft."""
    with app.lock:
        chat=next((c for c in app.preferences['chats'] if c['id']==chat_id and c['business_id']==bid),None)
        if not chat or chat.get('archived'):return
        rows=chat.get('queued_messages') or []
        if not rows:return
        row=rows[0]
        if row.get('status')=='sending':return
        if not manual and row.get('status')!='waiting':return
        if any(j.get('chat_id')==chat_id and j.get('status')=='working' for j in app.running_jobs(None)):return
        if not manual:
            if not finished or row.get('after')!=finished['id']:return
            acceptable=finished['status']=='complete' or row.get('interrupt') and finished['status']=='stopped' and chat.get('agent')!='hermes'
            if not acceptable:
                row.update(status='paused',note='Work stopped or needs attention. This message has not been sent.');app.save_preferences();return
            if row.get('basis')!=basis(app,chat):
                row.update(status='paused',note='The app, account, model, goal or permissions changed. Review before sending.');app.save_preferences();return
        row.update(status='sending');app.save_preferences()
        try:
            with workspace_scope(chat.get('workspace') or app.workspace_path):
                started=app.start_chat(bid,row['text'],None,chat_id=chat_id,files=row.get('files'),references=row.get('references'))
        except Exception:
            # The run may have started before its receipt failed. Never replay this entry automatically.
            row.update(status='paused',note='Sending could not be confirmed. Check the chat before sending again.');app.save_preferences();return
        rows.remove(row)
        for following in rows:
            following['after']=started['id'];following['basis']=basis(app,chat)
        app.save_preferences()
        if finished:finished['queued_messages']=[]
        started['queued_messages']=copy.deepcopy(rows)
        if rows:started['queue_dispatch_pending']=True


def change(app,bid,chat_id,ident,action):
    with app.lock:
        chat=next((c for c in app.preferences['chats'] if c['id']==chat_id and c['business_id']==bid),None)
        if not chat:raise ValueError('Choose a chat in this workspace.')
        row=next((r for r in chat.get('queued_messages',[]) if r['id']==ident),None)
        if not row:raise ValueError('This message is no longer queued.')
        if row['status']=='sending' and action!='remove':raise ValueError('Sending was not confirmed. Check the native chat before sending again. You can remove this local entry.')
        if action=='remove':chat['queued_messages'].remove(row);app.save_preferences()
        elif action!='send':raise ValueError('Choose a queued message action.')
    if action=='send':
        if chat['queued_messages'][0]['id']!=ident:raise ValueError('Send the first queued message first, or remove it.')
        flush(app,bid,chat_id,manual=True)
    return {'items':[{k:v for k,v in r.items() if k not in {'basis'}} for r in chat.get('queued_messages',[])]}


def remove_native(app,bid,data):
    import hashlib
    with app.lock:
        job=app.find_job(data.get('job_id'),bid)
        if job.get('chat_id')!=data.get('chat_id'):raise ValueError('Choose this native chat.')
        execution=app.executions.get(job['id'])
        if not execution or not execution.queue_remove:raise ValueError('Manage this queue in its native app.')
        matches=[t for t in getattr(execution,'native_queue_raw',{}).get('followUp',[]) if (hashlib.sha256(t.encode()).hexdigest() if isinstance(t,str) else t.get('id'))==data.get('id')]
        if len(matches)!=1:raise ValueError('This message is no longer uniquely queued. Check the native conversation.')
        remove=execution.queue_remove;text=matches[0] if isinstance(matches[0],str) else matches[0]['id']
    remove(text)
    with app.lock:
        path=app.chat_display_path(job['chat_id']);shown=json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
        for row in [*job.get('messages',[]),*shown]:
            if row.get('native_queue_id')==data['id']:
                row['delivery_status']='removed'
        from _common import write_json_atomic
        write_json_atomic(path,shown)
    return {'removed':True,'id':data['id']}
