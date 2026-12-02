"""Read-only discovery of workspace documents and explicit finding replacements."""
from collections import defaultdict
from pathlib import Path
import json
import re
import time

from _common import describe_object, object_index, workspace_root, workspace_scope
from workspace_goals import discoverable

TEXT_TYPES = {'.txt', '.md', '.markdown', '.rst', '.csv', '.tsv', '.json', '.yaml',
              '.yml', '.toml', '.html', '.htm', '.xml', '.log'}
MAX_FILE = 512 * 1024


def replacement_refs(objects, refs):
    """Follow explicit links to visible successors. Preserve competing branches."""
    findings = {obj['id']: obj for obj in objects
                if obj.get('object_type') == 'Insight' and discoverable(obj)}
    successors = defaultdict(list)
    for ident, obj in findings.items():
        previous = obj.get('extensions', {}).get('businessos', {}).get('supersedes')
        if isinstance(previous, str) and previous in findings:
            successors[previous].append(ident)
    result = {}
    for ref in refs:
        prior = findings.get(ref)
        if not prior or prior.get('status') != 'superseded':
            continue
        pending = list(successors.get(ref, ()))
        seen = {ref}
        current = []
        while pending:
            ident = pending.pop()
            if ident in seen:
                continue
            seen.add(ident)
            obj = findings[ident]
            if obj.get('status') == 'superseded':
                pending.extend(successors.get(ident, ()))
                continue
            current.append({'object_ref': ident, 'title': str(obj.get('statement') or ident)[:240],
                            'status': obj.get('status'),
                            'evidence_refs': [link.get('ref') or link.get('source_ref')
                                              for link in obj.get('evidence_links', [])[:5]
                                              if isinstance(link, dict) and (link.get('ref') or link.get('source_ref'))]})
        if current:
            result[ref] = sorted(current, key=lambda row: row['object_ref'])
    return result


def matching_line(text, query, terms):
    """Find a phrase or its words together in a line, with a short original excerpt."""
    other = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = ' '.join(raw.split())
        folded = line.casefold()
        start = folded.find(query)
        if start >= 0:
            return excerpt(line, number, min(start, len(line)))
        if other is None and all(term in folded for term in terms):
            other = excerpt(line, number, min(folded.find(terms[0]), len(line)))
    return other


def excerpt(line, number, at):
    start = max(0, at - 65)
    end = min(len(line), start + 220)
    return {'line': number, 'excerpt': ('…' if start else '') + line[start:end] + ('…' if end < len(line) else '')}


def file_contents(app, bid, query, offset=0, project='', location=''):
    """Search one bounded page of eligible originals, without storing their text."""
    from workspace_ui import local_file

    query = ' '.join(str(query).casefold().split())[:300]
    offset = max(0, int(offset))
    result = {'items': [], 'next_offset': None, 'name_only': 0, 'unavailable': 0, 'limited': False}
    if len(query) < 2:
        return result
    inventory = app.file_inventory(bid, {'project': project, 'refresh': '1' if not offset else '0'})
    result['limited'] = bool(inventory.get('limited'))
    if not offset:
        result['unavailable'] = sum(bool(item.get('missing')) for item in inventory.get('locations', [])
                                    if not location or item['id'] == location)
    root = workspace_root().resolve()
    with app.lock:
        if Path(inventory['workspace']).resolve() != root or Path(app.workspace_path).resolve() != root:
            raise ValueError('The workspace changed. Search again.')
        locations = [dict(item) for item in app.preferences['file_locations'].get(bid, ())]
    rows = [row for row in inventory['items'] if (not location or row.get('location') == location)
            and (row.get('asset') or row.get('location')
                 or row['path'].startswith((f'attachments/{bid}/', f'knowledge/{bid}/notes/', 'project/')))]
    # Use the stable reference order across pages, independent of content edits.
    rows.sort(key=lambda row: row['path'])
    terms = query.split()
    scanned_bytes = 0
    deadline = time.monotonic() + 0.7
    with workspace_scope(root):
        for index in range(offset, len(rows)):
            if index > offset and (index - offset >= 600 or scanned_bytes >= 8 * 1024 * 1024
                                   or len(result['items']) >= 40 or time.monotonic() >= deadline):
                result['next_offset'] = index
                break
            row = rows[index]
            ref = row['path']
            if not row.get('asset') and (ref.endswith('.source.txt') or
                    re.search(r'/imports/[^/]+/(?:instances|runtime|\.businessos)/', ref)):
                continue
            if Path(row['name']).suffix.casefold() not in TEXT_TYPES:
                result['name_only'] += 1
                continue
            try:
                path = local_file(bid, ref, locations)
                if any(path.is_relative_to(root / folder) for folder in ('runtime', 'instances', '.businessos')):
                    continue
                if path.stat().st_size > MAX_FILE:
                    result['name_only'] += 1
                    continue
                with path.open('rb') as stream:
                    raw = stream.read(MAX_FILE + 1)
                scanned_bytes += len(raw)
                if len(raw) > MAX_FILE or b'\0' in raw:
                    result['name_only'] += 1
                    continue
                match = matching_line(raw.decode('utf-8-sig'), query, terms)
            except UnicodeError:
                result['name_only'] += 1
                continue
            except (OSError, ValueError):
                result['unavailable'] += 1
                continue
            if match:
                result['items'].append({'path': ref, 'name': row['name'],
                    'title': row.get('saved_title') or row['name'], 'modified': row.get('modified'),
                    **match})
    with app.lock:
        if Path(app.workspace_path).resolve() != root or list(app.preferences['file_locations'].get(bid, ())) != locations:
            raise ValueError('The workspace or linked folders changed. Search again.')
    return result


def knowledge(bid, query, refs):
    from workspace_reading import search

    refs = [ref for ref in refs if ref]
    replacements = {}
    if refs:
        index = object_index(bid)
        replacements = replacement_refs((obj for obj, _ in index.values()), refs)
    return {'replacements': replacements, 'other_workspaces': search(query, limit=12) if query.strip() else []}


def record_preview(context, path):
    row = describe_object(context, path)
    row['summary'] = next((value[:1800] for key in ('statement', 'decision', 'summary', 'description',
                                                   'conclusion', 'business_role', 'name')
                           if isinstance(value := context.get(key), str) and value.strip()), '')
    evidence = context.get('evidence_links', [])
    if context.get('object_type') == 'Observation':
        evidence = [{'ref': ref, 'relationship': 'Source'} for ref in context.get('source_refs', [])]
    row['evidence_links'] = [{'ref': link.get('ref'), 'relationship': link.get('relationship'),
                              'reason': str(link.get('reason') or '')[:260]}
                             for link in evidence[:8] if isinstance(link, dict)]
    if context.get('object_type') == 'SourceRecord':
        row['source_reference'] = context.get('source_reference')
        quote = context.get('extensions', {}).get('businessos_evidence', {}).get('captured_text')
        if isinstance(quote, str) and quote:
            row['summary'] = quote[:1200]
    hidden = {'id', 'object_type', 'business_id', 'schema_version', 'created_at', 'updated_at', 'lineage',
              'extensions', 'status', 'evidence_links', 'source_reference', 'source_refs'}
    row['fields'] = []
    for name, value in context.items():
        if name in hidden or not value or value == row['summary'] or value == row['title']:
            continue
        shown = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        row['fields'].append({'name': name, 'value': shown[:240]})
        if len(row['fields']) >= 6:
            break
    return row
