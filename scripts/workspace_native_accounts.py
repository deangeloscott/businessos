"""Named accounts exposed by a native host. Never read or copy its credentials."""
import re
import subprocess
from functools import lru_cache


@lru_cache(maxsize=12)
def omp_pins(command):
    from workspace_agents import base_command
    try:
        import os
        p=subprocess.run([*base_command(list(command)),'--version'],capture_output=True,text=True,timeout=8,
                         creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        v=re.search(r'\b(\d+)\.(\d+)\.(\d+)\b',p.stdout)
        return bool(v and tuple(map(int,v.groups()))>=(18,18,6))
    except (OSError,subprocess.SubprocessError):return False


def read(kind,command,cwd,env,model=''):
    if kind!='omp' or not omp_pins(tuple(command)):return {'accounts':[],'scope':'native','note':'Choose accounts in this app’s native sign-in settings.'}
    from workspace_agents import Metadata
    host=Metadata(command,kind,cwd,env,model=model)
    try:
        state=host.call('get_state');provider=(state.get('model') or {}).get('provider')
        if not provider:return {'accounts':[],'scope':'chat','note':'Choose a model to see its provider’s accounts.'}
        rows=host.call('get_logout_accounts',providerId=provider).get('accounts') or []
        return {'scope':'chat','accounts':[{'id':provider+':'+str(r['credentialId']),'nickname':r['label'],'active':bool(r.get('active'))}
                for r in rows if r.get('type')=='oauth' and isinstance(r.get('credentialId'),int)],'note':'Selecting an account pins it to this OMP chat using its native account selector.'}
    finally:host.close()
