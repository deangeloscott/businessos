#!/usr/bin/env python3
"""Protect bounded Playbook/Workflow discovery without testing model semantics."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
from pathlib import Path
import json,sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from find_playbooks import find_candidates as find_playbooks
from find_workflows import find_candidates as find_workflows
from operating_knowledge import installed_playbooks
from resolve_workflow import resolve_workflow
import process_plan


def req(condition,message):
    if not condition:raise AssertionError(message)


def main():
    registry={row['id']:row for row in json.loads((ROOT/'generated/workflow-registry.json').read_text()).get('workflows',[])}
    playbook_ids={row['id'] for row in installed_playbooks(list(registry.values()))}
    req((ROOT/'generated/workflow-candidate-index.json').exists(),'Workflow candidate index was not generated')
    req(not (ROOT/'generated/playbook-candidate-index.json').exists(),'retired flattened playbook candidate index still exists')
    req(not (ROOT/'generated/route-index.json').exists(),'retired route index still exists')
    req(not (ROOT/'scripts/route_task.py').exists(),'retired route_task helper still exists')
    req(not (ROOT/'scripts/route_and_resolve.py').exists(),'retired route_and_resolve helper still exists')

    cases=[
        'Create a webinar.','Research our competitors and tell us where we can win.',
        'Why are customers leaving?','Create a presentation for our sales meeting.',
        'Research industry news that matters to us.','Figure out where customers are getting stuck.',
    ]
    for text in cases:
        rows=find_playbooks(text,5)
        req(len(rows)<=5,f'Playbook search exceeded bound for {text!r}: {len(rows)}')
        for row in rows:
            req(row.get('id') in playbook_ids,f'Playbook search returned unknown Playbook: {row}')
            req(row.get('selection_authority') is False,f'Playbook search claimed semantic authority: {row}')
            req(isinstance(row.get('matched_terms'),list),'Playbook discovery must expose lexical matches for model judgment')

    webinar=find_playbooks('Create a webinar.',5)
    req(any(row.get('entry_workflow')=='marketing.assets.webinar' for row in webinar),f'Webinar production Playbook was not discoverable: {webinar}')
    competitors=find_playbooks('Research our competitors and tell us where we can win.',5)
    req(any(row.get('id')=='competitor-research' for row in competitors),f'Competitor Research Playbook was not discoverable: {competitors}')

    # General research is navigation to existing expertise, not a domain-specific route.
    for question in ('Review scientific evidence on a research question and explain disagreements.',
                     'Investigate whether a public claim is supported by independent evidence.',
                     'Compare alternatives for our research project.'):
        rows=find_playbooks(question,3)
        req(any(row['id']=='research-investigation' for row in rows),f'General research expertise was not discoverable: {question!r}')
    with patch.object(process_plan,'workflow_map',side_effect=AssertionError('General research must not preload a procedure library')):
        research=process_plan.build_process_plan(playbook_id='research-investigation')
    req(research['entry_workflow'] is None and research['entry_workflow_view'] is None,'General research imposed one mandatory entry method')
    req(all(wid in registry for _,wid in research['playbook']['routes']),'Research navigation points to missing operating knowledge')

    # Selecting a method parses each authored header once and reuses its path.
    # This guards the repeated full scan, without using a timing-dependent assertion.
    with patch.object(process_plan,'read_frontmatter',wraps=process_plan.read_frontmatter) as reads:
        selected=process_plan.build_process_plan(workflow_id='industry.analysis.evidence-synthesis')
    paths=[call.args[0] for call in reads.call_args_list]
    req(len(paths)==len(set(paths)),'Workflow browse view reparsed files to recover a path it already read')
    req(selected['workflow_view']['path']==registry['industry.analysis.evidence-synthesis']['path'],'Selected research source path changed or was lost')

    workflow_cases=[
        ('Compare competitor pricing.','competitor.analysis.pricing','competitor-intelligence'),
        ('Create a publish-ready article.','content.production.article','content-synthesis'),
        ('Check our landing page claims.','marketing.landing-page.qa','marketing-synthesis'),
        ('Design a thumbnail cover.','content.production.thumbnail','content-synthesis'),
        ('Create an infographic.','content.production.infographic','content-synthesis'),
    ]
    for text,expected,owner in workflow_cases:
        rows=find_workflows(text,6,owner)
        req(len(rows)<=6,f'Workflow search exceeded bound for {text!r}: {len(rows)}')
        req(any(row.get('workflow_id')==expected for row in rows),f'expected Workflow {expected} not discoverable for {text!r}: {rows}')
        for row in rows:
            req(row.get('workflow_id') in registry,f'Workflow search returned unknown Workflow: {row}')
            req(row.get('selection_authority') is False,f'Workflow search claimed semantic authority: {row}')
            req(row.get('path')==registry[row['workflow_id']].get('path'),f'Workflow candidate lost its authored source path: {row}')
            req(isinstance(row.get('matched_terms'),list),'Workflow discovery must expose lexical matches for model judgment')

    # Function/request scaffolding alone must not manufacture a candidate set.
    req(find_playbooks('the and for with')==[],'stopword-only Playbook request should abstain')
    req(find_workflows('the and for with')==[],'stopword-only Workflow request should abstain')

    exact='content.production.presentation';rows=find_workflows(exact,3,'content-synthesis')
    req(rows and rows[0].get('workflow_id')==exact,'exact Workflow ID should be the highest Workflow candidate')
    path,meta=resolve_workflow(exact)
    req(meta.get('id')==exact and meta.get('type')=='workflow' and path.exists(),'exact selected Workflow ID did not resolve deterministically')

    print('Playbook/Workflow discovery passed: bounded navigation, model-owned semantic selection, exact Workflow resolution')

if __name__=='__main__':main()
