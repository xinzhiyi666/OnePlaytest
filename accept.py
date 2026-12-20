"""Compare PE identity, scene and save contracts independently from runtime observations."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from sandbox import ROOT, PE, git
import checks
import asset_gate


def compare(before, after):
    """A move can change a path, not a GUID. Report removals for explicit human review."""
    failures, moves = [], {}
    if not before or not after:
        raise ValueError('Empty asset inventory')
    for guid, path in before.items():
        if guid not in after:
            failures.append(f'Missing identity: {path} ({guid})')
        elif after[guid] != path:
            moves[guid] = [path, after[guid]]
    return failures, moves


def inspect(baseline=None):
    report = asset_gate.audit(PE)
    faults = report['failures']
    faults.extend(checks.check(lambda p: (PE/p).read_text('utf8')))
    story = '\n'.join(p.read_text('utf8') for p in (PE/'Assets/Scripts').rglob('*.cs'))
    faults.extend(checks.missing_writers(story))
    test = subprocess.run(['dotnet','run','--project',str(ROOT/'OnePlaytest.csproj'),'-c','Release'],
                          capture_output=True, encoding='utf8', errors='replace', timeout=180)
    report.update(head=git('rev-parse','HEAD').strip(), dirty=bool(git('status','--porcelain')),
                  unit=(test.stdout + test.stderr).strip(), moves={})
    if test.returncode or not test.stdout.startswith('PASS '):
        faults.append('Save/event contract failed: '+report['unit'][-600:])
    if not report['assets']:
        faults.append('No GUIDs scanned')
    if baseline:
        before = json.loads(baseline.read_text('utf8'))
        if before.get('failures') != []:
            raise ValueError('Refusing a failed baseline')
        missing, report['moves'] = compare(before['assets'],report['assets'])
        faults.extend(missing)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, help='Prior passing report, e.g. runs/before.json')
    parser.add_argument('--out', type=Path, required=True, help='New output path under runs/')
    args = parser.parse_args()
    if not args.out.resolve().is_relative_to(ROOT/'runs'):
        parser.error('Write reports under runs/')
    result = inspect(args.baseline)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x',encoding='utf8') as f:
        json.dump(result,f,indent=2,ensure_ascii=False)
    print(result['unit'])
    print({k: len(result[k]) for k in ('assets','moves','warnings','failures')})
    print(*result['failures'][:12],sep='\n')
    sys.exit(int(bool(result['failures'])))
