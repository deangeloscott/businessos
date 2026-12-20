"""Maintained results and dated reports, shared by native producers, CLI and UI."""
import argparse
import re
import copy
import json
import sys
from datetime import datetime,timezone
from pathlib import Path
from _common import workspace_root,workspace_scope,object_index,index_snapshot,organization_transaction,write_json_atomic,now,storage_ref
import workspace_projects as projects

KEPT_CHECKS=50  # the most recent checks kept in the collection itself; older ones move to its archive
ARCHIVE_AFTER_DAYS=365  # closed or replaced results untouched this long move to the archive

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
    if not ident:raise ValueError('Name the collection with --id (list shows them; create makes one and returns its id).')
    if not isinstance(ident,str) or not re.fullmatch(r'col_[a-f0-9]{20}',ident):raise ValueError('Choose a valid saved collection.')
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


def archive_path(bid,ident,year):return path(bid,ident).parent/'archive'/f'{ident}.{year}.json'


def archived_files(bid,ident):
    folder=path(bid,ident).parent/'archive'
    return sorted(folder.glob(f'{ident}.*.json'),reverse=True) if folder.is_dir() else []


def read_archive(bid,ident,year):
    p=archive_path(bid,ident,year)
    try:a=json.loads(p.read_text(encoding='utf-8')) if p.is_file() else None
    except (ValueError,UnicodeError):raise ValueError(f'The {year} archive of this collection could not be read. The original file was kept.') from None
    return a if isinstance(a,dict) else {'format':1,'collection_id':ident,'year':year,'items':[],'feedback':{},'checks':[]}


def archive_old(bid,d):
    """A collection keeps growing for years without its own file growing with it: results closed or replaced more than a
    year ago, and checks beyond the most recent ones, move to a yearly archive beside it. Nothing is deleted; an archived
    result still opens by its identity."""
    cutoff=datetime.now(timezone.utc).timestamp()-ARCHIVE_AFTER_DAYS*86400;moving={}
    placed={r for x in (d.get('outline') or {}).get('sections') or [] for r in x['refs']}
    def year(value):
        try:return timestamp(value).year
        except (ValueError,TypeError):return datetime.now(timezone.utc).year
    keep=[]
    for item in d['items']:
        try:old=timestamp(item.get('updated_at') or item.get('last_seen')).timestamp()<cutoff
        except (ValueError,TypeError):old=False
        if item.get('state') in {'closed','superseded'} and old and item['id'] not in placed:moving.setdefault(year(item.get('updated_at')),{'items':[],'checks':[]})['items'].append(item)
        else:keep.append(item)
    for check in d['checks'][:-KEPT_CHECKS] if len(d['checks'])>KEPT_CHECKS else []:moving.setdefault(year(check.get('at')),{'items':[],'checks':[]})['checks'].append(check)
    if not moving:return
    for y,part in moving.items():
        a=read_archive(bid,d['id'],y);ids={i['id'] for i in a['items']};runs={c.get('run_id') for c in a['checks']}
        a['items']+=[i for i in part['items'] if i['id'] not in ids]
        a['feedback'].update({i['id']:d['feedback'][i['id']] for i in part['items'] if i['id'] in d['feedback']})
        a['checks']+=[c for c in part['checks'] if c.get('run_id') not in runs]
        archive_path(bid,d['id'],y).parent.mkdir(parents=True,exist_ok=True);write_json_atomic(archive_path(bid,d['id'],y),a)
    gone={i['id'] for part in moving.values() for i in part['items']}
    d['items']=keep;d['feedback']={k:v for k,v in d['feedback'].items() if k not in gone}
    if len(d['checks'])>KEPT_CHECKS:d['checks']=d['checks'][-KEPT_CHECKS:]
    d['archived']={'results':d.get('archived',{}).get('results',0)+len(gone),'files':[f.name for f in archived_files(bid,d['id'])]}


def persist(bid,d,before=None):
    from remember import remember
    from workspace_history import capture
    archive_old(bid,d)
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


def source_ids(obj,index):
    """The distinct saved sources standing behind a finding's support: sources it links directly, and the sources of the
    observations it links. Two observations from one paper are one source."""
    found=set()
    for link in obj.get('evidence_links') or []:
        if not isinstance(link,dict) or link.get('relationship') not in {'supports','derived_from','extends'}:continue
        target=(index.get(link.get('ref')) or (None,))[0]
        if not isinstance(target,dict) or target.get('object_type')=='Insight':continue  # another finding is a connection, not a source
        if target.get('object_type')=='SourceRecord':found.add(target['id'])
        else:found.update(r for r in target.get('source_refs') or [] if isinstance(r,str))
    return found


def origin(source):
    """Where a saved source really comes from: the original it repeats, when the run recorded one, else its own address."""
    ev=((source or {}).get('extensions') or {}).get('businessos_evidence') or {}
    return str(ev.get('original_reference') or (source or {}).get('source_reference') or (source or {}).get('id') or '').strip().rstrip('/').lower()


def origins(obj,index):
    """The distinct origins behind a finding's support: copies of one press release or paper count once."""
    return {origin((index.get(ref) or (None,))[0]) or ref for ref in source_ids(obj,index)}


def who(producer):
    """An app's name, or where AURA ran the work: enough to tell one writer or checker from another."""
    if not isinstance(producer,dict):return ''
    app=str(producer.get('app') or {'chat':'a chat in AURA','task':'a scheduled task','agent':'an agent'}.get(producer.get('kind'),'') or '')
    person=str(producer.get('person') or '')
    return f'{person} in {app}' if person and app else person or app


def findings(bid,ident,limit=30,at=None):
    """Findings and source memory linked to a watch: what its things add up to, newest evidence first within each status."""
    from workspace_lifecycle import archived
    at=at or datetime.now(timezone.utc);rows=[];sources=[];objects=[];documents=[]
    index=object_index(bid)
    # How many other findings each finding links to or is linked from: the connections a person can follow.
    is_finding=lambda ref:((index.get(ref) or ({},))[0] or {}).get('object_type')=='Insight'
    ties={}
    for o,_ in index.values():
        if o.get('object_type')!='Insight':continue
        for l in o.get('evidence_links') or []:
            if isinstance(l,dict) and is_finding(l.get('ref')) and l['ref']!=o['id']:ties[o['id']]=ties.get(o['id'],0)+1;ties[l['ref']]=ties.get(l['ref'],0)+1
    for obj,where in index.values():
        if archived(obj) or not linked(obj,ident):continue
        if obj.get('object_type')=='Asset':
            # Documents written for this collection, such as a foundations briefing, open from it.
            documents.append({'id':obj['id'],'title':str(obj.get('business_role') or obj.get('title') or obj['id'])[:200],'location':obj.get('location_reference'),'updated_at':obj.get('updated_at')});continue
        if obj.get('object_type')=='SourceProfile':
            sources.append({'id':obj['id'],'name':obj.get('display_name') or obj.get('subject_name') or obj.get('source_reference') or obj['id'],
                            'watch_status':obj.get('watch_status'),'last_checked_at':obj.get('last_checked_at')});continue
        if obj.get('object_type')!='Insight':continue
        bos=(obj.get('extensions') or {}).get('businessos') or {}
        objects.append(obj)
        links=[l for l in obj.get('evidence_links') or [] if isinstance(l,dict) and ((index.get(l.get('ref')) or ({},))[0] or {}).get('object_type')!='Insight']
        count=lambda kind:sum(l.get('relationship')==kind for l in links)
        review=bos.get('review_after')
        try:due=bool(review) and timestamp(review)<=at
        except ValueError:due=False
        rows.append({'id':obj['id'],'title':headline(obj),'statement':str(obj.get('statement',''))[:800],'record':storage_ref(where),'status':obj.get('status'),'reviewed_at':obj.get('reviewed_at'),
                     'review_after':review,'needs_review':due,'updated_at':obj.get('updated_at'),'supersedes':bos.get('supersedes'),**({'kind':bos['kind']} if bos.get('kind') else {}),
                     'evidence':{'supports':count('supports')+count('derived_from'),'extends':count('extends'),'contradicts':count('contradicts')},
                     # Who wrote it and who last checked it, so a recheck can favour findings no other app has checked.
                     **({'made_by':who(made)} if (made:=(bos.get('work') or {}).get('producer')) else {}),
                     **({'checked_by':who(bos['reviewed_by'])} if bos.get('reviewed_by') else {}),
                     **({'reworded_by':who(bos['changed_by']) or 'unknown'} if bos.get('changed_by') else {}),
                     'sources':len(origins(obj,index)),'connections':ties.get(obj['id'],0),
                     # Researched for this collection, or linked in from another field it was researched for.
                     **({'linked_from':(bos.get('collection_refs') or [None])[0]} if (bos.get('collection_refs') or [ident])[0]!=ident else {})})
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
            'needs_review':sum(r['needs_review'] for r in current),'replaced':replaced[:10],'replaced_total':len(replaced),'source_memory':sources[:20],
            'documents':sorted(documents,key=lambda r:str(r.get('updated_at') or ''),reverse=True)[:12]}


def headline(obj,limit=140):
    """A finding's one-line headline: its title, or the start of its statement when it has none."""
    saved=(((obj.get('extensions') or {}).get('businessos')) or {}).get('title') if isinstance(obj.get('extensions'),dict) else None
    for title in (saved,obj.get('title')):
        if isinstance(title,str) and title.strip():return title.strip()
    text=' '.join(str(obj.get('statement') or '').split())
    first=text.split('. ')[0].split(': ')[0]
    text=first if 12<=len(first)<=limit else text
    return text if len(text)<=limit else text[:limit].rstrip()+'…'


OUTLINE_SECTIONS=15


def _known_refs(bid,d):
    return {i['id'] for i in d['items']}|{o['id'] for o,_ in object_index(bid).values() if o.get('object_type')=='Insight'}


def archived_results(bid,ident):
    for f in archived_files(bid,ident):
        year=f.name.split('.')[-2]
        archive=read_archive(bid,ident,year)
        for row in archive['items']:yield row,archive.get('feedback',{}),year


def result_by_id(bid,d,item,at=None):
    for row in d['items']:
        if row['id']==item:return effective(row,d['feedback'],at)
    for row,feedback,year in archived_results(bid,d['id']):
        if row['id']==item:return {**effective(row,feedback,at),'archived':year}


def outside_row(bid,ref,cache=None):
    """A result kept in another collection, written "<collection id>/<result id>": a thing keeps one home, and other
    collections show it from their outlines and findings point at it, without copies that drift apart."""
    if not isinstance(ref,str) or not ref.startswith('col_') or '/' not in ref:return None,None
    ident,item=ref.split('/',1);cache=cache if cache is not None else {}
    if ident not in cache:
        try:cache[ident]=read(bid,ident)
        except (OSError,ValueError):cache[ident]=None
    d=cache[ident];row=result_by_id(bid,d,item) if d else None
    return (d,row) if row else (None,None)


CADENCES=('day','week','month','quarter','year')


def set_cadence(d,value):
    """How often the collection should be checked and why. Earlier advice stays with its dates, so a change of pace
    (a burst of new work, a quiet field) shows when and why it happened."""
    old=d.get('cadence')
    if value in (None,{}):
        if old:d['cadence_history']=(d.get('cadence_history',[])+[{**d.pop('cadence'),'until':now()}])[-10:]
        return
    if not isinstance(value,dict) or value.get('every') not in CADENCES:raise ValueError('Say how often to check it as {"every": "day", "week", "month", "quarter" or "year", "reason": "why"}. Nothing has been saved.')
    reason=string(value.get('reason',''),'reason for how often to check it',500).strip()
    if old and old['every']==value['every']:
        if old.get('reason')!=reason:d['cadence']={**old,'reason':reason}
        return
    if old:d['cadence_history']=(d.get('cadence_history',[])+[{**old,'until':now()}])[-10:]
    d['cadence']={'every':value['every'],'reason':reason,'since':now()}


def outline_value(bid,d,value):
    """A collection's own map: a short overview and a few sections in reading order, each with a short introduction and
    the findings and results it holds. Optional; a small collection needs none. Placement lives here, so a finding linked
    to several collections can sit in each one's outline without being copied."""
    if value is None or value=={}:return None
    if not isinstance(value,dict):raise ValueError('Give the outline as an overview and a list of sections.')
    sections=value.get('sections',[])
    if not isinstance(sections,list) or len(sections)>OUTLINE_SECTIONS:raise ValueError(f'Keep the outline to {OUTLINE_SECTIONS} sections or fewer.')
    known=_known_refs(bid,d);out=[];ids=set();unknown=[];cache={}
    exists=lambda r:r in known or outside_row(bid,r,cache)[1] is not None
    before=d.get('outline') or {};prior=before.get('sections') or []
    # Entries already in the outline that have since gone (archived, forgotten) drop out quietly; new ones must exist.
    earlier={r for x in prior for r in x['refs']}
    for section in sections:
        if not isinstance(section,dict):raise ValueError('Each section needs a name.')
        name=string(section.get('name'),'section name',120).strip()
        # A section sent without its refs keeps what it holds, so rewriting an introduction never empties a section.
        old=next((x for x in prior if x['id']==section.get('id')),None) or next((x for x in prior if x['name'].casefold()==name.casefold()),None)
        sid=string(section.get('id') or (old or {}).get('id') or 'sec_'+projects.digest([name.casefold()])[:10],'section identity',60).strip()
        if sid in ids:raise ValueError('Give each section its own name.')
        ids.add(sid);refs=section['refs'] if 'refs' in section else list((old or {}).get('refs') or [])
        if not isinstance(refs,list) or len(refs)>500 or any(not isinstance(r,str) for r in refs):raise ValueError("List each section's findings and results by their identities.")
        unknown+=[r for r in refs if r not in earlier and not exists(r)]
        out.append({'id':sid,'name':name,'intro':string(section.get('intro',''),'section introduction',2000,True).strip(),'refs':[r for r in dict.fromkeys(refs) if exists(r)]})
    if unknown:raise ValueError('These are not saved findings or results of this collection (a result kept in another collection is written "<collection id>/<result id>"): '+', '.join(unknown[:5])+('…' if len(unknown)>5 else '')+'. Nothing has been saved.')
    value_out={'overview':string(value.get('overview',''),'overview',2000,True).strip(),'sections':out}
    # The outline is the collection's readable page: when its words change, it says when and, if given, why.
    words=lambda o:[o.get('overview',''),[(x['name'],x.get('intro','')) for x in o.get('sections') or []]]
    changed=words(before)!=words(value_out);note=string(value.get('note',''),'note on what changed',300,True).strip()
    value_out['updated_at']=now() if changed or not before.get('updated_at') else before['updated_at']
    if changed and note:value_out['note']=note
    elif not changed and before.get('note'):value_out['note']=before['note']
    return value_out


def place(bid,d,moves):
    """Move findings or results into one outline section each (by section identity or name); an empty section unplaces."""
    if not isinstance(moves,list) or len(moves)>500:raise ValueError('Place findings and results as a list of {"ref", "section"}.')
    sections=(d.get('outline') or {}).get('sections') or []
    if moves and not sections:raise ValueError('This collection has no outline yet. Suggest one to the person, then save it with configure. Nothing has been saved.')
    known=_known_refs(bid,d) if moves else set();cache={}
    for move in moves:
        if not isinstance(move,dict) or not isinstance(move.get('ref'),str):raise ValueError('Place each finding or result as {"ref", "section"}.')
        if move['ref'] not in known and outside_row(bid,move['ref'],cache)[1] is None:raise ValueError(f"{move['ref']} is not a saved finding or result of this collection. Nothing has been saved.")
        target=str(move.get('section') or '').strip()
        chosen=next((x for x in sections if target and target in {x['id'],x['name']}),None)
        if target and not chosen:raise ValueError(f'Choose one of these sections for {move["ref"]}: '+', '.join(x['name'] for x in sections)+'. Nothing has been saved.')
        for x in sections:
            if move['ref'] in x['refs'] and x is not chosen:x['refs'].remove(move['ref'])
        if chosen and move['ref'] not in chosen['refs']:chosen['refs'].append(move['ref'])


def placements(d):
    """Which outline sections each finding or result sits in."""
    out={}
    for x in (d.get('outline') or {}).get('sections') or []:
        for ref in x['refs']:out.setdefault(ref,[]).append(x['name'])
    return out


def _url(value):
    """One form for the same web address, so a result and a finding that cite the same page meet."""
    from urllib.parse import urlsplit
    text=str(value or '').strip()
    if not text.lower().startswith(('http://','https://')):return text.casefold()
    parts=urlsplit(text);host=parts.netloc.lower().removeprefix('www.')
    return host+parts.path.rstrip('/')+('?'+parts.query if parts.query else '')


def cited_sources(bid,index=None):
    """Each finding's cited sources (web addresses or references), through its evidence notes and saved sources."""
    index=index if index is not None else object_index(bid);objects={o['id']:o for o,_ in index.values()};out={}
    def sources(ref,depth=0):
        o=objects.get(ref)
        if not o or depth>2:return set()
        if o.get('object_type')=='SourceRecord':return {_url(o.get('source_reference'))} if o.get('source_reference') else set()
        if o.get('object_type')=='Observation':return set().union(set(),*(sources(r,depth+1) for r in o.get('source_refs') or []))
        return set()
    for o in objects.values():
        if o.get('object_type')=='Insight' and o.get('status')!='archived':
            urls=set().union(set(),*(sources(l.get('ref')) for l in o.get('evidence_links') or [] if isinstance(l,dict)))
            urls.discard('')
            if urls:out[o['id']]=urls
    return out


def _documents(bid,index):
    from workspace_lifecycle import archived
    out={}
    for obj,_ in index.values():
        info=((obj.get('extensions') or {}).get('businessos',{}).get('collection') or {})
        if obj.get('object_type')!='Asset' or not info.get('id') or archived(obj):continue
        try:out[info['id']]=read(bid,info['id'])
        except (OSError,ValueError):continue
    return out


def finding_context(bid,ref):
    """Where a finding or result sits and what it connects to, so it is never a dead end: the collections and sections
    that hold it, its neighbours there, and other findings and results that rest on the same sources (where a correction
    may also belong)."""
    index=object_index(bid);objects={o['id']:o for o,_ in index.values()};documents=_documents(bid,index);cited=cited_sources(bid,index)
    mine=set(cited.get(ref,set()));places=[];neighbours=[];shared=[];seen=set()
    target=objects.get(ref);refs=set(((target or {}).get('extensions') or {}).get('businessos',{}).get('collection_refs') or []) if target else set()
    subjects=[]
    for subject in (target or {}).get('subject_refs') or []:
        if not isinstance(subject,str) or subject.partition('/')[0] not in documents:continue
        home,result=outside_row(bid,subject,documents)
        if result:subjects.append({'kind':'result','ref':subject,'collection_id':home['id'],'collection':home['name'],
                                   'id':result['id'],'title':result['title'],'state':result['state']})
    homes={d['id']+'/'+ref for d in documents.values() if any(i['id']==ref for i in d['items'])}
    for d in documents.values():
        item=next((i for i in d['items'] if i['id']==ref),None)
        if item:mine|={_url(s.get('reference')) for s in item.get('source_refs') or []}
        sections=[x for x in (d.get('outline') or {}).get('sections') or [] if ref in x['refs'] or homes&set(x['refs'])]
        if not (item or d['id'] in refs or sections):continue
        places.append({'collection_id':d['id'],'collection':d['name'],'revision':revision(d),'sections':[x['name'] for x in sections],
                       'outline':[{'id':x['id'],'name':x['name']} for x in (d.get('outline') or {}).get('sections') or []]})
        for x in sections:
            for other in x['refs']:
                if other==ref or other in seen:continue
                o=objects.get(other);i=next((i for i in d['items'] if i['id']==other),None)
                if o and o.get('status') not in {'superseded','archived'}:neighbours.append({'kind':'finding','id':other,'title':headline(o),'status':o.get('status'),'section':x['name'],'collection_id':d['id']});seen.add(other)
                elif i and i.get('state')!='superseded':neighbours.append({'kind':'result','id':other,'title':effective(i,d['feedback'])['title'],'section':x['name'],'collection_id':d['id']});seen.add(other)
    mine.discard('')
    if mine:
        for other,urls in cited.items():
            if other!=ref and urls&mine and objects[other].get('status') not in {'superseded','archived'}:
                shared.append({'kind':'finding','id':other,'title':headline(objects[other]),'status':objects[other].get('status'),'shared':len(urls&mine)})
        for d in documents.values():
            for item in d['items']:
                urls={_url(s.get('reference')) for s in item.get('source_refs') or []}
                if item['id']!=ref and urls&mine and item.get('state')!='superseded':
                    shared.append({'kind':'result','id':item['id'],'collection_id':d['id'],'collection':d['name'],'title':effective(item,d['feedback'])['title'],'shared':len(urls&mine)})
    shared.sort(key=lambda r:-r['shared'])
    # Findings it links to, and findings that link to it: the web of ideas, read in both directions.
    live=lambda o:o and o.get('object_type')=='Insight' and o.get('status') not in {'superseded','archived'}
    linked=[{'direction':'to','relationship':l.get('relationship'),'id':l['ref'],'title':headline(objects[l['ref']])}
            for l in (target or {}).get('evidence_links') or [] if isinstance(l,dict) and live(objects.get(l.get('ref')))]
    linked+=[{'direction':'from','relationship':l.get('relationship'),'id':o['id'],'title':headline(o)} for o in objects.values() if o['id']!=ref and live(o)
             for l in o.get('evidence_links') or [] if isinstance(l,dict) and l.get('ref')==ref]
    return {'ref':ref,'places':places,'neighbours':neighbours[:12],'shared_sources':shared[:10],'linked_findings':linked[:20],
            'subjects':subjects,'used_by':dependent_assets(index,{ref}).get(ref,[])}


def related_findings(bid,d,limit=10,q=''):
    """Suggest project neighbours by actual links, common subjects and sources, then shared words."""
    from workspace_lifecycle import archived
    from _lexical import tokens,document_frequency,weighted_overlap
    mine=set(d.get('project_refs') or [])
    if not mine:return []
    index=object_index(bid);others=set();rows=[]
    for obj,_ in index.values():
        info=((obj.get('extensions') or {}).get('businessos',{}).get('collection') or {})
        if obj.get('object_type')=='Asset' and info.get('id') and info['id']!=d['id'] and mine&set(((obj.get('extensions') or {}).get('businessos',{}).get('work') or {}).get('project_refs',[])):others.add(info['id'])
    if not others:return []
    own=set();subjects={d['id']+'/'+i['id'] for i in d['items']};links=set();candidates=[]
    def targets(obj):return {l.get('ref') for l in obj.get('evidence_links',[]) if isinstance(l,dict) and l.get('ref')}
    for obj,_ in index.values():
        if obj.get('object_type')!='Insight' or archived(obj) or obj.get('status') in {'superseded','archived'}:continue
        refs=set(((obj.get('extensions') or {}).get('businessos') or {}).get('collection_refs') or [])
        if d['id'] in refs:
            own.add(obj['id']);links.update(targets(obj));subjects.update(obj.get('subject_refs') or [])
        elif refs&others:candidates.append({'obj':obj,'title':headline(obj)})
    words=tokens(q or d['name']+' '+d.get('purpose',''))
    freq=document_frequency(candidates,('title',))
    for row in candidates:
        obj=row['obj'];refs=targets(obj)
        direct=obj['id'] in links or bool(refs&own)
        shared=bool(subjects.intersection(obj.get('subject_refs') or []))
        score,matched=weighted_overlap(words,row['title'],freq,len(candidates))
        if not (direct or shared or refs&links or matched and len(matched)>=min(2,len(words))):continue
        rows.append(((direct,shared,len(refs&links),score),{'id':obj['id'],'title':row['title'],'status':obj.get('status')}))
    return [r for _,r in sorted(rows,key=lambda pair:pair[0],reverse=True)[:limit]]


def source_dates(d):
    """When each of the collection's own sources was last checked, so runs can rotate the ones checked least recently."""
    out=[]
    for source in d.get('source_refs') or []:
        name=source.get('source_id') or source['reference']
        last=next((c['at'] for c in reversed(d['checks']) if name in ((c.get('coverage') or {}).get('checked') or [])),None)
        out.append({'source':name,'last_checked':last})
    return out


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
    saved=persist(bid,d)
    # What makes a collection stay useful, said at the moment it is made, by whichever app made it.
    saved['next']=('Save each thing it tracks as one of its results (apply). Build its map of where to look (source_refs with configure: the people or organizations themselves, research and data, '
                   'releases, news, the community). Put any deadline, due or closing date in a result\'s expires_at so AURA reminds the person. '
                   'Say how often to check it ("cadence" in configure). Then keep it current: if the person asked for that, set up its scheduled check '
                   'where it runs with the app closed (workspace_os_schedules.py create --collection <this id>, which adds the method and links it), '
                   'and say when it runs; if they did not ask, offer to. The collection\'s page also offers "Keep this up to date". A cadence nothing runs keeps nothing current.')
    return saved


@organization_transaction
def configure(bid,ident,data):
    d=read(bid,ident);expected(d,data)
    if 'name' in data:d['name']=string(data['name'],'collection name',160)
    if 'purpose' in data:d['purpose']=string(data['purpose'],'purpose',2000,True)
    if 'source_refs' in data:d['source_refs']=references(data['source_refs'])
    if 'source_copies' in data:d['source_copies']=copies(data['source_copies'])
    if 'outline' in data:
        value=outline_value(bid,d,data['outline'])
        if value:d['outline']=value
        else:d.pop('outline',None)
    if 'place' in data:place(bid,d,data['place'])
    if 'cadence' in data:set_cadence(d,data['cadence'])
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
    if 'replace_fields' in raw and (not isinstance(raw['replace_fields'],bool) or 'fields' not in raw):
        raise ValueError('To replace all fields, supply fields and set replace_fields to true.')
    if 'fields' in raw:
        if not isinstance(raw['fields'],dict):raise ValueError('Give fields as an object.')
        fields={} if raw.get('replace_fields') else dict(old.get('fields') or {})
        fields.update(raw['fields'])
        if len(json.dumps(fields))>50000:raise ValueError('Keep each result bounded; link larger documents or native datasets.')
        item['fields']=fields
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


def source_key(doc):
    """Match a mapped source by its ID or its page. A host alone cannot stand in for all its pages."""
    aliases={}
    for source in doc.get('source_refs',[]):
        ref=source['reference']
        key=source.get('source_id') or ref
        aliases[_url(ref)]=key
        aliases[key]=key
    return lambda ref:aliases.get(ref) or aliases.get(_url(ref),ref)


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
    key=source_key(doc)
    expected_sources,checked,failed=[list(dict.fromkeys(map(key,values))) for values in ([*configured,*expected_sources],checked,failed)]
    complete=data.get('status')=='complete' and not deferred and bool(checked) and bool(expected_sources or v.get('scope')) and not failed and set(expected_sources)<=set(checked)
    status='complete' if complete else 'failed' if data.get('status')=='failed' else 'partial' if checked else 'unknown'
    return {'status':status,'expected':list(dict.fromkeys(expected_sources)),'checked':list(dict.fromkeys(checked)),
            'deferred':list(dict.fromkeys(deferred)),'failed':list(dict.fromkeys(failed)),'scope':str(v.get('scope',''))[:1000],'basis':'Producer-reported checks; not independent factual verification.'}


@organization_transaction
def apply(bid,ident,data):
    d=read(bid,ident);run_id=string(data.get('run_id'),'native run or request identity',500)
    def response(receipt):
        # Put reusable refs on the reply, without enlarging the stored history or changing the run hash.
        changes=[{**c,'ref':ident+'/'+c['id']} if 'id' in c else c for c in receipt.get('changes',[])]
        return {**receipt,'changes':changes}
    payload_hash=projects.digest({k:v for k,v in data.items() if k!='revision'})
    prior=d['receipts'].get(run_id)
    if prior:
        if prior['payload_hash']!=payload_hash:raise ValueError('This run identity was already used for different results. Read the current collection before retrying.')
        return {**response(prior),'replayed':True,'revision':revision(d)}
    expected(d,data);values=data.get('items',[])
    if not isinstance(values,list) or len(values)>2000:raise ValueError('Submit up to 2,000 results per update.')
    index={i['id']:i for i in d['items']};seen=set();changes=[]
    for raw in values:
        item_id=string(raw.get('id') if isinstance(raw,dict) else None,'item identity',500)
        if item_id in seen:raise ValueError('Submit each result identity once per update.')
        seen.add(item_id);old=index.get(item_id);item,changed,significant=item_value(raw,old)
        index[item['id']]=item
        if d['mode']=='series' and old and changed and not (data.get('amend') is True and raw.get('change_reason')):
            raise ValueError('Keep dated reports as separate installments. Use a new item identity, or explicitly amend this report with a reason.')
        if significant:
            kind='new' if old is None else 'closed' if item['state']=='closed' and old.get('state')!='closed' else 'changed'
            changes.append({'id':item['id'],'title':item['title'],'kind':kind,'reason':str(raw.get('change_reason') or ('New result' if old is None else 'Saved details changed'))[:1000]})
        if item.get('supersedes'):
            previous=index.get(item['supersedes'])
            if not previous and old and old.get('supersedes')==item['supersedes']:continue  # already archived
            if not previous:raise ValueError('Choose an existing result to replace. Nothing has been saved.')
            if previous['state']!='superseded':
                previous.update(state='superseded',superseded_by=item['id'],updated_at=now(),attention_revision=previous.get('attention_revision',0)+1)
                previous['revision']=projects.digest(material(previous));changes.append({'id':previous['id'],'title':previous['title'],'kind':'superseded','reason':'Replaced by '+item['title']})
    new_ids=seen-{i['id'] for i in d['items']}
    if new_ids:
        for row,_,_ in archived_results(bid,ident):
            if row['id'] in new_ids:raise ValueError(f"Result {row['id']} is archived. Use a new identity to keep existing links intact.")
    order=data.get('order',[])
    if not isinstance(order,list) or any(not isinstance(i,str) or i not in index for i in order) or len(set(order))!=len(order):raise ValueError('Order must contain distinct saved result identities.')
    for item in index.values():
        seen_chain=set();cursor=item
        while cursor.get('supersedes') in index:  # an older predecessor may already be archived
            if cursor['id'] in seen_chain:raise ValueError('Replacement links cannot form a cycle.')
            seen_chain.add(cursor['id']);cursor=index[cursor['supersedes']]
    cov=coverage(data,d);d['items']=[index[i] for i in order]+[v for k,v in index.items() if k not in set(order)];d['version']+=1;d['updated_at']=now()
    if 'remaining' in data:
        d['remaining']=string(data['remaining'],'remaining work',2000,True)
    # A run keeps the collection's readable page and its pace current in the same update as its results.
    if 'outline' in data:
        value=outline_value(bid,d,data['outline'])
        if value:d['outline']=value
        else:d.pop('outline',None)
    if 'place' in data:place(bid,d,data['place'])
    if 'cadence' in data:set_cadence(d,data['cadence'])
    if 'upkeep' in data and not isinstance(data['upkeep'],bool):raise ValueError('Upkeep must be true or false.')
    # Findings this collection holds that were added or changed since its last check count as this run's changes too,
    # so a week that moved what is known never looks like a quiet one. Nothing is asked of the AI for this.
    since=d['checks'][-1]['at'] if d['checks'] else d.get('created_at','');item_changes=len(changes)
    # What each finding says (statement, status, evidence, what it replaces), compared with the last check that kept
    # it: a new headline or placement is not a change in what is known. Without an earlier record, only new findings count.
    from workspace_lifecycle import archived
    seen=next((c['findings_seen'] for c in reversed(d['checks']) if isinstance(c.get('findings_seen'),dict)),None);current={}
    records=object_index(bid)
    for obj,_ in records.values():
        if obj.get('object_type')!='Insight' or archived(obj) or not linked(obj,ident):continue
        current[obj['id']]=projects.digest([obj.get('statement'),obj.get('status'),sorted((l.get('ref'),l.get('relationship')) for l in obj.get('evidence_links') or [] if isinstance(l,dict)),
                                            ((obj.get('extensions') or {}).get('businessos') or {}).get('supersedes')])[:16]
        new=obj['id'] not in seen if seen is not None else str(obj.get('created_at') or '')>since
        if new or seen is not None and seen.get(obj['id'])!=current[obj['id']]:
            changes.append({'finding':obj['id'],'title':headline(obj),'kind':'finding','reason':('New finding' if new else 'Finding updated')+(' · '+str(obj.get('status')) if obj.get('status') else '')})
    check={'run_id':run_id,'at':now(),'coverage':cov,'changes':changes[:250],'change_count':len(changes),
           'no_change_verified':cov['status']=='complete' and not changes,'changes_truncated':len(changes)>250}
    if data.get('upkeep'):check['upkeep']=True;d['last_upkeep_at']=check['at']
    # The chat, task or agent AURA started this work in, when AURA started it. Nothing is asked of the AI for this.
    by=projects.producer_context(bid)
    if by:check['by']={k:by[k] for k in ('kind','id','app','run_id') if k in by}
    # An edit that checked no source and changed no result (a placement, a quiet correction) is not a check: it keeps
    # the last real check as the latest, with its coverage and unread links. Finding changes then count in the next one.
    amended=next((c for c in reversed(d['checks']) if c.get('run_id')==data.get('amends')),None) if data.get('amends') else None
    if data.get('amends') and amended is None:raise ValueError('"amends" names a run this collection has no check for. Send the run ID of the check you are correcting.')
    if amended is not None:
        # A run adding to its own check afterwards (a coverage correction, or places it hadn't swept yet) adds to that
        # check, instead of becoming the latest check and hiding the run's real changes from anything that reads the
        # latest one (a digest, a person).
        held=amended['coverage']
        key=source_key(d)
        merged={k:list(map(key,held.get(k,[])))+cov[k] for k in ('expected','checked','failed')}
        # The latest attempt wins. Keep the original per-run receipts as history.
        merged['checked']=[v for v in merged['checked'] if v not in cov['failed']]
        merged['failed']=[v for v in merged['failed'] if v not in cov['checked'] or v in cov['failed']]
        for k in merged:merged[k]=list(dict.fromkeys(merged[k]))
        merged['deferred']=cov['deferred'] if 'deferred' in data.get('coverage',{}) else held.get('deferred',[])
        merged['scope']=cov.get('scope') or held.get('scope','')
        cov=amended['coverage']=coverage({'coverage':merged,'status':data.get('status',held['status'])},d)
        if changes and amended is d['checks'][-1]:
            for earlier in d['checks']:earlier.pop('findings_seen',None)
            amended['findings_seen']=current
        amended['changes']=(amended.get('changes',[])+changes)[:250];amended['change_count']=amended.get('change_count',0)+len(changes)
        amended['changes_truncated']=amended['change_count']>len(amended['changes'])
        amended['no_change_verified']=check['no_change_verified']=cov['status']=='complete' and not amended['change_count']
        amended.setdefault('amended_by',[]).append({'run_id':run_id,'at':check['at'],'change_count':len(changes)})
    elif cov['checked'] or cov['failed'] or item_changes or data.get('upkeep') or cov['status']=='failed' or not d['checks']:
        # Only the newest check keeps what each finding said; older ones don't need it.
        for earlier in d['checks']:earlier.pop('findings_seen',None)
        check['findings_seen']=current
        d['checks']=d['checks']+[check]  # beyond the most recent, persist moves older checks to the archive
    receipt={'run_id':run_id,'payload_hash':payload_hash,'version':d['version'],'coverage':cov,'changes':changes[:250],'change_count':len(changes),'no_change_verified':check['no_change_verified']}
    affected=result_impacts(records,ident,{change['id'] for change in changes if 'id' in change and change['kind']!='new'})
    if affected:receipt['check_also']=affected
    d['receipts'][run_id]=receipt;d['receipts']=dict(list(d['receipts'].items())[-500:])
    saved=persist(bid,d)
    # Said at the moment it matters, to whichever app saved: a collection with no results shows nothing on its page.
    empty=d['mode']=='collection' and not any(i.get('state')!='superseded' for i in d['items'])
    return {**response(receipt),**saved,'replayed':False,**({'note':'This collection holds no results yet. Save each thing it tracks (each company, grant, paper or '
            'other subject) as one of its results in "items", so its page, deadlines and later checks show them.'} if empty else {})}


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
    before=effective(item,d['feedback'])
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
    f['at']=now();d['version']+=1;d['updated_at']=now()
    affected={}
    if material(before)!=material(effective(item,d['feedback'])):
        affected=result_impacts(object_index(bid),ident,{item['id']})
    saved=persist(bid,d)
    if affected:saved['check_also']=affected
    return saved


def latest(checks):
    """The latest check that looked at something or changed something. An older empty record (a correction saved
    before edits stopped counting as checks) never hides the last real check."""
    real=lambda c:(c.get('coverage') or {}).get('checked') or (c.get('coverage') or {}).get('failed') or c.get('change_count') or c.get('upkeep')
    return next((c for c in reversed(checks) if real(c)),checks[-1] if checks else None)


def changes_since(bid,since,project='',offset=0,limit=200):
    """Every change the collections saved since a date, complete and oldest first, in pages: what a digest reads, so a
    busy week is never cut to the latest check or to twenty changes a field."""
    since=str(since).strip()
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',since):since+='T00:00:00+00:00'  # a plain date means that day, UTC
    start=timestamp(since);rows=[];documents={}
    inventory(bid,project,documents=documents)
    for d in documents.values():
        if d.get('mode')=='series' and not d.get('checks'):continue
        for c in d.get('checks') or []:
            try:at=timestamp(c.get('at'))
            except ValueError:continue
            if at<start:continue
            for change in c.get('changes') or []:
                rows.append({'at':c['at'],'collection_id':d['id'],'collection':d['name'],'run_id':c.get('run_id'),**change})
            if c.get('changes_truncated'):
                rows.append({'at':c['at'],'collection_id':d['id'],'collection':d['name'],'run_id':c.get('run_id'),'kind':'note',
                             'reason':f"This check made {c.get('change_count')} changes; open the collection for the rest."})
    rows.sort(key=lambda r:r['at'])
    offset=max(0,int(offset));limit=max(1,min(int(limit),500))
    page=rows[offset:offset+limit]
    return {'since':since,'total':len(rows),'offset':offset,'changes':page,
            **({'next_offset':offset+len(page)} if offset+len(page)<len(rows) else {})}


def check_summary(c):
    if not c:return None
    cov=c['coverage'];missing=sorted(set(cov['expected'])-set(cov['checked']))
    # Places are the collection's own expected sources; pages are everything else read along the way.
    places=len(set(cov['expected'])&set(cov['checked']))
    return {**{k:c[k] for k in ('run_id','at','change_count','no_change_verified')},'upkeep':bool(c.get('upkeep')),'changes':c.get('changes',[])[:20],
            **({'changes_note':'The first 20 changes; every change since a date: workspace_collections.py changes --since <date>.'} if len(c.get('changes') or [])>20 else {}),
            'coverage':{'status':cov['status'],'checked':len(cov['checked']),'expected':len(cov['expected']),
                        'places_checked':places,'pages_read':len(set(cov['checked'])-set(cov['expected'])),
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


def show(bid,ident,q='',view='current',offset=0,limit=50,at=None,item_id='',history=False,related=False,finding_offset=0):
    d=read(bid,ident)
    if item_id:
        selected=result_by_id(bid,d,item_id,at)
        if not selected:
            obj=(object_index(bid).get(item_id) or ({},))[0]
            if obj.get('object_type')=='Insight' and linked(obj,ident):
                return {'record':obj,'where':finding_context(bid,item_id),'revision':revision(d),'collection_id':ident}
        if not selected:raise ValueError('This result is unavailable. Refresh the collection.')
        return {'item':selected,'revision':revision(d),'collection_id':d['id'],'units':d.get('units',{}),**about(bid,d,item_id)}
    from workspace_views import shapes
    rows=select(d,view,q,at)
    offset=max(0,int(offset));limit=max(1,min(100,int(limit)))
    def compact(r):
        return {**{k:v for k,v in r.items() if k not in {'fields','reported','summary','source_refs','correction_note','trail'}},'summary':r.get('summary','')[:800],
                'fields':{k:(v if isinstance(v,(bool,int,float)) or v is None else str(v)[:200]) for k,v in list(r.get('fields',{}).items())[:6]},'excerpt':True,
                'ref':ident+'/'+r['id'],'source_count':len(r.get('source_refs') or []),'checked_at':max((s.get('last_checked_at') or '' for s in r.get('source_refs') or []),default=''),
                **({'sections':where[r['id']]} if r['id'] in where else {})}
    finding_offset=max(0,int(finding_offset))
    page_size=40 if related else 200
    where=placements(d);known=findings(bid,ident,limit=finding_offset+page_size,at=at)
    known['findings']=known['findings'][finding_offset:]
    if finding_offset+page_size<known['findings_total']:known['next_finding_offset']=finding_offset+page_size
    if offset+limit<len(rows):known['next_offset']=offset+limit
    if d.get('remaining'):known['remaining']=d['remaining']
    for row in known['findings']+known['replaced']:
        if row['id'] in where:row['sections']=where[row['id']]
    return {**{k:d[k] for k in ('id','name','mode','purpose','project_refs','version','producer','last_upkeep_at','units','outline','cadence','cadence_history','archived') if k in d},
            **({'outline_results':outline_results(bid,d)} if d.get('outline') else {}),'source_copies':d.get('source_copies','quotes'),'revision':revision(d),
            **known,'sources':source_dates(d),**({'related_findings':related_findings(bid,d,q=q)} if related else {}),
            'items':[compact(r) for r in rows[offset:offset+limit]],'total':len(rows),'offset':offset,'limit':limit,'latest_check':check_summary(latest(d['checks'])) if d['checks'] else None,
            'history':[check_summary(c) for c in reversed(d['checks'])] if history else [],'history_count':len(d['checks']),
            'views':shapes(effective(i,d['feedback'],at) for i in d['items']),
            'asset_id':(asset(bid,ident) or {}).get('id'),'location':str(path(bid,ident)),'search_scope':'Saved collection text and fields; linked file bodies, native-only data and archived results are not searched.'}


def outline_results(bid,d):
    """The results an outline names, including those kept in other collections, so every section reads whole on any page."""
    own={i['id']:effective(i,d['feedback']) for i in d['items']};cache={d['id']:d};out={}
    for ref in {r for x in d['outline']['sections'] for r in x['refs']}:
        home,row=(d,own[ref]) if ref in own else outside_row(bid,ref,cache)
        if row and row.get('state')!='superseded':out[ref]={'title':row['title'],'collection_id':home['id'],'item':row['id'],**({'collection':home['name']} if home is not d else {})}
    return out


def dependent_assets(index,refs):
    """Direct, authored dependencies only. Sharing a project or collection proves nothing."""
    from workspace_lifecycle import archived
    out={}
    for obj,_ in index.values():
        if obj.get('object_type')!='Asset' or obj.get('status') in {'superseded','archived'} or archived(obj):continue
        bos=(obj.get('extensions') or {}).get('businessos') or {}
        basis=bos.get('basis_refs')
        links=(basis if isinstance(basis,list) else []) + (obj.get('lineage') or [])
        for ref in sorted({r for r in links if isinstance(r,str)} & refs):
            out.setdefault(ref,[]).append({'kind':'asset','id':obj['id'],'title':str(obj.get('business_role') or obj['id'])[:160]})
    return out


def result_impacts(index,cid,ids):
    """Bound the save receipt. The result itself always opens with its current links."""
    if not ids:return {}
    from workspace_lifecycle import archived
    refs={cid+'/'+item for item in ids}
    affected=dependent_assets(index,refs)
    for obj,_ in index.values():
        if obj.get('object_type')!='Insight' or obj.get('status') in {'superseded','archived'} or archived(obj):continue
        for ref in sorted(set(obj.get('subject_refs') or []) & refs):
            affected.setdefault(ref,[]).append({'kind':'finding','id':obj['id'],'title':headline(obj)})
    if not affected:return {}
    return {'note':'Check linked work for any affected claims. Open each changed result for all its links.',
            'by_result':{ref:rows[:6] for ref,rows in list(affected.items())[:5]},'results_with_links':len(affected)}


def about(bid,d,item_id):
    """What is known about one result and where else it appears: findings that name it in subject_refs, and other
    collections that show it in their outlines."""
    from workspace_lifecycle import archived
    ref=d['id']+'/'+item_id;index=object_index(bid);findings_about=[];appears=[]
    for obj,_ in index.values():
        if obj.get('object_type')=='Insight' and not archived(obj) and obj.get('status') not in {'superseded','archived'} and ref in (obj.get('subject_refs') or []):
            findings_about.append({'id':obj['id'],'title':headline(obj),'status':obj.get('status')})
    for other in _documents(bid,index).values():
        sections=[x['name'] for x in (other.get('outline') or {}).get('sections') or [] if ref in x['refs']]
        if other['id']!=d['id'] and sections:appears.append({'collection_id':other['id'],'collection':other['name'],'sections':sections})
    return {'ref':ref,'known_about':findings_about,'appears_in':appears,'used_by':dependent_assets(index,{ref}).get(ref,[])}


def brief(result,chars=280):
    """A short first read. Keep status, review signals and IDs; open details on demand."""
    cut=lambda text:text if len(text)<=chars else text[:chars].rstrip()+'…'
    out={k:v for k,v in result.items() if k not in {'views','location','search_scope','history','replaced','asset_id','outline_results','cadence_history','archived'}}
    out['items']=[{**{k:item[k] for k in ('id','ref','title','display_state','disposition','source_count','checked_at','needs_review','corrected','correction_conflict') if item.get(k) not in (None,'',{},False)},
                   'summary':cut(item.get('summary',''))} for item in result.get('items',[])]
    out['findings']=[{k:v for k,v in f.items() if k in ('id','title','status','kind','reviewed_at','updated_at','needs_review','linked_from','sources','connections') and v not in (None,'',False)} for f in result.get('findings',[])]
    if out.get('latest_check') and len(out['latest_check'].get('changes',[]))>3:
        out['latest_check']={**out['latest_check'],'changes':out['latest_check']['changes'][:3],'changes_note':'First three changes. See changes --since for all checks.'}
    if result.get('outline'):
        out['outline']={'overview':cut(result['outline'].get('overview','')),'updated_at':result['outline'].get('updated_at'),'sections':[{'id':x['id'],'name':x['name'],'intro':cut(x.get('intro','')),'holds':len(x['refs'])} for x in result['outline']['sections']]}
    new=not result.get('total') and not result.get('findings_total') and not result.get('history_count')
    unfinished=out.get('remaining') or (out.get('latest_check') or {}).get('coverage',{}).get('status') in ('partial','failed','unknown')
    out['findings_note']='Open a finding by ID (aura_open or show --item), a result by --item, or use --full. More results: offset (--offset). More findings: finding_offset (--finding-offset).'
    last=timestamp(result.get('last_upkeep_at')) if result.get('last_upkeep_at') else None
    upkeep_due=not last or (datetime.now(timezone.utc)-last).days>=28
    out['notes']=[
        'Saved knowledge is the starting point, not the limit: look wider whenever the purpose needs it.',
        'Before adding a finding, check the findings above and related_findings. When one already says it, add your evidence to it (and add this collection to its collection_refs) instead of writing a near-copy.',
        *(['Start a foundation pass suited to this purpose. For a list, establish the things you track and how to compare them. For learning, teach the basics, the evidence today and open questions in reading order. Save works worth reading as results with why_read. Build the source map (source_refs via configure). Save useful parts as you go.'] if new else []),
        *(['Resume unfinished work from remaining and the last coverage. Check whether the foundation still has gaps before assuming this is routine upkeep.'] if unfinished else []),
        'When stopping partway, leave the next substantive question in remaining on apply. Omit to keep it, send an empty string when resolved.',
        *(['Its map of where to look (source_refs) is empty: build it with configure as you sweep, so later runs cover the whole topic.'] if not new and not result.get('sources') else []),
        'Give each new finding a one-line title as well as its statement, and a kind unless it describes the current state: "basics" for settled concepts and methods, "open_question" for unresolved questions, bets and forecasts (with review_after for when to look again).',
        'Search first and keep one home for each result. Reuse its ref (<collection id>/<result id>) in another outline, in subject_refs on findings about it, or basis_refs on files relying on it.',
        ('How often to check it: '+result['cadence']['every']+'ly ('+result['cadence']['reason'].rstrip('.')+'). When the pace of change in this topic shifts, send a new "cadence" with the reason.' if result.get('cadence') else 'Say how often this should be checked and why: "cadence": {"every": "week", "reason": "..."} (day, week, month, quarter or year).').replace('dayly','daily'),
        *(['Findings with "sources": 1 rest on a single saved source: find an independent second source, or keep them at status candidate.'] if any(f.get('sources')==1 and f.get('status')=='supported' for f in result.get('findings',[])) else []),
        *([f'{len(loose)} findings researched here connect to no other finding (for example {", ".join(loose[:8])}). As part of upkeep, see whether any build on, extend, challenge or give context to others, here or in other collections, and link them; a finding that is genuinely new can stay unlinked.'] if upkeep_due and (loose:=[f['id'] for f in result.get('findings',[]) if not f.get('linked_from') and not f.get('connections')]) else []),
        'Link a finding to another collection only when it is mainly about that collection\'s topic, so a field\'s count shows what was researched there.',
        'Record how deeply each source was read in its result\'s read_depth field (full text, partial, or abstract only). At the end of a foundation or broad run, say honestly what is covered well, thinly, or not yet.',
        'Send only what changed. Result fields merge by name. To remove fields, send the entire desired fields object with replace_fields: true. Omit source_refs to keep them.',
        'Keep working files (scripts, downloads, drafts, ledgers) under runtime/work/ in the workspace; the project folder is for what people read, such as a briefing.',
        'When a correction changes a fact, update every finding and result that states it, with the evidence for the correction.',
        'A fact that depends on a future date (a deadline, an expected closing) gets that date as its review_after.',
        *(['The outline is this collection\'s readable page. Place new findings and results with "place": [{"ref": "<id>", "section": "<section id or name>"}] in the same apply. When what you found changes what a section teaches, rewrite its intro (or the overview) in the same apply with "outline" and a short "note" saying why; a section sent without "refs" keeps what it holds. Suggest adding, removing or renaming sections in your report.'] if result.get('outline') else
          ["No outline yet. Once there are more than a handful of findings, write one in the apply: \"outline\": {\"overview\": \"...\", \"sections\": [{\"name\": \"...\", \"intro\": \"...\", \"refs\": [\"<finding or result id>\"]}]}: a short overview and a few sections in reading order, each with a short introduction that teaches the basics of what it holds."] if result.get('findings_total',0)>8 or new else []),
    ]
    return out


def inventory(bid,project='', *, documents=None, index=None):
    from workspace_lifecycle import archived
    out=[]
    p=projects.find(bid,project) if project else {};linked={r['id'] for r in p.get('members',[])};excluded={r['id'] for r in p.get('excluded_members',[])}
    index=index if index is not None else object_index(bid);researched={}
    from workspace_lifecycle import archived as gone
    for obj,_ in index.values():  # findings counted where they were researched (their first collection)
        refs=((obj.get('extensions') or {}).get('businessos') or {}).get('collection_refs') or []
        if obj.get('object_type')=='Insight' and refs and obj.get('status') not in {'superseded','archived'} and not gone(obj):researched[refs[0]]=researched.get(refs[0],0)+1
    for obj,p in index.values():
        info=((obj.get('extensions') or {}).get('businessos',{}).get('collection') or {})
        if obj['object_type']!='Asset' or not info.get('id') or archived(obj):continue
        if project and (obj['id'] in excluded or info['id'] in excluded or project not in ((obj.get('extensions') or {}).get('businessos',{}).get('work') or {}).get('project_refs',[]) and not linked.intersection({obj['id'],info['id']})):continue
        try:
            d=read(bid,info['id']);rows=[effective(i,d['feedback']) for i in d['items']]
            if documents is not None:documents[d['id']] = d
            out.append({'id':d['id'],'name':d['name'],'mode':d['mode'],'asset_id':obj['id'],'project_refs':d.get('project_refs',[]),'source_copies':d.get('source_copies','quotes'),
                        'current_count':sum(r['display_state']=='active' and not r['hidden'] for r in rows),'latest_check':check_summary(latest(d['checks'])) if d['checks'] else None,
                        'findings':researched.get(d['id'],0),**({'cadence':d['cadence']} if d.get('cadence') else {})})
        except (OSError,ValueError):out.append({'id':info['id'],'name':obj.get('business_role','Saved collection'),'unavailable':True})
    return {'items':out}


def instructions(bid,ident):
    from _common import PRODUCT_ROOT
    d=read(bid,ident)
    argv=[sys.executable,str(PRODUCT_ROOT/'scripts/workspace_collections.py'),'show','--workspace',str(workspace_root()),'--business-id',bid,'--id',ident,'--limit','5']
    copies_note=('Keep a full copy or snapshot of each source a finding relies on. ' if d.get('source_copies')=='full' else
                 'Keep each source as a stable link with the exact short quotes that support the finding; keep a full copy only when a source is fragile (likely to change or disappear). ')
    return ('\n\n[Aura results]\nCollection: '+ident+'. '+d['purpose']+'\n'+
            'Read current results, findings and the latest check with this argument list: '+json.dumps(argv)+'. '+
            'Open relevant findings by ID for their full evidence. Follow next_offset and next_finding_offset for more results and findings as needed. Reuse them, then cover the topic since the last check: sweep the collection\'s whole map of where to look (source_refs; add good new places with configure) and search openly beyond it; follow each important item\'s story (reactions, corrections, updates, responses); read what matters properly, working around PDFs, redirects and long pages rather than stopping; only then take up unread links in latest_check.coverage.deferred. A map source not swept this run stays in coverage.expected without being checked, so the next run starts there. Carry what genuinely doesn\'t fit forward in coverage.deferred; send [] when resolved. '+
            'For evidence that matters, fold it into the linked findings (support, challenge, extend or replace); add only genuinely new findings, leading with what is true under the conditions it was shown (dataset, setting, comparison), then the decisive evidence and its limits; link findings to the ones they build on, extend, challenge or give context to, in any collection. When the person wants everything about an organization, its people are part of the topic. A quiet period can change nothing. '+
            copies_note+'When upkeep is due (about monthly), recheck findings past their review date and mark that run with "upkeep": true. '+
            'Apply JSON on stdin (--input -) with the current revision, stable item IDs and the same native run ID on retries; a later correction to a run\'s own coverage sends "amends": that run\'s ID, so it adds to that check. Record the specific places actually read as coverage; a failed or missing source does not establish disappearance. A deadline, due or closing date goes in a result\'s expires_at so AURA reminds the person. '+
            ('Keep dated reports separate; amend only with a reason. A report on a whole project reads every change its collections saved in the period, complete (this script\'s "changes --since <date>", paged), sweeps the project\'s scope itself for what they haven\'t covered yet, connects stories across collections and separates what was published, newly added and corrected. ' if d['mode']=='series' else 'Update current entries, preserving feedback and distinct source dates. ')+
            'Keep the collection\'s outline (its readable page) and how often to check it current, as the notes in show say. Explain and surface only material changes; a report may also suggest a related area worth following (a new watch or next thing to learn), never starting one itself. '+
            'When results are places, include an address field and, when known, numeric latitude and longitude fields (plus rank when the order matters, yours: true for the business itself, an area GeoJSON polygon for a territory, or radius_km for a service area) so they can be shown on a map. '+
            'Use native scheduling and tools normally. References when needed: '+str(PRODUCT_ROOT/'core/policies/keeping-knowledge-current.md')+'; '+str(PRODUCT_ROOT/'docs/projects-and-results.md')+'.\n[/Aura results]')


def main():
    p=argparse.ArgumentParser(description=__doc__,epilog='To read one: list --search <name>, then show --id <id>.');p.add_argument('action',choices=['list','create','show','apply','feedback','configure','instructions','context','changes']);p.add_argument('--since',default='');p.add_argument('--project',default='');p.add_argument('--business-id',required=True);p.add_argument('--workspace',type=Path,default=workspace_root());p.add_argument('--id');p.add_argument('--input',default='{}');p.add_argument('--search',default='');p.add_argument('--view',default='current');p.add_argument('--offset',type=int,default=0);p.add_argument('--limit',type=int);p.add_argument('--item',default='');p.add_argument('--history',action='store_true');p.add_argument('--full',action='store_true',help='Show findings and interface details in full; the default show view is enough to read findings')
    p.add_argument('--finding-offset',type=int,default=0,help='Continue the finding list separately from results.')
    a=p.parse_args()
    with workspace_scope(a.workspace):
        data=json.loads(__import__('sys').stdin.read() if a.input=='-' else a.input)
        if a.action=='changes' and not a.since:raise ValueError('Give --since with a date, such as 2026-12-10.')
        if a.action=='changes':result=changes_since(a.business_id,a.since,a.project,a.offset,a.limit or 200)
        elif a.action=='context':result=finding_context(a.business_id,a.item)
        elif a.action=='list':result=inventory(a.business_id)
        elif a.action=='instructions':result={'instructions':instructions(a.business_id,a.id).strip()}
        elif a.action=='show':
            short=not (a.full or a.item or a.history)
            with index_snapshot():
                result=show(a.business_id,a.id,a.search,a.view,a.offset,a.limit or (10 if short else 50),item_id=a.item,history=a.history,related=short,finding_offset=a.finding_offset)
                if short:result=brief(result)
        elif a.action=='create':result=create(a.business_id,data)
        else:result={'apply':apply,'configure':configure,'feedback':feedback}[a.action](a.business_id,a.id,data)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    try:main()
    except (ValueError,OSError) as e:raise SystemExit(str(e))
