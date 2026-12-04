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
# Word, Excel and PowerPoint files (and their OpenDocument cousins) are zipped XML: their text is read with the standard
# library, paragraph by paragraph (cells and slide lines count as paragraphs). Older binary formats stay name-only.
OFFICE_PARTS = {'.docx': r'word/(document|header\d*|footer\d*)\.xml', '.xlsx': r'xl/(sharedStrings|worksheets/sheet\d+)\.xml',
                '.pptx': r'ppt/slides/slide\d+\.xml', '.odt': r'content\.xml', '.ods': r'content\.xml', '.odp': r'content\.xml'}
# The document's details (title, subject, author, keywords, description) are searchable too.
OFFICE_PARTS = {suffix: f'(?:{pattern}|docProps/core\\.xml|meta\\.xml)' for suffix, pattern in OFFICE_PARTS.items()}
DETAIL_END = re.compile(r'</(?:dc:title|dc:subject|dc:creator|dc:description|cp:keywords|cp:category|cp:lastModifiedBy|meta:keyword|meta:initial-creator)>')
MAX_FILE = 512 * 1024
MAX_OFFICE = 20 * 1024 * 1024      # the file on disk, pictures included
MAX_OFFICE_TEXT = 8 * 1024 * 1024  # the XML read out of it
PARAGRAPH_END = re.compile(r'</(?:w:p|a:p|text:p|text:h|si|row|c)>')
TAG = re.compile(r'<[^>]+>')
SHEET_SKIP = re.compile(r'<c\b[^>]*\bt="s"[^>]*>.*?</c>|<f\b[^>]*>.*?</f>', re.S)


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


def decode_text(raw):
    """Plain text as saved on any computer: UTF-8, UTF-16 with its marker, or (older Windows files) Windows-1252."""
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16')
    if b'\0' in raw:
        raise UnicodeError('binary')
    try:
        return raw.decode('utf-8-sig')
    except UnicodeError:
        return raw.decode('cp1252', errors='replace')


_PDF_TEXT = {}  # what this process has read from each PDF, by path, size and date: a PDF is slow to read, a repeat is free
MAX_PDF_PAGES = 300
MAX_PDF_CACHE = 64 * 1024 * 1024  # characters kept across PDFs before the oldest are let go


def pdf_text(path):
    """A PDF's text with the page each line is on, read with pypdf (bundled with AURA). Scanned pages have no text."""
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns)
    if key in _PDF_TEXT:
        return _PDF_TEXT[key]
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        if reader.is_encrypted and not reader.decrypt(''):
            raise UnicodeError('locked')
        lines, pages = [], []
        for number, page in enumerate(reader.pages[:MAX_PDF_PAGES], 1):
            for line in (page.extract_text() or '').splitlines():
                lines.append(line)
                pages.append(number)
    except UnicodeError:
        raise
    except Exception as error:  # pypdf missing (a source copy without it), or a damaged or unusual PDF: searchable by name
        raise UnicodeError('unreadable') from error
    found = ('\n'.join(lines), pages)
    _PDF_TEXT[key] = found
    while sum(len(text) for text, _ in _PDF_TEXT.values()) > MAX_PDF_CACHE and len(_PDF_TEXT) > 1:
        _PDF_TEXT.pop(next(iter(_PDF_TEXT)))
    return found


def office_text(path, suffix):
    """The words in a Word, Excel or PowerPoint file, one paragraph, cell or slide line per line."""
    import zipfile
    from html import unescape
    with zipfile.ZipFile(path) as archive:
        parts = sorted((info for info in archive.infolist() if re.fullmatch(OFFICE_PARTS[suffix], info.filename)),
                       key=lambda info: [int(n) if n.isdigit() else n for n in re.split(r'(\d+)', info.filename)])
        if sum(info.file_size for info in parts) > MAX_OFFICE_TEXT:
            raise UnicodeError('too large')
        lines = []
        for info in parts:
            xml = archive.read(info).decode('utf-8', errors='replace')
            if info.filename.startswith('xl/worksheets/'):
                # A sheet's text cells point into sharedStrings (read separately); formulas aren't words people wrote.
                xml = SHEET_SKIP.sub('', xml)
            ends = DETAIL_END if info.filename in {'docProps/core.xml', 'meta.xml'} else PARAGRAPH_END
            lines.extend(' '.join(unescape(TAG.sub(' ', piece)).split()) for piece in ends.split(xml))
    return '\n'.join(line for line in lines if line)


def content_rows(app, bid, project, location, fresh):
    """The files one search looks through, listed once per search rather than once per page."""
    def build():
        inventory = app.file_inventory(bid, {'project': project, 'refresh': '1' if fresh else '0'})
        rows = [row for row in inventory['items'] if (not location or row.get('location') == location)
                and (row.get('asset') or row.get('location')
                     or row['path'].startswith((f'attachments/{bid}/', f'knowledge/{bid}/notes/', 'project/')))]
        # A stable order across pages, independent of content edits.
        rows.sort(key=lambda row: row['path'])
        missing = sum(bool(item.get('missing')) for item in inventory.get('locations', []) if not location or item['id'] == location)
        return {'rows': rows, 'workspace': inventory['workspace'], 'limited': bool(inventory.get('limited')), 'missing': missing}
    return app.cached_read(('content-search', str(app.workspace_path), bid, project, location), build, seconds=600, force=fresh)


def file_contents(app, bid, query, offset=0, project='', location=''):
    """Search one bounded page of eligible originals, without storing their text."""
    from workspace_ui import local_file, asset_records

    query = ' '.join(str(query).casefold().split())[:300]
    offset = max(0, int(offset))
    result = {'items': [], 'next_offset': None, 'name_only': 0, 'unavailable': 0, 'limited': False}
    if len(query) < 2:
        return result
    listed = content_rows(app, bid, project, location, fresh=not offset)
    rows = listed['rows']
    result['limited'] = listed['limited']
    if not offset:
        result['unavailable'] = listed['missing']
    root = workspace_root().resolve()
    with app.lock:
        if Path(listed['workspace']).resolve() != root or Path(app.workspace_path).resolve() != root:
            raise ValueError('The workspace changed. Search again.')
        locations = [dict(item) for item in app.preferences['file_locations'].get(bid, ())]
    terms = query.split()
    scanned_bytes = 0
    assets = None  # saved-file records, read once per page when a saved file comes up
    # A few seconds per page keeps results arriving steadily without many round trips.
    deadline = time.monotonic() + 2.5
    with workspace_scope(root):
        for index in range(offset, len(rows)):
            if index > offset and (index - offset >= 4000 or scanned_bytes >= 48 * 1024 * 1024
                                   or len(result['items']) >= 40 or time.monotonic() >= deadline):
                result['next_offset'] = index
                break
            row = rows[index]
            ref = row['path']
            if not row.get('asset') and (ref.endswith('.source.txt') or
                    re.search(r'/imports/[^/]+/(?:instances|runtime|\.businessos)/', ref)):
                continue
            suffix = Path(row['name']).suffix.casefold()
            if suffix not in TEXT_TYPES and suffix not in OFFICE_PARTS and suffix != '.pdf':
                result['name_only'] += 1
                continue
            try:
                # Files in linked and project folders were found by walking those folders without following links,
                # so their path is already checked. Saved files and workspace files are checked as they open.
                if row.get('local_path') and not row.get('asset'):
                    path = Path(row['local_path'])
                else:
                    if assets is None and ref.startswith('asset/'):
                        assets = asset_records(bid)
                    path = local_file(bid, ref, locations, assets=assets)
                if path.is_symlink() or any(path.is_relative_to(root / folder) for folder in ('runtime', 'instances', '.businessos')):
                    continue
                size = path.stat().st_size
                if size > (MAX_OFFICE if suffix in OFFICE_PARTS or suffix == '.pdf' else MAX_FILE):
                    result['name_only'] += 1
                    continue
                if suffix == '.pdf':
                    scanned_bytes += size
                    text, pages = pdf_text(path)
                    match = matching_line(text, query, terms)
                    if match:
                        match['page'] = pages[match['line'] - 1]
                        match['line'] = 0  # pages, not lines: the page and excerpt show where
                elif suffix in OFFICE_PARTS:
                    scanned_bytes += size
                    match = matching_line(office_text(path, suffix), query, terms)
                    if match:
                        match['line'] = 0  # paragraphs, not lines: the excerpt shows where
                else:
                    with path.open('rb') as stream:
                        raw = stream.read(MAX_FILE + 1)
                    scanned_bytes += len(raw)
                    if len(raw) > MAX_FILE:
                        result['name_only'] += 1
                        continue
                    match = matching_line(decode_text(raw), query, terms)
            except (UnicodeError, __import__('zipfile').BadZipFile, KeyError):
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
