"""Regression contacts around a parked bike and a partially embedded nose."""
import sys
import uuid
import play
from triggers import start, events, warp, press
from sandbox import ROOT


def case():
    steps = start('Chapter1Beginning')
    marks = {}

    def mark(name, step=None):
        marks[name] = len(steps)
        steps.append(step or dict(op='sample', frames=8))

    mark('start')
    steps += [dict(op='press', arg='forward', frames=3), dict(op='wait', frames=24),
              dict(op='look', x=35, y=0), dict(op='wait', frames=24), press('interact')]
    mark('use')
    steps.append(dict(op='wait', frames=24))
    mark('finished')
    steps += [dict(op='checkpoint', arg='SacredActivated'), warp((50.4, -.5, 6))]
    mark('park')
    steps += [press('interact'), dict(op='wait', frames=130), press('interact')]
    mark('exit')
    mark('walkSide', dict(op='press', arg='right', frames=26))
    steps.append(warp((52, -.5, 8.25)))
    mark('walkFront', dict(op='press', arg='back', frames=30))
    steps += [warp((53.5, -.5, 6)), press('interact'), dict(op='wait', frames=130),
              dict(op='barrier', z=1.07)]
    mark('escape', dict(op='press', arg='back', frames=26))
    steps += [dict(op='barrier', z=0)]
    steps += [dict(op='checkpoint', arg='ReturnHome'), warp((53.3, -62.7, 649.5)),
              press('interact'), dict(op='wait', frames=130)]
    mark('arrival', dict(op='rideWarp', x=71.75, y=-42.17, z=401.4, frames=30))
    steps += [dict(op='dismiss'), dict(op='wait', frames=170)]
    mark('home')
    steps += [dict(op='checkpoint', arg='ReturnHome'), warp((53.3, -62.7, 649.5)),
              press('interact'), dict(op='wait', frames=130), dict(op='frameTime', x=.16)]
    mark('slowBack', dict(op='press', arg='back', frames=12))
    steps += [dict(op='wait', frames=8), dict(op='frameTime', x=.008)]
    mark('fastStart', dict(op='press', arg='forward', frames=50))
    steps.append(dict(op='frameTime', x=.04))
    mark('climb', dict(op='press', arg='forward', frames=230))
    return dict(platform='pc', steps=steps), marks


def assess(rows, marks):
    def end(name):
        return rows[marks[name]]['motion'][-1]
    m = dict(early=end('start')['bikeVisible'], guide=end('use')['struck'],
             completed=not end('finished')['promptVisible'] and end('finished')['trackerVisible'],
             front=end('park')['noseSolid'], middle=end('park')['bodySolid'],
             left=rows[marks['exit']-2]['riding'] and not end('exit')['riding'] and end('exit')['seatX'] < -.7,
             sideContact=-.9 < end('walkSide')['seatX'] < -.4,
             frontContact=1.2 < end('walkFront')['seatZ'] < 1.8,
             escape=end('escape')['riding'] and end('escape')['z'] < 4,
             arrival=rows[marks['arrival']-1]['riding'] and not rows[marks['arrival']]['riding'],
             parked=end('home')['bikeVisible'] and abs(end('home')['seatX']) < 2
                    and abs(end('home')['seatZ']) < 2 and not end('home')['echoDocked']
                    and not rows[marks['home']]['echoFollowing']
                    and rows[marks['home']]['state']=='CheckHomeTerminal')
    reverse = rows[marks['slowBack']]['motion'][6:]
    climb = [p for p in rows[marks['climb']]['motion'] if 465 < p['z'] < 600]
    advance = [a['z'] - b['z'] for a, b in zip(climb, climb[1:])]
    m.update(reverseSustained=len(reverse) >= 6 and all(p['speed'] < -4.9 for p in reverse),
             highRate=end('fastStart')['speed'] > 2.9,
             smooth=len(advance) > 110 and all(p['speed'] > 24.9 for p in climb)
                    and all(.95 < distance < 1.05 for distance in advance),
             inclinedView=bool(climb) and min(p['pitch'] for p in climb) < 8)
    return m


def run(out, record):
    plan, marks = case()
    out.mkdir(parents=True)
    play.dump(out/'plan.json', plan)
    if not play.play(out/'plan.json', 'pc', record, 480, out=out/'trace'):
        return False
    m = assess(events(out/'trace'), marks)
    play.dump(out/'metrics.json', m)
    print(out, m, flush=True)
    return all(m.values())


if __name__ == '__main__':
    snapshot = play.prepare('pc')
    play.launch()
    try:
        sys.exit(0 if run(ROOT/'runs'/('contact-'+uuid.uuid4().hex[:10]), snapshot) else 1)
    finally:
        play.close()
