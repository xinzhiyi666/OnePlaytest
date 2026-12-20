# PICO emulator preflight (2026-12-20)

Run `python pico_probe.py` with Python 3 from OnePlaytest for offline inventory.
Use `--online` for a metadata-only GET of the [PICO CLI global catalog](https://setting-global-api.picovr.com/service/settings/v3/?app=1&aid=13&caller_name=spatial_plugin),
field `sdk_config_global`, not beta or CN. Override `--emulator` with the directory
containing source.properties and `--pe` with the project root. Missing local
files yield null/false. This does not discover running devices or managed AVDs.

## Producer upgrade decision

- Standalone oversea installation: 0.12.0, build 2605130143. PE's
  `.pico-cli/pico-cli.cmd` invokes a private @picoxr/pico-cli 0.6.1.
  Updating a global npm package alone will not change that wrapper.
- Highest global Windows x64 bundle revision: [6.3.1, Dec 15 ZIP](https://lf-developer.picovr.com/obj/spatial-toolbox-mycis/oversea/emulator/pico_oversea_emulator_20261215_v6.3.1_win.zip).
  HEAD returned 200 and matched the catalog length (2,977,761,288 bytes).
  Catalog SHA-1: `974f6de4ca08c213b289d5c99052448d860ce3b7`.
  The recovered ZIP matched both values. Verified temporary files were removed.

## Isolated installation (2026-12-20)

- Root: `C:/zzh/0Interest/4Game/PicoTools/EmulatorLab`. Its `pico-cli.cmd`
  uses [CLI 1.0.0](https://registry.npmjs.org/@picoxr%2fpico-cli/1.0.0)
  (local package metadata), private `profile` and `sdk` directories.
  The old standalone installation and PE wrapper were left unchanged.
- Extracted side by side under `sdk/emulator/6.3.1/`. For the offline probe,
  pass the following directory relative to the installation root as `--emulator`:
  `sdk/emulator/6.3.1/swan_rls_spaceos_oversea_K_pico_emulator_win64_20261215`.
- All 298 files (7,831,363,063 bytes) matched ZIP sizes and CRC-32 values.
  The executable header is Windows x64. Package metadata reports release
  6.3.1, build 2612151450, with an x86_64 Android API 36 system image.
- Offline verification only. No AVD was created or started. CLI discovery,
  APK startup and input compatibility with PE's PICO Unity SDK 6.0.0 remain
  untested. For a separately approved runtime trial, follow the
  [emulator guide](https://developer.picoxr.com/document/pico-cli/emulator-guide/).
  Confirm the selected AVD and APK startup before promoting the bundle.
  Local 0.6.1 help describes list as AVD inventory, not remote releases;
  status queries ADB and can start its server. Neither was needed here.

## Input boundary

Local 0.6.1 emulator help has no input command. The
[1.0.0 release notes](https://developer.picoxr.com/zh/document/pico-cli/release-notes/)
and [command reference](https://developer.picoxr.com/zh/document/pico-cli/command-reference/)
document controller and eye-hand input. Check `pico-cli emulator input --help`
and the mode, tap and drag subcommand help for the installed syntax.
On a running test AVD check `pico-cli emulator input status` first.
Verify eye-hand mode and test tap/drag on a known target, then restore
the previous mode. An unsupported response is not a passing test.

No documented standalone XYZ gaze ray or gaze-only dwell command found.
[Camera hand tracking](https://developer.picoxr.com/document/spatial-toolkit/emulator-handtracking/)
can steer a simulated gaze point manually. Neither that nor a scripted tap
proves PE received the intended eye pose. Keep plan v1 gaze synthetic and
xr-sim only; validate direction without activation separately from a click.
