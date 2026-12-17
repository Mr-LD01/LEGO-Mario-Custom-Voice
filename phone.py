"""Optional USB helper. Only the official LEGO app communicates with the figure."""
import argparse
import secrets
import shutil
import subprocess
import tempfile
import zipfile
import zlib
from pathlib import Path

from voice import CUSTOM, NAME, STOCK, STOCK_SHA, check_stock, verify_pair

PACKAGE = "com.lego.supermario"
DIRECTORY = "/sdcard/Android/obb/" + PACKAGE
REMOTE = DIRECTORY + "/" + NAME


def adb(*args):
    result = subprocess.run(["adb", "-d", *args], capture_output=True, text=True,
                            errors="replace", timeout=600)
    if result.returncode:
        raise ValueError(result.stderr.strip() or result.stdout.strip() or "ADB failed.")
    return result.stdout.strip()


def remote_hash(path):
    fields = adb("shell", "sha256sum", path).split()
    if len(fields) != 2 or fields[1] != path or len(fields[0]) != 64:
        raise ValueError("Could not verify the phone file.")
    return fields[0]


def inspect_phone():
    details = adb("shell", "dumpsys", "package", PACKAGE)
    if not any(line.split()[:1] == ["versionCode=33261"] for line in details.splitlines()):
        raise ValueError("Expected the official app build 33261.")
    files = adb("shell", "ls", "-1", DIRECTORY).splitlines()
    if [f for f in files if f.endswith(".obb")] != [NAME]:
        raise ValueError("Unexpected expansion files. Leave the phone unchanged.")
    return remote_hash(REMOTE)


def backup(current):
    if current != STOCK_SHA:
        raise ValueError("This is not the supported original. Keep any existing backup.")
    STOCK.parent.mkdir(parents=True, exist_ok=True)
    if not STOCK.exists():
        with tempfile.TemporaryDirectory(dir=STOCK.parent) as tmp:
            local = Path(tmp) / NAME
            adb("pull", REMOTE, str(local))
            check_stock(local)
            with local.open("rb") as src, STOCK.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    check_stock(STOCK)
    print("Verified original backup:", STOCK)


def replace(current, custom_hash, restore, apply):
    if current not in (STOCK_SHA, custom_hash):
        raise ValueError("Unknown phone file. Refusing to replace it.")
    source, target = (STOCK, STOCK_SHA) if restore else (CUSTOM, custom_hash)
    if current == target:
        print("Already present on the phone.")
        return
    print("Source:", source)
    if not apply:
        print("Dry run passed. Save your game first. Add --apply to close LEGO and replace its OBB.")
        return
    temporary = DIRECTORY + "/.voice-" + secrets.token_hex(12) + ".tmp"
    moved = False
    try:
        print("Transferring a temporary copy. Keep USB connected.")
        adb("push", str(source), temporary)
        if remote_hash(temporary) != target:
            raise ValueError("Temporary copy failed verification.")
        adb("shell", "am", "force-stop", PACKAGE)
        if inspect_phone() != current:
            raise ValueError("App or OBB changed during transfer.")
        adb("shell", "mv", "-f", temporary, REMOTE)
        moved = True
        if remote_hash(REMOTE) != target:
            raise ValueError("Final check failed. Do not start a figure restore.")
    finally:
        if not moved:
            try:
                adb("shell", "rm", "-f", temporary)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                print("Could not clean up the temporary file:", temporary)
    print("Phone OBB verified. The figure has not been changed.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("backup", "status", "install", "restore"))
    p.add_argument("--apply", action="store_true", help="allow replacement on the phone")
    args = p.parse_args()
    if args.apply and args.action not in ("install", "restore"):
        p.error("--apply only works with install or restore.")
    try:
        current = inspect_phone()
        if args.action == "backup":
            backup(current)
        elif args.action == "status":
            if current == STOCK_SHA:
                print("Original OBB.")
            elif CUSTOM.exists() and current == verify_pair(STOCK, CUSTOM):
                print("Verified custom OBB on phone.")
            else:
                raise ValueError("Unknown phone file. Do not start a figure restore.")
        else:
            digest = verify_pair(STOCK, CUSTOM)
            replace(current, digest, args.action == "restore", args.apply)
    except (OSError, ValueError, subprocess.TimeoutExpired, zipfile.BadZipFile, zlib.error) as exc:
        p.exit(1, f"Stopped. {exc}\n")


if __name__ == "__main__":
    main()
