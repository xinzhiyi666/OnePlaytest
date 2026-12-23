"""Select game-provided subjects and score observable outcomes, never route instructions."""
import argparse
import json
from pathlib import Path
import sys
import uuid

GOALS = {
    'travel': ('entered', 'moved', 'arrived', 'exited'),
    'handling': ('steers', 'stable_at_rest', 'clears_passage'),
    'resume': ('restored', 'view_clear'),
    'recovery': ('survived', 'mobile', 'view_clear'),
    'contact': ('blocks_overlap', 'can_escape'),
    'restricted_parking': ('approached', 'stayed_outside', 'parked', 'exited', 'can_depart', 'bypass'),
    'enclosed_view': ('visible', 'outside_feed', 'dry', 'sheltered'),
    'towing': ('clear_path', 'operator_safe', 'recoverable', 'release_stops'),
}


def select(cases, goals=None, **filters):
    matches = [c for c in cases if all(v is None or c[k] == v for k, v in filters.items())]
    if not goals:
        return matches
    if set(goals).difference(c['goal'] for c in matches):
        return []
    return [c for c in matches if c['goal'] in goals]


def judge(goal, observed):
    return [key for key in GOALS[goal] if observed.get(key) is not True]


def run(adapter, platform, cases, out):
    if not cases:
        raise ValueError('No supported scenarios')
    out.mkdir(parents=True)
    record = adapter.prepare(platform)
    adapter.launch()
    try:
        results = []
        for i, case in enumerate(cases):
            info = {k: case[k] for k in ('subject','category','kind','scene','goal')}
            evidence = out / f'{i:02}'
            observed = case['observe'](evidence, record)
            missing = judge(info['goal'], observed)
            results.append(dict(**info, observed=observed, failed=missing, evidence=evidence.name))
            print(info, missing or 'PASS', flush=True)
            (out/'results.json').write_text(json.dumps(results, indent=2), encoding='utf8')
        return not any(r['failed'] for r in results)
    finally:
        adapter.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, required=True, help='Trusted adapter directory')
    parser.add_argument('--platform', required=True)
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--goal', action='append', help='Repeat to run multiple goals in one session')
    for field in ('category','kind','scene'):
        parser.add_argument('--'+field)
    args = parser.parse_args()
    project = args.project.resolve()
    if not (project/'playtest_adapter.py').is_file():
        parser.error('Missing playtest_adapter.py')
    sys.path.insert(0, str(project))
    import playtest_adapter as adapter
    cases = select(adapter.catalog(args.platform), goals=args.goal, category=args.category,
                   kind=args.kind, scene=args.scene)
    if not cases:
        parser.exit(2, 'UNSUPPORTED: no matching scenarios on this platform\n')
    if args.list:
        for case in cases:
            print(*(case[k] for k in ('category','kind','scene','goal','subject')))
        raise SystemExit(0)
    folder = Path(__file__).resolve().parent / 'runs' / ('suite-' + uuid.uuid4().hex[:10])
    print(folder, flush=True)
    raise SystemExit(0 if run(adapter, args.platform, cases, folder) else 1)
