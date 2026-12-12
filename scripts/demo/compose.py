"""Builds the README demo GIF (and an MP4) from the storyboard that apps/web/scripts/record-demo.mjs writes.

Each click gets a Loom-style treatment: the view eases in toward the click point, a cursor glides
there, a ripple marks the click, the result appears, and the view eases back out. A caption names
what is happening. Pure Pillow plus ffmpeg; nothing is sent anywhere.

    python scripts/demo/compose.py FRAMES_DIR OUT_DIR [--width 960] [--fps 12]
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ZOOM = 1.75
FONT_CANDIDATES = (
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/SFNS.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t**3 if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


class Composer:
    def __init__(self, src: Path, out_w: int, fps: int, work: Path, hold_scale: float = 1.0):
        sb = json.loads((src / "storyboard.json").read_text())
        self.steps = sb["steps"]
        self.src = src
        self.W, self.H = sb["width"], sb["height"]
        self.ow = out_w
        self.oh = round(out_w * self.H / self.W)
        self.fps = fps
        self.hold_scale = hold_scale
        self.work = work
        self.n = 0
        self.cursor: tuple[float, float] | None = None
        self.cache: dict[str, Image.Image] = {}
        self.cap_font = font(max(15, out_w // 48))
        self.last: Image.Image | None = None

    def img(self, name: str) -> Image.Image:
        if name not in self.cache:
            self.cache[name] = Image.open(self.src / name).convert("RGB")
        return self.cache[name]

    # --- drawing -----------------------------------------------------------------------------
    def view(self, im: Image.Image, z: float, focus: tuple[float, float]) -> tuple[Image.Image, float, float, float]:
        """Crop `im` at zoom z around focus (clamped inside the image), scaled to the output size."""
        cw, ch = self.W / z, self.H / z
        x0 = min(max(focus[0] - cw / 2, 0), self.W - cw)
        y0 = min(max(focus[1] - ch / 2, 0), self.H - ch)
        out = im.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((self.ow, self.oh), Image.LANCZOS)
        return out, x0, y0, z

    def to_out(self, p: tuple[float, float], x0: float, y0: float, z: float) -> tuple[float, float]:
        s = self.ow / self.W
        return ((p[0] - x0) * z * s, (p[1] - y0) * z * s)

    def cursor_icon(self, d: ImageDraw.ImageDraw, p: tuple[float, float], press: float = 0.0) -> None:
        k = self.ow / 960 * (1.0 - 0.12 * press)
        pts = [(0, 0), (0, 17), (4.5, 13), (7.5, 20), (10, 19), (7, 12.5), (13, 12.5)]
        poly = [(p[0] + x * k * 1.15, p[1] + y * k * 1.15) for x, y in pts]
        d.polygon([(x + 1.2, y + 1.6) for x, y in poly], fill=(15, 23, 42, 70))
        d.polygon(poly, fill=(255, 255, 255, 255), outline=(15, 23, 42, 255))

    def ripple(self, d: ImageDraw.ImageDraw, p: tuple[float, float], t: float) -> None:
        r = (10 + 30 * ease(t)) * self.ow / 960
        a = int(200 * (1 - t))
        d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), outline=(37, 99, 235, a), width=max(2, round(3 * self.ow / 960)))
        r2 = r * 0.45
        d.ellipse((p[0] - r2, p[1] - r2, p[0] + r2, p[1] + r2), fill=(37, 99, 235, int(a * 0.35)))

    def caption(self, im: Image.Image, text: str, fade: float) -> Image.Image:
        if not text or fade <= 0:
            return im
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        bbox = d.textbbox((0, 0), text, font=self.cap_font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        padx, pady = round(self.ow * 0.016), round(self.ow * 0.011)
        w, h = tw + 2 * padx, th + 2 * pady
        x, y = (self.ow - w) // 2, self.oh - h - round(self.oh * 0.04)
        a = int(235 * min(1, fade))
        d.rounded_rectangle((x, y, x + w, y + h), radius=round(self.ow * 0.009), fill=(15, 23, 42, a))
        d.text((x + padx, y + pady - bbox[1]), text, font=self.cap_font, fill=(255, 255, 255, int(255 * min(1, fade))))
        return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")

    def emit(self, im: Image.Image, caption: str = "", fade: float = 1.0, cursor=None, press=0.0, ripple=None) -> None:
        if cursor is not None or ripple is not None:
            im = im.convert("RGBA")
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            if ripple is not None:
                self.ripple(d, ripple[0], ripple[1])
            if cursor is not None:
                self.cursor_icon(d, cursor, press)
            im = Image.alpha_composite(im, layer).convert("RGB")
        im = self.caption(im, caption, fade)
        im.save(self.work / f"f{self.n:05d}.png")
        self.n += 1
        self.last = im

    def frames(self, seconds: float) -> int:
        return max(1, round(seconds * self.fps))

    # --- steps -------------------------------------------------------------------------------
    def crossfade_in(self, im: Image.Image, caption: str) -> None:
        if self.last is None:
            return
        base = self.last
        for i in range(1, 5):
            self.emit(Image.blend(base, self.caption(im.resize((self.ow, self.oh), Image.LANCZOS), caption, 1), i / 5))

    def still(self, step: dict) -> None:
        im = self.img(step["before"])
        full = im.resize((self.ow, self.oh), Image.LANCZOS)
        self.crossfade_in(im, step["caption"])
        for i in range(self.frames(step["hold"] * self.hold_scale)):
            self.emit(full, step["caption"], fade=min(1, (i + 1) / 3))
        self.cursor = None

    def click(self, step: dict) -> None:
        before, after = self.img(step["before"]), self.img(step["after"])
        cx, cy = step["click"]["x"], step["click"]["y"]
        cap = step["caption"]
        start = self.cursor or (self.W * 0.78, self.H * 0.92)
        full_before = before.resize((self.ow, self.oh), Image.LANCZOS)
        self.crossfade_in(before, cap)
        for i in range(self.frames(0.4)):
            self.emit(full_before, cap, fade=min(1, (i + 1) / 3), cursor=self.to_out(start, 0, 0, 1))

        zin = self.frames(0.6)
        for i in range(1, zin + 1):
            t = ease(i / zin)
            z = 1 + (ZOOM - 1) * t
            focus = (self.W / 2 + (cx - self.W / 2) * t, self.H / 2 + (cy - self.H / 2) * t)
            v, x0, y0, zz = self.view(before, z, focus)
            cur = (start[0] + (cx - start[0]) * t, start[1] + (cy - start[1]) * t)
            self.emit(v, cap, cursor=self.to_out(cur, x0, y0, zz))

        focus = (self.W / 2 + (cx - self.W / 2), self.H / 2 + (cy - self.H / 2))
        v, x0, y0, zz = self.view(before, ZOOM, focus)
        p = self.to_out((cx, cy), x0, y0, zz)
        for i in range(self.frames(0.45)):
            t = (i + 1) / self.frames(0.45)
            self.emit(v, cap, cursor=p, press=1 - abs(2 * t - 1) if t < 0.5 else 0, ripple=(p, t))

        va, xa, ya, za = self.view(after, ZOOM, focus)
        for _ in range(self.frames(0.35)):
            self.emit(va, cap, cursor=self.to_out((cx, cy), xa, ya, za))
        zout = self.frames(0.55)
        for i in range(1, zout + 1):
            t = ease(i / zout)
            z = ZOOM - (ZOOM - 1) * t
            f = (cx + (self.W / 2 - cx) * t, cy + (self.H / 2 - cy) * t)
            v, x0, y0, zz = self.view(after, z, f)
            self.emit(v, cap, cursor=self.to_out((cx, cy), x0, y0, zz))
        full_after = after.resize((self.ow, self.oh), Image.LANCZOS)
        for _ in range(self.frames(step["hold"] * self.hold_scale)):
            self.emit(full_after, cap, cursor=self.to_out((cx, cy), 0, 0, 1))
        self.cursor = (cx, cy)

    def run(self) -> int:
        for s in self.steps:
            (self.click if s["kind"] == "click" else self.still)(s)
        return self.n


def encode(work: Path, out: Path, fps: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    pat = str(work / "f%05d.png")
    gif = out / "demo.gif"
    vf = "split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", pat, "-vf", vf, "-loop", "0", str(gif)], check=True)
    mp4 = out / "demo.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", pat, "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "-movflags", "+faststart", str(mp4)],
        check=True,
    )
    print(f"{gif} {gif.stat().st_size / 1e6:.1f} MB, {mp4} {mp4.stat().st_size / 1e6:.1f} MB")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--width", type=int, default=960)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--hold-scale", type=float, default=1.0, help="shrink or stretch every pause")
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        print("ffmpeg is required", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        n = Composer(a.frames, a.width, a.fps, work, a.hold_scale).run()
        print(f"{n} frames, {n / a.fps:.1f}s")
        encode(work, a.out, a.fps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
