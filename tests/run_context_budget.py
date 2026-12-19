#!/usr/bin/env python3
"""What AURA adds to every chat stays within a budget, so its cost to the person doesn't creep up release by release.

Measures the shared guidance, the bundled and personal skills, and AURA's tool definitions. Going over a ceiling is a
warning, never a failure: it asks whether the added words earn their place, and nothing is blocked while that is decided.
"""
try:import _isolation  # first: never touch this computer's own AURA, AI apps or sign-in entry
except ImportError:pass  # a packaged download or isolated-mode run: no one's own setup to protect
from pathlib import Path
import json
import os
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
# Characters, roughly four to a token. Each ceiling leaves room above today's size.
CEILINGS = {'shared guidance (CONTEXT.md)': 20000, 'bundled skill': 2000, 'personal skill, no workspaces': 1700, 'AURA tool definitions': 5300}

with tempfile.TemporaryDirectory() as state:
    os.environ['AURA_STATE_DIR'] = state  # no readable workspaces: the skill's fixed part only
    import aura_mcp
    import workspace_everywhere
    sizes = {'shared guidance (CONTEXT.md)': len((ROOT / 'CONTEXT.md').read_text(encoding='utf-8')),
             'bundled skill': len((ROOT / 'skills/viraltrac-aura/SKILL.md').read_text(encoding='utf-8')),
             'personal skill, no workspaces': len(workspace_everywhere.skill_text()),
             'AURA tool definitions': len(json.dumps(aura_mcp.TOOLS, ensure_ascii=False))}
over = {name: (size, CEILINGS[name]) for name, size in sizes.items() if size > CEILINGS[name]}
for name, size in sizes.items():print(f'{name}: {size} of {CEILINGS[name]} characters')
if over:
    print('Warning, over budget: ' + '; '.join(f'{n} {s} > {c}' for n, (s, c) in over.items()) +
          '. Trim it, or raise its ceiling here if the added words earn their place.')
else:print('Context budget passed: guidance, skills and tool definitions within their ceilings.')
