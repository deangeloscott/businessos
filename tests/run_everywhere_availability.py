"""A skill file, a shared skill, a disabled skill and native discovery are different facts. No model calls."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
import workspace_apps as apps
import workspace_everywhere as everywhere


def main():
    with tempfile.TemporaryDirectory(prefix='aura-skill-availability-') as t:
        root=Path(t);home=root/'home';home.mkdir()
        # Hermes uses the same native home for skills, Library and session records.
        with patch('workspace_apps.sys.platform','win32'):
            expected=root/'local'/'hermes'
            assert apps.personal_skills('hermes',home,{'LOCALAPPDATA':str(root/'local')})==expected/'skills'
            assert apps.session_store('hermes',{'LOCALAPPDATA':str(root/'local')},home)==expected/'state.db'
            assert apps.personal_skills('hermes',home,{})==home/'AppData/Local/hermes/skills'
        with patch('workspace_apps.sys.platform','linux'):
            assert apps.personal_skills('hermes',home,{})==home/'.hermes/skills'
        for app,folder in [('omp','.omp/agent'),('pi','.pi/agent')]:
            assert apps.personal_skills(app,home,{})==home/folder/'skills'
        profile=root/'hermes/profiles/research'
        assert apps.personal_skills('hermes',home,{'HERMES_HOME':str(profile)})==profile/'skills'
        # The installed OMP catalogue needs neither a selected model nor credentials.
        fixture=root/'omp.py'
        fixture.write_text("import json,os,sys\nif '--help' in sys.argv:print('  skill    Manage skills')\nelif sys.argv[1:]==['skill','list','--json']:print(json.dumps({'skills':json.loads(os.environ['AURA_SKILL_FIXTURE']),'warnings':[]}))\nelse:raise SystemExit('A skill check attempted another operation')\n",encoding='utf-8')
        shared=home/'.agents/skills/viraltrac-aura/SKILL.md'
        row={'name':'viraltrac-aura','filePath':str(shared),'hide':False}
        def omp(rows):return everywhere.verify('omp',[sys.executable,str(fixture),'--print'],root,{**os.environ,'AURA_SKILL_FIXTURE':json.dumps(rows)})
        result=omp([row]);assert result['discovery']=='found' and result['path']==str(shared)
        assert omp([{**row,'hide':True}])['discovery']=='manual'
        assert omp([])['discovery']=='not found'
        # Disabling a Hermes skill must never be reported as successful availability.
        with patch('workspace_hermes.metadata',return_value={'skills':[{'name':'viraltrac-aura','enabled':False}]}) as native:
            result=everywhere.verify('hermes',['hermes'],root,{'HERMES_HOME':str(profile)})
            assert result['discovery']=='disabled' and native.call_args.kwargs['name']=='research'
        with patch('workspace_hermes.metadata',return_value={'skills':[{'name':'viraltrac-aura','enabled':True}]}):
            assert everywhere.verify('hermes',['hermes'],root,{'HERMES_HOME':str(root/'hermes')})['discovery']=='found'
        # A failed native check is unknown, not absence or success.
        with patch('workspace_hermes.metadata',side_effect=ValueError('Native host unavailable')):
            assert everywhere.verify('hermes',['hermes'],root,{})['discovery']=='not checked'
    print('Skill availability passed: native platform/profile paths, shared skill discovery without a model, disabled/manual distinctions, failed checks remain unknown.')


if __name__=='__main__':main()
