"""PE adapter for OnePlaytest. Drive only our dedicated, headless Unity workspace."""
import argparse
from datetime import datetime, timezone
import json
import re
from pathlib import Path
import subprocess
import sys
import time
import uuid

from sandbox import MARKER, PE, ROOT, SANDBOX, prepare
from checks import FLOW

LOG = SANDBOX / 'playtest-editor.log'
EVENTS = SANDBOX / 'playtest-events.jsonl'
PLAN = SANDBOX / 'playtest-plan.json'
GUARD = '''
if (!UnityEngine.Application.isBatchMode || UnityEngine.Application.companyName != "OnePlaytest" ||
    UnityEngine.Application.productName != "PE-Isolated" ||
    !System.IO.File.Exists(System.IO.Path.Combine(UnityEngine.Application.dataPath, "../.oneplaytest.json")))
    throw new System.Exception("Refusing to control a non-test editor");
'''
START = GUARD + '''
if (UnityEditor.EditorApplication.isPlayingOrWillChangePlaymode || UnityEditor.EditorApplication.isCompiling)
    throw new System.Exception("Editor busy");
var asm = System.AppDomain.CurrentDomain.GetAssemblies().First(a=>a.GetName().Name=="Assembly-CSharp");
if (asm.GetType("OnePlaytestDriver")==null) throw new System.Exception("Bridge missing");
var single = UnityEditor.SceneManagement.OpenSceneMode.Single;
var add = UnityEditor.SceneManagement.OpenSceneMode.Additive;
var boot = UnityEditor.SceneManagement.EditorSceneManager.OpenScene("Assets/Scenes/Bootstrap.unity",single);
var player = UnityEditor.SceneManagement.EditorSceneManager.OpenScene("Assets/Scenes/PLAYER_SCENE.unity",add);
var environment = UnityEditor.SceneManagement.EditorSceneManager.OpenScene("Assets/Scenes/Environment.unity",add);
UnityEngine.SceneManagement.SceneManager.SetActiveScene(player);
var bootstrap = boot.GetRootGameObjects().SelectMany(o=>o.GetComponentsInChildren<UnityEngine.MonoBehaviour>(true))
    .First(t=>t && t.GetType().Name=="Bootstrap");
var paths = (string[])bootstrap.GetType().GetMethod("GetScenePaths").Invoke(bootstrap,null);
if (!paths.SequenceEqual(new[]{player.path,environment.path}))
    throw new System.Exception("Platform/scene mismatch: "+string.Join(",",paths));
UnityEditor.EditorApplication.isPlaying=true;
return "PLAYTEST_STARTED";
'''


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), 'utf8')


def unity(*args, timeout=240):
    result = subprocess.run(['unity', *map(str, args)], cwd=SANDBOX, capture_output=True,
                            timeout=timeout, encoding='utf8', errors='replace')
    if result.returncode:
        raise RuntimeError((result.stdout + result.stderr)[-2400:])
    return result.stdout


def evaluate(code):
    return unity('command', '--project-path', SANDBOX, '--timeout', 180,
                 '--result-only', 'script', 'eval', code)


def launch():
    print('Opening isolated Unity editor. Log:', LOG, flush=True)
    unity('open', SANDBOX, '--batchmode', '--build-target', 'Win64', '--until-ready',
          '--timeout', 2400, '--args', f'-force-d3d11 -noaudio -job-worker-count 2 -logFile "{LOG}"',
          '--non-interactive', timeout=2460)


def close():
    unity('close', SANDBOX, '--non-interactive', '--timeout', 120)


def wait_for_exit():
    for _ in range(45):
        try:
            if 'PLAYTEST_IDLE' in evaluate(GUARD + '''
return UnityEditor.EditorApplication.isPlayingOrWillChangePlaymode ? "BUSY" : "PLAYTEST_IDLE";
'''):
                return
        except RuntimeError:
            pass
        time.sleep(1)
    raise TimeoutError('Editor did not return to Edit Mode')


def collect(run, seconds):
    start = time.monotonic()
    seen = 0
    while time.monotonic()-start < seconds:
        if EVENTS.is_file():
            raw = EVENTS.read_bytes()
            if raw.endswith(b'\n'):
                rows = [json.loads(line) for line in raw.splitlines()]
                if rows and rows[0].get('run') == run:
                    for event in rows[seen:]:
                        print(event['index'], event['op'], event['state'], event.get('prompt',''),
                              event.get('error','')[:260], flush=True)
                    seen = len(rows)
                    if rows[-1]['op']=='done':
                        return rows
        time.sleep(.5)
    raise TimeoutError(f'No complete trace after {seconds}s; {seen} events')


def chapter_faults(plan, events):
    failures = []
    forbidden = {'checkpoint','load','save','legacySave','autosave','loadAuto'}
    if any(s['op'] in forbidden for s in plan['steps']):
        failures.append('Full chapter cannot inject checkpoints or use save slots')
    states = [state for e in events if e['op'] != 'done' for state in e['transitions']]
    if states != FLOW:
        failures.append('Chapter progression mismatch: ' + ' -> '.join(states))
    if not events or events[-1]['state'] != FLOW[-1] or not events[-1]['mounted']:
        failures.append('Chapter 2 must start with the photo mounted')
    return failures


def missing_glyphs(log):
    return sorted(set(re.findall(r'The character with Unicode value (\\[uU][0-9A-Fa-f]+) was not found', log)))


def play(case, platform, record, timeout, chapter=False, *, out=None):
    import gates
    run = uuid.uuid4().hex
    if out is None:
        out = ROOT / 'runs' / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+run[:8])
    out.mkdir(parents=True)
    print('Evidence:', out, flush=True)
    case_copy = out/'case.json'
    case_copy.write_bytes(case.read_bytes())
    plan = gates.plan(case_copy, platform, run)
    dump(out/'plan.json', plan)
    manifest = {k:v for k,v in record.items() if k!='files'}
    manifest.update(run=run, platform=platform, case=case.name, mode='editor-headless', chapter=chapter,
                    shortcuts=[i for i,s in enumerate(plan['steps']) if s['op'] in ('checkpoint','warp','rideWarp','load')])
    dump(out/'manifest.json', manifest)
    report = {'passed':False, 'failures':['interrupted']}
    dump(out/'result.json', report)
    log_start = LOG.stat().st_size if LOG.exists() else 0
    try:
        wait_for_exit()
        dump(PLAN, plan)
        scene = 'XR_Player' if platform=='xr-sim' else 'PC_Player'
        result = evaluate(START.replace('PLAYER_SCENE',scene))
        if 'PLAYTEST_STARTED' not in result:
            raise RuntimeError(result[:1500])
        events = collect(run, timeout)
        wait_for_exit()
        report = gates.evaluate(case_copy, plan, events)
        for trip in report.get('trips', []):
            print('Travel:', trip, flush=True)
        if chapter:
            report['failures'].extend(chapter_faults(plan, events))
            report['passed'] = report['passed'] and not report['failures']
    except Exception as exc:
        report = {'passed':False, 'failures':[str(exc)]}
    finally:
        if EVENTS.exists() and run.encode() in EVENTS.read_bytes()[:500]:
            (out/'events.jsonl').write_bytes(EVENTS.read_bytes())
        if LOG.exists():
            with LOG.open('rb') as f:
                f.seek(log_start)
                log = f.read()
                (out/'editor.log').write_bytes(log)
                missing = missing_glyphs(log.decode('utf8', 'replace'))
                if missing:
                    report['failures'].append('Missing TMP glyphs: ' + ', '.join(missing))
                    report['passed'] = False
        dump(out/'result.json', report)
    print('PASS' if report['passed'] else 'FAIL', *report['failures'][:6], sep='\n', flush=True)
    return report['passed']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', type=Path, nargs='+')
    parser.add_argument('--platform', choices=['pc','xr-sim'], default='pc')
    parser.add_argument('--reuse', action='store_true', help='Replay an existing isolated snapshot, not the current PE tree')
    parser.add_argument('--timeout', type=int, default=480)
    parser.add_argument('--chapter', action='store_true', help='Require all 13 story edges, no restore or save')
    args = parser.parse_args()
    if args.reuse:
        record = json.loads((SANDBOX/MARKER).read_text('utf8'))
        if record['source'] != str(PE) or record.get('platform') != args.platform:
            raise ValueError('Wrong workspace or platform')
    else:
        record = prepare(args.platform)
        launch()
    try:
        results = [play(path, args.platform, record, args.timeout, args.chapter) for path in args.cases]
        return 0 if all(results) else 1
    finally:
        if not args.reuse:
            close()


if __name__ == '__main__':
    sys.exit(main())
