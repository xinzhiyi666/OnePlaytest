"""Breath, resurfacing and checkpoint-only recovery on the island."""
import sys
import uuid
from triggers import start, press, warp, events
import play
from sandbox import ROOT


def run(out, record):
    steps = start('SacredActivated')
    def sample(n):
        return dict(op='sample', frames=n)
    deep = warp((52, -68, 850))
    steps += [deep, sample(90), warp((53, -.5, 6)), sample(100)]
    for select in (False, True):
        steps += [deep, sample(680), dict(op='realtime',x=2)]
        if select:
            steps += [press('back'), press('confirm'), sample(10)]
        steps += [press('confirm'), sample(150), dict(op='press',arg='forward',frames=15)]
    out.mkdir(parents=True)
    play.dump(out/'water.json', dict(platform='pc', steps=steps))
    ok = play.play(out/'water.json','pc',record,480,out=out/'trace')
    rows = events(out/'trace')
    samples = [r['motion'] for r in rows if r['op']=='sample']
    walks = [r['motion'] for r in rows if r['op']=='press' and len(r['motion'])==16]
    print([(s[-1]['air'], s[-1]['recovery']) for s in samples])
    passed = (ok and len(samples)==7 and len(walks)==2
              and 0 < samples[0][-1]['air'] < .95
              and all(s[-1]['air']==1 and not s[-1]['recovery'] for s in (samples[1],samples[3],samples[6]))
              and all(s[-1]['air']==0 and s[-1]['recovery'] for s in (samples[2],samples[4],samples[5]))
              and all(abs(s[-1]['z']-s[0]['z'])>.2 for s in walks))
    print('Water:', passed)
    return passed


if __name__ == '__main__':
    snapshot = play.prepare('pc')
    play.launch()
    try:
        sys.exit(0 if run(ROOT/'runs'/('water-'+uuid.uuid4().hex[:10]), snapshot) else 1)
    finally:
        play.close()
