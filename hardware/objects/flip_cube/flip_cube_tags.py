"""Printable A4 sheets of the stickers of the flip cube: ArUco DICT_4X4_50, ids 0 to 5.

    uv run --group robot python hardware/objects/flip_cube/flip_cube_tags.py      # writes the two PDF files in tags/

    tags/flip_cube_tags_A4.pdf           2 sets, spaced out, each sticker with its face and the direction of its top edge
    tags/flip_cube_tags_A4_compact.pdf   40 stickers (6 sets and 4 spares) without gaps; neighbours share a cut line

A sticker is a 34.5 mm white square with the 30 mm marker in its centre. It fits the 35 mm pocket of a face.
The PDF is vector, written in millimetres. Print at 100 % ("actual size", never "fit to page") and check the 100 mm
scale with a ruler. The top of the page is the top edge of every marker.
"""

import os

from flip_cube_markers import FACES, MARKER, PLATES, STICKER, marker_bits

PAGE_W, PAGE_H = 210.0, 297.0  # A4, mm
MM = 72 / 25.4  # PDF points per mm
CELL = MARKER / 6  # a 4 x 4 marker with its black border is 6 x 6 cells


class Page:
    """Drawing commands of one page. Coordinates in mm, origin at the top left corner, y down."""

    def __init__(self):
        self.ops = []

    def rect(self, x, y, w, h, grey):
        self.ops.append(f'{grey:g} g {x * MM:.3f} {(PAGE_H - y - h) * MM:.3f} {w * MM:.3f} {h * MM:.3f} re f')

    def line(self, x0, y0, x1, y1, grey=0.0, width=0.2):
        a = f'{x0 * MM:.3f} {(PAGE_H - y0) * MM:.3f} m {x1 * MM:.3f} {(PAGE_H - y1) * MM:.3f} l S'
        self.ops.append(f'{grey:g} G {width:g} w {a}')

    def text(self, x, y, s, size=8.0, grey=0.0):
        s = s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        self.ops.append(f'BT {grey:g} g /F1 {size:g} Tf {x * MM:.3f} {(PAGE_H - y) * MM:.3f} Td ({s}) Tj ET')

    def marker(self, i, x, y):
        """The sticker of id i with its top left corner at (x, y): only the black cells, no outline."""
        m = (STICKER - MARKER) / 2
        bits = marker_bits(i)
        # all black cells go into one path that is filled once, so that no hairline shows between neighbours
        cells = [(x + m + c * CELL, y + m + r * CELL) for r in range(6) for c in range(6) if not bits[r, c]]
        path = ' '.join(
            f'{cx * MM:.3f} {(PAGE_H - cy - CELL) * MM:.3f} {CELL * MM:.3f} {CELL * MM:.3f} re' for cx, cy in cells
        )
        self.ops.append(f'0 g {path} f')


def pdf_bytes(pages):
    """A PDF file with one content stream per page and the standard font Helvetica."""
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', None, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    kids = []
    for p in pages:
        stream = '\n'.join(p.ops)
        objs.append(f'<< /Length {len(stream)} >>\nstream\n{stream}\nendstream')
        box = f'[0 0 {PAGE_W * MM:.3f} {PAGE_H * MM:.3f}]'
        res = '<< /Font << /F1 3 0 R >> >>'
        objs.append(f'<< /Type /Page /Parent 2 0 R /MediaBox {box} /Resources {res} /Contents {len(objs)} 0 R >>')
        kids.append(f'{len(objs)} 0 R')
    objs[1] = f'<< /Type /Pages /Kids [{" ".join(kids)}] /Count {len(kids)} >>'
    out = b'%PDF-1.4\n'
    offsets = []
    for n, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f'{n} 0 obj\n{body}\nendobj\n'.encode('latin-1')
    xref = len(out)
    out += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n'.encode()
    out += b''.join(f'{o:010d} 00000 n \n'.encode() for o in offsets)
    out += f'trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
    return out


def scale_bar(p, x, y, vertical=False):
    """A 100 mm scale with a tick every 10 mm, from (x, y) to the right or downwards."""
    for k in range(11):
        t = 3 if k % 5 == 0 else 1.5
        if vertical:
            p.line(x, y + 10 * k, x + t, y + 10 * k, width=0.5)
        else:
            p.line(x + 10 * k, y, x + 10 * k, y - t, width=0.5)
    if vertical:
        p.line(x, y, x, y + 100, width=0.5)
        p.text(x - 1, y + 105, '100 mm', 7)
    else:
        p.line(x, y, x + 100, y, width=0.5)
        p.text(x + 103, y, '100 mm', 8)


def spaced():
    p = Page()
    p.text(20, 15, 'Flip cube stickers: ArUco DICT_4X4_50, marker 30 mm, sticker 34.5 mm. Print at 100 %.', 9)
    p.text(20, 20, 'Cut on the grey lines. The top of the page is the top edge of every marker.', 9)
    for row in range(4):
        for col in range(3):
            i = (row % 2) * 3 + col
            x, y = 25 + col * 55, 30 + row * 52
            p.marker(i, x, y)
            for x0, y0, x1, y1 in ((0, 0, 1, 0), (1, 0, 1, 1), (1, 1, 0, 1), (0, 1, 0, 0)):
                p.line(x + x0 * STICKER, y + y0 * STICKER, x + x1 * STICKER, y + y1 * STICKER, grey=0.6)
            face, up = FACES[i]
            part = 'plate' if i in PLATES else 'side'
            p.text(x, y + STICKER + 3.5, f'id {i}   {face} {part}   top edge to {up}', 7, grey=0.3)
    scale_bar(p, 25, 275)
    return p


def compact(cols=5, rows=8):
    """rows x cols stickers without gaps. Rows 1 to 6 hold one id each, so every column is a full set."""
    p = Page()
    x0, y0 = (PAGE_W - cols * STICKER) / 2, (PAGE_H - rows * STICKER) / 2  # 18.75 mm at the sides, 10.5 mm above
    extra = 0
    for r in range(rows):
        ids = [r] * cols if r < 6 else [(extra + k) % 6 for k in range(cols)]
        if r >= 6:
            extra += cols
        for k, i in enumerate(ids):
            p.marker(i, x0 + k * STICKER, y0 + r * STICKER)
        if r < 6:
            p.text(4.5, y0 + (r + 0.5) * STICKER, f'id {r}', 8, grey=0.3)
        else:
            p.text(4.5, y0 + (r + 0.5) * STICKER - 2, 'id', 8, grey=0.3)
            p.text(4.5, y0 + (r + 0.5) * STICKER + 2, ' '.join(str(i) for i in ids), 6, grey=0.3)
    for k in range(cols + 1):
        p.line(x0 + k * STICKER, y0 - 4, x0 + k * STICKER, y0 + rows * STICKER + 4, grey=0.6)
    for r in range(rows + 1):
        p.line(x0 - 4, y0 + r * STICKER, x0 + cols * STICKER + 4, y0 + r * STICKER, grey=0.6)
    scale_bar(p, PAGE_W - 12, y0 + 20, vertical=True)
    p.text(
        x0, 6, 'Flip cube stickers, ArUco DICT_4X4_50, 30 mm in 34.5 mm. Print at 100 %. Top of the page = top edge.', 7
    )
    return p


if __name__ == '__main__':
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tags')
    os.makedirs(out, exist_ok=True)
    for name, page in (('flip_cube_tags_A4.pdf', spaced()), ('flip_cube_tags_A4_compact.pdf', compact())):
        with open(os.path.join(out, name), 'wb') as f:
            f.write(pdf_bytes([page]))
        print(os.path.join(out, name))
