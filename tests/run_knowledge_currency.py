"""Watches keep knowledge current: findings fold in, change notices fire once, and other workspaces are read-only."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json,os,subprocess,sys,tempfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from _common import workspace_scope
from setup import setup
from remember import remember
from workspace_ui import Workspace
import workspace_projects as projects
import workspace_collections as collections
import workspace_views as views
import workspace_reading as reading


def rejects(fn,words=''):
    try:fn()
    except ValueError as error:
        assert words in str(error),str(error);return
    raise AssertionError('An invalid change was accepted')


def finding(bid,statement,status,col,**bos):
    """A finding saved the way the method says: quoted source, observation, then the finding linked to its watch."""
    from persist_research_bundle import persist
    bundle={'method_type':'model_created','domain':'industry-intelligence',
            'sources':[{'source_type':'research_paper','origin':'public web','access_scope':'public','source_reference':'https://arxiv.org/abs/2501.0'+str(abs(hash(statement))%10000).zfill(4),
                        'acquisition_method':'direct_page_read','captured_text':statement}],
            'observations':[{'statement':'The paper reports: '+statement,'source_indexes':[0]}],
            'insights':[{'statement':statement,'observation_indexes':[0],'status':status,'insight_type':'finding','extensions':{'businessos':{'collection_refs':[col],**bos}}}]}
    written,_=persist(bid,bundle)
    return next(obj['id'] for obj,_ in written if obj['object_type']=='Insight')


def check_handoff(bid,root):
    import aura_mcp as m,workspace_os_schedules as schedules
    from enter import _saved_work_candidates
    from _common import object_index
    first,other='https://utility.example/report','https://utility.example/notices'
    made=collections.create(bid,{'key':'compare','name':'Compare','source_refs':[{'reference':first,'source_id':'report'},other]})
    cid=made['id']
    def save(run,**data):
        return collections.apply(bid,cid,{'run_id':run,'revision':collections.revision(collections.read(bid,cid)),**data})
    def latest():return collections.show(bid,cid)['latest_check']
    def call(tool,**args):
        result=m.call(tool,{'business':bid,**args},str(root))
        assert not result['isError'],result
        return json.loads(result['content'][0]['text'])
    item='sample "two" --item a'
    save('one',remaining='Verify the second source',coverage={'checked':[first]},items=[{'id':item,'title':'Old cranberry','fields':{'model':'A','price':50},'source_refs':[first]}])
    assert latest()['coverage']['missing']==[other]
    assert schedules.run_check({'prompt':collections.instructions(bid,cid),'workspace':str(root),'business_id':bid},'one')[1]==[other]
    brief=call('aura_collection',action='show',id=cid)
    assert brief['remaining'] and any('Resume' in n for n in brief['notes'])
    save('two',remaining='',status='complete',amends='one',coverage={'checked':[other]},items=[{'id':item,'fields':{'price':55}}])
    assert latest()['coverage']['status']=='complete'
    assert collections.show(bid,cid,item_id=item)['item']['fields']=={'model':'A','price':55}
    save('clean',status='complete',coverage={'checked':[first,other]})
    assert latest()['no_change_verified']
    save('fix',amends='clean',coverage={'failed':[other],'deferred':['new']},items=[{'id':item,'fields':{'price':60},'replace_fields':True}])
    assert latest()['coverage']['status']=='partial' and not latest()['no_change_verified']
    save('recover',amends='clean',status='complete',coverage={'checked':[other],'deferred':[]})
    assert latest()['coverage']['status']=='complete' and not latest()['coverage']['failed']
    collections.feedback(bid,cid,{'revision':collections.revision(collections.read(bid,cid)),'item_id':item,'action':'correct','correction':{'title':'Fresh cranberry','summary':'New wording'}})
    found=call('aura_search',words='Fresh cranberry')['results'][0]
    assert found['title']=='Fresh cranberry' and found['summary']=='New wording' and found['corrected']
    opened=call('aura_open',ref=found['open'])['item']
    assert opened['fields']=={'price':60} and opened['source_refs'][0]['reference']==first
    assert opened['title']==found['title']
    save('long',items=[{'id':str(i),'title':'Fruit '+str(i),'summary':'x'*800} for i in range(24)])
    page=call('aura_collection',action='show',id=cid)
    seen=set()
    while True:
        seen.update(o['id'] for o in page['items'])
        if 'next_offset' not in page:break
        page=call('aura_collection',action='show',id=cid,offset=page['next_offset'])
    assert len(seen)==25
    save('large',items=[{'id':'big','title':'Large','summary':'s'*12000,'fields':{'notes':'f'*49000}}])
    page=call('aura_open',ref=cid,item='big')
    parts=[page['fragment']]
    while 'next_chunk' in page:
        page=call('aura_open',ref=cid,item='big',chunk=page['next_chunk'])
        parts.append(page['fragment'])
    assert len(json.loads(''.join(parts))['item']['fields']['notes'])==49000
    rows=[{'object_type':'Insight','content':{'domain':'core','insight_type':'research_insight','status':'candidate',
           'title':'Apricot smoke '+str(i),'statement':'Example finding number '+str(i),'evidence_links':[],
           'extensions':{'businessos':{'collection_refs':[cid]}}}} for i in range(43)]
    remember(bid,{'objects':rows})
    first=call('aura_open',ref=cid)
    second=call('aura_open',ref=cid,finding_offset=first['next_finding_offset'])
    assert len({f['id'] for f in first['findings']+second['findings']})==43
    target=second['findings'][-1]
    assert call('aura_open',ref=cid,item=target['id'])['record']['id']==target['id']
    assert _saved_work_candidates('Apricot smoke 42',object_index(bid))[0]['object_type']=='Insight'
    from persist_research_bundle import persist
    finding={'title':'Cranberry review','statement':'Shared fruit comparison','collection_refs':[cid,cid]}
    written,_=persist(bid,{'insights':[finding]})
    assert written[0][0]['extensions']['businessos']['collection_refs']==[cid]
    rejects(lambda:persist(bid,{'insights':[{**finding,'collection_refs':['col_'+'c'*20]}]}),'unavailable')
    rejects(lambda:persist(bid,{'insights':[{**finding,'extensions':{'businessos':{'collection_refs':[]}}}]}),'different collections')


def main():
    with tempfile.TemporaryDirectory(prefix='aura-knowledge-') as t,patch.dict(os.environ):
        base=Path(t);root=base/'workspace';state=base/'state'
        os.environ.update(BUSINESSOS_WORKSPACE=str(root),BUSINESSOS_WORKSPACE_CONFIG=str(base/'pointer.json'),AURA_STATE_DIR=str(state))
        bid=setup(organization='Research desk')['business_id'];app=Workspace()

        check_handoff(bid,root)
        # Sources are kept as links and quotes unless the person chooses full copies.
        made=collections.create(bid,{'key':'papers','name':'Agent research','purpose':'Track what is known about coding agents'})
        shown=collections.show(bid,made['id'])
        assert shown['source_copies']=='quotes' and shown['findings']==[] and shown['findings_total']==0
        rejects(lambda:collections.create(bid,{'key':'bad','name':'Bad','source_copies':'everything'}),'full copies')
        changed=collections.configure(bid,made['id'],{'revision':shown['revision'],'source_copies':'full'})
        assert collections.show(bid,made['id'])['source_copies']=='full'
        assert 'full copy or snapshot' in collections.instructions(bid,made['id'])
        changed=collections.configure(bid,made['id'],{'revision':changed['revision'],'source_copies':'quotes'})
        text=collections.instructions(bid,made['id'])
        assert 'keeping-knowledge-current.md' in text and 'fold it into the linked findings' in text and 'exact short quotes' in text and '"upkeep": true' in text
        cli=subprocess.run([sys.executable,str(ROOT/'scripts/workspace_collections.py'),'instructions','--workspace',str(root),'--business-id',bid,'--id',made['id']],capture_output=True,text=True,check=True)
        assert json.loads(cli.stdout)['instructions'].startswith('[Aura results]'),'the CLI must print the same run instructions a bound task receives'

        # Upkeep is recorded on the run that did it, and only as true or false.
        rejects(lambda:collections.apply(bid,made['id'],{'revision':changed['revision'],'run_id':'bad','upkeep':'yes','items':[]}),'Upkeep')
        first=collections.apply(bid,made['id'],{'revision':changed['revision'],'run_id':'run-1','status':'complete','coverage':{'scope':'arXiv cs.AI','checked':['arxiv']},
                                               'items':[{'id':'arxiv:2501.00001','title':'A paper','source_refs':['https://arxiv.org/abs/2501.00001']}]})
        from workspace_context import resolve
        attachment={'kind':'collection','id':made['id'],'variant':'arxiv:2501.00001'}
        selected=resolve(app,bid,[attachment])
        assert selected['references'][0]['label']=='A paper'
        assert 'https://arxiv.org/abs/2501.00001' in selected['text'] and '--item=arxiv:2501.00001' in selected['text']
        assert first['change_count']==1 and 'last_upkeep_at' not in collections.read(bid,made['id'])
        second=collections.apply(bid,made['id'],{'revision':first['revision'],'run_id':'run-2','status':'complete','coverage':{'scope':'arXiv cs.AI','checked':['arxiv']},'items':[],'upkeep':True})
        shown=collections.show(bid,made['id'])
        assert shown['last_upkeep_at'] and shown['latest_check']['upkeep'] is True and second['no_change_verified']

        # Findings: challenged first, replaced ones kept as history, due reviews counted, archived and unlinked ones excluded.
        old=finding(bid,'Agents solve 30% of benchmark tasks.','supported',made['id'])
        new=finding(bid,'Agents solve 45% of benchmark tasks.','supported',made['id'],supersedes=old)
        remember(bid,{'objects':[{'object_ref':old,'content':{'status':'superseded'}}]})
        challenged=finding(bid,'Longer context always helps.','contradicted',made['id'])
        due=finding(bid,'Tool use reduces errors.','candidate',made['id'],review_after='2020-01-01T00:00:00Z')
        finding(bid,'Unrelated finding.','supported','col_00000000000000000000')
        archived=finding(bid,'Archived finding.','supported',made['id'])
        remember(bid,{'objects':[{'object_ref':archived,'content':{'extensions':{'businessos':{'collection_refs':[made['id']],'archive':{'at':1.0}}}}}]})
        shown=collections.show(bid,made['id'])
        order=[f['id'] for f in shown['findings']]
        assert order[0]==challenged and set(order)=={challenged,new,due},order
        assert shown['challenged']==1 and shown['needs_review']==1 and shown['findings_total']==3
        assert [f['id'] for f in shown['replaced']]==[old] and shown['replaced'][0]['superseded_by']==new
        assert next(f for f in shown['findings'] if f['id']==new)['supersedes']==old

        # Source memory that belongs to a watch is listed with it.
        remember(bid,{'objects':[{'object_type':'SourceProfile','content':{'source_reference':'https://arxiv.org/list/cs.AI/new','source_kind':'publication','topic_tags':['agents'],
                     'watch_status':'active','attention_priority':'medium','fact_type_assessments':[],'display_name':'arXiv cs.AI',
                     'extensions':{'businessos':{'collection_refs':[made['id']]}}}}]})
        assert [s['name'] for s in collections.show(bid,made['id'])['source_memory']]==['arXiv cs.AI']

        # What keeps a collection current comes from the saved task binding.
        projects.bind(bid,'task','t-papers',[],made['id'])
        projects.bind(bid,'task','t-other',[])
        tasks={'items':[{'id':'t-papers','name':'Agent research watch','app':'Codex','schedule':'0 9 * * 1','status':'active','last_run':'','last_status':''},
                        {'id':'t-other','name':'Other','app':'Codex','schedule':'0 9 * * 1','status':'active'}]}
        with patch('workspace_schedules.inventory',return_value=tasks):
            keeping=views.running(app,bid,collection_id=made['id'])
        assert [i['id'] for i in keeping['items']]==['t-papers'] and 'Results go to' not in keeping['items'][0]['text']
        assert keeping['items'][0]['text'].startswith('Every Monday at 9:00 AM, Codex runs “Agent research watch”.')
        rejects(lambda:views.running(app,bid,project_id='x',collection_id=made['id']))

        pending=collections.coverage({'status':'complete','coverage':{'checked':['arxiv'],'deferred':['paper-B']}},{})
        assert pending['status']=='partial' and pending['deferred']==['paper-B']
        prior={'checks':[{'coverage':pending}]}
        assert collections.coverage({'coverage':{}},prior)['deferred']==['paper-B']
        assert collections.coverage({'coverage':{'deferred':[]}},prior)['deferred']==[]
        # Change notices: earlier history is not news, a run with changes rings once, routine runs stay quiet.
        app.preferences['notification_items']=[]
        app.check_collection_changes()
        assert app.preferences['notification_items']==[],'existing history must not flood the bell'
        latest=collections.read(bid,made['id'])
        third=collections.apply(bid,made['id'],{'revision':collections.revision(latest),'run_id':'run-3','status':'complete','coverage':{'scope':'arXiv cs.AI','checked':['arxiv']},
                                               'items':[{'id':'arxiv:2501.00002','title':'Another paper'},{'id':'arxiv:2501.00003','title':'A third paper'}]})
        app.check_collection_changes();app.check_collection_changes()
        notes=[n for n in app.preferences['notification_items'] if n['kind']=='changes']
        # Findings added or changed since the last check count as this run's changes too (four were added above).
        assert sum(c['kind']=='finding' for c in third['changes'])==4 and third['change_count']==6,third['changes']
        assert len(notes)==1 and 'Another paper' in notes[0]['title'] and '+5 more' in notes[0]['title'] and notes[0]['collection_id']==made['id'],notes
        collections.apply(bid,made['id'],{'revision':third['revision'],'run_id':'run-4','status':'complete','coverage':{'scope':'arXiv cs.AI','checked':['arxiv']},'items':[]})
        app.check_collection_changes()
        assert len([n for n in app.preferences['notification_items'] if n['kind']=='changes'])==1,'a run without material changes must stay quiet'

        for action,items in [('coverage',[]),('price',[{'id':'arxiv:2501.00002','fields':{'price':5}}])]:
            collections.apply(bid,made['id'],{'revision':collections.revision(collections.read(bid,made['id'])),
                'run_id':action,'amends':'run-3','coverage':{'checked':['arxiv']},'items':items})
            app.check_collection_changes();app.check_collection_changes()
            assert len([n for n in app.preferences['notification_items'] if n['kind']=='changes'])==(1 if not items else 2)
        app.preferences['notification_items'].insert(0,{'kind':'input','status':'needs_input','id':'approval','chat_id':'waiting'})
        with patch.object(app,'running_jobs',return_value=[{'chat_id':'waiting'}]):
            for i in range(50):app.notify(bid,None,'Activity')
            assert app.preferences['notification_items'][0]['id']=='approval'
        app.preferences['notification_items']=[]

        # Reading across workspaces: off by default, set per workspace, read-only and labelled.
        other=base/'library'
        with workspace_scope(other):
            os.environ['BUSINESSOS_WORKSPACE']=str(other)
            lib=setup(organization='My research library')['business_id']
            library_ref=finding(lib,'Retrieval-augmented agents cut hallucinated citations.','supported','col_11111111111111111111')
        os.environ['BUSINESSOS_WORKSPACE']=str(root)
        state.mkdir(parents=True,exist_ok=True)
        (state/'recent-workspaces.json').write_text(json.dumps([{'path':str(root),'name':'Research desk'},{'path':str(other),'name':'My research library'},{'path':str(base/'missing'),'name':'Gone'}]),encoding='utf-8')
        assert reading.allowed() is False and reading.readable_workspaces()==[]
        assert reading.search('hallucinated citations')==[],'a workspace must stay private until it allows reading'
        reading.set_allowed(True,other)
        assert reading.allowed(other) and [w['name'] for w in reading.readable_workspaces()]==['My research library']
        rejects(lambda:reading.set_allowed('yes'))
        hits=reading.search('hallucinated citations')
        assert hits and hits[0]['workspace']=='My research library' and hits[0]['business_id']==lib and Path(hits[0]['path']).is_file()
        from enter import prepare_work
        result=prepare_work('What do we know about hallucinated citations?',bid)
        assert result['retrieval']['other_workspaces']['items'][0]['workspace']=='My research library' and 'never write' in result['retrieval']['other_workspaces']['read_only']
        import aura_mcp as mcp
        before={p:p.stat().st_mtime_ns for p in other.rglob('*') if p.is_file()}
        found=json.loads(mcp.tool_search(root,{'business':lib,'words':'hallucinated citations'}))['saved'][0]
        assert json.loads(mcp.tool_open(root,{'ref':found['open']}))['record']['id']==library_ref
        rejects(lambda:mcp.tool_save(root,{'business':lib,'objects':[]}), 'Read only')
        rejects(lambda:mcp.tool_collection(root,{'workspace':str(other),'action':'create'}),'Read only')
        assert before=={p:p.stat().st_mtime_ns for p in other.rglob('*') if p.is_file()}
        # Two open copies with the same business and record IDs must not be selected by order.
        import shutil
        copy=base/'another'/'library'
        shutil.copytree(other,copy)
        with workspace_scope(copy):
            remember(lib,{'objects':[{'object_ref':library_ref,'content':{'statement':'Changed in the copy.'}}]})
        with patch.object(mcp,'ROOTS',[str(copy),str(other)]):
            rejects(lambda:mcp.tool_save(root,{'business':lib}), 'workspace path')
            assert 'hallucinated' in json.loads(mcp.tool_open(root,{'ref':found['open']}))['record']['statement']
        preview=reading.preview(other,lib,library_ref)
        assert preview['workspace']=='My research library' and preview['evidence_links'][0]['ref']
        with workspace_scope(other):
            assert reading.readable_workspaces()==[],'the switch lets others read this workspace; it does not open the others'
        reading.set_allowed(False,other)
        rejects(lambda:mcp.tool_open(root,{'ref':found['open']}))
        assert prepare_work('What do we know about hallucinated citations?',bid)['retrieval']['other_workspaces'] is None
        rejects(lambda:reading.preview(other,lib,library_ref),'no longer available')

        # Follow replacement chains while keeping conflicting conclusions visible.
        latest=finding(bid,'Agents solve 52% on the updated benchmark.','contradicted',made['id'],supersedes=new)
        remember(bid,{'objects':[{'object_ref':new,'content':{'status':'superseded'}}]})
        alternate=finding(bid,'Benchmark results apply only to internal projects.','candidate',made['id'],supersedes=old)
        from workspace_search import knowledge
        replacements=knowledge(bid,'',[old])['replacements'][old]
        assert {r['object_ref'] for r in replacements}=={latest,alternate},replacements
        assert all(r['evidence_refs'] for r in replacements)
        result=prepare_work('Agents solve 30% of benchmark tasks.',bid,saved_work_limit=40)
        prior=next(row for row in result['retrieval']['saved_work_candidates'] if row['object_ref']==old)
        assert prior['replacement_refs']==replacements
        shown=collections.show(bid,made['id'])
        history=next(row for row in shown['replaced'] if row['id']==old)
        assert 'superseded_by' not in history and history['replacement_refs']==replacements

        # Every watch starter keeps knowledge current.
        import workspace_focus
        loaded,problems=workspace_focus.areas()
        assert not problems and len(loaded)==10,problems
        for area in (ROOT/'focus-areas').glob('*.md'):
            if area.name.lower()=='readme.md':continue
            watch=area.read_text(encoding='utf-8').split('kind: watch',1)
            if len(watch)==2:assert 'Keep what we know current' in watch[1].split('\n  - ',1)[0],area.name

        # A later session can recover a decision's basis and its evidence. Changed
        # findings identify work to review without reversing the person's decision.
        basis=finding(bid,'The pilot supports the proposed research method.','supported',made['id'])
        saved=remember(bid,{'objects':[{'object_type':'DecisionRecord','content':{
            'decision':'Use the proposed method for the next pilot.','made_by':'Research team',
            'made_at':'2026-11-01T10:00:00Z','basis_refs':[basis],'status':'current'}}]})
        decision=saved['objects'][0]['id']
        from context_plan import build_plan
        plan=build_plan(bid,'industry.analysis.evidence-synthesis',focus=[decision])
        assert {decision,basis}<=set(plan['object_refs'])
        from _common import object_index
        original=object_index(bid)[basis][0]
        assert {link['ref'] for link in original['evidence_links']}<=set(plan['object_refs'])
        assert any(row['object_type']=='SourceRecord' for row in plan['material_inputs']['canonical_inputs'])
        remember(bid,{'objects':[{'object_ref':basis,'content':{'status':'contradicted'},
                                  'correction_summary':'Later evidence challenges the pilot finding.'}]})
        continued=prepare_work('Revisit the method chosen for the next pilot.',bid,focus=[decision])
        review=continued['retrieval']['correction_review']
        assert any(row['object_ref']==decision for event in review['events'] for row in event['possible_impacts'])
        refreshed=build_plan(bid,'industry.analysis.evidence-synthesis',focus=[decision])
        assert next(row for row in refreshed['object_context'] if row['object_ref']==basis)['status']=='contradicted'
        assert object_index(bid)[decision][0]['status']=='current'

        # Knowledge has a shape: headlines, an outline in reading order, findings placed in it, and no dead ends.
        titled=finding(bid,'Agents that plan first finish more long tasks. Strength: two papers agree.','supported',made['id'])
        remember(bid,{'objects':[{'object_ref':titled,'content':{'title':'Planning first helps long tasks'}}]})
        assert collections.headline(object_index(bid)[titled][0])=='Planning first helps long tasks'
        assert collections.headline({'statement':'Agents that plan first finish more long tasks. Strength: two papers agree.'})=='Agents that plan first finish more long tasks'
        shown=collections.show(bid,made['id'])
        rejects(lambda:collections.configure(bid,made['id'],{'revision':shown['revision'],'outline':{'sections':[{'name':'Planning','refs':['ins_missing']}]}}),'Nothing has been saved')
        rejects(lambda:collections.configure(bid,made['id'],{'revision':shown['revision'],'place':[{'ref':titled,'section':'Planning'}]}),'no outline yet')
        saved=collections.configure(bid,made['id'],{'revision':shown['revision'],'outline':{'overview':'What agents can do on long tasks.',
                                    'sections':[{'name':'Planning','intro':'Why planning matters.','refs':[titled]},{'name':'Benchmarks','refs':['arxiv:2501.00002']}]}})
        checks=len(collections.read(bid,made['id'])['checks'])
        placed=collections.apply(bid,made['id'],{'revision':saved['revision'],'run_id':'place-1','items':[],'place':[{'ref':latest,'section':'Benchmarks'}]})
        doc=collections.read(bid,made['id'])
        assert len(doc['checks'])==checks,'an edit that checked no source and changed nothing is not a check'
        assert collections.placements(doc)[latest]==['Benchmarks'] and collections.placements(doc)[titled]==['Planning']
        shown=collections.show(bid,made['id'])
        assert shown['outline']['sections'][0]['name']=='Planning' and next(f for f in shown['findings'] if f['id']==titled)['sections']==['Planning']
        assert next(f for f in shown['findings'] if f['id']==titled)['title']=='Planning first helps long tasks'
        context=collections.finding_context(bid,titled)
        assert context['places'][0]['sections']==['Planning'] and {x['name'] for x in context['places'][0]['outline']}=={'Planning','Benchmarks'}
        brief=collections.brief(collections.show(bid,made['id'],related=True))
        assert brief['outline']['sections'][1]['holds']==2 and any('place' in n for n in brief['notes']) and 'related_findings' in brief
        # A new headline is not a change in what is known; a changed statement is.
        doc=collections.read(bid,made['id'])
        base_run=collections.apply(bid,made['id'],{'revision':collections.revision(doc),'run_id':'seen-1','status':'complete','coverage':{'scope':'arXiv cs.AI','checked':['arxiv']},'items':[]})
        remember(bid,{'objects':[{'object_ref':titled,'content':{'title':'Planning ahead helps long agent tasks'}}]})
        quiet=collections.apply(bid,made['id'],{'revision':base_run['revision'],'run_id':'seen-2','status':'complete','coverage':{'scope':'arXiv cs.AI','checked':['arxiv']},'items':[]})
        assert not [c for c in quiet['changes'] if c['kind']=='finding'],quiet['changes']
        remember(bid,{'objects':[{'object_ref':titled,'content':{'statement':'Agents that plan first finish more long tasks, by about a third.'}}]})
        moved=collections.apply(bid,made['id'],{'revision':quiet['revision'],'run_id':'seen-3','status':'complete','coverage':{'scope':'arXiv cs.AI','checked':['arxiv']},'items':[]})
        assert [c['finding'] for c in moved['changes'] if c['kind']=='finding']==[titled],moved['changes']
        assert sum('findings_seen' in c for c in collections.read(bid,made['id'])['checks'])==1
        # The coverage line names places checked and pages read separately.
        summary=collections.check_summary({'run_id':'x','at':'2026-12-01T00:00:00Z','change_count':0,'no_change_verified':False,
                                           'coverage':{'status':'partial','expected':['arxiv','blog'],'checked':['arxiv','https://a.example/1','https://a.example/2'],'failed':[],'basis':''}})
        assert summary['coverage']['places_checked']==1 and summary['coverage']['pages_read']==2 and summary['coverage']['expected']==2

        # An AI starting a chat sees what the workspace holds, and one lookup finds it, labelled, past chats last.
        import workspace_summary
        note=workspace_summary.note(bid)
        assert 'Agent research' in note and 'finding' in note and 'workspace_context.py search' in note and 'not a limit' in note
        import workspace_context
        found=workspace_context.lookup(app,bid,'planning long tasks agents')
        assert found['saved'] and found['saved'][0]['title']=='Planning ahead helps long agent tasks' and found['saved'][0]['kind']=='finding'
        assert found['saved'][0]['sections']==['Agent research › Planning'] and 'not checked knowledge' in found['note']
        rejects(lambda:workspace_context.lookup(app,bid,'   '),'words')
        # Apps used directly read the same map from their instruction file; a chat then doesn't repeat it.
        import workspace_guidance
        workspace_guidance.attach('claude',ROOT,root)
        held=workspace_summary.holdings(bid)
        assert 'Agent research' in (root/'CLAUDE.md').read_text(encoding='utf-8') and workspace_guidance.carries_map('claude',root,held)
        assert not workspace_guidance.carries_map('antigravity',root,held),'an app without an instruction file still gets the map in its chat'
        # AURA in the apps everywhere: its own skill and Claude Code's message hook, added and removed without touching anything else.
        import workspace_everywhere as everywhere
        home=base/'home';(home/'.claude').mkdir(parents=True)
        (home/'.claude'/'settings.json').write_text(json.dumps({'model':'x','hooks':{'UserPromptSubmit':[{'hooks':[{'type':'command','command':'echo mine'}]}]}}))
        foreign=home/'.codex'/'skills'/everywhere.NAME/'SKILL.md';foreign.parent.mkdir(parents=True);foreign.write_text('---\nname: viraltrac-aura\n---\nsomeone else')
        with patch.dict(os.environ,{'CLAUDE_CONFIG_DIR':str(home/'.claude'),'CODEX_HOME':str(home/'.codex')}):
            assert everywhere.add_skill('claude',home)['status']=='current' and 'AURA' in everywhere.skill_path('claude',home).read_text(encoding='utf-8')
            rejects(lambda:everywhere.add_skill('codex',home),'did not write')
            assert everywhere.remove_skill('codex',home)['status']=='other' and foreign.read_text()=='---\nname: viraltrac-aura\n---\nsomeone else'
            everywhere.hook_on(home);assert everywhere.hook_status(home)
            settings=home/'.claude'/'settings.json'
            config=json.loads(settings.read_text());group=config['hooks']['UserPromptSubmit'][-1]
            extra={'type':'command','command':'echo aura_prompt_hook.py'}
            group.update(matcher='test');group['hooks'].append(extra)
            settings.write_text(json.dumps(config))
            everywhere.hook_on(home);everywhere.hook_off(home)
            remaining=json.loads(settings.read_text())
            assert remaining['hooks']['UserPromptSubmit'].pop()=={'matcher':'test','hooks':[extra]}
            assert remaining=={'model':'x','hooks':{'UserPromptSubmit':[{'hooks':[{'type':'command','command':'echo mine'}]}]}}
            assert everywhere.remove_skill('claude',home)['status']=='not added' and not everywhere.skill_path('claude',home).exists()
            # Installation follows native skill discovery, not the app's unrelated config directory.
            assert everywhere.skill_path('codex',home)==home/'.agents/skills/viraltrac-aura/SKILL.md'
            assert everywhere.skill_path('antigravity',home)==home/'.gemini/config/skills/viraltrac-aura/SKILL.md'
            old=everywhere.previous_paths('antigravity',home)[0];old.parent.mkdir(parents=True)
            old.write_text(everywhere.skill_text(),encoding='utf-8')
            everywhere.refresh_skills(home)
            assert everywhere.skill_path('antigravity',home).is_file() and not old.exists()
            installed=everywhere.skill_path('claude',home);installed.parent.mkdir(parents=True,exist_ok=True)
            installed.write_text(everywhere.MARK+'\nRead `another-install/CONTEXT.md`.',encoding='utf-8')
            everywhere.refresh_skills(home)
            assert 'another-install' in installed.read_text(), 'A development copy retargeted a personal skill'
            # A verified active update can take over its predecessor's managed pointer.
            predecessor=home/'previous-aura'
            installed.write_text(everywhere.MARK+'\nRead `'+str(predecessor/'CONTEXT.md')+'`.',encoding='utf-8')
            with patch('workspace_updates.read',return_value={'active':str(everywhere.PRODUCT_ROOT),'previous':str(predecessor)}),patch('workspace_updates.home_folders',return_value=[]):
                everywhere.refresh_skills(home)
            assert installed.read_text(encoding='utf-8')==everywhere.skill_text()
        assert 'What this workspace already holds' not in workspace_summary.note(bid,held='') and 'workspace_context.py search' in workspace_summary.note(bid,held='')
        # A message that clearly matches saved knowledge names it by headline; small talk adds nothing.
        assert any(r['title']=='Planning ahead helps long agent tasks' for r in workspace_context.related(bid,'Do agents that plan first finish long tasks better?'))
        assert workspace_context.related_note(bid,'hi, how are you?')=='' and workspace_context.related_note(bid,'Write a haiku about autumn')==''
        # A later or native-direct request sees the explicit ambition, without inheriting another chat's goal.
        intent={
            'biz':({'id':'biz_intent','object_type':'Business','name':'Research library','description':'Expert-level understanding for building useful systems.'},None),
            'current':({'id':'clm_current','object_type':'BusinessClaim','authority':'explicit_user','status':'approved','statement':'Build a world-class research library, with depth and broad coverage.'},None),
            'retired':({'id':'clm_retired','object_type':'BusinessClaim','authority':'explicit_user','status':'retired','statement':'Retired direction must not carry.'},None),
            'other-chat':({'id':'obj_other','object_type':'Objective','status':'active','name':'Another chat only','extensions':{'businessos':{'goal':{'scope':'chat'}}}},None)}
        with patch('workspace_summary.collections.inventory',return_value={'items':[]}),patch('workspace_summary.collections.projects.list_projects',return_value=[]):
            carried=workspace_summary.holdings(bid,index=intent)
        assert 'world-class research library' in carried and 'Retired direction' not in carried and 'Another chat only' not in carried
        assert 'Expert-level understanding' in workspace_summary.intent(bid,index=intent),'A native instruction cache hid the current purpose'
    print('Knowledge currency passed: sources kept as chosen, upkeep recorded, findings ordered and replaced as history, keepers shown, one change notice per run, reading across workspaces opt-in and read-only, starters current.')


if __name__=='__main__':main()
