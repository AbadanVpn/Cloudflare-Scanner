"""Generate assets/icon.png and assets/icon.ico (run: python tools/make_icon.py)."""
import os

from PIL import Image, ImageDraw

SIZE = 512
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def draw_icon(size=SIZE):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 512.0

    def box(x0, y0, x1, y1):
        return [x0 * s, y0 * s, x1 * s, y1 * s]

    # Dark rounded-square tile with a subtle orange rim.
    d.rounded_rectangle(box(16, 16, 496, 496), radius=112 * s,
                        fill=(20, 24, 33, 255), outline=(246, 130, 31, 255),
                        width=max(2, int(10 * s)))
    # Radar rings behind the cloud.
    for r, alpha in ((190, 45), (148, 75)):
        d.ellipse(box(256 - r, 246 - r, 256 + r, 246 + r),
                  outline=(246, 130, 31, alpha), width=max(2, int(5 * s)))
    # Cloud (overlapping circles + base), Cloudflare orange.
    cloud = (246, 130, 31, 255)
    d.ellipse(box(118, 218, 286, 386), fill=cloud)          # left puff
    d.ellipse(box(196, 148, 392, 344), fill=cloud)          # main puff
    d.ellipse(box(300, 226, 430, 356), fill=cloud)          # right puff
    d.rounded_rectangle(box(118, 292, 430, 386), radius=47 * s, fill=cloud)
    # Scan beam: white bolt through the cloud.
    bolt = [(282, 238), (216, 348), (262, 348), (238, 430),
            (330, 306), (280, 306), (316, 238)]
    d.polygon([(x * s, y * s) for x, y in bolt], fill=(255, 255, 255, 255))
    return img


def main():
    assets = os.path.join(ROOT, "assets")
    os.makedirs(assets, exist_ok=True)
    icon = draw_icon()
    icon.save(os.path.join(assets, "icon.png"))
    icon.save(os.path.join(assets, "icon.ico"),
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                     (64, 64), (128, 128), (256, 256)])
    print("wrote assets/icon.png and assets/icon.ico")


if __name__ == "__main__":
    main()
