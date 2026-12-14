"""Speech readiness refuses native download fallbacks before capture starts."""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
import json,os,subprocess,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,MagicMock
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))


def main():
 import workspace_voice as voice
 choice={'argv':['omp']};config={'stt.enabled':{'value':True},'modelRoles.dictation':{'value':'local/whisper-small'}}
 with patch('workspace_context_settings.run',return_value=json.dumps(config)),patch('workspace_agents.Metadata') as host:
  assert not voice.omp_status(choice,ROOT,{})['ready'];host.assert_not_called()
 config['modelRoles.dictation']['value']='openai/whisper-1'
 with patch('workspace_context_settings.run',return_value=json.dumps(config)),patch('workspace_agents.Metadata') as host:
  host.return_value.call.return_value={'models':[{'provider':'openai','id':'whisper-1','api':'openai-responses'}]}
  assert not voice.omp_status(choice,ROOT,{})['ready'],'A missing dictation role could download the native fallback'
  host.return_value.call.return_value={'models':[{'provider':'openai','id':'whisper-1','api':'openai-transcriptions'}]}
  assert voice.omp_status(choice,ROOT,{})['ready']
 import workspace_hermes_voice as hv
 fake=SimpleNamespace(_load_stt_config=lambda:{},_get_provider=lambda c:'local',_builtin_model_name=lambda *a:'not-cached',_HAS_FASTER_WHISPER=True)
 with patch.dict(sys.modules,{'speech.transcription':SimpleNamespace(transcriber=fake),'faster_whisper.utils':SimpleNamespace(download_model=lambda *a,**kw:(_ for _ in ()).throw(ValueError('not cached')))}):
  assert not hv.readiness()['ready']
 node=__import__('shutil').which('node')
 if node:subprocess.run([node,str(ROOT/'tests/workspace_voice_ui.cjs'),str(ROOT/'interface/app.js')],check=True)
 print('Speech preflight passed: local/missing/fallback models never start capture; native cloud API is verified, missing models remain a setup decision.')


if __name__=='__main__':main()
