"""First-chapter PC contact audit. Keep the site contract outside the Unity plan."""
from collections import Counter
import json
import sys
import uuid

import play
from first_ride import held_still, route as first_ride
from sandbox import ROOT

# Independent player-foot positions, not recomputed from the colliders under test.
# A volume moved away from its intended location must fail, not move the test.
SITES = {
    'SpiritMissingTrigger': ((-13, .05, -5), 'CheckSpiritConsole'),
    'SpiritConsoleTrigger': ((-15, .05, -9.74), 'CheckSecurityTerminal'),
    'SecurityTerminalTrigger': ((26, 6.3, 25.1), 'GoToBeach'),
    'DoorLockTrigger': ((37.65, .05, -14), None),
    'LeaveHangarTrigger': ((46, .05, 0), 'TravelToBeach'),
    'BeachArrivalTrigger': ((52, -41, 410), 'EchoJoined'),
    'BeachMemoryTrigger': ((52, -62.7, 677.5), 'ReturnHome'),
    'HomeArrivalTrigger': ((71.75, -42.17, 401.4), 'CheckHomeTerminal'),
    'HomeTerminalTrigger': ((71.14, -42.17, 405.16), 'ReturnToHangar'),
    'SacredActivationTrigger': ((20, .05, -6), 'SacredActivated'),
    'HomeDepartureDiningInspect': ((79.05, -42.1, 405), None),
    'HomeDepartureBookcaseInspect': ((80.84, -42.1, 405), None),
    'HomeDepartureBedInspect': ((69.015, -39.61, 405.02), None),
    'HomeDeparturePhotoInspect': ((71.305, -39.61, 405.88), 'BoardSacred'),
    'BoardingSacredSequence': ((16.66, .05, -4.5), 'Chapter2Beginning'),
    'ZephyrRide': ((58, -41.7, 402), None),
}
HOME = [site for site in SITES if site.startswith('HomeDeparture')]


def warp(p, **expect):
    return dict(op='warp', x=p[0], y=p[1], z=p[2], frames=12, expect=expect)


def press(key, **expect):
    return dict(op='press', arg=key, expect=expect)


def start(state):
    return [press('confirm'), press('confirm'), dict(op='wait', frames=100),
            dict(op='checkpoint', arg=state, expect=dict(state=state))]


def probes(sites):
    steps = start('CheckHomeTerminal')
    spans = {}
    for site in sorted(SITES, key=lambda s: (s == 'HomeTerminalTrigger', s)):
        phase = 'CheckHomeTerminal'
        if site == 'HomeTerminalTrigger':
            phase = 'ReturnToHangar'
            steps.append(dict(op='checkpoint', arg=phase))
        p = SITES[site][0]
        # Use a point beyond one face, including clearance for the player capsule.
        # For the coast volume the landward Z face is safer than the offshore edge.
        info = sites[site]
        axis = 'z' if site == 'BeachArrivalTrigger' else 'x'
        sign = -1 if axis == 'z' else 1
        outside = list(p)
        outside['xyz'.index(axis)] = info['center'][axis] + sign * (info['size'][axis]/2 + 1)
        if site == 'ZephyrRide':
            outside = (52, -41.7, 402)
        begin = len(steps)
        for position in (outside, p, outside, p, outside):
            steps.append(warp(position, state=phase, dialogue=False, prompt='', riding=False, codePanel=False))
        spans[site, 'wrongState'] = (begin, len(steps))
    steps.append(dict(op='checkpoint', arg='SacredActivated'))
    for site in HOME:
        p = SITES[site][0]
        begin = len(steps)
        alternate = -39.61 if p[1] < -41 else -42.1
        steps += [warp(p, prompt=site), warp((p[0], alternate, p[2]), prompt=''),
                  warp(p, prompt=site)]
        spans[site, 'floorReentry'] = (begin, len(steps))
        if site != 'HomeDeparturePhotoInspect':
            steps += [press('interact', dialogue=True, movementBlocked=True),
                      dict(op='dismiss'), dict(op='wait', frames=8, expect=dict(
                          state='SacredActivated', dialogue=False, movementBlocked=False))]
            spans[site, 'normal'] = (begin + 2, len(steps))
    steps.append(dict(op='checkpoint', arg='GoToBeach'))
    begin = len(steps)
    steps += [warp(SITES['DoorLockTrigger'][0]), press('confirm'), press('interact', codePanel=True),
              dict(op='text', arg='badcode'), press('confirm'),
              dict(op='wait', frames=150, expect=dict(doorOpen=False, state='GoToBeach')),
              warp((31, .05, -14), codePanel=False, movementBlocked=False, prompt=''),
              warp(SITES['DoorLockTrigger'][0]), press('confirm'), press('interact', codePanel=True),
              warp((31, .05, -14), codePanel=False, movementBlocked=False, prompt='')]
    spans['DoorLockTrigger', 'rejectExitRetry'] = (begin, len(steps))
    return dict(platform='pc', steps=steps), spans


def inventory(sites):
    counts = Counter(s['id'] for s in sites)
    return (['unmapped: ' + k for k in sorted(counts.keys() - SITES.keys())] +
            ['missing: ' + k for k in sorted(SITES.keys() - counts.keys())] +
            ['duplicate: ' + k for k, n in counts.items() if n > 1] +
            ['inactive: ' + s['id'] for s in sites if not s['active']])


def edge_ok(site, check, rows):
    if check == 'wrongState':
        if len(rows) != 5 or any(x['transitions'] or x['prompt'] or x['codePanel'] or
                                 x['dialogue'] or x['riding'] for x in rows):
            return False
        if site == 'ZephyrRide':
            x, _, z = SITES[site][0]
            return all((abs(r['x']-x) < .5 and abs(r['z']-z) < .5) == bool(i%2)
                       for i, r in enumerate(rows))
        return all(site in rows[i]['entered' if i%2 else 'exited'] for i in range(1, 5))
    if check == 'floorReentry':
        return (site in rows[1]['exited'] and not rows[1]['prompt'] and
                all(site in rows[i]['entered'] and rows[i]['prompt'] == site for i in (0, 2)))
    if check == 'rejectExitRetry':
        return (not rows[5]['doorOpen'] and
                all(site in rows[i]['entered'] and rows[i+2]['codePanel'] for i in (0, 7)) and
                all(site in rows[i]['exited'] and not rows[i]['codePanel'] and
                    not rows[i]['movementBlocked'] for i in (6, 10)))
    return (check == 'normal' and site in rows[0]['touched'] and rows[0]['prompt'] == site
            and rows[1]['dialogue'] and not rows[-1]['dialogue'] and not rows[-1]['movementBlocked'])


def coverage(chapter, edges, bike, spans):
    checks = {k: {} for k in SITES}

    def record(site, test, route, ok, indices):
        checks[site][test] = dict(passed=bool(ok), route=route, steps=list(indices))

    # An effect needs matching contact since the preceding story edge. Boarding
    # removes the player collider before the end of the cinematic.
    for site, (_, effect) in SITES.items():
        if not effect and site != 'DoorLockTrigger':
            continue
        begin = 0
        for i, row in enumerate(chapter):
            if (effect in row['transitions'] if effect else row['doorOpen']):
                window = chapter[begin:i+1]
                ok = any(site in x['touched'] for x in window)
                if site == 'DoorLockTrigger':
                    ok &= any(x['promptKind'] == site for x in window) and any(x['codePanel'] for x in window)
                if site == 'BoardingSacredSequence':
                    ok &= row['mounted']
                record(site, 'normal', 'chapter', ok, range(begin, i+1))
                break
            if row['transitions']:
                begin = i+1
        else:
            record(site, 'normal', 'chapter', False, [])
    mounts = [i for i in range(1, len(bike)) if bike[i]['riding'] and not bike[i-1]['riding']]
    record('ZephyrRide', 'normal', 'bike', len(mounts) == 3 and all(
        bike[i-1]['promptKind'] == 'ZephyrRide' and bike[i]['echoDocked'] for i in mounts), mounts)
    for (site, check), (a, b) in spans.items():
        record(site, check, 'edges', edge_ok(site, check, edges[a:b]), range(a, b))
    return checks


def events(folder):
    with (folder/'events.jsonl').open(encoding='utf8') as f:
        return [json.loads(line) for line in f if line.strip()]


def audit(out):
    failures = []
    checks = {}
    traces = {}
    for name in ('chapter', 'edges', 'bike', 'regression', 'pickup', 'remount'):
        folder = out/name
        result = json.loads((folder/'result.json').read_text('utf8'))
        if not result['passed']:
            failures.append(f"{name}: {result['failures']}")
            continue
        traces[name] = events(folder)
        failures.extend(name + ': ' + f for f in inventory(traces[name][0]['sites']))
    if not failures:
        generated, spans = probes({s['id']: s for s in traces['chapter'][0]['sites']})
        if generated != json.loads((out/'edges/case.json').read_text('utf8')):
            failures.append('Stale probe plan')
        checks = coverage(traces['chapter'], traces['edges'], traces['bike'], spans)
        for name in ('pickup', 'remount'):
            rows = traces[name]
            steps = [r['index'] for r in rows if r['op'] == 'press' and r['promptKind'] == 'ZephyrRide']
            checks['ZephyrRide'][name] = dict(passed=bool(steps) and held_still(rows), route=name, steps=steps)
        for site, tests in checks.items():
            required = {'normal', 'wrongState'}
            if site in HOME:
                required.add('floorReentry')
            if site == 'DoorLockTrigger':
                required.add('rejectExitRetry')
            if site == 'ZephyrRide':
                required.update(('pickup', 'remount'))
            failures.extend(site + ': ' + k for k in sorted(required) if not tests.get(k, {}).get('passed'))
    return dict(passed=not failures, failures=failures, checks=checks)


def run(out, snapshot):
    def execute(name, case):
        return play.play(case, 'pc', snapshot, 480, name == 'chapter', out=out/name)

    if not execute('chapter', ROOT/'routes/first_chapter.json'):
        return dict(passed=False, failures=['See chapter/result.json'])
    sites = events(out/'chapter')[0]['sites']
    faults = inventory(sites)
    if faults:
        return dict(passed=False, failures=faults)
    plan, _ = probes({s['id']: s for s in sites})
    play.dump(out/'generated.json', plan)
    execute('edges', out/'generated.json')
    execute('bike', ROOT/'cases/zephyr.json')
    execute('regression', ROOT/'cases/chapter1.json')
    for name in ('pickup', 'remount'):
        case = out/(name + '.json')
        play.dump(case, first_ride(dismount=name == 'remount'))
        execute(name, case)
    return audit(out)


def main():
    out = ROOT/'runs'/('triggers-' + uuid.uuid4().hex[:12])
    out.mkdir(parents=True)
    play.dump(out/'coverage.json', dict(passed=False, failures=['interrupted']))
    snapshot = play.prepare('pc')
    play.launch()
    try:
        report = run(out, snapshot)
        play.dump(out/'coverage.json', report)
        print(out/'coverage.json', 'PASS' if report['passed'] else report['failures'])
        return 0 if report['passed'] else 1
    finally:
        play.close()


if __name__ == '__main__':
    sys.exit(main())
