"""Prepare a standalone, disposable Unity import. No user saves, git history or signing keys."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
PE = ROOT.parent.parent / 'ProjectEternal'
CACHE = Path('C:/zzh/0Downloads/tmp') if Path('C:/zzh').exists() else Path(tempfile.gettempdir())
SANDBOX = CACHE / 'OnePlaytest-PE'
MARKER = '.oneplaytest.json'
SETTINGS = 'ProjectSettings/ProjectSettings.asset'


def git(*args):
    return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=PE).decode('utf-8')


def inputs():
    names = git('ls-files', '-z', '--cached', '--others', '--exclude-standard',
                '--', 'Assets', 'Packages', 'ProjectSettings').split('\0')
    return sorted(n for n in names if n and (PE / n).is_file())


def prepare(platform='pc'):
    if platform not in ('pc', 'xr-sim'):
        raise ValueError(platform)
    work = SANDBOX
    marker = work / MARKER
    if work.resolve() != work or (work / 'Temp/UnityLockfile').exists():
        raise RuntimeError('Close the isolated editor before preparing a new run')
    if not work.exists():
        work.mkdir(parents=True)
        marker.write_text(json.dumps({'source': str(PE), 'files': {}}), 'utf8')
    old = json.loads(marker.read_text('utf8'))
    if old['source'] != str(PE):
        raise RuntimeError('Wrong sandbox')
    names = inputs()
    digest = hashlib.sha256()
    files = {}
    for name in names:
        src, dst = PE / name, work / name
        if not dst.resolve().is_relative_to(work) or not src.resolve().is_relative_to(PE):
            raise ValueError(name)
        with src.open('rb') as source:
            sha = hashlib.file_digest(source, 'sha256').hexdigest()
        digest.update(f'{name}\0{sha}\n'.encode())
        dst.parent.mkdir(parents=True, exist_ok=True)
        if name == 'Packages/manifest.json':
            # The editor-only assistant auto-starts a network relay even in batch mode.
            manifest = json.loads(src.read_text('utf8'))
            manifest['dependencies'].pop('com.unity.ai.assistant', None)
            dst.write_text(json.dumps(manifest, indent=2, ensure_ascii=False)+'\n', 'utf8', newline='\n')
        elif name == SETTINGS:
            data = src.read_text('utf8')
            for field, value in [('companyName', 'OnePlaytest'), ('productName', 'PE-Isolated'),
                                 ('productGUID', '79e559acb1264834acc2c19671c657dc')]:
                data, count = re.subn(r'(?m)^  '+field+r': .*$', f'  {field}: {value}', data)
                if count != 1:
                    raise ValueError(field)
            if platform == 'xr-sim':
                data, count = re.subn(r'(?m)(^  scriptingDefineSymbols:\n(?:    [^\n]*\n)*?    Standalone: [^\n]*)$',
                                      r'\1;PROJECT_ETERNAL_XR', data)
                if count != 1:
                    raise ValueError('Standalone XR simulation define missing')
            dst.write_text(data, 'utf8', newline='\n')
        elif not dst.exists() or old['files'].get(name) != sha or dst.stat().st_mtime_ns != src.stat().st_mtime_ns:
            shutil.copy2(src, dst)
        files[name] = sha
    for name in set(old['files']) - set(names):
        path = work / name
        if not path.resolve().is_relative_to(work) or Path(name).parts[0] not in ('Assets','Packages','ProjectSettings'):
            raise ValueError(name)
        path.unlink(missing_ok=True)
    record = dict(source=str(PE), platform=platform, excluded=['com.unity.ai.assistant'],
                  head=git('rev-parse','HEAD').strip(), files=files,
                  snapshot=digest.hexdigest(), dirty=bool(git('status','--porcelain')))
    marker.write_text(json.dumps(record, ensure_ascii=False), 'utf8')
    print(work, record['head'], record['snapshot'], len(files), flush=True)
    return record


if __name__ == '__main__':
    prepare()
