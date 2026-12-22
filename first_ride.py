"""Two PC variants at the first Echo pickup. Reuse the real door and exit sequence."""
import json
from sandbox import ROOT


def route(dismount=False):
    story = json.loads((ROOT/'routes/first_chapter.json').read_text('utf8'))['steps']
    exit_step = next(i for i,s in enumerate(story) if s.get('expect', {}).get('state') == 'TravelToBeach')
    steps = story[:exit_step+2]

    def press(arg, frames=1, **checks):
        steps.append(dict(op='press', arg=arg, frames=frames, expect=checks))

    def ride_to_line(frames):
        press('forward', frames, riding=True)
        press('confirm')

    steps.append(dict(op='warp', x=53, y=-.5, z=6, frames=24, expect=dict(promptKind='ZephyrRide')))
    press('interact', riding=True, echoDocked=False)
    steps.append(dict(op='wait', frames=20, expect=dict(promptKind='ZephyrRide', riding=True)))
    for frames in (340, 180, 90, 90, 80):
        ride_to_line(frames)
    press('forward', 12, z=[404.2,405], state='TravelToBeach', riding=True,
          echoDocked=False, promptKind='ZephyrRide')
    if dismount:
        press('interact', riding=False)
    steps.append(dict(op='confirmUntil', arg='EchoJoined',
                      expect=dict(riding=not dismount, echoFollowing=dismount, echoDocked=not dismount)))
    if dismount:
        press('interact', riding=True, echoDocked=True)
    steps.append(dict(op='wait', frames=52, expect=dict(riding=True, echoDocked=True, promptKind='ZephyrRide')))
    for frames in (140, 130, 190):
        ride_to_line(frames)
    # Dismount parks the bike in the adjacent lane, not on top of the player.
    press('forward', 60, state='BeachArrivalComplete', riding=True, echoDocked=True,
          nearXZ=[50.5 if dismount else 52,649.5,1], promptKind='ZephyrRide')
    press('interact', riding=False, echoFollowing=True, echoDocked=False)
    if not dismount:
        steps += [dict(op='warp', x=52, y=-62.7, z=677.5),
                  dict(op='confirmUntil', arg='ReturnHome', frames=3000),
                  dict(op='warp', x=52, y=-62.7, z=649.5, frames=24)]
        press('interact', riding=True, echoDocked=True)
        steps.append(dict(op='wait', frames=52, expect=dict(riding=True, promptKind='ZephyrRide')))
        press('forward', 380, nearXZ=[52,402,1], state='ReturnHome')
        press('interact', riding=False, echoFollowing=True)
    return dict(platform='pc', steps=steps)


def held_still(rows):
    holds = [r for r in rows if r['state'] == 'TravelToBeach' and r['riding']
             and len(r['motion']) == 13]
    if len(holds) != 1:
        return False
    points = holds[0]['motion']
    start = points[0]
    return all(p['riding'] and not p['echoDocked'] and
               (p['x']-start['x'])**2 + (p['z']-start['z'])**2 < .01**2 for p in points)
