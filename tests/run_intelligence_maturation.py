#!/usr/bin/env python3
"""Regression checks for durable intelligence without semantic/runtime control."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from _common import workflow_files,read_frontmatter
from generate_knowledge_layer import _page_for,_entry,_tracked_subjects
from validate_research_evidence import DIRECT_ACQUISITION_METHODS,DISCOVERY_ONLY_METHODS,_capture_quality


def fail(msg): raise AssertionError(msg)
def workflow(workflow_id):
    for p in workflow_files():
        meta,body=read_frontmatter(p)
        if meta.get('id')==workflow_id:return p,meta,body
    fail(f'missing Workflow {workflow_id}')


def main():
    policy=ROOT/'core/policies/intelligence-foundation.md'
    if not policy.exists():fail('missing shared intelligence foundation policy')
    ptext=policy.read_text()
    for phrase in ['The organization is the durable unit of intelligence','Shared mechanics, domain-specific meaning','Tool/model neutral','Minimum sufficient research','Contextual comparison','Human and machine legibility']:
        if phrase not in ptext:fail(f'intelligence foundation missing invariant: {phrase}')
    if 'universal capability' in ptext.lower() or 'provider-neutral capability' in ptext.lower():fail('intelligence foundation retained invented capability ontology')

    research=(ROOT/'core/policies/research-evidence.md').read_text()
    for phrase in ['Modality-specific support boundary','image_inspection','audio_inspection','video_inspection','transcript_read','does not establish tone','Transcript-only evidence can support spoken-language claims']:
        if phrase not in research:fail(f'research evidence policy missing multimodal boundary: {phrase}')
    for method in ['image_inspection','audio_inspection','video_inspection','transcript_read','document_visual_inspection']:
        if method not in DIRECT_ACQUISITION_METHODS:fail(f'multimodal acquisition method not support-grade: {method}')
    if not {'search_result','ai_summary'} <= DISCOVERY_ONLY_METHODS:fail('discovery-only evidence boundary regressed')
    media_source={'extensions':{'businessos_evidence':{'capture_status':'captured','acquisition_method':'video_inspection','asset_refs':['ast_frame']}}}
    if not _capture_quality(media_source)[0]:fail('direct inspected media with preserved evidence should pass capture-quality floor')
    unseen_summary={'extensions':{'businessos_evidence':{'capture_status':'captured','acquisition_method':'ai_summary','captured_text':'model summary'}}}
    if _capture_quality(unseen_summary)[0]:fail('AI summary of unseen media must remain discovery-only')

    schema=json.loads((ROOT/'core/schemas/intelligence/source-profile.schema.json').read_text());props=schema.get('properties',{})
    for field in ['subject_key','subject_name','subject_kind','subject_relationships','source_modalities','monitoring_questions','material_change_signals','monitoring_cadence','monitoring_signal_cadences','monitoring_notification','last_material_change_at']:
        if field not in props:fail(f'SourceProfile missing intelligence-maturation field {field}')
    required=set(schema.get('required',[]))
    optional_monitoring={'subject_key','subject_name','subject_kind','source_modalities','monitoring_questions','monitoring_cadence','monitoring_signal_cadences','monitoring_notification'}
    if optional_monitoring & required:fail('SourceProfile made optional subject/watch enrichment mandatory for every source')
    rels=set(props['subject_relationships']['items']['enum'])
    if {'customer','prospect'} & rels:fail('shared public subject monitoring must not become a customer/prospect surveillance relationship model')

    helper=(ROOT/'scripts/upsert_source_profile.py').read_text()
    for flag in ['--subject-key','--subject-name','--subject-kind','--subject-relationship','--source-modality','--monitoring-question','--material-change-signal','--cadence-mode','--cadence-expression','--cadence-source','--signal-cadence-json','--notification-mode']:
        if flag not in helper:fail(f'SourceProfile helper missing {flag}')
    if '--owner-system' in helper:fail('SourceProfile helper regained internal AURA ownership')

    _,subject_meta,subject_body=workflow('core.intelligence.subject-monitoring')
    if subject_meta.get('type')!='workflow':fail('subject monitoring must be represented as a Workflow')
    for phrase in ['one SourceProfile per source/surface','shared `subject_key`','text, documents, images, audio, video, transcripts','Cadence and `next_check_at` are organizational monitoring intent','never proof that a background task exists','monitoring_signal_cadences','notification intent separate','material-change-oriented default','set up the collection\'s check where it runs with the app closed','The watch itself is a maintained collection']:
        if phrase not in subject_body:fail(f'subject monitoring missing behavior: {phrase}')
    if subject_meta.get('workflows'):fail('subject monitoring reintroduced machine-readable Workflow composition')
    if 'core.intelligence.ecosystem.maintain-source-profile' not in subject_body or 'not a mandatory stage' not in subject_body:fail('subject monitoring lost advisory SourceProfile operating knowledge')
    if 'AURA capability declarations' in subject_body:fail('subject monitoring reintroduced AURA-owned capability vocabulary')

    if (ROOT/'core/contracts/routing/resolve-intent').exists():fail('retired semantic intent resolver still exists in Core')
    core_map=json.loads((ROOT/'core/process-map.json').read_text());activities=core_map.get('activities',[]);entry_ids=[a.get('entry_workflow') for a in activities]
    if any(a.get('id')=='resolve-intent' or a.get('entry_workflow')=='core.routing.resolve-intent' for a in activities):fail('Core process map reintroduced semantic intent routing')
    if 'core.intelligence.subject-monitoring' not in entry_ids:fail('Core process map missing durable subject monitoring')
    if 'core.monitoring.status' not in entry_ids:fail('Core process map missing human monitoring status view')

    for rel,phrases in {
        'systems/competitor-intelligence/DEFAULTS.md':['Contextual Competitive Set','geography/service area','aspirational/category-benchmark'],
        'systems/customer-intelligence/DEFAULTS.md':['Decision Context and Motivations','loss avoidance','status/identity'],
        'systems/content-synthesis/DEFAULTS.md':['TOF/MOF/BOF','up to three genuinely distinct options','Content Stretching'],
        'systems/marketing-synthesis/DEFAULTS.md':['Persuasion Context','Marketing Doctrine and Baseline Excellence','up to three genuinely distinct strategic options','Offer and Value Reasoning'],
        'systems/seo-aeo/DEFAULTS.md':['Contextual Organic Competition','local/map packs','national category giant'],
        'systems/customer-optimization/DEFAULTS.md':['mutually valuable','cost-to-serve','High-value customer','value-at-risk'],
    }.items():
        text=(ROOT/rel).read_text()
        for phrase in phrases:
            if phrase not in text:fail(f'{rel} missing intelligence behavior: {phrase}')

    _,value_meta,value_body=workflow('customer-optimization.measurement.customer-value')
    for phrase in ['customer ROI/value realization','LTV','cost-to-serve','high spend alone','risk likelihood','value/consequence at risk']:
        if phrase not in value_body:fail(f'customer-value Workflow missing {phrase}')
    if value_meta.get('owner_system')!='customer-optimization':fail('customer-value knowledge owner changed')
    if 'routed to the correct semantic owner' in value_body:fail('customer-value Workflow reintroduced semantic routing')
    if 'continue directly' not in value_body:fail('customer-value Workflow lost direct-continuation boundary')
    co_map=json.loads((ROOT/'systems/customer-optimization/process-map.json').read_text())
    if 'customer-optimization.measurement.customer-value' not in [a.get('entry_workflow') for a in co_map.get('activities',[])]:fail('Customer Optimization process map missing customer-value analysis')

    source_profile={'id':'sprof_demo','object_type':'SourceProfile','subject_name':'Example Creator','subject_kind':'creator','subject_relationships':['thought_leader'],'source_reference':'https://example.com/channel','source_modalities':['video'],'watch_status':'active','attention_priority':'medium','discovery_reason':'Learn durable content mechanisms.','monitoring_questions':['What topics are changing?'],'material_change_signals':['Major positioning shift'],'monitoring_cadence':{'mode':'recurring','expression':'weekly','source':'inferred','timezone':None,'notes':None},'monitoring_notification':{'mode':'material_changes_only','source':'policy','notes':None},'last_checked_at':'2026-08-29T00:00:00Z','next_check_at':'2026-09-05T00:00:00Z'}
    profile_path=ROOT/'instances/example/intelligence/source-profiles/sprof_demo.json'
    if _page_for(source_profile)!='Tracked-Subjects':fail('SourceProfile human view is not routed to Tracked-Subjects')
    rendered=_entry(source_profile,profile_path)
    for phrase in ['Example Creator','thought_leader','What topics are changing?','Major positioning shift','Cadence intent','Notification intent','material_changes_only','Scheduling/execution is runtime state outside AURA','do not prove a background task exists','Last checked','Next useful check']:
        if phrase not in rendered:fail(f'tracked-subject entry view missing {phrase}')
    grouped=_tracked_subjects([(source_profile,profile_path)])
    for phrase in ['Example Creator','creator','thought_leader','Cadence intent','Notification intent','material_changes_only','Runtime scheduling','external / not inferred by AURA','What topics are changing?','Major positioning shift','Next useful check']:
        if phrase not in grouped:fail(f'tracked-subject grouped human view missing {phrase}')

    print('AURA intelligence maturation regressions passed: durable monitoring intent, multimodal evidence, contextual intelligence, model-owned semantics, customer value, and human/machine legibility')

if __name__=='__main__':main()
