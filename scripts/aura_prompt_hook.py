#!/usr/bin/env python3
"""Claude Code message hook (UserPromptSubmit), added only when the person turns it on in AURA > AI apps.

When a message clearly shares words with saved findings, decisions or files (in the AURA workspace Claude Code is in,
and in workspaces that allow reading), it names up to four with their status and date, as AURA's own chat does. It adds
nothing otherwise, never blocks a message and never fails one: any problem here leaves the message as it was.
"""
import json
import os
import sys
from pathlib import Path


def main():
    try:data = json.load(sys.stdin)
    except ValueError:return
    prompt = str(data.get('prompt') or '').strip()
    if len(prompt) < 8 or prompt.startswith('/'):return
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from workspace_everywhere import matches
    note = matches(prompt, data.get('cwd') or os.getcwd())
    if note:print(json.dumps({'hookSpecificOutput': {'hookEventName': 'UserPromptSubmit', 'additionalContext': note}}))


if __name__ == '__main__':
    try:main()
    except Exception:pass  # a convenience: the message goes ahead unchanged
