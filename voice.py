"""Build a local copy of one supported Mario OBB with one or two custom clips."""
import argparse
import hashlib
import shutil
import struct
import wave
import zipfile
import zlib
from pathlib import Path

NAME = "main.33261.com.lego.supermario.obb"
STOCK = Path("private/original") / NAME
CUSTOM = Path("private/custom") / NAME
STOCK_SHA = "717a5c732de123c966edf6e46d840eaf4c66c75779ea1e08a5bc1dbb23980156"
ENTRY = "assets/AssetPack/Mario/Mario_AssetPack-11-5-1-226.bin"
# Offsets are valid ONLY for the exact stock file identified above.
PACK_START = 324066653
PACK_SIZE = 6890913
CRC_FIELDS = (324066584, 1006417207)  # local header and central directory
SLOTS = {"006": (6867745, 23168), "007": (6843681, 13696)}
RATE = 16000
CHUNK = 1024 * 1024


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(CHUNK), b""):
            h.update(part)
    return h.hexdigest()


def check_stock(path):
    if sha256(path) != STOCK_SHA:
        raise ValueError("Unsupported OBB. Only the exact original build 33261 is supported.")


def read_clip(path, limit):
    with wave.open(str(path), "rb") as src:
        width = src.getsampwidth()
        frames = src.getnframes()
        if (src.getframerate() != RATE or src.getnchannels() != 1
                or src.getcomptype() != "NONE" or width not in (1, 2)):
            raise ValueError(f"{path} must be mono 16000 Hz PCM WAV, 8 or 16 bit.")
        if not 0 < frames <= limit:
            raise ValueError(f"{path} must contain 1 to {limit} samples ({limit/RATE:.3f} s max).")
        raw = src.readframes(frames)
        if len(raw) != frames * width:
            raise ValueError(f"Incomplete WAV file: {path}")
    if width == 2:
        # Signed, little-endian PCM16 to unsigned PCM8.
        raw = bytes(high ^ 128 for high in raw[1::2])
    return raw.ljust(limit, b"\x80")


def verify_pair(stock, custom):
    """Validate the complete archive and compare every byte outside the allowlist."""
    check_stock(stock)
    if stock.stat().st_size != custom.stat().st_size:
        raise ValueError("The OBB length changed.")
    allowed = [(pos, 4) for pos in CRC_FIELDS]
    allowed.extend((PACK_START + pos, n) for pos, n in SLOTS.values())
    allowed.append((stock.stat().st_size, 0))
    with stock.open("rb") as a, custom.open("rb") as b:
        for pos, size in sorted(allowed):
            while a.tell() < pos:
                count = min(CHUNK, pos - a.tell())
                data = a.read(count)
                if len(data) != count or data != b.read(count):
                    raise ValueError("Unexpected change outside the audio and ZIP CRC fields.")
            a.seek(size, 1)
            b.seek(size, 1)
        b.seek(PACK_START)
        pack = b.read(PACK_SIZE)
        crc = struct.pack("<I", zlib.crc32(pack))
        for pos in CRC_FIELDS:
            b.seek(pos)
            if b.read(4) != crc:
                raise ValueError("Invalid ZIP CRC field.")
    with zipfile.ZipFile(custom) as z:
        if z.read(ENTRY) != pack or z.testzip() is not None:
            raise ValueError("Archive verification failed.")
    digest = sha256(custom)
    if digest == STOCK_SHA:
        raise ValueError("Neither clip changed.")
    return digest


def build(stock, custom, inputs):
    if not inputs:
        raise ValueError("Supply --greeting, --goodnight or both.")
    clips = {key: read_clip(path, SLOTS[key][1]) for key, path in inputs.items()}
    check_stock(stock)
    with zipfile.ZipFile(stock) as z:
        pack = bytearray(z.read(ENTRY))
    for key, data in clips.items():
        pos, length = SLOTS[key]
        pack[pos:pos + length] = data
    custom.parent.mkdir(parents=True, exist_ok=True)
    with stock.open("rb") as src, custom.open("xb") as dst:
        shutil.copyfileobj(src, dst, CHUNK)
        dst.seek(PACK_START)
        dst.write(pack)
        for pos in CRC_FIELDS:
            dst.seek(pos)
            dst.write(struct.pack("<I", zlib.crc32(pack)))
    return verify_pair(stock, custom)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--greeting", type=Path, help="006 WAV, up to 1.448 seconds")
    p.add_argument("--goodnight", type=Path, help="007 WAV, up to 0.856 seconds")
    p.add_argument("--verify", action="store_true", help="check an existing output")
    args = p.parse_args()
    inputs = {k: v for k, v in [("006", args.greeting), ("007", args.goodnight)] if v}
    if args.verify and inputs:
        p.error("Use --verify separately.")
    try:
        result = verify_pair(STOCK, CUSTOM) if args.verify else build(STOCK, CUSTOM, inputs)
    except (OSError, ValueError, wave.Error, EOFError, zipfile.BadZipFile, zlib.error) as exc:
        p.exit(1, f"Stopped. {exc}\n")
    print(f"Verified {CUSTOM}\nSHA-256 {result}")


if __name__ == "__main__":
    main()
