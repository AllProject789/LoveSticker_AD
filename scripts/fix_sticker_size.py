#!/usr/bin/env python3
import argparse
import io
import sys
from pathlib import Path

from PIL import Image

SIZE = 512
MAX_STATIC_BYTES = 100 * 1024
MAX_ANIMATED_BYTES = 500 * 1024
ROOT = Path(__file__).resolve().parent.parent / "images" / "packs"


def encode(img: Image.Image) -> bytes:
    for quality in (90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 40):
        buf = io.BytesIO()
        img.save(buf, "WEBP", quality=quality, method=6)
        if buf.tell() <= MAX_STATIC_BYTES:
            return buf.getvalue()
    raise ValueError("cannot fit under 100 KB")


def pad(path: Path) -> bytes:
    with Image.open(path) as src:
        if getattr(src, "is_animated", False):
            raise ValueError("animated, skipped")
        img = src.convert("RGBA")
    # Padding, not stretching: WhatsApp shows the sticker as-is, so a distorted face is worse than a margin.
    img.thumbnail((SIZE, SIZE), Image.LANCZOS)
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(img, ((SIZE - img.width) // 2, (SIZE - img.height) // 2), img)
    return encode(canvas)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("packs", nargs="*", help="pack ids; default every pack")
    ap.add_argument("--write", action="store_true", help="rewrite files (default: report only)")
    args = ap.parse_args()

    dirs = [ROOT / p for p in args.packs] if args.packs else sorted(ROOT.iterdir(), key=lambda d: d.name)
    bad_packs, fixed, failed = set(), 0, []
    for pack in dirs:
        for f in sorted((pack / "stickers").glob("*.webp")):
            with Image.open(f) as im:
                animated = getattr(im, "is_animated", False)
                limit = MAX_ANIMATED_BYTES if animated else MAX_STATIC_BYTES
                ok = im.size == (SIZE, SIZE) and f.stat().st_size <= limit
            if ok:
                continue
            bad_packs.add(pack.name)
            try:
                data = pad(f)
            except ValueError as e:
                failed.append(f"{f.relative_to(ROOT)}: {e}")
                continue
            if args.write:
                f.write_bytes(data)
            fixed += 1
    print(f"packs with bad stickers: {len(bad_packs)} -> {' '.join(sorted(bad_packs, key=int))}")
    print(f"stickers {'fixed' if args.write else 'fixable'}: {fixed}")
    for line in failed:
        print("FAILED", line)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
