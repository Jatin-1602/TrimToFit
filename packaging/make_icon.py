"""Draw trimtofit.ico: a waveform with a cut, in the app's colours. Run: python packaging/make_icon.py"""
from pathlib import Path
import sys

from PIL import Image, ImageDraw

SIZE = 512
BG = (30, 32, 36, 255)
WAVE = (90, 169, 230, 255)
CUT = (224, 100, 92, 255)
HEIGHTS = [.18, .34, .52, .30, .70, .46, .86, .58, .38, .66, .44, .24, .14]


def draw():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([16, 16, SIZE - 16, SIZE - 16], radius=110, fill=BG)
    n = len(HEIGHTS)
    left, right = 78, SIZE - 78
    step = (right - left) / n
    bar = step * .58
    mid = SIZE / 2
    for i, h in enumerate(HEIGHTS):
        x = left + i * step + (step - bar) / 2
        half = h * (SIZE * .34)
        colour = CUT if 5 <= i <= 7 else WAVE
        d.rounded_rectangle([x, mid - half, x + bar, mid + half], radius=bar / 2, fill=colour)
    # Cut markers either side of the selected part
    for x in (left + 5 * step - 6, left + 8 * step + 2):
        d.rounded_rectangle([x, 92, x + 9, SIZE - 92], radius=4, fill=(235, 235, 235, 255))
    return img


def main(out=None):
    out = Path(out or Path(__file__).with_name("trimtofit.ico"))
    draw().save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128),
                            (256, 256)])
    return out


if __name__ == "__main__":
    print(main(sys.argv[1] if len(sys.argv) > 1 else None))
