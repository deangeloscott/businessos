#!/usr/bin/env python3
"""AURA product-integrity gate.

Run every product-owned regression even when one fails so one local execution reveals
the complete failure set. Qualification-harness self-tests run separately under
`qualification/self_test.py` and are not counted as AURA product tests.
"""
import argparse
from pathlib import Path
import os,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--group',choices=('all','core','workspace','distribution','browser'),default='all')
group=parser.parse_args().group
env=dict(os.environ);env['PYTHONDONTWRITEBYTECODE']='1';env['PYTHONUTF8']='1'
# Tests are the same from inside an AI app as outside one: drop session ids the app gives its commands.
for name in ('CLAUDE_CODE_SESSION_ID','PI_SESSION_ID','PI_SESSION_FILE','HERMES_SESSION_ID','ANTIGRAVITY_CONVERSATION_ID','AURA_PRODUCER'):env.pop(name,None)
# Legacy fixtures use repository-relative paths. Never follow a user's selected
# workspace; individual external-workspace suites set their own isolated roots.
env['BUSINESSOS_WORKSPACE']=str(ROOT)
# Tests keep their settings, history and recent-workspace list away from the person's own AURA.
import shutil,tempfile
state=tempfile.mkdtemp(prefix='aura-tests-state-');env['AURA_STATE_DIR']=state
# Personal skill refreshes and native configuration checks must never touch the person's real app homes.
test_home=Path(state)/'home';test_home.mkdir()
env.update(USERPROFILE=str(test_home),HOME=str(test_home),CODEX_HOME=str(test_home/'.codex'),
           CLAUDE_CONFIG_DIR=str(test_home/'.claude'),PI_CODING_AGENT_DIR=str(test_home/'.pi/agent'),
           HERMES_HOME=str(test_home/'.hermes'))
TESTS=[
    'tests/run_viraltrac_connection.py',
    'tests/run_distribution.py',
    'tests/run_playbook_discovery.py',
    'tests/run_canonical_model_boundary.py',
    'tests/run_ecosystem_intelligence.py',
    'tests/run_intelligence_maturation.py',
    'tests/run_intelligence_evidence_closure.py',
    'tests/run_competitor_composition.py',
    'tests/run_monitoring_continuity.py',
    'tests/run_monitoring_pause.py',
    'tests/run_attention_platform_lifecycle.py',
    'tests/run_workflow_evolution_exchange.py',
    'tests/run_explicit_operating_knowledge.py',
    'tests/run_workspace_human_knowledge.py',
    'tests/run_component_distributions.py',
    'tests/run_workspace_migration_path_guard.py',
    'tests/run_agent_hardening.py',
    'tests/run_aura_entry.py',
    'tests/run_first_principles_interface.py',
    'tests/run_memory_interface.py',
    'tests/run_audit_repairs.py',
    'tests/run_setup_readiness.py',
    'tests/run_visual_workspace.py',
    'tests/run_workspace_conversations.py',
    'tests/run_workspace_assistants.py',
    'tests/run_workspace_coordination.py',
    'tests/run_workspace_native_interop.py',
    'tests/run_workspace_native_sessions.py',
    'tests/run_workspace_acp.py',
    'tests/run_workspace_hermes.py',
    'tests/run_workspace_composer.py',
    'tests/run_workspace_messages.py',
    'tests/run_workspace_native_queue.py',
    'tests/run_workspace_voice.py',
    'tests/run_workspace_insight.py',
    'tests/run_workspace_projects.py',
    'tests/run_workspace_native_goals.py',
    'tests/run_workspace_recovery_controls.py',
    'tests/run_workspace_library.py',
    'tests/run_workspace_documents.py',
    'tests/run_workspace_usage.py',
    'tests/run_workspace_updates.py',
    'tests/run_workspace_recovery.py',
    'tests/run_workspace_archive.py',
    'tests/run_workspace_continuity.py',
    'tests/run_workspace_sharing.py',
    'tests/run_workspace_organization.py',
    'tests/run_workspace_startup_schedules.py',
    'tests/run_workspace_accounts.py',
    'tests/run_workspace_views.py',
    'tests/run_knowledge_currency.py',
    'tests/run_everywhere_availability.py',
    'tests/run_context_budget.py',
    'tests/run_continue_and_terminal.py',
    'tests/run_workspace_signals.py',
    'tests/run_workspace_costs.py',
    'tests/run_workspace_app_updates.py',
    'tests/run_hermes_messages.py',
    'tests/run_native_chat_events.py',
    'tests/run_native_delivery.py',
    'tests/run_workspace_focus.py',
    'tests/run_workspace_summary.py',
    'tests/run_workspace_world.py',
    'tests/workspace_world_browser.py',
    'tests/run_workspace_example.py',
    'tests/run_runtime_bundle.py',
    'tests/run_bootstrap_reference_ids.py',
    'tests/run_preferences_multioperator.py',
    'tests/run_preference_task_constraint_separation.py',
    'tests/run_onboarding_context_hardening.py',
    'tests/run_brand_onboarding.py',
    'tests/run_run_provenance.py',
    'tests/run_run_continuity_receipt.py',
    'tests/run_organizational_state_truth.py',
    'tests/run_platform_python_compat.py',
    'tests/run_platform_semantic_reverification.py',
    'tests/run_local_evidence.py',
    'tests/run_decision_grounding.py',
    'tests/run_customer_facing_draft_provenance.py',
    'tests/run_customer_facing_qa_invariant.py',
    'tests/run_claim_manifest_operational_promises.py'
]
release_groups={
    'tests/run_distribution.py':'distribution',
    'tests/run_component_distributions.py':'distribution',
    'tests/workspace_world_browser.py':'browser',
    'tests/run_workspace_world.py':'core',
    'tests/run_workspace_conversations.py':'core',
}
selected=[test for test in TESTS if group=='all' or release_groups.get(test,'workspace' if test.startswith('tests/run_workspace_') else 'core')==group]
scope='product-integrity' if group=='all' else group
failures=[]
try:
    if group=='workspace':
        subprocess.run([sys.executable,str(ROOT/'scripts/generate_registry.py')],cwd=ROOT,env=env,check=True)
    for rel in selected:
        print(f'== {rel} ==',flush=True)
        started=time.monotonic()
        completed=subprocess.run([sys.executable,str(ROOT/rel)],cwd=ROOT,env=env)
        print(f'   {time.monotonic()-started:.1f}s',flush=True)
        if completed.returncode!=0:failures.append((rel,completed.returncode))
finally:shutil.rmtree(state,ignore_errors=True)
if failures:
    print(f'\nAURA {scope} gate failed: {len(failures)}/{len(selected)} suites failed')
    for rel,code in failures:print(f'- {rel} (exit {code})')
    raise SystemExit(1)
suffix='suite' if len(selected)==1 else 'suites'
print(f'all AURA {scope} tests passed: {len(selected)} {suffix}')
