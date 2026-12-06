#!/usr/bin/env python3
"""Generate optimized /system/build.prop cleanly from backups/original/system_build.prop."""

from pathlib import Path

SRC = Path("backups/original/system_build.prop")
DST = Path("scripts/system_build.prop.optimized")

REPLACEMENTS = {
    "dalvik.vm.dex2oat-threads": "2",
    "dalvik.vm.heapgrowthlimit": "128m",
    "pm.dexopt.shared": "speed",
    "persist.traced.enable": "0",
    "ro.statsd.enable": "false",
    "persist.sys.qc.sub.rdump.on": "0",
    "vidc.debug.level": "0",
    "ro.lmk.kill_heaviest_task": "true",
    "ro.use_data_netmgrd": "false",
}

ADDITIONS = [
    "",
    "# === TITAN-OPT BEGIN (Moto G 2014 LineageOS 17.1 Performance & RAM Tuning) ===",
    "ro.hwui.render_ahead=1",
    "ro.radio.noril=1",
    "persist.radio.noril=1",
    "dalvik.vm.dex2oat-Xmx=256m",
    "dalvik.vm.minidebuginfo=false",
    "dalvik.vm.dex2oat-minidebuginfo=false",
    "logd.logpersistd.enable=false",
    "ro.config.max_starting_bg=3",
    "ro.vendor.qti.sys.fw.bservice_limit=5",
    "ro.vendor.qti.sys.fw.bservice_age=5000",
    "persist.sys.io.scheduler=noop",
    "# === TITAN-OPT END ===",
]


def main() -> None:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    out = []
    seen = set()
    for line in lines:
        if "=" in line and not line.lstrip().startswith("#"):
            key = line.split("=", 1)[0].strip()
            if key in REPLACEMENTS:
                out.append(f"{key}={REPLACEMENTS[key]}")
                seen.add(key)
                continue
        out.append(line)

    missing = set(REPLACEMENTS) - seen
    if missing:
        raise RuntimeError(f"Expected keys missing in original build.prop: {sorted(missing)}")

    out.extend(ADDITIONS)
    DST.parent.mkdir(parents=True, exist_ok=True)
    DST.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Wrote {DST} ({len(out)} lines, replaced {len(seen)} keys, added {len(ADDITIONS)-3} keys)")


if __name__ == "__main__":
    main()
