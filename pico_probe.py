"""Offline inventory by default. Never execute the CLI, ADB or emulator."""

import argparse
import json
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree

UNITY = Path(__file__).resolve().parents[2]
BUNDLE = UNITY.parent / "swan_rls_spaceos_oversea_K_pico_emulator_win64_20260513"
FEED = "https://setting-global-api.picovr.com/service/settings/v3/?app=1&aid=13&caller_name=spatial_plugin"


def latest_windows():
    with urlopen(FEED, timeout=12) as response:
        settings = json.load(response)["data"]["settings"]
    root = ElementTree.fromstring(settings["sdk_config_global"])
    releases = {}
    for package in root.iter("remotePackage"):
        if not package.get("path", "").endswith(";emulator"):
            continue
        for archive in package.findall("archives/archive"):
            if (archive.findtext("host-os"), archive.findtext("host-arch")) != ("windows", "x64"):
                continue
            version = tuple(int(package.findtext("revision/" + k)) for k in ("major", "minor", "micro"))
            checksum = archive.find("complete/checksum")
            releases[version] = {
                "version": ".".join(map(str, version)),
                "bytes": int(archive.findtext("complete/size")),
                "checksum": {checksum.get("type"): checksum.text},
                "url": archive.findtext("complete/url"),
            }
    if not releases:
        raise ValueError("No Windows x64 emulator in global stable feed")
    return releases[max(releases)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="GET global release metadata only")
    parser.add_argument("--emulator", type=Path, default=BUNDLE / "picoemulator")
    parser.add_argument("--pe", type=Path, default=UNITY / "ProjectEternal")
    args = parser.parse_args()
    props = args.emulator / "source.properties"
    cli = args.pe / ".codex_tmp/pico_cli_runtime/node_modules/@picoxr/pico-cli/package.json"
    info = {}
    if props.is_file():
        for line in props.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            info[key] = value
    result = {
        "local_revision": info.get("Pkg.Revision"),
        "local_build": info.get("Pkg.BuildId"),
        "executable_present": (args.emulator / "emulator.exe").is_file(),
        "wrapper_present": (args.pe / ".pico-cli/pico-cli.cmd").is_file(),
        "pe_cli_package": json.loads(cli.read_text(encoding="utf-8"))["version"] if cli.is_file() else None,
    }
    if args.online:
        result["global_stable_windows_x64"] = latest_windows()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
