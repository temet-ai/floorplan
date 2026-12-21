"""Whether two pictures of the house lie exactly on each other: how far B is shifted against A, in points, in each of 8 x 6 parts of the picture.

    .venv/bin/python tools/pictures/align.py A B

Both are laid on the card's dark ground, their edges found (how fast the brightness changes), and each part of B matched against the same part of A by phase
correlation. Parts without edges (sky, empty ground) are skipped. Lists every part shifted by more than one point, by its column and row from the top left, and
ends with 1 when there is one. B may be of another size, such as a screenshot of the bench: it is scaled to A's size first, so it has to show the whole picture and nothing else
(`bench.mjs OUT/ --world ...` at z=1, or `pack.py HOME.toml --against SHOT.png`).
pack.py runs it on each new base picture against the one packed before.
"""
import sys

import numpy as np
from PIL import Image

GROUND = (27, 32, 42, 255)          # the card's dark ground
PARTS = (8, 6)                      # across, down


def edges(path, size=None):
    im = Image.open(path).convert("RGBA")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    back = Image.new("RGBA", im.size, GROUND)
    back.alpha_composite(im)
    a = np.asarray(back.convert("L"), np.float32)
    gy, gx = np.gradient(a)
    g = np.hypot(gx, gy)
    return g / (g + 8)


def shifts(a_path, b_path):
    """(column, row, dx, dy, how sure) for each part with edges in both: B is dx points right and dy down of A there."""
    a = edges(a_path)
    b = edges(b_path, (a.shape[1], a.shape[0]))
    H, W = a.shape
    across, down = PARTS
    h, w = H // down, W // across
    win = np.outer(np.hanning(h), np.hanning(w))
    out = []
    for i in range(down):
        for j in range(across):
            s = (slice(i * h, (i + 1) * h), slice(j * w, (j + 1) * w))
            p, q = a[s], b[s]
            if min(p.std(), q.std()) < .04:
                continue
            f = np.conj(np.fft.fft2((p - p.mean()) * win)) * np.fft.fft2((q - q.mean()) * win)
            c = np.fft.ifft2(f / (np.abs(f) + 1e-3 * np.abs(f).max())).real
            k = np.unravel_index(c.argmax(), c.shape)
            dy, dx = [v - n if v > n // 2 else v for v, n in zip(k, c.shape)]
            out.append((j, i, int(dx), int(dy), round(float(c.max()), 3)))
    return out


def check(a_path, b_path, say=print):
    """Says what is shifted; True when every part lies within one point."""
    found = shifts(a_path, b_path)
    far = [o for o in found if max(abs(o[2]), abs(o[3])) > 1]
    say(f"{b_path} against {a_path}: {len(found)} parts with edges; shifted by more than 1 point: "
        + (", ".join(f"part {c},{r} by {dx},{dy}" for c, r, dx, dy, _ in far) if far else "none"))
    return not far


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(names) != 2:
        sys.exit(__doc__)
    sys.exit(0 if check(*names) else 1)
