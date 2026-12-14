#!/usr/bin/env python3
"""Copies a sync service made when two computers changed the same file at once, and how to settle them.

A workspace in a shared OneDrive, Dropbox, Google Drive or iCloud folder works for a team: each record is its own file,
and collections refuse a save based on an older version. When two people still change the same file before it syncs,
the service keeps both, naming the second something like "ins_… (Sam's conflicted copy).json". AURA keeps using the
file named after the record and reports the copy here. Nothing is deleted: settling moves the copy you don't keep into
.businessos/conflicts/, so it can still be read.

    python scripts/sync_conflicts.py list --business-id <id>
    python scripts/sync_conflicts.py show --business-id <id> --copy <path>
    python scripts/sync_conflicts.py settle --business-id <id> --copy <path> --keep original|copy

To merge, save the merged content to the original as usual (remember.py for a record, workspace_collections.py apply
for a collection), then settle with --keep original.
"""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import re
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import workspace_root, object_index, storage_ref

# Names sync services give the second copy of "name.json" (no service names it consistently, so this is used only for
# workspace files that carry no ID of their own).
COPY_NAMES = r'(?: \(\d+\)| \d+| \([^)]*conflict[^)]*\)|\.sync-conflict-[\w-]+|-[A-Za-z0-9_-]{2,40})'


def _read(path):
    try:data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, UnicodeError):return None
    return data if isinstance(data, dict) else None


def _differs(a, b):
    a, b = a or {}, b or {}
    fields = sorted(k for k in set(a) | set(b) if k not in {'updated_at'} and a.get(k) != b.get(k))
    ext = lambda o: ((o.get('extensions') or {}).get('businessos') or {}) if isinstance(o.get('extensions'), dict) else {}
    if 'extensions' in fields:
        fields.remove('extensions')
        fields += ['extensions.businessos.' + k for k in sorted(set(ext(a)) | set(ext(b))) if ext(a).get(k) != ext(b).get(k)]
    return fields


def _row(kind, oid, original, copy):
    a, b = _read(original), _read(copy)
    return {'kind': kind, 'id': oid, 'original': storage_ref(original), 'copy': storage_ref(copy),
            'original_updated': (a or {}).get('updated_at'), 'copy_updated': (b or {}).get('updated_at'),
            'differs': _differs(a, b) if a is not None and b is not None else ['unreadable']}


def find(bid):
    """Every sync copy in this organization's records and collections, and in the workspace's own settings files."""
    rows, root = [], Path(workspace_root())
    notes = []
    index = object_index(bid, notes)
    for note in notes:
        if note.get('sync_copy'):
            rows.append(_row('record', note['id'], index[note['id']][1], root / note['path']))
    folder = root / 'attachments' / bid / 'collections'
    if folder.is_dir():
        for path in sorted(folder.glob('*.json')):
            data = _read(path)
            oid = (data or {}).get('id')
            if oid and path.stem != oid and (folder / (oid + '.json')).is_file():
                rows.append(_row('collection', oid, folder / (oid + '.json'), path))
    state = root / '.businessos'
    if state.is_dir():
        names = {p.stem for p in state.glob('*.json')}
        for path in sorted(state.glob('*.json')):
            for stem in names:
                if path.stem != stem and re.fullmatch(re.escape(stem) + COPY_NAMES, path.stem):
                    rows.append(_row('workspace setting', stem, state / (stem + '.json'), path));break
    return rows


def _resolve(bid, copy):
    root = Path(workspace_root()).resolve()
    target = Path(copy)
    target = (target if target.is_absolute() else root / target).resolve()
    row = next((r for r in find(bid) if (root / r['copy']).resolve() == target), None)
    if not row:raise ValueError('That file isn’t a sync conflict copy in this workspace. List them with: sync_conflicts.py list.')
    return row, root


def show(bid, copy):
    row, root = _resolve(bid, copy)
    return {**row, 'original_content': _read(root / row['original']), 'copy_content': _read(root / row['copy'])}


def settle(bid, copy, keep):
    if keep not in {'original', 'copy'}:raise ValueError('Choose which to keep: original or copy.')
    row, root = _resolve(bid, copy)
    original, duplicate = root / row['original'], root / row['copy']
    aside = root / '.businessos' / 'conflicts' / datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    def move_aside(path):
        target = aside / path.relative_to(root);target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(target));return storage_ref(target)
    if keep == 'original':
        kept_aside = move_aside(duplicate)
    else:
        kept_aside = move_aside(original)
        shutil.move(str(duplicate), str(original))
    return {'kept': keep, 'file': row['original'], 'moved_aside': kept_aside,
            'note': 'Nothing was deleted; the other version is kept in .businessos/conflicts.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=['list', 'show', 'settle'])
    parser.add_argument('--business-id', required=True)
    parser.add_argument('--copy', help='The copy, as list shows it.')
    parser.add_argument('--keep', choices=['original', 'copy'])
    args = parser.parse_args()
    try:
        if args.action == 'list':result = {'conflicts': find(args.business_id)}
        elif not args.copy:raise ValueError('Name the copy with --copy, as list shows it.')
        elif args.action == 'show':result = show(args.business_id, args.copy)
        else:
            if not args.keep:raise ValueError('Choose --keep original or --keep copy.')
            result = settle(args.business_id, args.copy, args.keep)
    except ValueError as error:raise SystemExit(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':main()
