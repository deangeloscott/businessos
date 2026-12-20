"""Check the same saved facts through the model, collection and correction interfaces."""
try:import _isolation
except ImportError:pass
import json,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from run_knowledge_currency import finding,rejects
from _common import object_index
from setup import setup
from remember import remember
from correction_impacts import pending_corrections
import aura_mcp as mcp,workspace_context as context,workspace_collections as collections


def check(bid,root):
    def call(tool,**args):
        result=mcp.call(tool,{'business':bid,**args},str(root))
        assert not result['isError'],result
        text=result['content'][0]['text']
        return json.loads(text.split('\n',1)[1] if tool=='aura_save' else text)
    def change(ref,content,**more):
        return remember(bid,{'objects':[{'object_ref':ref,'content':content,**more}]})
    def get(ref):return object_index(bid)[ref][0]
    def pending():return pending_corrections(object_index(bid))['pending_event_count']
    def update(cid,key,**fields):
        return collections.apply(bid,cid,{'run_id':key,'revision':collections.revision(collections.read(bid,cid)),
            'items':[{'id':item,**fields}]})
    def feedback(action,**fields):
        return collections.feedback(bid,cid,{'revision':collections.revision(collections.read(bid,cid)),
            'item_id':item,'action':action,**fields})
    cid,other=[collections.create(bid,{'name':name,'key':name.lower()})['id'] for name in ('Offers','Alternatives')]
    item='frame / "mini" --id x'
    origin='https://example.org/catalog'
    for col,title in ((cid,'Tangerine easel'),(other,'Oak easel')):
        update(col,'first',title=title,fields={'price':50,'size':'A4'},source_refs=[origin])
    ref=cid+'/'+item
    row=call('aura_search',words='Tangerine easel')['results'][0]
    assert row['ref']==ref==call('aura_collection',action='show',id=cid)['items'][0]['ref']
    assert call('aura_open',ref=ref)['item']['id']==item
    f=finding(bid,'Tangerine easel costs fifty.','supported',cid)
    g=finding(bid,'Canvas mounting options.','candidate',cid)
    change(f,{'title':'Tangerine easel price','subject_refs':[ref]})
    obj=get(f)
    assert not obj.get('reviewed_at')
    text='Tangerine easel price'
    rows=context.related(bid,text,others=False)
    assert any(r['kind']=='finding' and r['updated'] and not r['checked'] for r in rows),rows
    assert 'updated ' in context.related_note(bid,text) and 'checked ' not in context.related_note(bid,text)
    with patch('_common.object_index',return_value={f:(obj,None),**{i:({'object_type':'Insight','statement':'Other'},None) for i in range(30)}}):
        assert not context.topical(bid,text)[0]['checked']
        import workspace_everywhere as everywhere
        with patch.object(everywhere,'readable',return_value=[]),patch.object(everywhere,'workspace_of',return_value=root),patch.object(everywhere,'business_directory',return_value=[{'id':bid}]):
            note=everywhere.matches(text,root)
            assert 'updated ' in note and 'checked ' not in note and 'reviewed ' not in note,note
    foreign={'object_type':'Insight','workspace':'Reading room','title':text,'matched_terms':['easel','price'],
             'path':str(root/'no-longer-here.json'),'updated_at':'2025-06-03'}
    with patch('workspace_reading.search',return_value=[foreign]):
        last=context.related(bid,text,limit=20)[-1]
        assert last['where']=='Reading room' and last['updated']=='2025-06-03' and not last['checked']
    reviewed='2023-04-15T00:00:00Z'
    assert context.context_facts(context._dates({},'2026-01-01'))=='updated 2026-01-01'
    assert context.context_facts(context._dates({'reviewed_at':reviewed,'updated_at':'2025-02-01'}))=='reviewed 2023-04-15, updated 2025-02-01'
    path=root/'attachments'/bid/'work'/'offers.md'
    path.parent.mkdir(exist_ok=True,parents=True);path.write_text('Original',encoding='utf8')
    asset={'asset_type':'document','business_role':'Price guide','status':'draft','version':'1',
           'location_reference':path.relative_to(root).as_posix(),'basis_refs':[ref,f,ref]}
    a=call('aura_save',objects=[{'object_type':'Asset','content':asset}])['objects'][0]['id']
    for invalid in (a,[a],['ins_other_business'],[cid+'/missing'],[item],['@missing']):
        rejects(lambda:change(a,{'basis_refs':invalid}))
    change(a,{'version':'2'})
    assert get(a)['extensions']['businessos']['basis_refs']==[ref,f]
    details=call('aura_open',ref=ref)
    assert details['known_about'][0]['id']==f and details['used_by'][0]['id']==a
    where=call('aura_open',ref=f)['where']
    assert where['used_by']==details['used_by'] and where['subjects'][0]['ref']==ref
    assert not collections.show(bid,other,item_id=item)['used_by']
    baseline=pending()
    links=get(f)['evidence_links']
    extra={'ref':g,'relationship':'contextualizes'}
    assert not change(f,{'evidence_links':links+[extra]})['corrections']
    assert not change(f,{'reviewed_at':reviewed})['corrections']
    assert not change(f,{'extensions':{'businessos':{'collection_refs':[other,cid]}}})['corrections']
    assert 'reviewed 2023-04-15' in context.related_note(bid,text)
    source=next(o for o,_ in object_index(bid).values() if o['object_type']=='SourceRecord')
    sid=source['id']
    assert not change(sid,{'retrieved_at':reviewed})['corrections']
    assert pending()==baseline
    assert any(o.get('change_kind')=='retrieval_update' and o['before_state']['retrieved_at']==source['retrieved_at']
               for o,_ in object_index(bid).values())
    assert change(sid,{'retrieved_at':source['retrieved_at']},correction_summary='Date affects applicability')['corrections']
    assert change(sid,{'published_at':reviewed})['corrections']
    assert change(f,{'evidence_links':links})['corrections']
    assert change(f,{'evidence_links':links+[extra]},correction_summary='Review this connection')['corrections']
    assert change(f,{'evidence_links':links+[dict(extra,relationship='contradicts')]})['corrections']
    assert change(f,{'status':'candidate'})['review_files']['by_record'][f][0]['id']==a
    changed=change(f,{'statement':'Tangerine easel now costs sixty.'})
    assert changed['review_files']['by_record'][f][0]['id']==a and pending()>baseline
    before=pending()
    assert not change(f,{'reviewed_at':'2024-01-01T00:00:00Z'})['corrections'] and pending()==before
    assert 'check_also' not in update(other,'second',fields={'price':60})
    assert 'check_also' not in update(cid,'again',fields={'price':50})
    assert 'check_also' not in update(cid,'refresh',source_refs=[{'reference':origin,'last_checked_at':reviewed}])
    receipt=update(cid,'second',fields={'price':60})
    assert receipt['changes'][0]['ref']==ref
    assert update(cid,'second',fields={'price':60})['changes']==receipt['changes']
    assert {x['id'] for x in receipt['check_also']['by_result'][ref]}=={a,f}
    assert collections.show(bid,cid,item_id=item)['item']['fields']=={'price':60,'size':'A4'}
    assert 'check_also' not in feedback('acknowledge')
    assert 'check_also' in feedback('correct',correction={'title':'Updated name'})
    assert collections.finding_context(bid,f)['subjects'][0]['title']=='Updated name'
    assert 'check_also' in feedback('clear-correction')
    assert path.read_text(encoding='utf8')=='Original'
    change(a,{'status':'archived'})
    assert not collections.finding_context(bid,f)['used_by'] and not collections.show(bid,cid,item_id=item)['used_by']
    change(a,{'status':'draft'})
    change(a,{'basis_refs':[]})
    assert not collections.finding_context(bid,f)['used_by'] and not collections.show(bid,cid,item_id=item)['used_by']
    assert pending()>=before

    # A local view and the source can both change while someone is comparing them.
    import asset_views as views, workspace_documents as docs
    view=root/'preview.md';view.write_text('Original')
    change(a,{'basis_refs':[ref]})
    views.add(bid,path,'Notes','https://example.org/a',str(view))
    view.write_text('Edited remotely')
    views.pulled(bid,path,'Notes','2')
    assert path.read_text()=='Edited remotely'
    path.write_text('Edited here');view.write_text('New remote edit')
    views.add(bid,path,'Notes','https://example.org/a',str(view))
    status=views.status(bid,path);row=status['views'][0]
    assert row['edited_in_app'] and row['file_changed_since']
    merge=dict(content='Combined',merged=True,expected_revision=status['revision'],expected_view_revision=row['current_view_revision'])
    path.write_text('Intervening edit')
    rejects(lambda:views.pulled(bid,path,'Notes','3',**merge),'changed')
    assert path.read_text()=='Intervening edit'
    views.add(bid,path,'Notes','https://example.org/b','two')
    rejects(lambda:views.gone(bid,path,'Notes'),'several')
    views.gone(bid,path,'Notes',ref='two')
    merge['expected_revision']=views.status(bid,path)['revision']
    views.pulled(bid,path,'Notes','3',ref=str(view),**merge)
    assert path.read_text()=='Combined' and views.status(bid,path)['views'][1]['status']=='unavailable'
    for mode in ('version','copy'):
        saved=docs.save(path,bid,{'mode':mode,'content':'Guide','expected_revision':docs.revision(path)},True,get(a))
        meta=get(saved['asset']).get('extensions',{}).get('businessos',{})
        assert 'views' not in meta and meta.get('basis_refs',[])==([ref] if mode=='version' else [])
    update(cid,'closed',state='closed')
    doc=collections.read(bid,cid)
    doc['items'][0]['updated_at']='2020-01-01T00:00:00Z'
    collections.persist(bid,doc)
    rejects(lambda:update(cid,'reuse',title='Different product'),'archived')
    assert collections.outside_row(bid,ref)[1]['archived']=='2020'
    assert len(collections.show(bid,cid,item_id=item)['used_by'])==2
    assert collections.finding_context(bid,f)['subjects'][0]['ref']==ref


def main():
    with tempfile.TemporaryDirectory(prefix='aura-links-') as t,patch.dict(os.environ):
        base=Path(t);root=base/'workspace'
        os.environ.update(BUSINESSOS_WORKSPACE=str(root),BUSINESSOS_WORKSPACE_CONFIG=str(base/'pointer.json'),AURA_STATE_DIR=str(base/'state'))
        check(setup(organization='Art supply')['business_id'],root)
    print('Continuity passed: dates, evidence, explicit corrections, result and file links, review boundaries.')


if __name__=='__main__':main()
