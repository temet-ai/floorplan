"""Draws the example's floor plan as an architect's PDF would have it: exact lines, written dimensions, a scale in the title block.

    .venv/bin/python example/draw_plan.py            # example/plans/weatherwax-cottage.pdf

The house is made up. This file stands in for the architect; example/build.py only knows what can be read off the PDF.
"""
import os

import pymupdf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plans", "weatherwax-cottage.pdf")
A3 = (420, 297)
doc = pymupdf.open()


class Sheet:
    """One A3 page. Positions are real millimetres from the drawing's own corner, which lies `at` millimetres of paper from the top left."""

    def __init__(self, title, number, scale, at):
        self.page, self.k, self.at = doc.new_page(width=A3[0] * 72 / 25.4, height=A3[1] * 72 / 25.4), scale, at
        w, h = A3
        self.paper_rect(8, 8, w - 8, h - 8, .7)
        self.paper_rect(w - 108, h - 40, w - 8, h - 8, .5)
        for i, line in enumerate(("WEATHERWAX COTTAGE, LANCRE", title, f"Drawing {number}    Status CONSTRUCTION", f"Scale 1:{scale}")):
            self.page.insert_text(self.pt(w - 104, h - 33 + 7 * i), line, fontsize=9 if i else 11, fontname="helv")

    @staticmethod
    def pt(x, y):
        return pymupdf.Point(x * 72 / 25.4, y * 72 / 25.4)

    def to(self, X, Y):
        return self.pt(self.at[0] + X / self.k, self.at[1] + Y / self.k)

    def paper_rect(self, x0, y0, x1, y1, w):
        self.page.draw_rect(pymupdf.Rect(self.pt(x0, y0), self.pt(x1, y1)), width=w)

    def line(self, X0, Y0, X1, Y1, w=.5, dashes=None, colour=(0, 0, 0)):
        self.page.draw_line(self.to(X0, Y0), self.to(X1, Y1), width=w, dashes=dashes, color=colour)

    def rect(self, X0, Y0, X1, Y1, w=.5, dashes=None, colour=(0, 0, 0)):
        for a in ((X0, Y0, X1, Y0), (X1, Y0, X1, Y1), (X1, Y1, X0, Y1), (X0, Y1, X0, Y0)):
            self.line(*a, w, dashes, colour)

    def text(self, X, Y, words, size=8):
        wide = pymupdf.get_text_length(words, "helv", size)
        p = self.to(X, Y)
        self.page.insert_text((p.x - wide / 2, p.y), words, fontsize=size, fontname="helv")

    def wall(self, X0, Y0, X1, Y1, holes=()):
        """Both faces of a wall, with its openings left out and the ends of each piece closed."""
        across = X1 - X0 > Y1 - Y0
        a, b = (X0, X1) if across else (Y0, Y1)
        cuts = [a, *(v for h in sorted(holes) for v in h[:2]), b]
        for p, q in zip(cuts[::2], cuts[1::2]):
            self.rect(*((p, Y0, q, Y1) if across else (X0, p, X1, q)), .9)
        for h in holes:
            if h[2] == "window":
                mid = (Y0 + Y1) / 2 if across else (X0 + X1) / 2
                self.line(*((h[0], mid, h[1], mid) if across else (mid, h[0], mid, h[1])), .4)

    def chain(self, stops, at, way="h"):
        """A dimension line with a figure between each pair of stops."""
        for p, q in zip(stops, stops[1:]):
            self.line(*((p, at, q, at) if way == "h" else (at, p, at, q)), .3)
            m = (p + q) / 2
            if way == "h":
                self.text(m, at - 60, f"{q - p}", 6)
            else:
                at_ = self.to(at - 60, m)
                wide = pymupdf.get_text_length(f"{q - p}", "helv", 6)
                self.page.insert_text((at_.x, at_.y + wide / 2), f"{q - p}", fontsize=6, fontname="helv", rotate=90)
        for s in stops:
            self.line(*((s, at - 80, s, at + 80) if way == "h" else (at - 80, s, at + 80, s)), .3)


g = Sheet("GROUND FLOOR", "W-01", 50, (70, 50))
g.wall(0, 0, 10800, 250, [(1200, 2700, "window"), (4600, 5600, "door"), (7600, 9100, "window")])
g.wall(0, 6950, 10800, 7200, [(1000, 2200, "window"), (2700, 3600, "door"), (7400, 8100, "window")])
g.wall(0, 250, 250, 6950, [(4700, 5900, "window")])
g.wall(10550, 250, 10800, 6950, [(1400, 2900, "window"), (5200, 6000, "door")])
g.wall(6200, 250, 6320, 6950, [(3200, 4000, "door"), (5000, 5800, "door")])
g.wall(6320, 4200, 10550, 4320)
g.wall(9000, 4320, 9120, 6950)
for i in range(12):
    g.line(3800 + i * 170, 6100, 3800 + i * 170, 6900, .4)
g.rect(3800, 6100, 5670, 6900, .4)
g.text(4750, 6550, "UP 12 x 217", 6)
g.line(3800, 250, 3800, 6100, .3, "[6 3 1 3] 0")
g.text(3000, 1050, "loft over", 6)
for X, Y, t in ((3100, 2300, "FRONT ROOM"), (2300, 5000, "KITCHEN"), (8400, 2300, "BEDROOM"), (7650, 5700, "BATHROOM"), (9830, 5000, "LARDER")):
    g.text(X, Y, t, 9)
g.text(3100, 2650, "FFL 0.000", 7)
g.text(8400, 2650, "ceiling 2600", 7)
g.chain([0, 1200, 2700, 4600, 5600, 7600, 9100, 10800], -700)
g.chain([0, 10800], -1200)
g.chain([0, 1000, 2200, 2700, 3600, 7400, 8100, 10800], 7900)
g.chain([0, 4700, 5900, 7200], -700, "v")
g.chain([0, 1400, 2900, 5200, 6000, 7200], 11500, "v")
g.text(5400, 8600, "Windows: sill 900, head 2100. Bathroom and kitchen sink: sill 1200. Doors 2050 high. External walls 250, internal 120.", 7)

u = Sheet("LOFT, AND SECTION A-A", "W-02", 50, (60, 45))
u.wall(0, 0, 250, 7200, [(3000, 4200, "window")])
u.wall(250, 1350, 3800, 1450)
u.wall(250, 5750, 3800, 5850)
u.line(3800, 1450, 3800, 6100, .5)
u.text(2000, 3300, "LOFT", 9)
u.text(2000, 3650, "FFL +2750", 7)
u.chain([0, 1350, 1450, 3000, 4200, 5750, 5850, 7200], -500, "v")
u.chain([0, 250, 3800], 7700)
S = 6800                                                              # the section stands to the right: its X is the plan's Y, its floor line lies at Y 6000
F = 6000
u.line(S, F, S + 7200, F, .9)
for x in (0, 6950):
    u.rect(S + x, F - 2750, S + x + 250, F, .9)
u.rect(S + 250, F - 2750, S + 6950, F - 2600, .6)
u.line(S - 350, F - 2400, S + 3600, F - 6350, .9)
u.line(S + 3600, F - 6350, S + 7550, F - 2400, .9)
u.text(S + 3600, F - 5200, "45 degrees", 7)
u.text(S + 3600, F - 1200, "SECTION A-A", 9)
u.chain([F - 6350, F - 2750, F - 2600, F], S - 900, "v")

s = Sheet("SITE AND GARDEN", "W-03", 100, (110, 85))
s.rect(0, 0, 10800, 7200, .9)
s.text(5400, 3700, "COTTAGE", 9)
s.rect(-3600, -6400, 14400, 10200, .7)
s.line(4600, -6400, 4600, 0, .4)
s.line(5600, -6400, 5600, 0, .4)
s.rect(250, -900, 4600, 0, .4)
s.rect(5600, -900, 10800, 0, .4)
s.line(10800, -900, 14400, -900, .4)
s.line(10800, 7200, 14400, 7200, .4)
s.rect(11600, 200, 13700, 2900, .4)
s.rect(11600, 3700, 13700, 6400, .4)
for X, Y, t in ((-1400, -3400, "LAWN"), (9800, -3600, "LAWN"), (4000, 9000, "BACK LAWN"), (2400, -350, "HERBS"), (8200, -350, "BEES' BED"), (12650, 1600, "CABBAGES"), (12650, 5100, "BEANS"), (5100, -3400, "PATH")):
    s.text(X, Y, t, 7)
s.text(5100, -6700, "GATE, street", 7)
s.chain([-3600, 0, 4600, 5600, 10800, 14400], 10700)
s.chain([-6400, -900, 0, 7200, 10200], -4100, "v")
s.line(-5600, -4000, -5600, -5600, .8)
s.text(-5600, -5800, "N", 10)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT, deflate=True, no_new_id=True)
print(OUT, len(doc), "sheets")
