"""Build a distinct, non-shipping Android package with opt-in fixture placement."""
import hashlib
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / 'ProjectEternal' / 'Tools'))
import prepare_player
import build_player

PKG = 'com.LoongVsWarrior.projecteternal.mobile.oneplaytest'


def build():
    prepare_player.CACHE = prepare_player.CACHE / 'OnePlaytestPhone'
    stage = prepare_player.prepare('Android')
    settings = stage / 'ProjectSettings/ProjectSettings.asset'
    data = settings.read_text('utf8')
    key = '    Android: com.LoongVsWarrior.projecteternal.mobile\n'
    if data.count(key) != 1:
        raise ValueError('Cannot isolate mobile identifier')
    settings.write_text(data.replace(key, '    Android: ' + PKG + '\n'), 'utf8', newline='\n')
    # Keep the pre-build isolation check strict, with the fixture ID as its only allowed ID.
    guard = stage / 'Assets/Editor/PhoneBuildGuard.cs'
    source = (prepare_player.ROOT / 'Assets/Editor/PhoneBuildGuard.cs').read_text('utf8')
    original = '"com.LoongVsWarrior.projecteternal.mobile"'
    if source.count(original) != 1:
        raise ValueError('Unexpected Android package guard')
    guard.write_text(source.replace(original, f'"{PKG}"'), 'utf8', newline='\n')
    shutil.copyfile(ROOT / 'PhoneFixture.cs.txt', stage / 'Assets/PhoneFixture.cs')
    out = ROOT / 'runs/phone-stage'
    build_player.build_prepared('Android', stage, out)
    apk = out / 'Android/Mobile/ProjectEternal.apk'
    with apk.open('rb') as stream:
        print(apk, hashlib.file_digest(stream, 'sha256').hexdigest())


if __name__ == '__main__':
    build()
