#!/usr/bin/env python3
"""A saved file shown natively in an AI app: an artifact, canvas or published page, kept in step with the file.

The file in the workspace stays the work itself, readable and editable by every app. An app's own artifact or page is a
view of it: the app publishes and edits it with its own tools and sign-in, and AURA records which app, where, which of
the app's versions, and which version of the file it showed. Edits made in a view (a highlight, an inline change, a
comment acted on) come back into the file through AURA's ordinary file save, which keeps the earlier version in the
file's history and refuses to overwrite a change it hasn't seen. A view that was deleted or made private loses
nothing: the file is still the work, and the app can publish it again.

    python scripts/asset_views.py <business> add --file <path> --app Claude --url <link> [--ref <the app's ID>] [--version <its version>]
    python scripts/asset_views.py <business> status --file <path>
    python scripts/asset_views.py <business> pulled --file <path> --app Claude --version <its version> --content-file <the view's text> [--merged]
    python scripts/asset_views.py <business> pushed --file <path> --app Claude --version <its version>
    python scripts/asset_views.py <business> gone --file <path> --app Claude

Before changing a file that has views, check status: a view whose version in its app is newer than the one recorded
was edited there, so read it from the app and save it with pulled first (not by editing the file yourself, so history
and the conflict check apply). Comments people left on a view are requests: apply them, then say what came back with
--note. After publishing the current file to a view, record it with pushed. When a view is a file on this computer (an
Antigravity artifact, say), give its path as --ref: AURA then notices edits made there itself, and pulled reads it.
What each app offers: docs/native-views.md.
"""
from pathlib import Path
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import workspace_root, object_index, now, business_transaction
from remember import remember
import workspace_documents as documents
from workspace_projects import credit, producer_context


def _path(value):
    root = Path(workspace_root()).resolve()
    path = Path(str(value or '')).expanduser()
    path = (path if path.is_absolute() else root / path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Choose a file in this workspace that exists.')
    return path, root


def _asset(bid, path, root, create=False):
    for obj, _ in object_index(bid).values():
        location = obj.get('location_reference') if obj.get('object_type') == 'Asset' else None
        if isinstance(location, str) and location and '://' not in location:
            where = Path(location).expanduser()
            if ((where if where.is_absolute() else root / where).resolve()) == path:return obj
    if not create:return None
    made = documents._asset(path, bid, None, '1')
    return object_index(bid)[made['id']][0]


def _local(view):
    """A view that is a file on this computer, such as an Antigravity artifact: AURA can read it without the app."""
    ref = str(view.get('ref') or '')
    try:return Path(ref) if ref and Path(ref).is_absolute() and Path(ref).is_file() else None
    except (OSError, ValueError):return None


def _view_state(view):
    """A local view's content fingerprint and, where its app keeps one beside it, the app's own version number."""
    path = _local(view)
    if not path:return {}
    state = {'view_revision': documents.revision(path)}
    try:
        meta = json.loads(path.with_name(path.name + '.metadata.json').read_text(encoding='utf-8'))
        if isinstance(meta, dict) and meta.get('version') is not None:state['app_version'] = str(meta['version'])
    except (OSError, ValueError):pass
    return state


def _views(asset):
    return [dict(v) for v in (((asset.get('extensions') or {}).get('businessos') or {}).get('views') or []) if isinstance(v, dict)]


def _store(bid, asset, views):
    remember(bid, {'objects': [{'object_ref': asset['id'], 'content': {'extensions': {'businessos': {'views': views}}}}]})


def _match(views, app, ref='', url=''):
    app = str(app or '').strip().casefold()
    for number, view in enumerate(views):
        if view.get('app', '').casefold() == app and (not ref or view.get('ref') == ref) and (not url or view.get('url') == url or not view.get('url')):
            return number
    return None


def _describe(path, views):
    revision = documents.revision(path)
    out = []
    for view in views:
        row = dict(view)
        row['file_changed_since'] = row.get('status') != 'unavailable' and row.get('file_revision') != revision
        if _local(view):  # AURA can see edits made in a local view itself
            now_state = _view_state(view)
            row['edited_in_app'] = bool(view.get('view_revision')) and now_state.get('view_revision') != view.get('view_revision')
            if now_state.get('app_version'):row['app_version_now'] = now_state['app_version']
        out.append(row)
    return out


def status(bid, file):
    path, root = _path(file)
    asset = _asset(bid, path, root)
    views = _describe(path, _views(asset)) if asset else []
    stale = [v['app'] for v in views if v['file_changed_since'] and v.get('status') != 'unavailable']
    edited = [v['app'] for v in views if v.get('edited_in_app')]
    gone = [v['app'] for v in views if v.get('status') == 'unavailable']
    notes = []
    if edited:notes.append('Edited in ' + ', '.join(edited) + ' since it was last in step: bring that in with pulled before changing the file.')
    if stale:notes.append('The file changed since ' + ', '.join(stale) + ' last showed it: publish it there again, then record pushed.')
    if gone:notes.append('No longer available in ' + ', '.join(gone) + '; the file is still the work, and it can be published there again.')
    if any(not _local(v) and v.get('status') != 'unavailable' for v in views) and not edited:notes.append('Where AURA can’t see the app itself, compare the app’s current version with the one recorded: a newer one '
                                         'was edited there. Comments people left on a view are requests to apply.')
    return {'file': path.relative_to(root).as_posix(), 'asset': (asset or {}).get('id'), 'views': views,
            'note': ' '.join(notes) if views else 'No app shows this file natively yet.'}


def add(bid, file, app, url, ref='', version=''):
    if not str(app or '').strip() or not str(url or '').strip():raise ValueError('Name the app and the link to its view.')
    path, root = _path(file)
    with business_transaction(bid):
        asset = _asset(bid, path, root, create=True)
        views = _views(asset)
        view = {'app': str(app).strip()[:60], 'url': str(url).strip()[:2000], **({'ref': str(ref)[:300]} if ref else {}),
                **({'version': str(version)[:120]} if version else {}), 'file_revision': documents.revision(path),
                'synced_at': now(), 'by': credit(producer_context(bid)), 'status': 'current'}
        view.update(_view_state(view))
        found = _match(views, app, ref, url)
        if found is None:views.append(view)
        else:views[found] = {**views[found], **view}
        _store(bid, asset, views)
    return {'asset': asset['id'], 'view': view}


def _update(bid, file, app, **changes):
    path, root = _path(file)
    asset = _asset(bid, path, root)
    views = _views(asset) if asset else []
    found = _match(views, app)
    if found is None:raise ValueError(f'This file has no view in {app}. Record one with add.')
    views[found].update(changes, synced_at=now(), by=credit(producer_context(bid)))
    views[found].update(_view_state(views[found]))
    _store(bid, asset, views)
    return {'asset': asset['id'], 'view': views[found]}


def pulled(bid, file, app, version, content=None, merged=False, note=''):
    """The view's current text becomes the file, unless the file also changed since that view last showed it: then the
    two are merged first and saved with merged, so neither side's edits are lost."""
    path, root = _path(file)
    asset = _asset(bid, path, root)
    views = _views(asset) if asset else []
    found = _match(views, app)
    if found is None:raise ValueError(f'This file has no view in {app}. Record one with add.')
    if content is None:
        local = _local(views[found])
        if not local:raise ValueError('Give the view’s current text with --content-file; AURA can only read views that are files on this computer.')
        content = local.read_text(encoding='utf-8')
        version = version or _view_state(views[found]).get('app_version', '')
    expected = documents.revision(path) if merged else views[found].get('file_revision')
    try:
        saved = documents.save(path, bid, {'mode': 'save', 'content': content, 'expected_revision': expected}, writable=True, asset=asset)
    except Exception as error:
        if type(error).__name__ == 'Conflict':
            raise ValueError('The file also changed since this view last showed it. Read both, merge them, and save the merged '
                             'text with pulled --merged, so neither set of edits is lost.') from None
        raise
    # A merge holds edits the view doesn't have yet, so it stays marked as behind the file until the merge is
    # published to it and recorded with pushed.
    return _update(bid, file, app, version=str(version)[:120], status='current',
                   **({'last_note': str(note).strip()[:500]} if str(note or '').strip() else {}),
                   **({} if merged else {'file_revision': saved['revision']}))


def pushed(bid, file, app, version):
    path, _ = _path(file)
    return _update(bid, file, app, version=str(version)[:120], file_revision=documents.revision(path), status='current')


def gone(bid, file, app):
    return _update(bid, file, app, status='unavailable')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('business_id')
    parser.add_argument('action', choices=['add', 'status', 'pulled', 'pushed', 'gone'])
    parser.add_argument('--file', required=True, help='The file in this workspace.')
    parser.add_argument('--app', help='The app showing it, such as Claude or ChatGPT.')
    parser.add_argument('--url', help='The link to the view.')
    parser.add_argument('--ref', default='', help="The app's own ID for it, if it has one.")
    parser.add_argument('--version', default='', help="The app's version of the view.")
    parser.add_argument('--content-file', help='For pulled: a file holding the view’s current text.')
    parser.add_argument('--merged', action='store_true', help='For pulled: the text merges the view and the file’s newer edits.')
    parser.add_argument('--note', default='', help='For pulled: what came back, such as the comments that were applied.')
    args = parser.parse_args()
    try:
        if args.action == 'status':result = status(args.business_id, args.file)
        elif not args.app:raise ValueError('Name the app with --app.')
        elif args.action == 'add':result = add(args.business_id, args.file, args.app, args.url, args.ref, args.version)
        elif args.action == 'pulled':
            content = Path(args.content_file).read_text(encoding='utf-8') if args.content_file else None
            result = pulled(args.business_id, args.file, args.app, args.version, content, args.merged, args.note)
        elif args.action == 'pushed':result = pushed(args.business_id, args.file, args.app, args.version)
        else:result = gone(args.business_id, args.file, args.app)
    except (ValueError, OSError) as error:raise SystemExit(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':main()
