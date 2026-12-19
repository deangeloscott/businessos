#!/usr/bin/env python3
"""What AURA is watching: each collection (what it tracks, how often, its latest check and what keeps it current),
then any older SourceProfile watch plans. Scheduling itself belongs to the app or computer scheduler that runs it."""
from list_due_monitoring import summarize
import argparse,json


def _fmt_signal(row):
    bits=[row.get('signal') or '(unnamed signal)',row.get('expression') or row.get('mode') or 'manual']
    if row.get('watch_status'):bits.append(f"watch {row['watch_status']}")
    if row.get('next_check_at'):bits.append(f"next {row['next_check_at']}")
    if row.get('notification_mode'):bits.append(f"notify {row['notification_mode']}")
    return ' · '.join(bits)


def watched(bid):
    """Each collection, with what keeps it current. Due means its suggested pace has passed since its latest check."""
    import workspace_collections,workspace_views
    from datetime import datetime,timezone
    out=[]
    for row in workspace_collections.inventory(bid)['items']:
        if row.get('unavailable') or row.get('mode')!='collection':continue
        d=workspace_collections.read(bid,row['id']);latest=(d.get('checks') or [{}])[-1].get('at')
        every=workspace_views.PERIODS.get((d.get('cadence') or {}).get('every'))
        stamp=workspace_collections.timestamp(latest) if latest else None
        try:running=workspace_views.running(None,bid,collection_id=d['id'])['text']
        except Exception as error:running=f'What keeps it current could not be read: {error}'
        out.append({'id':d['id'],'name':d['name'],'results':row.get('current_count',0),'map':len(d.get('source_refs',[])),
                    **({'cadence':d['cadence']['every']} if d.get('cadence') else {}),'latest_check':latest,
                    'due':bool(every and (not stamp or (datetime.now(timezone.utc)-stamp).days>=every)),'running':running})
    return out


def main():
    p=argparse.ArgumentParser(description='Show what AURA intends to monitor. Runtime scheduling/execution is external.')
    p.add_argument('business_id');p.add_argument('--at');p.add_argument('--due-only',action='store_true');p.add_argument('--json',action='store_true')
    a=p.parse_args()
    try:data=summarize(a.business_id,a.at)
    except ValueError as e:raise SystemExit(str(e))
    data['collections']=watched(a.business_id)
    rows=[x for x in data['subjects'] if (x.get('due') if a.due_only else True)]
    if a.json:print(json.dumps({**data,'subjects':rows},indent=2));return
    print(f"What AURA is watching — {a.business_id}")
    for c in data['collections']:
        print(f"\n{c['name']} ({c['id']}): {c['results']} tracked, {c['map']} places on its map"+(f", check {c['cadence']}ly" if c.get('cadence') else '').replace('dayly','daily')+(' DUE' if c.get('due') else ''))
        print(f"  latest check: {c.get('latest_check') or 'none yet'}")
        print('  '+c['running'].replace('\n','\n  '))
    if data['collections']:print('\nTo pause a collection\'s checks, pause its scheduled task where it runs (AURA\'s own: scripts/workspace_os_schedules.py pause <task id>); what it learned stays.')
    if not data['subjects']:return
    print(f"\nOlder watch plans")
    print(f"Tracked subjects: {data['tracked_subject_count']} | Due for another useful check: {data['due_count']}")
    print('Runtime scheduling is external to AURA; this view does not claim any background task is active.')
    if not rows:print('No matching monitoring plans.');return
    for row in rows:
        due=' DUE' if row.get('due') else ''
        print(f"\n{row.get('subject_name') or row.get('subject_key')}{due}")
        if row.get('watch_statuses'):print(f"  watch: {', '.join(row['watch_statuses'])}")
        if row.get('cadences'):print(f"  cadence intent: {', '.join(row['cadences'])}")
        print(f"  notification intent: {', '.join(row.get('notification_modes') or [data.get('default_notification_mode','material_changes_only')])}")
        if row.get('next_check_at'):print(f"  next useful check: {row['next_check_at']}" + (f" ({row.get('next_check_signal')})" if row.get('next_check_signal') else ''))
        for signal in row.get('signal_cadences') or []:print(f"  signal: {_fmt_signal(signal)}")

if __name__=='__main__':main()
