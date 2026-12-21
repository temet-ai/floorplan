#!/usr/bin/env python3
"""Read an architect's or maker's drawing from the PDF itself: its text and its lines are exact there, so nothing is
measured off a picture.

    python drawing.py text  --home example/home.toml --panel ground-floor bed         # where a word or number is written
    python drawing.py text  --home example/home.toml --panel ground-floor '^\\d{3,5}$' # every dimension figure
    python drawing.py lines --home example/home.toml --panel ground-floor --box 1500,2000,14000,6000 --dir v --min 800
    python drawing.py crop  --home example/home.toml --panel ground-floor --box 1500,2000,14000,6000 out.png
    python drawing.py text  --pdf part.pdf --page 1 --scale 50 58                     # any PDF, with no house

Positions are real millimetres from the panel's top left corner, x right and y down. --box takes the same. When
home.toml says where the panel lies in the model, the model's own x and y (metres) are printed too.
--panel is a name in the house's panels.json (see catalog.py). The scale is read off the sheet; --scale 50 overrides it.
"""
import argparse, json, os, re, sys
import pymupdf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import home as homes

PT = 25.4 / 72                                                                    # a PDF point in mm of paper


def slug(n): return re.sub(r'[^A-Za-z0-9]+', '-', re.sub(r'\.pdf$', '', n, flags=re.I)).strip('-').lower()


def open_panel(h, name):
    """The PDF, the page and the part of it a panel was cut from."""
    plans = h.path(h['plans']['folder']); pdfs = h.path(h['plans'].get('pdfs', h['plans']['folder']))
    P = json.load(open(os.path.join(plans, 'panels.json'))); q = next((p for p in P if p['name'] == name), None)
    if not q: sys.exit(f'no panel "{name}". There are: ' + ', '.join(p['name'] for p in P if not p.get('superseded_by'))[:1500])
    if q.get('superseded_by'): print(f'NOTE: superseded by {q["superseded_by"]}, read that one instead')
    stem, page = re.match(r'(.*)_p(\d+)\.png$', os.path.basename(q['source'])).groups(); hits = [os.path.join(d, f) for d, _, fs in os.walk(pdfs) for f in fs if f.lower().endswith('.pdf') and slug(f) == stem]
    if not hits: sys.exit(f'no PDF for {q["source"]} under {pdfs}')
    x, y, w, h_ = (v * 72 / 150 for v in q['box_px']); return hits[0], int(page) - 1, pymupdf.Rect(x, y, x + w, y + h_)


def registration(h, name):
    """Where the panel's top left corner lies in the model, and its scale, as home.toml has them."""
    q = h['plans'].get('sheets', {}).get(name, {}) if h else {}; return tuple(q['corner']) if 'corner' in q else None, q.get('scale')


def sheet_scale(page, area):
    """The scales stated on the panel, else the one in the title block. A bare 1:60 is a floor's fall, so the word has to be near."""
    t = ' '.join(w[4] for w in page.get_text('words', clip=area)); S = {int(m) for m in re.findall(r'scale\W{0,3}1\s*:\s*(\d{1,4})$|scale\W{0,3}1\s*:\s*(\d{1,4})\D', t + ' ', re.I) for m in m if m}
    if S: return sorted(S), ' (written on the panel: make sure it belongs to this view)'
    W = page.get_text('words'); key = [w for w in W if re.match(r'scale', w[4], re.I)]; near = {int(m[1]) for w in W if (m := re.match(r'1:(\d{1,4})$', w[4])) for q in key if abs(w[0] - q[0]) < 90 and abs(w[1] - q[1]) < 40}
    return sorted(near), ' (from the title block: check one written dimension against the lines)'


def segments(page, area):
    for g in page.get_drawings():
        r = g['rect']
        if r.x1 < area.x0 or r.x0 > area.x1 or r.y1 < area.y0 or r.y0 > area.y1: continue          # a straight line's box has no width, so Rect.intersects would drop it
        for it in g['items']:
            pts = [(it[1], it[2])] if it[0] == 'l' else [(it[1].tl, it[1].tr), (it[1].tr, it[1].br), (it[1].br, it[1].bl), (it[1].bl, it[1].tl)] if it[0] == 're' else [(it[1].ul, it[1].ur), (it[1].ur, it[1].lr), (it[1].lr, it[1].ll), (it[1].ll, it[1].ul)] if it[0] == 'qu' else []
            for a, b in pts: yield a, b, g.get('width') or 0, g.get('color')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest='c', required=True)
    for c in ('text', 'lines', 'crop'):
        q = s.add_parser(c); q.add_argument('what', nargs='?', default=None, help='text: a pattern to look for. crop: the picture to write'); q.add_argument('--home', help='the house: its home.toml'); q.add_argument('--panel'); q.add_argument('--pdf'); q.add_argument('--page', type=int, default=1); q.add_argument('--scale', type=float); q.add_argument('--box', help='x0,y0,x1,y1 in real mm from the top left'); q.add_argument('--dir', choices=['v', 'h'], default='v', help='lines that run up the sheet, or across it'); q.add_argument('--min', type=float, default=300, help='shortest line to list, real mm'); q.add_argument('--dpi', type=int, default=500)
    a = p.parse_args()
    if not (a.panel and a.home or a.pdf): sys.exit('give --home and --panel, or --pdf')
    h = homes.load(a.home) if a.home else None; pdf, n, area = open_panel(h, a.panel) if a.panel else (a.pdf, a.page - 1, None); page = pymupdf.open(pdf)[n]; area = area or page.rect; seen, whence = sheet_scale(page, area); reg, own = registration(h, a.panel); k = a.scale or own or (seen[0] if len(seen) == 1 else None)
    if not k: sys.exit(f'the panel shows {"no scale" if not seen else "scales " + ", ".join(f"1:{v}" for v in seen)}: look at it and pass --scale')
    mm = PT * k; org = area.tl; print(f'{os.path.basename(pdf)} page {n + 1}, scale 1:{k:g}{'' if a.scale or own else whence}' + (f', model x = {reg[0]} + x/1000, y = {reg[1]} - y/1000' if reg else ''))
    if a.box: x0, y0, x1, y1 = (float(v) / mm for v in a.box.split(',')); area = pymupdf.Rect(org.x + x0, org.y + y0, org.x + x1, org.y + y1)
    X, Y = lambda v: (v - org.x) * mm, lambda v: (v - org.y) * mm; here = lambda x, y: f'   model {reg[0] + x / 1000:8.3f},{reg[1] - y / 1000:8.3f}' if reg else ''
    if a.c == 'text':
        for b in page.get_text('dict', clip=area)['blocks']:
            for l in b.get('lines', []):
                t = ''.join(q['text'] for q in l['spans']).strip()
                if t and (a.what is None or re.search(a.what, t, re.I)): r = l['bbox']; x, y = X((r[0] + r[2]) / 2), Y((r[1] + r[3]) / 2); up = abs(l['dir'][1]) > .7; print(f'  x {x:8.0f}  y {y:8.0f}  {"reads up " if up else "across   "} {t}{here(x, y)}')
    elif a.c == 'lines':
        i = 0 if a.dir == 'v' else 1; L = {}
        for p0, p1, w, col in segments(page, area):
            if abs(p0[i] - p1[i]) > .06: continue
            lo, hi = sorted((p0[1 - i], p1[1 - i])); lo, hi = max(lo, area.tl[1 - i]), min(hi, area.br[1 - i])
            if hi < lo or not area.tl[i] <= p0[i] <= area.br[i]: continue
            L.setdefault((round(p0[i] / .06), round(w, 2), col), []).append((p0[i], lo, hi, w))
        rows = []
        for q in L.values():                                                       # join the pieces of one line, dashes too
            q.sort(key=lambda s: s[1]); cur = [*q[0], 0]
            for s_ in q[1:]:
                gap = s_[1] - cur[2]
                if gap <= 5.5 / PT: cur[2] = max(cur[2], s_[2]); cur[4] += gap > .3
                else: rows.append(cur); cur = [*s_, 0]
            rows.append(cur)
        rows = sorted(r for r in rows if (r[2] - r[1]) * mm >= a.min); f, g = (X, Y) if i == 0 else (Y, X); last = None; me, other = 'xy' if i == 0 else 'yx'
        for c, lo, hi, w, gaps in rows: v = f(c); print(f'  {me} {v:8.0f}   {"" if last is None else f"+{v - last:.0f}":>7s}   {other} {g(lo):7.0f} to {g(hi):7.0f}   long {(hi - lo) * mm:6.0f}   pen {w:.2f}{" broken or dashed" if gaps else ""}' + ('' if not reg else f'   model {me} {reg[0] + v / 1000:.3f}' if i == 0 else f'   model {me} {reg[1] - v / 1000:.3f}')); last = v
        print(f'{len(rows)} lines. Dimension lines, wall faces and tiles are in here too: check on a crop which line is which.')
    else:
        if not a.what: sys.exit('crop needs a picture to write, such as out.png')
        dpi = min(a.dpi, int(3000 * 72 / max(area.width, area.height))); z = dpi / 72; doc = pymupdf.open(); t = doc.new_page(width=area.width, height=area.height); t.show_pdf_page(t.rect, page.parent, n, clip=area)
        step = next(v for v in (50, 100, 250, 500, 1000, 2500, 5000, 10000) if area.width * mm / v <= 14)
        for i, (lo, hi) in enumerate(((X(area.x0), X(area.x1)), (Y(area.y0), Y(area.y1)))):
            v = -(-lo // step) * step
            while v < hi:
                q = (v - lo) / mm; e = 5 / z * 2
                if i == 0: t.draw_line((q, 0), (q, e), color=(1, 0, 0), width=.8 / z); t.insert_text((q + 2 / z, 11 / z), f'{v:.0f}', fontsize=12 / z, color=(1, 0, 0))
                else: t.draw_line((0, q), (e, q), color=(1, 0, 0), width=.8 / z); t.insert_text((e, q + 4 / z), f'{v:.0f}', fontsize=12 / z, color=(1, 0, 0))
                v += step
        t.get_pixmap(dpi=dpi).save(a.what); print('wrote', a.what, f'({dpi} dpi, ruler every {step} mm)')


if __name__ == '__main__': main()
