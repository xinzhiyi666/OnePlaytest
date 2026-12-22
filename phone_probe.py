"""LDPlayer instance 0 only. Use --launch for a visible window, --install for a fresh APK."""
import argparse
from contextlib import contextmanager, nullcontext
import datetime
import hashlib
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parent
LD = Path("C:/leidian/LDPlayer9/ldconsole.exe")
ADB = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Android/Sdk/platform-tools/adb.exe"
PKG = "com.LoongVsWarrior.projecteternal.mobile"
# Replay from the named screen, not from an arbitrary save or a loading screen.
ROUTES = {
    "opening": ["swipe 82 280 82 326 260", "tap 596 316", "tap 608 29",
                "swipe 82 283 82 236 270", "tap 596 316"],
    "difficulty": ["tap 595 317", "wait 8", "tap 596 316", "tap 596 316", "tap 596 316"],
    "hangar": ["swipe 82 281 82 180 1800", "swipe 410 164 488 154 370",
               "tap 608 30", "tap 608 30", "swipe 320 110 563 112 450"],
    "opening-resume": ["swipe 82 280 82 326 260", "swipe 82 280 82 326 260", "tap 596 316",
                       "tap 608 29", "swipe 82 283 82 236 270", "tap 596 316"],
    "touch": ["dual", "capture", "swipe 320 110 563 112 450", "tap 608 30", "tap 608 30"],
    # Start on foot with the Zephyr USE prompt visible and Echo following.
    "ride": ["capture", "tap 539 306", "wait 3", "capture", "tap 539 306",
             "wait 2", "capture", "tap 539 306", "wait 3", "capture"],
    "approach": ["swipe 563 112 320 110 450", "swipe 82 281 82 100 7000",
                 "swipe 82 281 218 280 1450", "swipe 82 281 82 100 4550",
                 "swipe 82 281 2 197 2100", "swipe 82 281 82 120 1100"],
    "console": ["swipe 563 137 180 137 620", "swipe 82 281 82 100 1820",
                "swipe 82 282 204 281 700", "swipe 315 120 542 120 420",
                "swipe 533 136 215 136 500", "swipe 82 281 82 160 660",
                "swipe 82 281 3 281 560", "swipe 82 281 82 140 790",
                "swipe 330 120 585 172 480", "swipe 276 113 614 113 500",
                "swipe 82 282 1 184 850", "swipe 320 117 490 117 300"],
}


def run(*cmd, timeout=30):
    return subprocess.check_output(cmd, timeout=timeout).decode("utf8", "replace").strip()


def instance():
    return next(line.split(",") for line in run(LD, "list2").splitlines() if line.startswith("0,"))


def connect(launch):
    row = instance()
    if launch and row[5] == "-1":
        run(LD, "launch", "--index", "0")
    for attempt in range(45 if launch else 1):
        row = instance()
        if row[4] == "1" and int(row[6]) > 0:
            ports = run("netstat", "-ano", "-p", "TCP")
            if re.search(rf"(?m)^\s*TCP\s+\S+:5555\s+\S+\s+LISTENING\s+{int(row[6])}\s*$", ports):
                serial = "127.0.0.1:5555"
                run(ADB, "connect", serial)
                if serial + "\tdevice" in run(ADB, "devices").splitlines():
                    return serial
        if not launch or (attempt > 10 and row[5] == "-1"):
            break
        time.sleep(2)
    raise SystemExit("No verified instance 0 ADB endpoint; LD state: " + ",".join(row[2:]))


@contextmanager
def dual_touch(shell):
    """Hold the left stick and USE together on the LDPlayer 9 portrait-native touchscreen."""
    device = "/dev/input/event2"
    info = shell("getevent", "-lp", device)
    display = shell("dumpsys", "input").split("Device 3: input", 1)[-1].split("Device 4:", 1)[0]
    if not (re.search(r"ABS_MT_POSITION_X.*max 639,", info)
            and re.search(r"ABS_MT_POSITION_Y.*max 359,", info)
            and "ABS_MT_SLOT" in info and "SurfaceOrientation: 1" in display
            and "SurfaceWidth: 360px" in display and "SurfaceHeight: 640px" in display):
        raise SystemExit("Unsupported touch geometry")

    def send(*events):
        shell("; ".join(f"sendevent {device} {kind} {code} {value}"
                        for kind, code, value in (*events, (0, 0, 0))))

    def point(x, y):
        return (3, 53, round((359 - y) * 639 / 359)), (3, 54, round(x * 359 / 639))

    try:
        send((3, 47, 0), (3, 57, 91), *point(82, 282), (3, 58, 1), (1, 330, 1))
        send((3, 47, 1), (3, 57, 92), *point(539, 306), (3, 58, 1))
        send((3, 47, 0), *point(82, 224))
        time.sleep(0.7)
        yield
    finally:
        send((3, 47, 1), (3, 57, -1), (3, 47, 0), (3, 57, -1), (1, 330, 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launch", action="store_true")
    parser.add_argument("--install", type=Path)
    parser.add_argument("--replace-sha256", help="Allow in-place upgrade only from this known test APK")
    parser.add_argument("--sha256")
    parser.add_argument("--route", choices=ROUTES, help="Replay from this screen on 640x360 LDPlayer")
    parser.add_argument("--step", action="append", default=[], help="tap X Y | swipe X Y X Y MS | capture")
    args = parser.parse_args()
    if args.route and (args.install or args.step):
        parser.error("Start a route separately after checking the current screen")
    if args.install and hashlib.sha256(args.install.read_bytes()).hexdigest() != (args.sha256 or "").lower():
        parser.error("Provide the expected APK --sha256")
    serial = connect(args.launch)
    target = (ADB, "-s", serial)

    def shell(*cmd):
        return run(*target, "shell", *cmd)

    out = ROOT / "runs" / datetime.datetime.now().strftime("phone-%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    print(out)
    print(shell("getprop", "ro.build.version.sdk"), shell("getprop", "ro.product.cpu.abilist"), shell("wm", "size"))
    if args.install:
        flags = []
        if shell("pm", "list", "packages", "-u", PKG):
            path = shell("pm", "path", PKG).removeprefix("package:")
            if not re.fullmatch(r"/data/app/[\w.=-]+/base.apk", path) or not args.replace_sha256:
                raise SystemExit("Existing package; refusing to replace it")
            if shell("sha256sum", path).split()[0] != args.replace_sha256.lower():
                raise SystemExit("Unexpected installed APK")
            flags.append("-r")
        print(run(*target, "install", *flags, args.install, timeout=150))
        print(shell("am", "start", "-W", "-n", PKG + "/com.unity3d.player.UnityPlayerActivity"))
        time.sleep(12)
    try:
        for i, step in enumerate(ROUTES.get(args.route) or args.step or ["capture"]):
            if args.route and not re.search(r"\b(?:cur=640x360|640 x 360)\b", shell("dumpsys", "window", "displays")):
                raise SystemExit("Route requires a 640x360 display")
            if step.startswith("wait "):
                time.sleep(int(step.split()[1]))
                continue
            if not re.search(r"mCurrentFocus=.*" + re.escape(PKG) + "/", shell("dumpsys", "window", "windows")):
                raise SystemExit("Game not focused; stopping")
            if step not in ("capture", "dual"):
                if not re.fullmatch(r"tap \d+ \d+|swipe \d+ \d+ \d+ \d+ \d+", step):
                    parser.error("Invalid gesture")
                shell("input", "touchscreen", *step.split())
                time.sleep(1)
            with dual_touch(shell) if step == "dual" else nullcontext():
                image = subprocess.check_output([*target, "exec-out", "screencap", "-p"], timeout=12)
            if not image.startswith(b"\x89PNG"):
                raise SystemExit("Invalid screenshot")
            (out / f"{i:02}.png").write_bytes(image)
            print(i, step, hashlib.sha256(image).hexdigest()[:12])
    finally:
        pid = shell("pidof", PKG)
        if pid.isdigit():
            log = run(*target, "logcat", "-d", "--pid=" + pid, "-t", "200", "Unity:I", "AndroidRuntime:E", "*:S")
            (out / "player.log").write_text(log, encoding="utf8")


if __name__ == "__main__":
    main()
