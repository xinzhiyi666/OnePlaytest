"""Round-trip world poses, old slots and safe oxygen recovery in an isolated player."""
import math
import sys
import uuid
import play
from triggers import start, events, warp, press
from sandbox import ROOT


def run(out, record):
    steps = start('SacredActivated')
    marks = {}

    def sample(name, frames=5):
        marks[name] = len(steps)
        steps.append(dict(op='sample', frames=frames))

    def load(slot):
        return dict(op='load', arg=str(slot), frames=2)

    steps += [warp((53.3, -.5, 6)), press('interact'), dict(op='wait', frames=130),
              dict(op='press', arg='forward+right', frames=16), dict(op='wait', frames=32),
              dict(op='look', x=100, y=-50)]
    sample('seat')
    steps += [dict(op='save', arg='0'), press('interact'), dict(op='wait', frames=80),
              dict(op='look', x=-220, y=100)]
    sample('foot')
    steps += [dict(op='save', arg='1'), dict(op='checkpoint', arg='ReturnHome'), load(0)]
    sample('rideLoad', 32)
    steps += [dict(op='autosave'), press('interact'), dict(op='wait', frames=60), dict(op='loadAuto', frames=2)]
    sample('autoLoad', 32)
    steps.append(load(1))
    sample('footLoad', 32)
    steps += [dict(op='legacySave', arg='SacredActivated'), load(4)]
    sample('legacy', 40)
    steps += [warp((54, -.5, 6)), press('interact'), dict(op='wait', frames=130),
              dict(op='press', arg='forward', frames=65), dict(op='wait', frames=40)]
    sample('dry')
    steps += [dict(op='rideWarp', x=52, y=-68, z=850, frames=20), dict(op='autosave'),
              dict(op='save', arg='2'), dict(op='checkpoint', arg='ReturnHome'), load(2)]
    sample('wetLoad', 20)
    steps += [dict(op='wait', frames=680), dict(op='realtime', x=2)]
    sample('death')
    steps.append(press('confirm'))
    sample('safe', 50)
    # Resume between two route cues: no repeated line, no skipped next line.
    steps += [dict(op='checkpoint', arg='EchoJoined'), warp((52, -46, 510), dialogue=True),
              press('confirm'), dict(op='wait', frames=40, expect=dict(dialogue=False)),
              dict(op='save', arg='3'), dict(op='checkpoint', arg='ReturnHome'), load(3),
              dict(op='wait', frames=40, expect=dict(dialogue=False, state='EchoJoined')),
              warp((52, -53, 590), dialogue=True)]
    out.mkdir(parents=True)
    play.dump(out/'poses.json', dict(platform='pc', steps=steps))
    if not play.play(out/'poses.json', 'pc', record, 480, out=out/'trace'):
        return False
    rows = events(out/'trace')
    p = {key: rows[i]['motion'][-1] for key, i in marks.items()}

    def matches(a, b, seated):
        xyz = [('x','footY','z'), ('bikeX','bikeY','bikeZ'), ('companionX','companionY','companionZ')]
        return (a['riding'] == b['riding'] == seated and a['echoDocked'] == b['echoDocked'] == seated
                and all(math.dist([a[k] for k in keys], [b[k] for k in keys]) < .12 for keys in xyz)
                and all(abs((a[k]-b[k]+180)%360-180) < 1 for k in ('yaw','pitch','bikeYaw','companionYaw')))

    checks = dict(ride=matches(p['seat'], p['rideLoad'], True), foot=matches(p['foot'], p['footLoad'], False),
                  automatic=matches(p['seat'], p['autoLoad'], True),
                  legacy=abs(p['legacy']['bikeZ']-6)<.1 and p['legacy']['z']>390 and not p['legacy']['riding'],
                  underwater=p['wetLoad']['footY'] < -67 and p['wetLoad']['air'] < 1,
                  safety=p['death']['recovery'] and not p['safe']['recovery'] and p['safe']['air']==1
                  and matches(p['dry'], p['safe'], True))
    play.dump(out/'metrics.json', dict(checks=checks, samples=p))
    print(checks, flush=True)
    return all(checks.values())


if __name__ == '__main__':
    snapshot = play.prepare('pc')
    play.launch()
    try:
        sys.exit(0 if run(ROOT/'runs'/('poses-'+uuid.uuid4().hex[:10]), snapshot) else 1)
    finally:
        play.close()
