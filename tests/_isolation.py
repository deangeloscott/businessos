"""Tests never touch the computer's own AURA setup: its settings, the AI apps' homes (where AURA's skill and tools
live), the sign-in entry or Start menu shortcut, and the app folders under AppData. Every suite imports this first,
so running one on its own is as safe as running them all; run_all isolates once and the suites reuse it.

Only the real-apps check works with the person's installed apps on purpose, and it keeps its own throwaway workspace."""
import os
import tempfile
from pathlib import Path


def isolate(env=os.environ):
    # Session attribution belongs to the test fixture, including when launched from a live Codex chat.
    for name in ('CLAUDE_CODE_SESSION_ID','CODEX_THREAD_ID','PI_SESSION_ID','PI_SESSION_FILE','HERMES_SESSION_ID','ANTIGRAVITY_CONVERSATION_ID','AURA_PRODUCER','AURA_HOST_APP'):
        env.pop(name,None)
    if env.get('AURA_TEST_HOME'):return env  # already isolated by run_all or a parent test
    real_local = env.get('LOCALAPPDATA')
    state = tempfile.mkdtemp(prefix='aura-tests-state-')
    home = Path(state) / 'home'
    roaming, local = home / 'AppData/Roaming', home / 'AppData/Local'
    for folder in (roaming, local, home / '.config', home / '.local/state', home / '.local/share'):folder.mkdir(parents=True)
    env['AURA_STATE_DIR'] = state
    env.update(AURA_TEST_HOME=str(home), USERPROFILE=str(home), HOME=str(home), CODEX_HOME=str(home / '.codex'),
               CLAUDE_CONFIG_DIR=str(home / '.claude'), PI_CODING_AGENT_DIR=str(home / '.pi/agent'), HERMES_HOME=str(home / '.hermes'),
               APPDATA=str(roaming), LOCALAPPDATA=str(local), XDG_CONFIG_HOME=str(home / '.config'),
               XDG_STATE_HOME=str(home / '.local/state'), XDG_DATA_HOME=str(home / '.local/share'))
    # Browser tests still find the browsers installed for them.
    if real_local and not env.get('PLAYWRIGHT_BROWSERS_PATH') and (Path(real_local) / 'ms-playwright').is_dir():
        env['PLAYWRIGHT_BROWSERS_PATH'] = str(Path(real_local) / 'ms-playwright')
    return env


isolate()
