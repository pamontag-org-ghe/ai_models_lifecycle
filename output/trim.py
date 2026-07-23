"""Trim uniform white borders from PNGs and re-add a small uniform margin.
Guarantees no stray page whitespace regardless of draw.io export behavior."""
import sys
from PIL import Image, ImageChops

PAD = 14

def trim(path):
    im = Image.open(path).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bbox = ImageChops.difference(im, bg).getbbox()
    if not bbox:
        print("no content", path)
        return
    c = im.crop(bbox)
    out = Image.new("RGB", (c.width + 2 * PAD, c.height + 2 * PAD), (255, 255, 255))
    out.paste(c, (PAD, PAD))
    out.save(path)
    print(f"trimmed {path} -> {out.width}x{out.height}")

if __name__ == "__main__":
    for p in sys.argv[1:]:
        trim(p)
