"""Use Hermes's configured transcription service, with installs/downloads disabled.

Executed by the installed Hermes Python, like its own audio upload endpoint.
Audio arrives from the browser's device, never the server's microphone.
"""
import json
import os
from pathlib import Path
import sys
import tempfile


def readiness():
    from speech.transcription import transcriber as stt
    config=stt._load_stt_config()
    provider=stt._get_provider(config)
    if provider not in {'local','openai','groq','mistral','xai','elevenlabs','deepinfra'}:
        return {'ready':False,'note':'Set up speech in Hermes first. Aura does not install speech models or dependencies.'}
    model=stt._builtin_model_name(provider,config,None)
    if provider=='local':
        if not stt._HAS_FASTER_WHISPER:
            return {'ready':False,'note':'Hermes needs its speech dependencies. Nothing has been installed.'}
        from faster_whisper.utils import download_model
        try:
            folder=Path(model) if Path(model).is_dir() else Path(download_model(model,local_files_only=True))
            if not all((folder/name).is_file() for name in ('model.bin','config.json','tokenizer.json')):
                raise ValueError('Incomplete model')
        except (OSError,ValueError,RuntimeError):
            return {'ready':False,'note':'Hermes needs a speech model download. Nothing has been downloaded.'}
    elif provider in {'openai','groq','deepinfra'} and not stt._HAS_OPENAI:
        return {'ready':False,'note':'Hermes needs its speech dependencies. Nothing has been installed.'}
    return {'ready':True,'backend':'hermes','capture':'browser','provider':provider,'model':model,
            'label':'Hermes · '+('on this computer' if provider=='local' else provider),
            'cost_note':'Uses your existing model.' if provider=='local' else 'Uses Hermes’s configured speech service. Speech charges are not reported by Hermes.'}


def main(root,mode,profile=''):
    sys.path.insert(0,str(Path(root).resolve()))
    os.environ.update(HERMES_DISABLE_LAZY_INSTALLS='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    import hermes_bootstrap  # Activate the installed dependency generation, as Hermes does.
    hermes_bootstrap.harden_import_path()
    if profile:
        from hermes_cli.profiles import get_profile_dir
        home=get_profile_dir(profile)
        if not home.is_dir():raise ValueError('The selected Hermes speech profile is unavailable.')
        from hermes_constants import set_hermes_home_override
        set_hermes_home_override(home)
    from hermes_cli.config import load_env
    load_env()
    status=readiness()
    if mode=='status' or not status['ready']:return status
    import base64
    data=json.load(sys.stdin)
    if data.get('provider')!=status['provider'] or data.get('model')!=status['model']:
        raise ValueError('Hermes speech settings changed. Your recording was not sent to another service.')
    suffix={'audio/webm':'.webm','audio/ogg':'.ogg','audio/mp4':'.m4a','audio/wav':'.wav'}.get(data.get('mime','').split(';')[0])
    if not suffix:raise ValueError('This recording format is not supported.')
    audio=base64.b64decode(data.get('audio',''),validate=True)
    if not audio or len(audio)>25*1024*1024:raise ValueError('Record up to 25 MB of audio.')
    from speech.voice.mode import transcribe_recording
    with tempfile.TemporaryDirectory(prefix='aura-native-voice-') as folder:
        path=Path(folder)/('recording'+suffix);path.write_bytes(audio)
        result=transcribe_recording(str(path))
    if not result.get('success'):raise ValueError(result.get('error') or 'Hermes could not transcribe this recording.')
    return {'text':result.get('transcript',''),'provider':result.get('provider') or status['provider'],
            'cost_reported':False,'cost_note':status['cost_note']}


if __name__=='__main__':
    try:result=main(*sys.argv[1:4])
    except Exception as error:result={'ready':False,'error':str(error)}
    print(json.dumps(result,ensure_ascii=True),flush=True)
