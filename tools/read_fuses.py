#!/usr/bin/env python3
"""
Read the Electron fuse wire burned into an Electron executable.

Electron embeds a sentinel string followed by one version byte, one
fuse-count byte, and then one byte per fuse: 0x30 ('0') = disabled,
0x31 ('1') = enabled, 0x72 ('r') = removed/inert.

Knowing which fuses are burned tells us whether the app can be loaded from an
unpacked directory, whether ASAR integrity is enforced, and whether Node CLI
options / inspect arguments are usable - all of which decide which MOD
injection strategies are even possible.

READ-ONLY. Usage:
    py tools/read_fuses.py <electron.exe>
"""
import sys
from pathlib import Path

SENTINEL = b"dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX"

# Fuse order for the v1 wire (electron/fuses). Index == position after the
# version and length bytes.
FUSE_NAMES = [
    "RunAsNode",
    "EnableCookieEncryption",
    "EnableNodeOptionsEnvironmentVariable",
    "EnableNodeCliInspectArguments",
    "EnableEmbeddedAsarIntegrityValidation",
    "OnlyLoadAppFromAsar",
    "LoadBrowserProcessSpecificV8Snapshot",
    "GrantFileProtocolExtraPrivileges",
]

STATE = {0x30: "DISABLED", 0x31: "ENABLED", 0x72: "REMOVED (inert)"}


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2

    data = Path(sys.argv[1]).read_bytes()
    idx = data.find(SENTINEL)
    if idx == -1:
        print("fuse sentinel NOT found - not an Electron binary, or fuses stripped")
        return 1

    pos = idx + len(SENTINEL)
    version = data[pos]
    count = data[pos + 1]
    wire = data[pos + 2 : pos + 2 + count]

    print(f"sentinel offset : 0x{idx:X}")
    print(f"wire version    : {version}")
    print(f"fuse count      : {count}")
    print()
    for i, byte in enumerate(wire):
        name = FUSE_NAMES[i] if i < len(FUSE_NAMES) else f"<unknown #{i}>"
        print(f"  {name:42s} {STATE.get(byte, f'?? 0x{byte:02X}')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
