"""Read-only Unity Assets inventory and pre-refactor checks (no Library needed)."""

import os
from pathlib import Path
import re


_GUID = rb"([0-9a-fA-F]{32})\b"
_META = re.compile(rb"^guid:[ \t]*" + _GUID, re.M)
_REF = re.compile(rb"\bguid:[ \t]*" + _GUID)
_LITERAL = re.compile(r'//[^\n]*|/\*.*?\*/|(?<!\$)"(Assets[/\\][^"\r\n]*)"', re.S)
_LFS = b"version https://git-lfs.github.com/spec/v1"
_BUILTIN = {"0" * 32, "0" * 16 + "e" + "0" * 15, "0" * 16 + "f" + "0" * 15}


def _owned(path):
    return path.split("/")[1] not in {"ThirdParty", "Samples", "Plugins"}


def audit(pe: Path) -> dict:
    failures, warnings, assets = [], [], {}
    report = dict(failures=failures, warnings=warnings, assets=assets)
    if not (pe / "Assets").is_dir():
        failures.append("Missing Assets directory")
        return report

    files, folders = set(), set()

    def unreadable(error):
        failures.append(str(error))

    for root, dirs, names in os.walk(pe / "Assets", onerror=unreadable):
        prefix = Path(root).relative_to(pe).as_posix() + "/"
        dirs[:] = [d for d in dirs if not d.startswith(".") and not d.endswith("~")]
        folders.update(prefix + d for d in dirs)
        files.update(prefix + n for n in names if not n.startswith(".") and not n.endswith("~"))

    paths = files | folders
    if not files:
        failures.append("Empty Assets directory")

    def read(path, size=-1):
        try:
            with (pe / path).open("rb") as stream:
                return stream.read(size)
        except OSError as error:
            (failures if _owned(path) else warnings).append(f"{path}: {error}")
            return b""

    refs = {}
    required = set()
    for path in sorted(paths):
        owned = _owned(path)
        if path.endswith(".meta"):
            target = path[:-5]
            header = read(path, 1024)
            issues = failures if owned else warnings
            if target not in paths:
                # Git does not preserve empty Unity directories.
                (warnings if b"folderAsset: yes" in header else issues).append(
                    f"Missing asset: {target}")
            match = _META.search(header.removeprefix(b"\xef\xbb\xbf"))
            if not match or not int(match[1], 16):
                issues.append(f"Invalid GUID: {path}")
                continue
            guid = match[1].decode().lower()
            prior = assets.setdefault(guid, target)
            if prior != target:
                (failures if owned or _owned(prior) else warnings).append(
                    f"Duplicate GUID {guid}: {prior}, {target}")
            continue

        if not owned:
            continue
        if path + ".meta" not in files:
            (warnings if path in folders else failures).append(f"Missing .meta: {path}")
        if path in folders:
            continue
        required.add(path)
        if path.endswith((".unity", ".prefab", ".mat")):
            for raw in _REF.findall(read(path)):
                guid = raw.decode().lower()
                if guid not in _BUILTIN:
                    refs.setdefault(guid, path)
        elif path.endswith(".cs"):
            source = read(path).decode("utf-8-sig", errors="replace")
            if "/Editor/" not in path and "UnityEditor" not in source:
                continue
            for match in _LITERAL.finditer(source):
                literal = match[1]
                if not literal or any(c in literal for c in "{}*"):
                    continue
                target = literal.rstrip("/")
                if "\\" in literal:
                    failures.append(f"{path}: use forward slashes: {literal}")
                elif target in files:
                    required.add(target)
                elif target not in folders and target != "Assets":
                    suffix = source[match.end():].lstrip()
                    uncertain = suffix.startswith("+") or not Path(target).suffix
                    (warnings if uncertain else failures).append(
                        f"{path}: missing literal path: {literal}")

    for guid, source in refs.items():
        target = assets.get(guid)
        if target is None:
            warnings.append(f"{source}: unresolved GUID {guid} (possibly package)")
        elif target in files:
            required.add(target)
        elif not _owned(target) and target not in folders:
            failures.append(f"{source}: missing dependency: {target}")

    for path in sorted(required):
        # Git LFS pointer files are at most 1 KiB.
        try:
            if (pe / path).stat().st_size > 1024:
                continue
        except OSError as error:
            failures.append(f"{path}: {error}")
            continue
        if read(path, len(_LFS)) == _LFS:
            failures.append(f"Git LFS pointer: {path}")
    return report
