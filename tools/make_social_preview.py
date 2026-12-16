# -*- coding: utf-8 -*-
"""Generate docs/social-preview.png (1280x640) from the main screenshot."""
from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "social-preview.png"
W, H = 1280, 640

def find_font(candidates, size):
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()

def zh_font(size, bold=False):
    win = "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"
    linux = "/usr/share/fonts/opentype/noto/NotoSansCJK-%s.ttc" % ("Bold" if bold else "Regular")
    return find_font([win, "/System/Library/Fonts/PingFang.ttc", linux], size)

def en_font(size, bold=False):
    win = "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"
    return find_font([win, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"], size)

def rounded_card(base, src_path, xy, wh, radius=16, border=6, shadow=26):
    x, y = xy; w, h = wh
    img = Image.open(src_path).convert("RGB").resize((w, h), Image.LANCZOS)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    if shadow:
        sh = Image.new("L", base.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle((x + 4, y + 14, x + w + 4, y + h + 14), radius=radius, fill=150)
        sh = sh.filter(ImageFilter.GaussianBlur(shadow))
        dark = Image.new("RGBA", base.size, (0, 0, 0, 255))
        base.paste(dark, (0, 0), sh)
    base.paste(img, (x, y), mask)
    if border:
        ImageDraw.Draw(base).rounded_rectangle((x, y, x + w - 1, y + h - 1), radius=radius, outline=(226, 232, 240, 230), width=border)

def fit_font(draw, text, maker, size, max_w):
    while size > 12:
        font = maker(size)
        if draw.textlength(text, font=font) <= max_w:
            return font
        size -= 2
    return maker(size)

def main():
    base = Image.new("RGBA", (W, H), (9, 15, 28, 255))
    grad = Image.new("RGBA", (W, H), (9, 15, 28, 255))
    gd = ImageDraw.Draw(grad)
    for row in range(H):
        t = row / (H - 1)
        gd.line([(0, row), (W, row)], fill=(int(9 + 3 * t), int(15 + 11 * t), int(28 + 20 * t), 255))
    base = Image.alpha_composite(base, grad)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((720, -280, 1500, 430), fill=(56, 189, 248, 95))
    base = Image.alpha_composite(base, glow.filter(ImageFilter.GaussianBlur(130)))
    grid = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(grid)
    for gx in range(0, W, 64): gd.line([(gx, 0), (gx, H)], fill=(148, 163, 184, 12), width=1)
    for gy in range(0, H, 64): gd.line([(0, gy), (W, gy)], fill=(148, 163, 184, 12), width=1)
    base = Image.alpha_composite(base, grid)
    rounded_card(base, ROOT / "docs/screenshot-main.png", (700, 144), (504, 336), radius=14, border=6)
    d = ImageDraw.Draw(base, "RGBA")
    d.text((72, 86), "HCLStudio  ·  Open Source", font=en_font(23, True), fill=(125, 211, 252, 255))
    d.text((72, 138), "LanShare", font=en_font(88, True), fill=(248, 250, 252, 255))
    d.text((74, 258), "局域网文件共享", font=zh_font(38, True), fill=(226, 232, 240, 255))
    d.rounded_rectangle((72, 326, 162, 331), radius=2, fill=(56, 189, 248, 255))
    d.text((72, 352), "一个进程，同时是网页服务、WebDAV 服务器和桌面窗口。", font=zh_font(23), fill=(203, 213, 225, 255))
    d.text((72, 390), "浏览器扫码即可上传下载，大文件分片断点续传。", font=zh_font(23), fill=(203, 213, 225, 255))
    cx, cy = 72, 454
    chip_font = zh_font(18)
    chip = "网页端 + WebDAV"
    tw = int(d.textlength(chip, font=chip_font)); cw = tw + 28
    d.rounded_rectangle((cx, cy, cx + cw, cy + 40), radius=20, fill=(255, 255, 255, 18), outline=(125, 211, 252, 95), width=2)
    d.text((cx + 14, cy + 6), chip, font=chip_font, fill=(226, 232, 240, 255))
    cx += cw + 9
    chip = "分片续传"
    tw = int(d.textlength(chip, font=chip_font)); cw = tw + 28
    d.rounded_rectangle((cx, cy, cx + cw, cy + 40), radius=20, fill=(255, 255, 255, 18), outline=(125, 211, 252, 95), width=2)
    d.text((cx + 14, cy + 6), chip, font=chip_font, fill=(226, 232, 240, 255))
    cx += cw + 9
    chip = "中 / EN / VI"
    tw = int(d.textlength(chip, font=chip_font)); cw = tw + 28
    d.rounded_rectangle((cx, cy, cx + cw, cy + 40), radius=20, fill=(255, 255, 255, 18), outline=(125, 211, 252, 95), width=2)
    d.text((cx + 14, cy + 6), chip, font=chip_font, fill=(226, 232, 240, 255))
    cx += cw + 9
    chip = "MIT 开源"
    tw = int(d.textlength(chip, font=chip_font)); cw = tw + 28
    d.rounded_rectangle((cx, cy, cx + cw, cy + 40), radius=20, fill=(255, 255, 255, 18), outline=(125, 211, 252, 95), width=2)
    d.text((cx + 14, cy + 6), chip, font=chip_font, fill=(226, 232, 240, 255))
    cx += cw + 9
    d.line([(72, 552), (604, 552)], fill=(148, 163, 184, 55), width=1)
    d.text((72, 570), "github.com/HCLLVHM/lanshare", font=find_font(["C:/Windows/Fonts/consola.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"], 18), fill=(148, 163, 184, 255))
    note = "v4.33.0 · Windows x64"; nf = zh_font(15); nw = int(d.textlength(note, font=nf))
    d.rounded_rectangle((1188 - nw - 24, 574, 1204, 606), radius=16, fill=(15, 23, 42, 195), outline=(148, 163, 184, 85), width=1)
    d.text((1188 - nw - 12, 580), note, font=nf, fill=(203, 213, 225, 235))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(OUT, optimize=True)
    print("saved", OUT, Image.open(OUT).size, OUT.stat().st_size, "B")

if __name__ == "__main__":
    main()
