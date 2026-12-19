"""A short, read-only picture of one organization: what is known, what changed, what needs someone.

The home page draws this; the CLI and API return the same data, so any AI app or custom view gets the
same facts in one step. It reads existing memory and adds nothing: no scores, no guesses, and counts
only of what was actually saved. Bounded on purpose: a few recent items of each kind, never whole
datasets. Open the record or collection itself for more.
"""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from _common import workspace_root, workspace_scope, object_index, object_title
from workspace_lifecycle import archived
import workspace_collections as collections

# Every finding belongs to one operating area. Shown in this order, including areas with nothing yet.
AREAS = [('competitor-intelligence', 'Competitors'), ('customer-intelligence', 'Customers'), ('industry-intelligence', 'Industry'),
         ('seo-aeo', 'Search and AI answers'), ('content-synthesis', 'Content'), ('marketing-synthesis', 'Marketing'),
         ('customer-optimization', 'Customer growth'), ('funding-impact', 'Funding'), ('core', 'General')]
SEVERITY = {'critical': 4, 'high': 3, 'medium': 2, 'low': 1, 'informational': 0}
FRESH_DAYS = 30


def _time(value):
    try:return collections.timestamp(value)
    except ValueError:return None


def finding_label(status, due):
    """The same words the interface uses for a finding's status."""
    if status == 'contradicted':return 'challenged'
    if due:return 'needs_review'
    return {'supported': 'supported', 'active': 'supported', 'candidate': 'unverified', 'stale': 'out_of_date'}.get(status, 'unverified')


def _relevant_areas(chosen):
    """The operating areas a business's focus points to, read from each focus area's knowledge paths.
    With no focus chosen there is nothing to go on, so every area counts as relevant (None)."""
    if not chosen:return None
    found = set()
    for area in chosen:
        for path in area.get('knowledge') or []:
            m = re.match(r'systems/([^/]+)/', path) or re.match(r'docs/playbooks/([^/.]+)\.md$', path)
            if m:found.add(m.group(1))
    return found or None


def _knowledge(objects, at, relevant=None):
    labels = dict.fromkeys(('supported', 'unverified', 'challenged', 'needs_review', 'out_of_date'), 0)
    areas = dict.fromkeys((key for key, _ in AREAS), 0);outside = dict.fromkeys(areas, 0);held = {};own = {}
    dated = fresh = total = 0
    for o in objects:
        if o.get('object_type') != 'Insight' or o.get('status') in {'superseded', 'archived'}:continue
        total += 1
        review = _time((((o.get('extensions') or {}).get('businessos')) or {}).get('review_after'))
        labels[finding_label(o.get('status'), bool(review and review <= at))] += 1
        if o.get('domain') in areas:areas[o['domain']] += 1
        refs = (((o.get('extensions') or {}).get('businessos')) or {}).get('collection_refs') or []
        for n, ref in enumerate(refs):
            held[ref] = held.get(ref, 0) + 1
            if not n:own[ref] = own.get(ref, 0) + 1  # researched for its first collection, linked into the rest
        # Findings kept in a collection are shown with it; areas show the rest, so each finding has one obvious home.
        if not refs and o.get('domain') in outside:outside[o['domain']] += 1
        reviewed = _time(o.get('reviewed_at'))
        if reviewed:
            dated += 1
            if timedelta(0) <= at - reviewed <= timedelta(days=FRESH_DAYS):fresh += 1
    return {'findings': total, 'by_status': labels, 'held': held, 'own': own,
            'by_area': [{'id': key, 'name': name, 'findings': areas[key], 'outside': outside[key], 'relevant': relevant is None or key in relevant} for key, name in AREAS],
            # How current the findings are, only among those that record when they were last reviewed.
            'reviewed': {'with_date': dated, 'within_days': FRESH_DAYS, 'recent': fresh}}


def _attention(objects, limit):
    rows = [o for o in objects if o.get('object_type') == 'AttentionItem' and o.get('status') in {'open', 'acknowledged'}]
    rows.sort(key=lambda o: str(o.get('last_seen') or ''), reverse=True)
    rows.sort(key=lambda o: -SEVERITY.get(o.get('severity'), 0))
    return [{'id': o['id'], 'title': o.get('title', ''), 'reason': str(o.get('reason', ''))[:300], 'severity': o.get('severity'),
             'recommended_action': str(o.get('recommended_action') or '')[:300]} for o in rows[:limit]], len(rows)


def _goals(objects, limit):
    from workspace_views import goal_targets
    targets = goal_targets(objects);out = []
    for o in objects:
        if o.get('object_type') != 'Objective' or (o.get('status') or 'active') != 'active':continue
        info = ((o.get('extensions') or {}).get('businessos') or {}).get('goal') or {}
        if info.get('scope') == 'chat' or info.get('deleted_at'):continue
        row = {'id': o['id'], 'name': o.get('name', '')}
        measure = targets.get(o['id'])
        if measure:row.update({k: measure.get(k) for k in ('metric', 'unit', 'direction', 'target', 'latest', 'reached')})
        out.append(row)
    out.sort(key=lambda g: 'target' not in g)  # goals that track a number first
    return out[:limit], len(out)


def _watches(bid, at, days, limit, change_limit, *, documents=None, index=None):
    """Collections kept current, most recently checked first, and what their recent checks changed."""
    since = at - timedelta(days=days);watches = [];changes = []
    try:bindings=collections.projects.load().get('bindings',{}).values()
    except (ValueError,OSError):bindings=()
    linked={v.get('collection_id') for v in bindings if v.get('kind')=='task' and v.get('business_id')==bid}
    documents = {} if documents is None else documents
    for row in collections.inventory(bid, documents=documents, index=index)['items']:
        if row.get('unavailable'):continue
        d = documents[row['id']]
        checks = [c for c in d['checks'] if isinstance(c.get('at'), str)]
        last = collections.latest(checks) if checks else None
        watches.append({'id': d['id'], 'name': d['name'], 'kind': 'reports' if d['mode'] == 'series' else 'results', 'current': row['current_count'],
                        'task_linked': d['id'] in linked, 'coverage': (last.get('coverage') or {}).get('status','unknown') if last else None,
                        'last_checked': last['at'] if last else None, 'last_changes': int(last.get('change_count') or 0) if last else 0,
                        # Used only to notice a list that was being kept current and has stopped: its own rhythm, not a fixed deadline.
                        '_rhythm': _rhythm([c['at'] for c in checks]), '_kept_current': len(checks) > 1 and any(int(c.get('change_count') or 0) for c in checks[1:])})
        for position, check in enumerate(checks):
            when = _time(check['at'])
            if not when or not since <= when <= at:continue
            # Filling a collection for the first time is not a change; later checks are.
            if position == 0 and len(d['checks']) < 50:continue
            for change in check.get('changes') or []:
                changes.append({'kind': change.get('kind', 'changed'), 'title': change.get('title', ''), 'reason': str(change.get('reason', ''))[:300],
                                'at': check['at'], 'collection_id': d['id'], 'collection': d['name'], 'item_id': change.get('id'),
                                **({'finding': change['finding']} if change.get('finding') else {})})
    watches.sort(key=lambda w: w['last_checked'] or '', reverse=True)
    changes.sort(key=lambda c: c['at'], reverse=True)
    return watches[:limit], len(watches), changes[:change_limit], len(changes)


def _rhythm(times):
    """The usual number of days between dated events (median of the last few gaps), or None with fewer than two."""
    stamps = sorted(t for t in (_time(x) for x in times) if t)[-6:]
    gaps = sorted((b - a).total_seconds() / 86400 for a, b in zip(stamps, stamps[1:]) if b > a)
    return gaps[len(gaps) // 2] if gaps else None


def _overdue(age, usual, fallback):
    """Late means well past this thing's own rhythm: twice its usual gap, and never sooner than a week."""
    return age > max(7, 2 * usual) if usual else age > fallback


def _suggestions(objects, watches, at, limit=2):
    """Things you set up to keep going that have stopped: a goal with a target but no recent numbers, or a list
    that was being kept current and has not been checked for a while. Each only prepares a request; how to do it
    (which source, tool or method) stays with your AI. Keys change when the state does, so a dismissal holds
    until something new happens. Scheduled work that failed is already under Needs you, so it is left out."""
    from workspace_views import goal_targets
    targets = goal_targets(objects);by_id = {o.get('id'): o for o in objects};found = []
    observed = {}
    for o in objects:
        if o.get('object_type') == 'MetricObservation' and o.get('window_end'):observed.setdefault(o.get('metric_ref'), []).append(o)
    for goal in objects:
        measure = targets.get(goal.get('id'))
        info = ((goal.get('extensions') or {}).get('businessos') or {}).get('goal') or {}
        if not measure or (goal.get('status') or 'active') != 'active' or info.get('scope') == 'chat' or info.get('deleted_at'):continue
        metric, name = measure.get('metric') or 'the measure', goal.get('name', '')
        points = sorted(observed.get((goal.get('metric_refs') or [None])[0], []), key=lambda o: o['window_end'])
        if not points:
            found.append((1.0, {'key': f"goal:{goal['id']}:none", 'kind': 'goal', 'title': f'Start tracking {metric.lower()}',
                'why': f'"{name}" has a target but no numbers yet.',
                'prompt': f'Help me start tracking "{metric}" for our goal "{name}". If you can reach a source for it, such as a tool we already use, record the current value with its source and date; otherwise ask me for it. Suggest how it could stay up to date without me, but set nothing up until I agree.'}))
            continue
        last = points[-1];when = _time(last['window_end'])
        if not when:continue
        age = (at - when).total_seconds() / 86400;usual = _rhythm([o['window_end'] for o in points])
        if not _overdue(age, usual, 30):continue
        src = str(last.get('source_ref') or '');src = object_title(by_id[src]) if src in by_id else src
        src = src if src and not re.fullmatch(r'[a-z]+_[A-Za-z0-9_-]+', src) else ''
        found.append((age / max(7, 2 * (usual or 15)), {'key': f"goal:{goal['id']}:{last['window_end']}", 'kind': 'goal', 'title': f'Update {metric.lower()}',
            'why': f'Last recorded {round(age)} days ago' + (f' from {src[:60]}' if src else '') + '.',
            'prompt': f'Bring "{metric}" up to date for our goal "{name}". Use whatever source you can reach' + (f' (it has come from {src[:80]})' if src else '') + '; if none is available, ask me for the number. Record it with its source and date.'}))
    for w in watches:
        if w.get('task_linked') or not w.get('_kept_current') or not w.get('last_checked'):continue
        when = _time(w['last_checked'])
        if not when:continue
        age = (at - when).total_seconds() / 86400
        if not _overdue(age, w.get('_rhythm'), 30):continue
        found.append((age / max(7, 2 * (w.get('_rhythm') or 15)), {'key': f"collection:{w['id']}:{w['last_checked']}", 'kind': 'collection', 'title': f"Check {w['name']} again",
            'why': f'Last checked {round(age)} days ago; earlier checks found changes.',
            'prompt': f'Check "{w["name"]}" again and update it with what has changed since it was last checked. Keep its existing results, mark what is new, changed or gone, and tell me only what matters.'}))
    found.sort(key=lambda pair: -pair[0])
    return [item for _, item in found[:limit]]


def _challenged(objects, at, days):
    """Findings that new evidence contradicted recently: the kind of change worth seeing first."""
    since = at - timedelta(days=days);rows = []
    for o in objects:
        when = _time(o.get('updated_at'))
        if o.get('object_type') == 'Insight' and o.get('status') == 'contradicted' and when and since <= when <= at:
            rows.append({'kind': 'challenged', 'title': str(o.get('statement', ''))[:200], 'reason': 'New evidence challenges this finding.', 'at': o['updated_at'], 'record': o['id']})
    return rows


def _basics(objects, limit):
    """What is established about the business itself, newest first: facts and rules it stated, what it offers and
    decisions still current. These answer most everyday questions, so they come before findings."""
    rows = []
    for o in objects:
        typ, status = o.get('object_type'), o.get('status')
        if typ == 'BusinessClaim' and status in {'approved', 'prohibited'}:
            rule = o.get('claim_kind') in {'constraint', 'prohibition'} or status == 'prohibited'
            rows.append((o, 'rule' if rule else 'fact', str(o.get('statement') or '')))
        elif typ == 'ProductService' and status not in {'retired', 'archived', 'inactive', 'discontinued'}:
            name, about = str(o.get('name') or ''), str(o.get('description') or '')
            rows.append((o, 'offering', name + (': ' + about if about and about != name else '')))
        elif typ == 'DecisionRecord' and status == 'current':
            rows.append((o, 'decision', str(o.get('decision') or '')))
    rows = [r for r in rows if r[2].strip()]
    rows.sort(key=lambda r: str(r[0].get('updated_at') or r[0].get('created_at') or ''), reverse=True)
    return [{'id': o['id'], 'kind': kind, 'text': words[:240]} for o, kind, words in rows[:limit]], len(rows)


def _results(objects, limit):
    rows = [o for o in objects if o.get('object_type') == 'Asset' and not (((o.get('extensions') or {}).get('businessos')) or {}).get('collection')]
    rows.sort(key=lambda o: str(o.get('updated_at') or o.get('created_at') or ''), reverse=True)
    name = lambda o: str(o.get('business_role') or Path(str(o.get('location_reference') or '')).name or o.get('asset_type') or 'Saved result')[:160]
    return [{'id': o['id'], 'title': name(o), 'location': str(o.get('location_reference') or ''), 'type': o.get('asset_type', ''),
             'missing': _file_missing(o.get('location_reference')), 'updated_at': o.get('updated_at') or o.get('created_at')}
            for o in rows[:limit]], len(rows)


def _file_missing(location):
    """A saved result whose file is no longer where it was saved, as Files reports it. Web addresses aren't checked."""
    if not isinstance(location, str) or not location or re.match(r'^[a-zA-Z][\w+.-]*://', location):
        return False
    path = Path(location).expanduser()
    try:return not (path if path.is_absolute() else workspace_root() / path).exists()
    except (OSError, ValueError):return False


OPEN_OPPORTUNITY = {'prioritized': 0, 'qualified': 1, 'reopened': 2, 'investigating': 3, 'candidate': 4}


def _opportunities(objects, limit):
    """Saved opportunities still worth doing, most decided-on first, with the goals they serve by name."""
    goals = {o['id']: o.get('name', '') for o in objects if o.get('object_type') == 'Objective'}
    rows = [o for o in objects if o.get('object_type') == 'Opportunity' and o.get('status') in OPEN_OPPORTUNITY]
    rows.sort(key=lambda o: str(o.get('updated_at') or o.get('created_at') or ''), reverse=True)
    rows.sort(key=lambda o: OPEN_OPPORTUNITY[o['status']])
    return [{'id': o['id'], 'title': str(o.get('title', ''))[:200], 'why': str(o.get('diagnosis') or o.get('statement') or '')[:300],
             'status': o['status'], 'goals': [goals[g] for g in o.get('objective_refs') or [] if goals.get(g)][:2]} for o in rows[:limit]], len(rows)


def _agents(bid):
    """Named agents saved with the workspace. Reading them never starts one."""
    try:
        import workspace_storage
        saved = (workspace_storage.view_preferences(workspace_root()).get('assistants') or {}).get(bid) or []
    except (OSError, ValueError, TypeError, KeyError, ImportError):return []
    return [{'id': a.get('id'), 'name': a.get('name', ''), 'tasks': len(a.get('task_ids') or [])} for a in saved if isinstance(a, dict) and a.get('id') and not a.get('archived_at')]


def summary(bid, at=None, days=7, *, index=None, watches_snapshot=None, documents=None):
    """One bounded picture of the organization. `days` is how far back "what changed" looks."""
    import workspace_focus
    from workspace_views import deadlines
    at = at or datetime.now(timezone.utc);days = max(1, min(int(days), 90))
    objects = [o for o, _ in (index if index is not None else object_index(bid)).values() if not archived(o)]
    business = next((o for o in objects if o.get('object_type') == 'Business'), None)
    if not business:raise ValueError('This business is unavailable in the selected workspace.')
    try:chosen = workspace_focus.get(bid)['areas']
    except ValueError:chosen = []
    focus = [{'id': a['id'], 'name': a['name']} for a in chosen]
    relevant = _relevant_areas(chosen)
    knowledge = _knowledge(objects, at, relevant)
    held = knowledge.pop('held');own = knowledge.pop('own')
    try:named = {r['id']: r for r in collections.inventory(bid, index=index)['items'] if not r.get('unavailable')} if held else {}
    except (OSError, ValueError):named = {}
    try:projects = {p['id']: p['name'] for p in collections.projects.list_projects(bid)} if held else {}
    except (OSError, ValueError):projects = {}
    knowledge['by_collection'] = sorted(({'id': ref, 'name': named[ref]['name'], 'findings': n, 'researched': own.get(ref, 0),
                                          'project': next((projects[p] for p in named[ref].get('project_refs') or [] if p in projects), '')}
                                         for ref, n in held.items() if ref in named), key=lambda r: (-r['findings'], r['name'].casefold()))
    attention, attention_total = _attention(objects, 5)
    goals, goals_total = _goals(objects, 6)
    watches, watches_total, changes, changes_total = watches_snapshot or _watches(bid, at, days, 8, 8)
    watches = watches[:8]
    challenged = _challenged(objects, at, days)
    changes_total += len(challenged)
    changes = sorted(challenged + changes, key=lambda c: c['at'], reverse=True)[:8]
    results, results_total = _results(objects, 6)
    basics, basics_total = _basics(objects, 12)
    opportunities, opportunities_total = _opportunities(objects, 3)
    suggestions = _suggestions(objects, watches, at)
    watches = [{k: v for k, v in w.items() if not k.startswith('_')} for w in watches]
    agents = _agents(bid)
    try:due = [{k: d[k] for k in ('collection_id', 'collection', 'item_id', 'title', 'due', 'days')} for d in deadlines(bid, now=at, documents=documents)][:5]
    except (OSError, ValueError):due = []
    example = (((business.get('extensions') or {}).get('businessos')) or {}).get('example')
    return {'business': {'id': bid, 'name': business.get('name', ''), 'description': str(business.get('description') or '')[:600],
                         # AURA's made-up example business says so wherever it is shown.
                         **({'example': True, 'example_built': example.get('built_at')} if isinstance(example, dict) else {})},
            'focus': focus, 'as_of': at.isoformat(timespec='seconds').replace('+00:00', 'Z'), 'changes_days': days, 'basics': basics,
            'knowledge': knowledge, 'changes': changes, 'attention': attention, 'deadlines': due, 'goals': goals,
            'watches': watches, 'results': results, 'agents': agents[:12], 'opportunities': opportunities, 'suggestions': suggestions,
            'totals': {'basics': basics_total, 'findings': knowledge['findings'], 'changes': changes_total, 'attention': attention_total, 'goals': goals_total,
                       'watches': watches_total, 'results': results_total, 'agents': len(agents), 'opportunities': opportunities_total},
            # Nothing saved beyond the organization itself: the home page shows first steps instead of empty tiles.
            'empty': not agents and all(o.get('object_type')=='Business' or (o.get('object_type')=='SourceRecord' and o.get('origin')=='initialization input') for o in objects)}


def text(s):
    """The same picture in plain words, for a morning brief or any AI app without the interface."""
    b = s['business'];k = s['knowledge'];lines = [b['name'] + (': ' + b['description'] if b['description'] else '')]
    if b.get('example'):lines.append("This is AURA's example business. Everything in it is made up.")
    if s['focus']:lines.append('Focus: ' + ', '.join(a['name'] for a in s['focus']))
    if s['empty']:
        lines.append('Nothing has been saved yet beyond the organization itself.')
        return '\n'.join(lines)
    if s.get('basics'):
        lines.append('About the business:')
        label = {'fact': '', 'rule': 'Rule: ', 'offering': 'Offers ', 'decision': 'Decided: '}
        lines += [f"- {label[r['kind']]}{r['text']}" for r in s['basics']]
        more = s['totals']['basics'] - len(s['basics'])
        if more > 0:lines.append(f"- and {more} more (scripts/enter.py finds them by topic)")
    by = k['by_status']
    if k['findings']:
        parts = [f"{by[key]} {label}" for key, label in (('supported', 'supported'), ('unverified', 'unverified'), ('challenged', 'challenged'), ('needs_review', 'due for review'), ('out_of_date', 'out of date')) if by[key]]
        lines.append(f"What we know: {k['findings']} finding{'' if k['findings'] == 1 else 's'} ({', '.join(parts)}).")
        borrowed = lambda c: '' if c.get('researched', c['findings']) >= c['findings'] else ' (all linked in)' if not c.get('researched') else f" ({c['findings'] - c['researched']} linked in)"
        if k.get('by_collection'):lines.append('By collection: ' + ', '.join(f"{c['name']} {c['findings']}{borrowed(c)}" for c in k['by_collection'][:10]) + '.')
        known = [f"{a['name']} {a['outside']}" for a in k['by_area'] if a['outside']]
        if known:lines.append(('Other findings by area: ' if k.get('by_collection') else 'By area: ') + ', '.join(known) + '.')
    if s['changes']:
        lines.append(f"Changed in the last {s['changes_days']} days:")
        lines += [f"- {c['title']} ({c['kind']}{', ' + c['collection'] if c.get('collection') else ''}): {c['reason']}" for c in s['changes']]
    else:lines.append(f"No changes found by checks or new evidence in the last {s['changes_days']} days.")
    if s['attention']:
        lines.append('Needs someone:')
        lines += [f"- {a['title']}: {a['reason']}" for a in s['attention']]
    if s['opportunities']:
        lines.append('Worth doing next:')
        lines += [f"- {o['title']}" + (f" (for {', '.join(o['goals'])})" if o['goals'] else '') + (f": {o['why']}" if o['why'] else '') for o in s['opportunities']]
    if s.get('suggestions'):
        lines.append('Gone quiet (set up to keep going, not updated lately):')
        lines += [f"- {x['title']}: {x['why']}" for x in s['suggestions']]
    if s['deadlines']:
        lines.append('Deadlines coming up:')
        lines += [f"- {d['title']} ({d['collection']}): due {d['due'][:10]}, {d['days']} days" for d in s['deadlines']]
    if s['goals']:
        lines.append('Goals:')
        for g in s['goals']:
            if 'target' in g:
                latest = 'no measurement yet' if g.get('latest') is None else f"{g['latest']:g}"
                joiner = ', target ' if g.get('direction') == 'lower_better' else ' of '
                lines.append(f"- {g['name']}: {latest}{joiner}{g['target']:g}" + (' (reached)' if g.get('reached') else ''))
            else:lines.append('- ' + g['name'])
    if s['watches']:
        lines.append('Saved collections:')
        lines += [f"- {w['name']}: {w['current']} current, last checked {w['last_checked'][:10] if w['last_checked'] else 'never'}{', '+w['coverage'] if w.get('coverage') else ''}" for w in s['watches']]
    if s['results']:
        lines.append('Recent results:')
        lines += [f"- {r['title']} — {r['location'] or r['id']}" + (' (file missing)' if r.get('missing') else '') for r in s['results']]
    if s['agents']:lines.append('Agents: ' + ', '.join(a['name'] for a in s['agents']))
    lines.append('Counts are of saved records only. Open a record or collection for its evidence.')
    return '\n'.join(lines)


def intent(bid, index=None, with_purpose=True):
    """The person's current direction in a few short lines: purpose, their newest own words, and active goals. It
    keeps a stated ambition in view for every chat and run, even when an app cached its instruction file. Plain
    text only (no record IDs); everything else is found by looking it up."""
    from workspace_lifecycle import archived as is_archived
    index=index if index is not None else object_index(bid)
    objects=[o for o,_ in index.values() if not is_archived(o)]
    clean=lambda text,n:(lambda t:t if len(t)<=n else t[:n].rstrip()+'…')(' '.join(str(text or '').split()))
    lines=[]
    business=next((o for o in objects if o.get('object_type')=='Business'),{})
    if with_purpose and business.get('description'):lines.append('- Purpose: '+clean(business['description'],240))
    said=[o for o in objects if o.get('object_type')=='BusinessClaim' and o.get('authority')=='explicit_user' and o.get('status') in {'approved','prohibited'}]
    said.sort(key=lambda o:str(o.get('updated_at') or o.get('created_at') or ''),reverse=True)
    if said:lines.append('- In their words (newest first): '+' | '.join(clean(o.get('statement'),200) for o in said[:3]))
    goals=[o for o in objects if o.get('object_type')=='Objective' and o.get('status','active')=='active'
           and (((o.get('extensions') or {}).get('businessos') or {}).get('goal') or {}).get('scope')!='chat' and str(o.get('name','')).strip()]
    if goals:lines.append('- Active goals: '+'; '.join(clean(o['name'],120) for o in goals[:3])+(f' (and {len(goals)-3} more)' if len(goals)>3 else ''))
    return '\n'.join(lines)


DEPTH_LABELS = (('full', 'in full'), ('part', 'in part'), ('abstract', 'abstract only'), ('surface', 'landing page or summary only'), ('unknown', 'depth not stated'))


def depth_kind(text):
    """How deeply a source was read, from the run's own words, counted honestly: sections read are a part, a landing
    page, README or a summarizing tool's report is not the source, and only an unqualified full read counts as full."""
    t = ' '.join(str(text or '').lower().split())
    if not t:return 'unknown'
    if re.search(r'summari[sz]ing|readme|home ?page|landing|catalog|preface|contents|course description|listing|metadata|snippet|title only|opening paragraph', t):
        return 'surface'
    if re.fullmatch(r'(?:partial: ?)?(?:[\w()-]+ ){0,3}abstract(?: only)?(?: \(.*\))?(?: page)?', t):return 'abstract'
    if re.search(r'partial|section|method|result|chapter|excerpt|selected|relevant|introduction|appendix|pages? \d|targeted|limitation', t):return 'part'
    if re.match(r'(full|entire|whole|complete)\b', t):return 'full'
    return 'unknown'


def holdings(bid, *, limit=10, index=None):
    """What this workspace already holds, in a few lines for an AI starting a chat or a scheduled run: what it is for,
    kinds and counts, its projects and collections by name with what each holds, and the other workspaces it may read.
    It says what exists, not what to do; the AI decides what is relevant and looks things up for their content.
    Bounded on purpose, so a large workspace adds a few hundred tokens, not a page."""
    from workspace_lifecycle import archived as is_archived
    index = index if index is not None else object_index(bid)
    objects = [o for o, _ in index.values() if not is_archived(o)]
    business = next((o for o in objects if o.get('object_type') == 'Business'), None)
    if not business:return ''
    findings = [o for o in objects if o.get('object_type') == 'Insight' and o.get('status') not in {'superseded', 'archived'}]
    kinds = [('finding', len(findings)),
             ('decision', sum(o.get('object_type') == 'DecisionRecord' and o.get('status') == 'current' for o in objects)),
             ('fact', sum(o.get('object_type') == 'BusinessClaim' and o.get('status') in {'approved', 'prohibited'} for o in objects)),
             ('product or service', sum(o.get('object_type') == 'ProductService' and o.get('status') not in {'retired', 'archived', 'inactive', 'discontinued'} for o in objects)),
             ('goal', sum(o.get('object_type') == 'Objective' and o.get('status') not in {'completed', 'abandoned', 'archived', 'deleted'} for o in objects)),
             ('saved file', sum(o.get('object_type') == 'Asset' and not (((o.get('extensions') or {}).get('businessos')) or {}).get('collection') for o in objects)),
             ('saved source', sum(o.get('object_type') == 'SourceRecord' and o.get('origin') != 'initialization input' for o in objects)),
             ('own method', sum(o.get('object_type') == 'ProcessExtension' for o in objects))]
    plural = lambda n, word: f"{n} {word if n == 1 else {'product or service': 'products or services'}.get(word, word + 's')}"
    about = ' '.join(str(business.get('description') or '').split())
    lines = [f"{business.get('name') or bid}" + (': ' + (about if len(about) <= 240 else about[:240].rstrip() + '…') if about else '')]
    direction=intent(bid,index,with_purpose=False)
    if direction:lines.append(direction)
    counted = [plural(n, word) for word, n in kinds if n]
    lines.append('- Saved: ' + (', '.join(counted) if counted else 'nothing yet beyond its description') + '.')
    # A workspace several people share says who, from the credit on its records, so work can be attributed and asked about.
    people = {}
    for o in objects:
        bos = ((o.get('extensions') or {}).get('businessos') or {})
        for credit in (((bos.get('work') or {}).get('producer')), bos.get('reviewed_by'), bos.get('changed_by')):
            name = (credit or {}).get('person') if isinstance(credit, dict) else None
            if isinstance(name, str) and name.strip():people[name.strip()] = people.get(name.strip(), 0) + 1
    try:
        import sync_conflicts
        copies = len(sync_conflicts.find(bid))
    except (OSError, ValueError, ImportError):copies = 0
    if copies:
        lines.append(f'- Sync conflicts: {copies} file{"s" if copies != 1 else ""} changed on two computers at once; AURA uses the original. '
                     'Compare and settle with scripts/sync_conflicts.py.')
    if len(people) > 1:
        named = sorted(people, key=lambda n: -people[n])
        lines.append('- People who work here: ' + ', '.join(named[:8]) + (f' and {len(named) - 8} more' if len(named) > 8 else '') + '.')
    held = {};linked_in = {};read = {}
    for o in findings:
        refs = ((o.get('extensions') or {}).get('businessos') or {}).get('collection_refs') or []
        for n, ref in enumerate(refs):
            held[ref] = held.get(ref, 0) + 1
            if n:linked_in[ref] = linked_in.get(ref, 0) + 1  # researched for its first collection, linked into the rest
        if refs:  # how deeply the sources behind the field's own findings were read, where the run said
            for source in collections.source_ids(o, index):
                depth = ((((index.get(source) or (None,))[0] or {}).get('extensions') or {}).get('businessos_evidence') or {}).get('read_depth')
                if depth:read.setdefault(refs[0], {})[collections.origin(index[source][0])] = str(depth).lower()
    documents = {}
    try:rows = [r for r in collections.inventory(bid, documents=documents, index=index)['items'] if not r.get('unavailable')]
    except (OSError, ValueError):rows = []
    try:listed_projects = collections.projects.list_projects(bid)
    except (OSError, ValueError):listed_projects = []
    named = {p['id']: p['name'] for p in listed_projects};outlines = {p['name']: (p.get('outline') or {}).get('sections') or [] for p in listed_projects}
    def describe(row, project=''):
        name = row['name']
        if project and name.casefold().startswith(project.casefold() + ' · '):name = name[len(project) + 3:]
        total, borrowed = held.get(row['id'], 0), linked_in.get(row['id'], 0)
        found = (plural(total, 'finding') + (', all linked in from other fields' if borrowed == total else f' ({borrowed} linked in from other fields)' if borrowed else '')) if total else ''
        depth = list((read.get(row['id']) or {}).values()) or [str((i.get('fields') or {}).get('read_depth') or '').lower()
                 for i in (documents.get(row['id']) or {}).get('items') or [] if i.get('state') == 'active']  # earlier runs noted it on results
        counted = {}
        for d in depth:
            if d.strip():counted[depth_kind(d)] = counted.get(depth_kind(d), 0) + 1
        read_text = ', '.join(f'{counted[k]} {label}' for k, label in DEPTH_LABELS if counted.get(k))
        parts = [plural(row['current_count'], 'result') if row['current_count'] else '', found,
                 f'sources read: {read_text}' if read_text else '']
        sections = ((documents.get(row['id']) or {}).get('outline') or {}).get('sections') or []
        if sections:parts.append(plural(len(sections), 'outline section'))
        return name + (' (' + '; '.join(p for p in parts if p) + ')' if any(parts) else ' (empty)')
    groups = {}
    for row in rows:
        project = next((named[p] for p in row.get('project_refs') or [] if p in named), '')
        groups.setdefault(project, []).append(row)
    shown = 0
    for project, members in sorted(groups.items(), key=lambda g: (g[0] == '', g[0].casefold())):
        members.sort(key=lambda r: (-(r['current_count'] + held.get(r['id'], 0) - linked_in.get(r['id'], 0)), r['name'].casefold()))
        filled = [r for r in members if r['current_count'] or held.get(r['id'])];empty = [r for r in members if r not in filled]
        room = max(0, limit - shown);listed = filled[:room];shown += len(listed)
        text = ', '.join(describe(r, project) for r in listed)
        if outlines.get(project):
            # The project's own outline groups its collections in reading order: detail for the fullest, names for the rest.
            ids = {r['id']: r for r in members};detailed = {r['id'] for r in listed};placed = set()
            def short(r):return describe(r, project) if r['id'] in detailed else describe(r, project).split(' (')[0] + (' (empty)' if r in empty else '')
            groups_text = [f"{x['name']}: " + ', '.join(short(ids[ref]) for ref in x['refs'] if ref in ids) for x in outlines[project] if any(ref in ids for ref in x['refs'])]
            placed = {ref for x in outlines[project] for ref in x['refs']}
            rest = [short(r) for r in members if r['id'] not in placed]
            lines.append(f'- {project} project, in its own order: ' + '; '.join(groups_text + (['Other: ' + ', '.join(rest)] if rest else [])));continue
        if empty:text += ('; ' if text else '') + 'not filled yet: ' + ', '.join(describe(r, project).removesuffix(' (empty)') for r in empty[:6]) + (f' and {len(empty) - 6} more' if len(empty) > 6 else '')
        if len(filled) > len(listed):text += f'; and {len(filled) - len(listed)} more collections'
        lines.append(f'- {project} project: {text}' if project else f'- Collections: {text}')
    try:
        import workspace_reading
        readable = workspace_reading.readable_workspaces()
    except (OSError, ValueError, ImportError):readable = []
    if readable:
        # What each covers, so a question on its topic is recognised as one it can help with.
        lines.append('- Other workspaces you may read (read only; say where it came from):')
        for workspace in readable[:5]:lines.append('  - ' + _covers(workspace))
    return '\n'.join(lines)


def topics(bid, room, *, index=None):
    """Every collection this organization keeps, by name and in its own order, in at most `room` characters: what lets an
    app recognise a question on any of them, not only on the biggest. When they don't all fit, the fullest are named in
    that order and the rest counted, so the text gets shorter as a workspace grows instead of dropping topics silently."""
    try:rows = [r for r in collections.inventory(bid, index=index)['items'] if not r.get('unavailable')]
    except (OSError, ValueError, KeyError):return ''
    try:listed = collections.projects.list_projects(bid)
    except (OSError, ValueError):listed = []
    order = [ref for p in listed for section in (p.get('outline') or {}).get('sections') or [] for ref in section.get('refs') or []]
    place = {ref: n for n, ref in enumerate(dict.fromkeys(order))}
    rows.sort(key=lambda r: (place.get(r['id'], len(place)), -r['current_count'], r['name'].casefold()))
    names = list(dict.fromkeys(r['name'].split(' · ', 1)[-1] for r in rows))
    if len('; '.join(names)) <= room:return '; '.join(names)  # semicolons: topic names often contain commas
    size = {r['name'].split(' · ', 1)[-1]: r['current_count'] for r in rows}
    kept = list(names)
    while kept:
        text = '; '.join(kept) + f'; and {len(names) - len(kept)} more'
        if len(text) <= room:return text
        kept.remove(min(reversed(kept), key=lambda n: size.get(n, 0)))  # the emptiest goes first; ties drop from the end
    return f'{len(names)} topics' if len(f'{len(names)} topics') <= room else ''


def _covers(workspace):
    """A readable workspace in one line: its name, what it is for, and what it keeps."""
    name = workspace['name']
    try:
        from _common import business_directory
        with workspace_scope(workspace['path']):
            parts = []
            for business in business_directory()[:2]:
                record = next((o for o, _ in object_index(business['id']).values() if o.get('object_type') == 'Business'), {})
                about = ' '.join(str(record.get('description') or '').split())
                kept = topics(business['id'], 300)
                parts.append((about[:160] + ('…' if len(about) > 160 else '') if about else '') + (' Topics: ' + kept if kept else ''))
        return name + (': ' + ' '.join(p for p in parts if p).strip() if any(parts) else '')
    except (OSError, ValueError, KeyError):return name


def note(bid, held=None):
    """The lines a chat's first message or a scheduled run gets: what this workspace already holds, and the one lookup
    that searches all of it. It shows what exists so the AI can judge relevance itself (a question about a topic looks
    like general knowledge otherwise); it asks for no step and limits nothing."""
    from _common import PRODUCT_ROOT
    held = holdings(bid) if held is None else held
    return (("What this workspace already holds (saved records: a starting point, not a limit; go further whenever the request needs it):\n" + held + "\n" if held else '') +
            "Look up anything saved (findings, decisions, facts, collections and their results, files, its own methods, AURA's playbooks and workflows, "
            f"readable workspaces and past chats) in one step: {PRODUCT_ROOT / 'scripts/workspace_context.py'} search --business-id {bid} --workspace \"{workspace_root()}\" --search <words>.\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--business-id', required=True);p.add_argument('--workspace', type=Path, default=workspace_root())
    p.add_argument('--days', type=int, default=7, help='How far back "what changed" looks (1-90)')
    p.add_argument('--text', action='store_true', help='Print plain words instead of JSON')
    a = p.parse_args()
    with workspace_scope(a.workspace):
        result = summary(a.business_id, days=a.days)
    print(text(result) if a.text else json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    try:main()
    except (ValueError, OSError) as e:raise SystemExit(str(e))
