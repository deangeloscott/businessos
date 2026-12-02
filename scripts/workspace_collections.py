"""Maintained results and dated reports, shared by native producers, CLI and UI."""
import argparse
import copy
import json
import sys
from datetime import datetime,timezone
from pathlib import Path
from _common import workspace_root,workspace_scope,object_index,organization_transaction,write_json_atomic,now,storage_ref
import workspace_projects as projects

KEPT_CHECKS=50  # the most recent checks kept per collection; older ones fall off the front

MAX_BYTES=32*1024*1024
SOURCE_COPIES={'quotes','full'}
# Findings: what the watched things add up to. Superseded findings stay as history.
FINDING_ORDER={'contradicted':0,'supported':1,'active':1,'candidate':2,'stale':3,'superseded':5,'archived':6}


def timestamp(value):
    if value is None or value=='':return None
    if not isinstance(value,str):raise ValueError('Use a date, time, and timezone.')
    try:v=datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError:raise ValueError('Use a date, time, and timezone.') from None
    if v.tzinfo is None:raise ValueError('Include the timezone for this date.')
    return v.astimezone(timezone.utc)


def string(value,label,limit=2000,empty=False):
    if not isinstance(value,str) or len(value)>limit or not empty and not value.strip():raise ValueError(f'Enter a valid {label}.')
    return value.strip()


def path(bid,ident):
    if not isinstance(ident,str) or not __import__('re').fullmatch(r'col_[a-f0-9]{20}',ident):raise ValueError('Choose a valid saved collection.')
    p=workspace_root()/'attachments'/bid/'collections'/(ident+'.json')
    if not p.resolve().is_relative_to(workspace_root().resolve()/'attachments'/bid):raise ValueError('Keep collections inside the workspace. Link external datasets as files instead.')
    return p


def read(bid,ident):
    projects.check_business(bid);p=path(bid,ident)
    if not p.is_file():raise ValueError('This collection is unavailable in the selected workspace.')
    if p.is_symlink() or not p.resolve().is_relative_to(workspace_root().resolve()/'attachments'/bid):raise ValueError('Reconnect the original collection file before editing.')
    try:d=json.loads(p.read_text(encoding='utf-8'))
    except (ValueError,UnicodeError):raise ValueError('This collection file could not be read. The original file was kept; restore a history copy or correct its JSON.') from None
    if not isinstance(d,dict) or d.get('format')!=1 or d.get('business_id')!=bid or d.get('id')!=ident:raise ValueError('This collection needs attention. The original file was kept.')
    if not all(isinstance(d.get(k),t) for k,t in [('items',list),('feedback',dict),('checks',list),('receipts',dict)]):raise ValueError('This collection needs attention. The original file was kept.')
    return d


def revision(d):return projects.digest(d)


def expected(d,data):
    if data.get('revision')!=revision(d):raise ValueError('This collection changed. Read its current version before saving; your changes have not been applied.')


def asset(bid,ident):
    return next((o for o,p in object_index(bid).values() if o['object_type']=='Asset' and ((o.get('extensions') or {}).get('businessos',{}).get('collection') or {}).get('id')==ident),None)


def persist(bid,d,before=None):
    from remember import remember
    from workspace_history import capture
    p=path(bid,d['id']);encoded=json.dumps(d,ensure_ascii=False,indent=2).encode()
    if len(encoded)>MAX_BYTES:raise ValueError('This collection is large. Split it by purpose or keep the larger dataset in its native tool and link it here.')
    previous=p.read_bytes() if p.exists() else None
    if previous:capture(p,bid,'Before collection change',previous)
    original=asset(bid,d['id']);bos=copy.deepcopy((original or {}).get('extensions') or {})
    bos.setdefault('businessos',{})['collection']={'id':d['id'],'mode':d['mode']}
    bos['businessos'].setdefault('work',{})['project_refs']=d.get('project_refs',[])
    if d.get('producer'):bos['businessos']['work']['producer']=d['producer']
    content={'asset_type':'collection' if d['mode']=='collection' else 'report_series','business_role':d['name'],
             'location_reference':p.relative_to(workspace_root()).as_posix(),'version':str(d['version']),'status':'active','extensions':bos}
    try:
        write_json_atomic(p,d)
        remember(bid,{'objects':[{**({'object_ref':original['id']} if original else {'object_type':'Asset'}),'content':content}]})
    except Exception:
        if previous is not None:p.write_bytes(previous)
        elif p.exists():p.unlink()
        raise
    return {'id':d['id'],'revision':revision(d),'version':d['version'],'asset_id':(asset(bid,d['id']) or {})['id']}


def copies(value):
    if value not in SOURCE_COPIES:raise ValueError('Choose links and key quotes, or full copies.')
    return value


def linked(obj,ident):
    bos=((obj.get('extensions') or {}).get('businessos') or {}) if isinstance(obj.get('extensions'),dict) else {}
    refs=bos.get('collection_refs') if isinstance(bos,dict) else None
    return isinstance(refs,list) and ident in refs


def findings(bid,ident,limit=30,at=None):
    """Findings and source memory linked to a watch: what its things add up to, newest evidence first within each status."""
    from workspace_lifecycle import archived
    at=at or datetime.now(timezone.utc);rows=[];sources=[];objects=[]
    for obj,where in object_index(bid).values():
        if archived(obj) or not linked(obj,ident):continue
        if obj.get('object_type')=='SourceProfile':
            sources.append({'id':obj['id'],'name':obj.get('display_name') or obj.get('subject_name') or obj.get('source_reference') or obj['id'],
                            'watch_status':obj.get('watch_status'),'last_checked_at':obj.get('last_checked_at')});continue
        if obj.get('object_type')!='Insight':continue
        bos=(obj.get('extensions') or {}).get('businessos') or {}
        objects.append(obj)
        links=[l for l in obj.get('evidence_links') or [] if isinstance(l,dict)]
        count=lambda kind:sum(l.get('relationship')==kind for l in links)
        review=bos.get('review_after')
        try:due=bool(review) and timestamp(review)<=at
        except ValueError:due=False
        rows.append({'id':obj['id'],'statement':str(obj.get('statement',''))[:800],'record':storage_ref(where),'status':obj.get('status'),'reviewed_at':obj.get('reviewed_at'),
                     'review_after':review,'needs_review':due,'updated_at':obj.get('updated_at'),'supersedes':bos.get('supersedes'),
                     'evidence':{'supports':count('supports')+count('derived_from'),'extends':count('extends'),'contradicts':count('contradicts')}})
    from workspace_search import replacement_refs
    replaced_by = replacement_refs(objects, [r['id'] for r in rows if r['status']=='superseded'])
    for row in rows:
        successors = replaced_by.get(row['id'], [])
        if len(successors) == 1:
            row['superseded_by'] = successors[0]['object_ref']
        elif successors:
            row['replacement_refs'] = successors
    current=[r for r in rows if r['status'] not in {'superseded','archived'}]
    current.sort(key=lambda r:str(r.get('updated_at') or ''),reverse=True);current.sort(key=lambda r:FINDING_ORDER.get(r['status'],4))
    replaced=sorted([r for r in rows if r['status']=='superseded'],key=lambda r:r.get('updated_at') or '',reverse=True)
    return {'findings':current[:limit],'findings_total':len(current),'challenged':sum(r['status']=='contradicted' for r in current),
            'needs_review':sum(r['needs_review'] for r in current),'replaced':replaced[:10],'replaced_total':len(replaced),'source_memory':sources[:20]}


def units(value):
    """What a field's numbers are in, from the producer: a currency code (USD) or words (reviews, out of 5, minutes).
    The interface shows "$7.50" or "4.5 out of 5" instead of a bare 7.5; nothing is inferred from field names."""
    if not isinstance(value,dict) or len(value)>100:raise ValueError('Give units as an object of field name to unit, like {"price":"USD"}.')
    return {string(k,'field name',120):string(v,'unit',40) for k,v in value.items()}


def references(value):
    if not isinstance(value,list) or len(value)>200:raise ValueError('Choose a bounded list of source references.')
    out=[]
    for ref in value:
        if isinstance(ref,str):ref={'reference':ref}
        if not isinstance(ref,dict):raise ValueError('Choose a valid source reference.')
        row={'reference':string(ref.get('reference'),'source reference',2000)}
        for k in ('published_at','data_as_of','last_checked_at'):
            if ref.get(k):timestamp(ref[k]);row[k]=ref[k]
        if ref.get('source_id'):row['source_id']=string(ref['source_id'],'source identity',500)
        if row not in out:out.append(row)
    return out


@organization_transaction
def create(bid,data):
    projects.check_business(bid);key=string(data.get('key'),'collection key',200)
    ident='col_'+projects.digest([bid,key])[:20];p=path(bid,ident)
    if p.exists():
        d=read(bid,ident)
        if d['name']!=data.get('name') or d['mode']!=data.get('mode','collection'):raise ValueError('This collection key already belongs to another result. Open it or choose another key.')
        return {'id':ident,'revision':revision(d),'asset_id':asset(bid,ident)['id'],'existing':True}
    mode=data.get('mode','collection')
    if mode not in {'collection','series'}:raise ValueError('Choose a maintained collection or dated reports.')
    context=projects.producer_context(bid)
    project_refs=[projects.find(bid,x)['id'] for x in data.get('project_refs',context.get('project_refs',[]))]
    d={'format':1,'id':ident,'business_id':bid,'key':key,'name':string(data.get('name'),'collection name',160),
       'mode':mode,'purpose':string(data.get('purpose',''),'purpose',2000,True),'project_refs':list(dict.fromkeys(project_refs)),
       'source_refs':references(data.get('source_refs',[])),'source_copies':copies(data.get('source_copies') or 'quotes'),'created_at':now(),'updated_at':now(),'version':1,
       'items':[],'feedback':{},'checks':[],'receipts':{}}
    if data.get('units'):d['units']=units(data['units'])
    if data.get('producer') or context:
        v=data.get('producer') or context
        if not isinstance(v,dict) or v.get('kind') not in {'chat','task','agent','session'}:raise ValueError('Choose a chat, task, or agent producer.')
        d['producer']={'kind':v['kind'],'id':string(v.get('id'),'producer identity',1000),**({'app':str(v['app'])[:80]} if v.get('app') else {})}
    return persist(bid,d)


@organization_transaction
def configure(bid,ident,data):
    d=read(bid,ident);expected(d,data)
    if 'name' in data:d['name']=string(data['name'],'collection name',160)
    if 'purpose' in data:d['purpose']=string(data['purpose'],'purpose',2000,True)
    if 'source_refs' in data:d['source_refs']=references(data['source_refs'])
    if 'source_copies' in data:d['source_copies']=copies(data['source_copies'])
    if 'units' in data:d['units']=units(data['units'] or {})
    if 'project_refs' in data:
        values=data['project_refs']
        if not isinstance(values,list) or len(values)>100:raise ValueError('Choose a bounded list of projects.')
        d['project_refs']=list(dict.fromkeys(projects.find(bid,p)['id'] for p in values))
    d['version']+=1;d['updated_at']=now();return persist(bid,d)


def material(item):return {k:item[k] for k in ('title','summary','fields','state','expires_at','review_after','supersedes','source_refs') if k in item}


def item_value(raw,before=None):
    if not isinstance(raw,dict):raise ValueError('Each result needs a stable identity and title.')
    ident=string(raw.get('id'),'item identity',500);old=before or {};item=copy.deepcopy(old)
    item['id']=ident
    for k,limit in [('title',500),('summary',12000)]:
        if k in raw:item[k]=string(raw[k],k,limit,k=='summary')
    if not item.get('title'):raise ValueError('Each result needs a title.')
    if 'fields' in raw:
        if not isinstance(raw['fields'],dict) or len(json.dumps(raw['fields']))>50000:raise ValueError('Keep each result bounded; link larger documents or native datasets.')
        item['fields']=raw['fields']
    for k in ('expires_at','review_after'):
        if k in raw:timestamp(raw[k]);item[k]=raw[k] or None
    if 'source_refs' in raw:item['source_refs']=references(raw['source_refs'])
    if 'state' in raw:
        if raw['state'] not in {'active','closed','superseded'}:raise ValueError('Choose Active, Closed, or Superseded.')
        item['state']=raw['state']
    item.setdefault('state','active')
    if 'supersedes' in raw:item['supersedes']=string(raw['supersedes'],'earlier result identity',500)
    if item.get('supersedes')==ident:raise ValueError('A result cannot replace itself.')
    # Checking a source again does not make its meaning a new finding.
    compare=lambda x:{**material(x),'source_refs':[{k:v for k,v in r.items() if k!='last_checked_at'} for r in x.get('source_refs',[])]}
    changed=compare(item)!=compare(old)
    significant=changed and raw.get('material_change',True) is not False
    if 'material_change' in raw and not isinstance(raw['material_change'],bool):raise ValueError('Material change must be true or false.')
    if significant:item['change_reason']=string(raw.get('change_reason') or ('New result' if not old else 'Saved details changed'),'change reason',1000)
    item.update(first_seen=old.get('first_seen') or now(),last_seen=now(),updated_at=now() if changed else old.get('updated_at',now()),
                attention_revision=old.get('attention_revision',0)+int(significant),revision=projects.digest(compare(item)))
    trail(item)
    return item,changed,significant


TRAIL_POINTS=26  # about six months of weekly checks


def trail(item):
    """Keep a short history of a result's numbers (rank, rating, reviews) for trends and rank changes.
    Not part of its meaning: it never creates a change to review."""
    values={k:v for k,v in (item.get('fields') or {}).items() if isinstance(v,(int,float)) and not isinstance(v,bool) and k not in {'latitude','longitude','lat','lng','lon'}}
    if not values:return
    points=list(item.get('trail',[]))
    recent=points and points[-1]['values']==values and (datetime.now(timezone.utc)-datetime.fromisoformat(points[-1]['at'].replace('Z','+00:00'))).total_seconds()<20*3600
    if not recent:points.append({'at':now(),'values':values})
    item['trail']=points[-TRAIL_POINTS:]


def coverage(data,doc):
    v=data.get('coverage') or {}
    if not isinstance(v,dict):raise ValueError('Coverage needs expected, checked, and failed source identities.')
    expected_sources=v.get('expected')
    configured=[r.get('source_id') or r['reference'] for r in doc.get('source_refs',[])]
    if expected_sources is None:expected_sources=configured
    checked=v.get('checked',[]);failed=v.get('failed',[])
    previous=(doc.get('checks') or [{}])[-1].get('coverage',{})
    deferred=v.get('deferred',previous.get('deferred',[]))
    for values in (expected_sources,checked,failed,deferred):
        if not isinstance(values,list) or len(values)>2000 or any(not isinstance(s,str) or not s or len(s)>2000 for s in values):raise ValueError('Coverage needs bounded source identities for expected, checked, and failed sources.')
    expected_sources=list(dict.fromkeys([*configured,*expected_sources]))
    complete=data.get('status')=='complete' and not deferred and bool(checked) and bool(expected_sources or v.get('scope')) and not failed and set(expected_sources)<=set(checked)
    status='complete' if complete else 'failed' if data.get('status')=='failed' else 'partial' if checked else 'unknown'
    return {'status':status,'expected':list(dict.fromkeys(expected_sources)),'checked':list(dict.fromkeys(checked)),
            'deferred':list(dict.fromkeys(deferred)),'failed':list(dict.fromkeys(failed)),'scope':str(v.get('scope',''))[:1000],'basis':'Producer-reported checks; not independent factual verification.'}


@organization_transaction
def apply(bid,ident,data):
    d=read(bid,ident);run_id=string(data.get('run_id'),'native run or request identity',500)
    payload_hash=projects.digest({k:v for k,v in data.items() if k!='revision'})
    prior=d['receipts'].get(run_id)
    if prior:
        if prior['payload_hash']!=payload_hash:raise ValueError('This run identity was already used for different results. Read the current collection before retrying.')
        return {**prior,'replayed':True,'revision':revision(d)}
    expected(d,data);values=data.get('items',[])
    if not isinstance(values,list) or len(values)>2000:raise ValueError('Submit up to 2,000 results per update.')
    index={i['id']:i for i in d['items']};seen=set();changes=[]
    for raw in values:
        if not isinstance(raw,dict) or raw.get('id') in seen:raise ValueError('Submit each result identity once per update.')
        seen.add(raw.get('id'));old=index.get(raw.get('id'));item,changed,significant=item_value(raw,old)
        index[item['id']]=item
        if d['mode']=='series' and old and changed and not (data.get('amend') is True and raw.get('change_reason')):
            raise ValueError('Keep dated reports as separate installments. Use a new item identity, or explicitly amend this report with a reason.')
        if significant:
            kind='new' if old is None else 'closed' if item['state']=='closed' and old.get('state')!='closed' else 'changed'
            changes.append({'id':item['id'],'title':item['title'],'kind':kind,'reason':str(raw.get('change_reason') or ('New result' if old is None else 'Saved details changed'))[:1000]})
        if item.get('supersedes'):
            previous=index.get(item['supersedes'])
            if not previous:raise ValueError('Choose an existing result to replace. Nothing has been saved.')
            if previous['state']!='superseded':
                previous.update(state='superseded',superseded_by=item['id'],updated_at=now(),attention_revision=previous.get('attention_revision',0)+1)
                previous['revision']=projects.digest(material(previous));changes.append({'id':previous['id'],'title':previous['title'],'kind':'superseded','reason':'Replaced by '+item['title']})
    order=data.get('order',[])
    if not isinstance(order,list) or any(not isinstance(i,str) or i not in index for i in order) or len(set(order))!=len(order):raise ValueError('Order must contain distinct saved result identities.')
    for item in index.values():
        seen_chain=set();cursor=item
        while cursor.get('supersedes'):
            if cursor['id'] in seen_chain:raise ValueError('Replacement links cannot form a cycle.')
            seen_chain.add(cursor['id']);cursor=index[cursor['supersedes']]
    cov=coverage(data,d);d['items']=[index[i] for i in order]+[v for k,v in index.items() if k not in set(order)];d['version']+=1;d['updated_at']=now()
    if 'upkeep' in data and not isinstance(data['upkeep'],bool):raise ValueError('Upkeep must be true or false.')
    check={'run_id':run_id,'at':now(),'coverage':cov,'changes':changes[:250],'change_count':len(changes),
           'no_change_verified':cov['status']=='complete' and not changes,'changes_truncated':len(changes)>250}
    if data.get('upkeep'):check['upkeep']=True;d['last_upkeep_at']=check['at']
    # The chat, task or agent AURA started this work in, when AURA started it. Nothing is asked of the AI for this.
    by=projects.producer_context(bid)
    if by:check['by']={k:by[k] for k in ('kind','id','app') if k in by}
    d['checks']=(d['checks']+[check])[-KEPT_CHECKS:]
    receipt={'run_id':run_id,'payload_hash':payload_hash,'version':d['version'],'coverage':cov,'changes':changes[:250],'change_count':len(changes),'no_change_verified':check['no_change_verified']}
    d['receipts'][run_id]=receipt;d['receipts']=dict(list(d['receipts'].items())[-500:])
    saved=persist(bid,d)
    return {**receipt,**saved,'replayed':False}


def effective(item,feedback,at=None):
    # A shallow copy: every change below replaces a value rather than editing one in place, so the stored item is untouched.
    at=at or datetime.now(timezone.utc);row=dict(item);f=feedback.get(item['id'],{});overrides=f.get('correction',{})
    row['reported']={k:item.get(k) for k in overrides}
    for k,v in overrides.items():row[k]={**row.get(k,{}),**v} if k=='fields' else v
    baseline=f.get('correction_reported',{})
    def differs(k,v):
        if k=='fields':return any(item.get(k,{}).get(field)!=baseline.get(k,{}).get(field) and item.get(k,{}).get(field)!=value for field,value in v.items())
        return item.get(k)!=baseline.get(k) and item.get(k)!=v
    row['corrected']=bool(overrides);row['correction_conflict']=any(differs(k,v) for k,v in overrides.items())
    row['correction_note']=f.get('correction_note','')
    expired=bool(timestamp(row.get('expires_at')) and timestamp(row['expires_at'])<=at)
    row['display_state']='expired' if expired and row.get('state')=='active' else row.get('state','active')
    row['needs_review']=bool(timestamp(row.get('review_after')) and timestamp(row['review_after'])<=at)
    row['disposition']=f.get('disposition','');row['saved']=f.get('saved',False)
    row['snoozed']=bool(timestamp(f.get('snoozed_until')) and timestamp(f['snoozed_until'])>at)
    row['changed_since_handled']=bool(f.get('attention_basis') is not None and item.get('attention_revision',0)>f['attention_basis'])
    row['hidden']=row['snoozed'] or row['disposition']=='dismissed' and not row['changed_since_handled']
    return row


@organization_transaction
def feedback(bid,ident,data):
    d=read(bid,ident);expected(d,data);item=next((i for i in d['items'] if i['id']==data.get('item_id')),None)
    if not item:raise ValueError('This result is no longer available.')
    f=d['feedback'].setdefault(item['id'],{});action=data.get('action')
    if action in {'dismiss','acknowledge','restore'}:
        f['disposition']={'dismiss':'dismissed','acknowledge':'acknowledged','restore':''}[action];f['attention_basis']=item.get('attention_revision',0)
        if action=='restore':f.pop('snoozed_until',None)
    elif action=='save':f['saved']=not f.get('saved',False)
    elif action=='snooze':timestamp(data.get('until'));f['snoozed_until']=data.get('until')
    elif action=='correct':
        correction=data.get('correction')
        if not isinstance(correction,dict) or not correction or set(correction)-{'title','summary','fields','expires_at','review_after'}:raise ValueError('Correct the title, summary, fields, or dates.')
        item_value({**item,**correction},item)
        old=f.get('correction',{});merged={**old,**correction}
        if 'fields' in correction:merged['fields']={**old.get('fields',{}),**correction['fields']}
        baseline=f.get('correction_reported',{}).copy()
        for k in correction:
            baseline[k]={**baseline.get(k,{}),**{field:item.get(k,{}).get(field) for field in correction[k]}} if k=='fields' else item.get(k)
        f['correction']=merged;f['correction_reported']=baseline;f['correction_note']=string(data.get('note') or 'User correction','correction note',2000)
    elif action=='clear-correction':f.pop('correction',None);f.pop('correction_note',None)
    else:raise ValueError('Choose a result action.')
    f['at']=now();d['version']+=1;d['updated_at']=now();return persist(bid,d)


def check_summary(c):
    if not c:return None
    cov=c['coverage'];missing=sorted(set(cov['expected'])-set(cov['checked']))
    return {**{k:c[k] for k in ('run_id','at','change_count','no_change_verified')},'upkeep':bool(c.get('upkeep')),'changes':c.get('changes',[])[:20],
            'coverage':{'status':cov['status'],'checked':len(cov['checked']),'expected':len(cov['expected']),
                        'deferred':cov.get('deferred',[]),'failed':cov['failed'][:10],'missing':missing[:10],'scope':cov.get('scope',''),'basis':cov['basis']}}


def select(d,view='current',q='',at=None):
    """The results a view shows, with feedback applied. Shared by the list, map, chart and board."""
    if view not in {'current','all','saved','handled','review','changes'}:raise ValueError('Choose Current, Changes, Saved, Review, Handled, or All.')
    needle=str(q).casefold();rows=[effective(i,d['feedback'],at) for i in d['items']]
    if view=='current':rows=[r for r in rows if r['display_state']=='active' and not r['hidden']]
    elif view=='saved':rows=[r for r in rows if r['saved']]
    elif view=='handled':rows=[r for r in rows if r['hidden'] or r['disposition']=='acknowledged' or r['display_state']!='active']
    elif view=='review':rows=[r for r in rows if r['needs_review'] or r['correction_conflict']]
    elif view=='changes':
        rows=[r for r in rows if not r['hidden'] and (r['changed_since_handled'] or r['disposition']!='acknowledged')]
    if needle:rows=[r for r in rows if needle in json.dumps({k:r.get(k) for k in ('title','summary','fields','source_refs')},ensure_ascii=False).casefold()]
    return rows


def sharing_preview(bid,ident,item_id='',query=''):
    """A readable snapshot of current values, independent of UI pagination."""
    d=read(bid,ident)
    if item_id:
        item=next((i for i in d['items'] if i['id']==item_id),None)
        if not item:raise ValueError('This result is no longer available.')
        rows=[effective(item,d['feedback'])]
    else:
        rows=select(d,'saved',query)
        if not rows:raise ValueError('No saved results match this selection.')
    blocks=[]
    for row in rows:
        lines=[row['title']]
        if row.get('summary'):lines.append(row['summary'])
        for field,value in row.get('fields',{}).items():
            lines.append(field.replace('_',' ')+': '+(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False)))
        if row.get('expires_at'):lines.append('Deadline: '+row['expires_at'])
        if row['display_state']!='active':lines.append('Status: '+row['display_state'])
        if row['correction_conflict']:lines.append('The source differs from a saved correction.')
        for source in row.get('source_refs',[]):
            ref=source['reference']
            if ref.lower().startswith(('https://','http://')):
                dates=[label+source[k] for k,label in [('data_as_of','as of '),('last_checked_at','checked ')] if source.get(k)]
                lines.append(ref+(' ('+', '.join(dates)+')' if dates else ''))
        blocks.append('\n'.join(lines))
    header=(d['name']+'\n' if not item_id else '')+'Snapshot as of '+now().split('T')[0]+' (UTC)'
    return {'text':header+'\n\n'+'\n\n'.join(blocks),'count':len(rows)}


def show(bid,ident,q='',view='current',offset=0,limit=50,at=None,item_id='',history=False):
    d=read(bid,ident)
    if item_id:
        selected=next((effective(i,d['feedback'],at) for i in d['items'] if i['id']==item_id),None)
        if not selected:raise ValueError('This result is unavailable. Refresh the collection.')
        return {'item':selected,'revision':revision(d),'collection_id':d['id'],'units':d.get('units',{})}
    from workspace_views import shapes
    rows=select(d,view,q,at)
    offset=max(0,int(offset));limit=max(1,min(100,int(limit)))
    def compact(r):
        return {**{k:v for k,v in r.items() if k not in {'fields','reported','summary','source_refs','correction_note','trail'}},'summary':r.get('summary','')[:800],
                'fields':{k:(v if isinstance(v,(bool,int,float)) or v is None else str(v)[:200]) for k,v in list(r.get('fields',{}).items())[:6]},'excerpt':True,
                'source_count':len(r.get('source_refs') or []),'checked_at':max((s.get('last_checked_at') or '' for s in r.get('source_refs') or []),default='')}
    return {**{k:d[k] for k in ('id','name','mode','purpose','project_refs','version','producer','last_upkeep_at','units') if k in d},'source_copies':d.get('source_copies','quotes'),'revision':revision(d),
            **findings(bid,ident,at=at),
            'items':[compact(r) for r in rows[offset:offset+limit]],'total':len(rows),'offset':offset,'limit':limit,'latest_check':check_summary(d['checks'][-1]) if d['checks'] else None,
            'history':[check_summary(c) for c in reversed(d['checks'])] if history else [],'history_count':len(d['checks']),
            'views':shapes(effective(i,d['feedback'],at) for i in d['items']),
            'asset_id':(asset(bid,ident) or {}).get('id'),'location':str(path(bid,ident)),'search_scope':'Saved collection text and fields; linked file bodies and native-only data are not searched.'}


def brief(result,chars=280):
    """What a scheduled run needs from its collection, in fewer tokens: every current finding (shortened, with the
    path to its full record), counts instead of replaced findings, and no interface-only details."""
    cut=lambda text:text if len(text)<=chars else text[:chars].rstrip()+'…'
    out={k:v for k,v in result.items() if k not in {'views','location','search_scope','history','replaced','asset_id'}}
    out['items']=[{**{k:item[k] for k in ('id','title','fields','display_state','disposition','source_count','checked_at','updated_at','change_reason') if item.get(k) not in (None,'',{},False)},
                   'summary':cut(item.get('summary',''))} for item in result.get('items',[])]
    out['findings']=[{**{k:v for k,v in f.items() if v not in (None,'',False)},'statement':cut(f['statement'])} for f in result.get('findings',[])]
    out['findings_note']='Statements are shortened; read a finding\'s record file when its full text matters.'
    return out


def inventory(bid,project='', *, documents=None, index=None):
    from workspace_lifecycle import archived
    out=[]
    p=projects.find(bid,project) if project else {};linked={r['id'] for r in p.get('members',[])};excluded={r['id'] for r in p.get('excluded_members',[])}
    for obj,p in (index if index is not None else object_index(bid)).values():
        info=((obj.get('extensions') or {}).get('businessos',{}).get('collection') or {})
        if obj['object_type']!='Asset' or not info.get('id') or archived(obj):continue
        if project and (obj['id'] in excluded or info['id'] in excluded or project not in ((obj.get('extensions') or {}).get('businessos',{}).get('work') or {}).get('project_refs',[]) and not linked.intersection({obj['id'],info['id']})):continue
        try:
            d=read(bid,info['id']);rows=[effective(i,d['feedback']) for i in d['items']]
            if documents is not None:documents[d['id']] = d
            out.append({'id':d['id'],'name':d['name'],'mode':d['mode'],'asset_id':obj['id'],'project_refs':d.get('project_refs',[]),'source_copies':d.get('source_copies','quotes'),
                        'current_count':sum(r['display_state']=='active' and not r['hidden'] for r in rows),'latest_check':check_summary(d['checks'][-1]) if d['checks'] else None})
        except (OSError,ValueError):out.append({'id':info['id'],'name':obj.get('business_role','Saved collection'),'unavailable':True})
    return {'items':out}


def instructions(bid,ident):
    from _common import PRODUCT_ROOT
    d=read(bid,ident)
    argv=[sys.executable,str(PRODUCT_ROOT/'scripts/workspace_collections.py'),'show','--workspace',str(workspace_root()),'--business-id',bid,'--id',ident,'--limit','5']
    copies_note=('Keep a full copy or snapshot of each source a finding relies on. ' if d.get('source_copies')=='full' else
                 'Keep each source as a stable link with the exact short quotes that support the finding; keep a full copy only when a source is fragile (likely to change or disappear). ')
    return ('\n\n[Aura results]\nCollection: '+ident+'. '+d['purpose']+'\n'+
            'Read the current collection, its findings and its latest check by executing this argument list (each string is a separate argument): '+json.dumps(argv)+'. '+
            'Keep what is known current instead of piling up results: revisit links in latest_check.coverage.deferred first, then ask sources for what is new since the last check. Carry unread links forward in coverage.deferred on each apply, triage cheaply, read only what matters within a sensible budget, '+
            'then fold it into the linked findings (support, challenge, extend or replace them) and add a finding only when it is genuinely new. Most runs change nothing; that is fine. '+
            copies_note+'When upkeep is due (about monthly), recheck findings past their review date and mark that run with "upkeep": true. '+
            'Use the helper apply action with JSON on standard input (--input -), the current revision, stable result identities, '+
            'and a stable native run identity reused on retries. Report only sources actually checked in coverage; a failed or missing source is not evidence that an opportunity disappeared. '+
            ('Keep dated reports as separate item identities. ' if d['mode']=='series' else 'Update the current entries; preserve user feedback and keep source dates distinct from report time. ')+
            'Explain material changes and avoid repeating unchanged findings as alerts. '+
            'When results are places, include an address field and, when known, numeric latitude and longitude fields (plus rank when the order matters, yours: true for the business itself, an area GeoJSON polygon for a territory, or radius_km for a service area) so they can be shown on a map. '+
            'Use actual native scheduling and tools normally. Method: '+str(PRODUCT_ROOT/'core/policies/keeping-knowledge-current.md')+'. Helper examples: '+str(PRODUCT_ROOT/'docs/projects-and-results.md')+'.\n[/Aura results]')


def main():
    p=argparse.ArgumentParser(description=__doc__,epilog='To read one: list --search <name>, then show --id <id>.');p.add_argument('action',choices=['list','create','show','apply','feedback','configure','instructions']);p.add_argument('--business-id',required=True);p.add_argument('--workspace',type=Path,default=workspace_root());p.add_argument('--id');p.add_argument('--input',default='{}');p.add_argument('--search',default='');p.add_argument('--view',default='current');p.add_argument('--offset',type=int,default=0);p.add_argument('--limit',type=int,default=50);p.add_argument('--item',default='');p.add_argument('--history',action='store_true');p.add_argument('--full',action='store_true',help='Show findings and interface details in full; the default show view is enough to read findings')
    a=p.parse_args()
    with workspace_scope(a.workspace):
        data=json.loads(__import__('sys').stdin.read() if a.input=='-' else a.input)
        result=inventory(a.business_id) if a.action=='list' else {'instructions':instructions(a.business_id,a.id).strip()} if a.action=='instructions' else (lambda r:r if a.full or a.item or a.history else brief(r))(show(a.business_id,a.id,a.search,a.view,a.offset,a.limit,item_id=a.item,history=a.history)) if a.action=='show' else create(a.business_id,data) if a.action=='create' else apply(a.business_id,a.id,data) if a.action=='apply' else configure(a.business_id,a.id,data) if a.action=='configure' else feedback(a.business_id,a.id,data)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    try:main()
    except (ValueError,OSError) as e:raise SystemExit(str(e))
