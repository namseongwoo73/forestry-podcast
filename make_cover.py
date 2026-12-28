#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""팟캐스트 커버(cover.png, 512x512) 생성 — 개인정보 없는 단순 그림.

사용: python3 work/forestry-podcast-site/make_cover.py
"""
from __future__ import annotations

import pathlib
from PIL import Image, ImageDraw, ImageFont

SITE = pathlib.Path(__file__).resolve().parent
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
OUT = SITE / "cover.png"
SIZE = 512


def lerp(a: int, b: int, t: float) -> int:
    return int(round(a + (b - a) * t))


def main() -> None:
    img = Image.new("RGB", (SIZE, SIZE), "#123f29")
    d = ImageDraw.Draw(img)
    # 세로 그라디언트 (짙은 숲 초록 → 밝은 초록)
    top = (14, 58, 38)
    bot = (36, 108, 70)
    for y in range(SIZE):
        t = y / (SIZE - 1)
        d.line([(0, y), (SIZE, y)], fill=tuple(lerp(top[i], bot[i], t) for i in range(3)))

    # 은은한 원형 배경
    d.ellipse((96, 26, 416, 346), fill=(46, 128, 84))
    d.ellipse((146, 70, 366, 290), fill=(58, 146, 98))

    # 소나무 3그루 (삼각형 겹침)
    def tree(cx: int, base_y: int, h: int, w: int, color: tuple[int, int, int]) -> None:
        tiers = 3
        for i in range(tiers):
            ty = base_y - int(h * i / tiers)
            tw = int(w * (1 - i * 0.22))
            th = int(h * 0.55)
            d.polygon([(cx, ty - th), (cx - tw // 2, ty), (cx + tw // 2, ty)], fill=color)
        d.rectangle((cx - max(4, w // 16), base_y - 4, cx + max(4, w // 16), base_y + int(h * 0.12)), fill=(92, 62, 36))

    tree(150, 292, 170, 120, (221, 243, 226))
    tree(362, 292, 170, 120, (221, 243, 226))
    tree(256, 318, 230, 160, (245, 252, 246))

    # 작은 음파를 상단 왼쪽에 그린다
    wave_x, wave_base, wave_max = 46, 118, 44
    heights = [12, 24, 40, 28, 44, 30, 18, 10]
    for i, hh in enumerate(heights):
        x = wave_x + i * 16
        d.rounded_rectangle((x, wave_base - hh, x + 8, wave_base), radius=4, fill=(198, 236, 213))

    # 제목
    f1 = ImageFont.truetype(FONT, 66)
    f2 = ImageFont.truetype(FONT, 40)
    f3 = ImageFont.truetype(FONT, 24)

    def center_text(y: int, text: str, font: ImageFont.FreeTypeFont, fill: tuple[int, int, int], stroke: int = 1) -> None:
        bb = d.textbbox((0, 0), text, font=font, stroke_width=stroke)
        w = bb[2] - bb[0]
        d.text(((SIZE - w) / 2 - bb[0], y), text, font=font, fill=fill, stroke_width=stroke, stroke_fill=fill)

    center_text(340, "산림기능사", f1, (255, 255, 255), 2)
    center_text(422, "기출 팟캐스트", f2, (206, 240, 220), 1)
    center_text(478, "필기 기출 복원 · 귀로 듣는 문제풀이", f3, (170, 214, 188), 0)

    img.save(OUT, "PNG", optimize=True)
    print("saved", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
