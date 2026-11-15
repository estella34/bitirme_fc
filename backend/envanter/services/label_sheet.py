"""Yazdırılabilir raf adres etiketleri (A4, çok sayfalı PDF).

Her raf gözü için bir etiket: büyük QR + okunaklı yazı. Etiket gözün kirişine yapıştırılır.
Tarama hattı aynı karede okuduğu adres etiketiyle kolileri o göze bağlar (services/
association.py); böylece robotun depodaki konumunu bilmesi gerekmez ve yanlış göze konmuş
koli de yakalanır.
"""

from __future__ import annotations

import io

from PIL import Image, ImageDraw

from .test_sheet import _get_font, _make_qr

PAGE_W, PAGE_H = 1240, 1754  # A4, 150 dpi
COLS, ROWS = 3, 6
MARGIN = 60


def generate_label_sheet(codes: list[str], prefix: str = "", title: str = "") -> bytes:
    cell_w = (PAGE_W - 2 * MARGIN) // COLS
    cell_h = (PAGE_H - 2 * MARGIN - 40) // ROWS
    f_code = _get_font(34, bold=True)
    f_small = _get_font(15)
    pages: list[Image.Image] = []
    per_page = COLS * ROWS
    for start in range(0, len(codes), per_page):
        page = Image.new("RGB", (PAGE_W, PAGE_H), "white")
        d = ImageDraw.Draw(page)
        n = start // per_page + 1
        total = (len(codes) + per_page - 1) // per_page
        d.text(
            (MARGIN, 26),
            f"DepoGöz raf adres etiketleri — {title}   ·   sayfa {n}/{total}",
            fill=(60, 60, 60),
            font=f_small,
        )
        for i, code in enumerate(codes[start : start + per_page]):
            col, row = i % COLS, i // COLS
            x0 = MARGIN + col * cell_w
            y0 = MARGIN + 30 + row * cell_h
            # Kesim çizgisi (kesikli)
            for x in range(x0 + 6, x0 + cell_w - 6, 14):
                d.line([(x, y0 + 4), (x + 7, y0 + 4)], fill=(170, 170, 170))
                d.line([(x, y0 + cell_h - 4), (x + 7, y0 + cell_h - 4)], fill=(170, 170, 170))
            for y in range(y0 + 6, y0 + cell_h - 6, 14):
                d.line([(x0 + 4, y), (x0 + 4, y + 7)], fill=(170, 170, 170))
                d.line([(x0 + cell_w - 4, y), (x0 + cell_w - 4, y + 7)], fill=(170, 170, 170))
            qr = _make_qr(prefix + code, ec="H", scale=7)
            side = min(cell_w - 60, cell_h - 90)
            qr = qr.resize((side, side), Image.Resampling.NEAREST)
            page.paste(qr, (x0 + (cell_w - side) // 2, y0 + 18))
            tw = d.textlength(code, font=f_code)
            d.text((x0 + (cell_w - tw) / 2, y0 + side + 24), code, fill=(0, 0, 0), font=f_code)
        pages.append(page)
    buf = io.BytesIO()
    pages[0].save(buf, format="PDF", resolution=150.0, save_all=True, append_images=pages[1:])
    return buf.getvalue()
