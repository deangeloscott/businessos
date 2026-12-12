"""Small project-local pointers for documented native instruction files."""
from pathlib import Path
import re


GUIDES = {
    'codex': ('https://learn.chatgpt.com/docs/codex/cli', 'Install the Codex command connection, then open Codex and sign in with your supported account.'),
    'claude': ('https://code.claude.com/docs/en/quickstart', 'Install Claude Code for your computer, then open it and sign in. A Claude desktop sign-in alone may not expose its command connection.'),
    'pi': ('https://pi.dev/docs/latest', 'Install Pi using its setup guide, then open Pi and connect your model account or local model.'),
    'omp': ('https://github.com/can1357/oh-my-pi#installation', 'Install OMP using its setup guide, then open OMP and connect your model account or local model.'),
    'hermes': ('https://hermes-agent.nousresearch.com/docs/getting-started/installation', 'Install Hermes using its platform guide, then open Hermes and complete its model connection.'),
    'antigravity': ('https://antigravity.google/download/', 'This connection needs the agy command. If your app does not provide it, paste the connection instructions below into your AI app for help.'),
}


START, END = '<!-- AURA workspace attachment -->', '<!-- /AURA workspace attachment -->'


def attachment_block(product, workspace):
    """The one managed pointer: go straight to the shared guidance, with a short map of what the workspace holds, so an
    app used directly (not through AURA's chat) sees it too. AURA refreshes the map when it opens and after work changes it."""
    product = Path(product)
    return (START + f'\nFor organizational work, read `{product / "CONTEXT.md"}` once, unless AURA already gave you its text in this chat. AURA product folder: `{product}`.\n'
            # No path here: a copied or moved workspace keeps this text until AURA next opens it, and models follow a written
            # path over the folder they are in, so work in the copy would land in the original.
            'Organization workspace: the project folder that holds this file. Use AURA helpers with BUSINESSOS_WORKSPACE set to that folder. '
            'Resolve the intended business; do not guess across businesses.\n'
            'The user owns this workspace. Customize its optional visual interface in an organization-owned copy, '
            f'using `{product / "docs/visual-workspace.md"}`.\n' + workspace_map(product, workspace) + END)


MAP_HEADING = 'What this workspace holds (kept current by AURA; a starting point, not a limit):'


def workspace_map(product, workspace):
    """What each organization here holds, and the one lookup that searches it. Empty when nothing is saved yet."""
    try:
        from _common import workspace_scope, business_directory
        import workspace_summary
        with workspace_scope(workspace):
            businesses = business_directory()
            held = [workspace_summary.holdings(b['id']) for b in businesses[:3]]
            ids = [b['id'] for b in businesses[:3]]
    except Exception:return ''  # the pointer above still works without the map
    held = [h for h in held if h]
    if not held:return ''
    search = f'`{Path(product) / "scripts/workspace_context.py"}` search --business-id {ids[0] if len(ids) == 1 else "<id>"} --search <words>'
    return MAP_HEADING + '\n' + '\n'.join(held) + f'\nLook up anything saved with AURA\'s aura_search tool when this app has it, or with {search}.\n'


def carries_map(kind, workspace, held):
    """Whether the instruction file this app reads already carries this map, so a chat need not repeat it."""
    names = {'claude': ('CLAUDE.md', '.claude/CLAUDE.md'), 'codex': ('AGENTS.md',), 'pi': ('AGENTS.md', 'AGENTS.override.md'), 'omp': ('AGENTS.md',),
             'hermes': ('.hermes.md', 'HERMES.md', 'AGENTS.override.md', 'AGENTS.md', 'CLAUDE.md')}.get(kind, ())
    if not held:return False
    for name in names:
        try:text = (Path(workspace) / name).read_text(encoding='utf-8')
        except OSError:continue
        if START in text and held in text:return True
    return False


def attach(kind, product, workspace):
    product, workspace = Path(product).resolve(), Path(workspace).resolve()
    import workspace_apps
    name = workspace_apps.APPS.get(kind, {}).get('guidance') if kind in {'claude', 'pi', 'omp'} else None
    if kind == 'claude' and not (workspace / name).exists() and (workspace / '.claude/CLAUDE.md').is_file():
        name = '.claude/CLAUDE.md'
    if kind == 'pi' and (workspace / 'AGENTS.override.md').exists():
        name = 'AGENTS.override.md'
    if kind == 'hermes':
        name = next((n for n in ('.hermes.md','HERMES.md','AGENTS.override.md','AGENTS.md','CLAUDE.md') if (workspace/n).exists()), 'AGENTS.md')
    if not name:
        return {'status':'request-guidance', 'note':'AURA guidance is supplied with requests from this interface.'}
    path = workspace / name
    if path.is_symlink() or not path.resolve().is_relative_to(workspace):
        raise ValueError('Workspace instructions are linked elsewhere. Ask your AI to attach AURA without replacing them.')
    current = path.read_text(encoding='utf-8') if path.exists() else ''
    if workspace == product and path.is_file():
        return {'instructions':str(path), 'status':'project-guidance'}
    start, end = '<!-- AURA workspace attachment -->', '<!-- /AURA workspace attachment -->'
    if (start in current) != (end in current):
        raise ValueError('An unfinished AURA instruction was found. Ask your AI to check it; existing instructions were kept.')
    block = attachment_block(product, workspace)
    pattern = re.escape(start) + r'[\s\S]*?' + re.escape(end)
    updated = re.sub(pattern, lambda _:block, current) if start in current else current.rstrip() + '\n\n' + block + '\n'
    if updated != current:
        temporary = path.with_suffix(path.suffix + '.aura-tmp')
        temporary.write_text(updated.lstrip('\n'), encoding='utf-8')
        temporary.replace(path)
    # Preparing a native instruction is not a claim the host has loaded it.
    return {'instructions':str(path), 'status':'prepared'}


def refresh(product, workspace):
    """Refresh only existing managed pointers when opening with a newer AURA."""
    workspace = Path(workspace).resolve()
    for name in ('CLAUDE.md','.claude/CLAUDE.md','AGENTS.md','AGENTS.override.md','.hermes.md','HERMES.md'):
        path = workspace / name
        if path.is_file() and path.resolve() == path:
            text = path.read_text(encoding='utf-8')
            start, end = '<!-- AURA workspace attachment -->', '<!-- /AURA workspace attachment -->'
            if start in text and end in text:
                block = attachment_block(product, workspace)
                updated = re.sub(re.escape(start)+r'[\s\S]*?'+re.escape(end), lambda _:block, text)
                if updated != text:
                    temporary = path.with_suffix(path.suffix + '.aura-tmp')
                    temporary.write_text(updated, encoding='utf-8')
                    temporary.replace(path)
    skill = workspace / '.agents/skills/viraltrac-aura/SKILL.md'
    if skill.is_file() and not skill.is_symlink() and '<!-- AURA native Skill pointer -->' in skill.read_text(encoding='utf-8'):
        import workspace_codex
        workspace_codex.attach(product, workspace)
