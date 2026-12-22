"""Repeatable one-press, clearance and control probes in isolated PC Play Mode."""
import math
import sys

import play
from sandbox import ROOT
from triggers import start, warp, press, events


def case():
    steps = start('SacredActivated')
    marks = {}

    def add(name, step):
        marks[name] = len(steps)
        steps.append(step)

    def button(key, frames):
        return dict(op='press', arg=key, frames=frames)

    def mount(name, xyz, settle):
        steps.append(warp(xyz, promptKind='ZephyrRide') | dict(frames=settle))
        add(name, press('interact'))
        add(name+'Pose', dict(op='sample', frames=115, expect=dict(riding=True, echoDocked=True)))

    mount('landing', (53, .3, 6), 2)
    steps.append(dict(op='checkpoint', arg='SacredActivated'))
    mount('edge', (54.3, -.5, 6), 25)
    add('stationary', button('right', 14))
    add('turn', button('forward+right', 22))
    add('recover', button('forward+left', 52))
    steps.append(dict(op='checkpoint', arg='SacredActivated'))
    mount('rear', (52, -.5, 3.9), 25)
    steps.append(dict(op='checkpoint', arg='SacredActivated'))
    mount('approachWall', (53.5, -.5, 6), 25)
    steps.append(dict(op='barrier', z=6))
    add('wall', button('forward', 45))
    steps.append(dict(op='barrier', z=0))
    steps.append(dict(op='barrier', z=-4))
    add('reverse', button('back', 44))
    steps.append(dict(op='barrier', z=0))
    steps.append(dict(op='checkpoint', arg='SacredActivated'))
    mount('front', (53, -.5, 8.1), 25)
    add('free', button('forward+right', 42))
    add('straight', button('forward', 30))
    steps.append(dict(op='checkpoint', arg='SacredActivated'))
    mount('center', (52, -.5, 6), 25)
    steps.append(dict(op='corridor', x=1.25, z=8))
    add('gap', button('forward', 38))
    steps.append(dict(op='corridor', x=0, z=8))
    add('route', button('forward', 530))
    # Deliberate overlap, measured before the controller can depenetrate.
    add('positive', dict(op='corridor', x=.35, z=4))
    return dict(platform='pc', steps=steps), marks


def metrics(rows, marks):
    def trace(name):
        pts = rows[marks[name]]['motion']
        if not pts:
            raise ValueError('missing motion: ' + name)
        return pts
    def delta(name, axis):
        p = trace(name)
        return p[-1][axis]-p[0][axis]
    points = [p for key in marks if key != 'positive' for p in trace(key)]
    pose = trace('edge') + trace('edgePose')
    def distance(a, b):
        return math.hypot(a['x']-b['x'], a['z']-b['z'])
    jump = [p for p in pose if p['echoDocked'] and p['echoDistance'] > .05]
    rear = trace('rear') + trace('rearPose')
    return dict(singlePress={key: rows[marks[key]+1]['riding'] for key in ('landing','edge','center','front','rear')},
                side=any(abs(p['seatX'])>.65 and abs(p['seatZ'])<.25 for p in rear),
                runup=any(p['echoZ'] < -1.35 and p['echoY'] < .38 for p in pose),
                nose=6-delta('wall','z'), tail=4+delta('reverse','z'),
                escape=max(abs(p['x']-52) for p in trace('free')+trace('straight')),
                focusFrames=sum(p['echoAngle'] < 20 for p in jump),
                earlyMove=max((distance(p, pose[0]) for p in jump), default=0),
                maxStep=max(distance(a,b) for a,b in zip(pose,pose[1:])),
                seatTravel=distance(pose[0], pose[-1]),
                restYaw=abs(delta('stationary','yaw')), lateral=delta('turn','x'),
                recovery=delta('recover','x'), turnYaw=(delta('turn','yaw')+180)%360-180,
                bank=max(abs(p['bank']) for p in trace('turn')), clearance=delta('gap','z'),
                finish=trace('route')[-1]['z'], overlapControl=trace('positive')[0]['depth'],
                **{key:max(p[key] for p in points) for key in ('depth','tireDepth','tireGap')})


def evaluate(m):
    return [key for key,ok in dict(mount=all(m['singlePress'].values()), stationary=m['restYaw']<.2,
            watch=m['focusFrames']>=10 and m['earlyMove']<.05,
            approach=m['maxStep']<.3 and m['seatTravel']>1.9,
            steering=m['lateral']>1.5 and m['recovery'] < -1 and 5<m['turnYaw']<63,
            lean=3<m['bank']<28, narrow=m['clearance']>8, travel=m['finish']>401,
            approachSide=m['side'], runup=m['runup'], nose=1.10<m['nose']<1.5,
            tail=1.10<m['tail']<1.5, escape=m['escape']>8,
            detector=m['overlapControl']>.03, collision=m['depth']<.04,
            ground=m['tireDepth']<.04 and m['tireGap']<.06).items() if not ok]


def run(out, record):
    plan, marks = case()
    out.mkdir(parents=True)
    play.dump(out/'handling.json', plan)
    passed = play.play(out/'handling.json','pc',record,480,out=out/'trace')
    if not (out/'trace/events.jsonl').exists():
        return False
    rows = events(out/'trace')
    m = metrics(rows, marks)
    faults = evaluate(m)
    if not passed:
        faults.append('trace')
    play.dump(out/'metrics.json', dict(metrics=m, failures=faults))
    print(m, faults)
    return not faults


if __name__ == '__main__':
    import uuid
    snapshot = play.prepare('pc')
    play.launch()
    try:
        sys.exit(0 if run(ROOT/'runs'/('handling-'+uuid.uuid4().hex[:10]), snapshot) else 1)
    finally:
        play.close()
