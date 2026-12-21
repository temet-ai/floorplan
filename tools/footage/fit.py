#!/usr/bin/env python3
"""Lay the tracked cameras on the drawing's coordinates, and show which readings of the drawing the footage disagrees with.

    python fit.py work/track.json marks.json work/solution.json

marks.json:
    {"units": "m",
     "points": {
       "D5 head, left":   {"xyz": [1.20, 6.07, 2.10], "from": "101 ground plan", "obs": {"12": [410, 220], "31": [255, 310]}},
       "handrail end":    {"obs": {"12": [700, 540], "40": [612, 498]}}},
     "distances": [{"points": ["D5 head, left", "D5 head, right"], "value": 0.90, "from": "101 ground plan", "known": true}]}

xyz is where the DRAWING puts the point, in model coordinates. obs is frame number -> pixel, from two or more places.
A point without xyz is only measured. Four or more points with xyz, not all in one plane, place the cameras. With
fewer, distances marked "known" set the size alone, which is enough to check other distances.
"""
import argparse, itertools, json, math, sys
import numpy as np


def ray(t, cam, p):
    u, v = (p[0] - t['image_size'][0] / 2) / t['f'], (p[1] - t['image_size'][1] / 2) / t['f']; a, b = u, v
    for _ in range(8): k = 1 + t['k1'] * (a * a + b * b); a, b = u / k, v / k
    d = np.array(cam['R']).T @ np.array([a, b, 1.0]); return np.array(cam['pos'], float), d / np.linalg.norm(d)


def pixel(t, cam, X):
    c = np.array(cam['R']) @ (np.asarray(X, float) - cam['pos']); uv = c[:2] / c[2]; return np.array(t['image_size']) / 2 + t['f'] * uv * (1 + t['k1'] * (uv @ uv))


def triangulate(t, obs):
    rays = [ray(t, t['cameras'][f], p) for f, p in obs.items()]; w = np.ones(len(rays)); X = None
    for _ in range(10):                                                           # reweighted, so one bad mark cannot drag the answer
        P = [k * (np.eye(3) - np.outer(d, d)) for k, (_, d) in zip(w, rays)]; X = np.linalg.solve(sum(P) + 1e-12 * np.eye(3), sum(p @ o for p, (o, _) in zip(P, rays)))
        miss = np.array([np.linalg.norm(pixel(t, t['cameras'][f], X) - p) for f, p in obs.items()]); w = 1 / np.sqrt(1 + (miss / 3) ** 2) / np.array([np.linalg.norm(X - o) ** 2 for o, _ in rays]); w /= w.max()
    angle = max(math.degrees(math.acos(np.clip(a[1] @ b[1], -1, 1))) for a, b in itertools.combinations(rays, 2)); return X, miss, angle


def similarity(A, B, w=None):
    """Scale, turn and shift that carry A onto B."""
    w = np.ones(len(A)) if w is None else w; w = w / w.sum(); a, b = w @ A, w @ B; U, S, V = np.linalg.svd((B - b).T @ ((A - a) * w[:, None])); D = np.diag([1, 1, np.sign(np.linalg.det(U @ V))])
    R = U @ D @ V; k = np.trace(np.diag(S) @ D) / (w @ ((A - a) ** 2).sum(1)); return k, R, b - k * R @ a


def move(T, X): k, R, s = T; return k * np.asarray(X) @ R.T + s


def agree(A, B, tol):
    """The placement most points agree on. A misread dimension must not be allowed to pull it."""
    best = None
    for q in itertools.islice(itertools.combinations(range(len(A)), 3), 4000):
        q = list(q); side = B[q]
        if np.linalg.norm(np.cross(side[1] - side[0], side[2] - side[0])) < 1e-3 * np.ptp(B, 0).max() ** 2: continue      # three in a line hold nothing
        T = similarity(A[q], B[q]); gap = np.linalg.norm(move(T, A) - B, axis=1); score = np.minimum(gap / tol, 1).sum()
        if best is None or score < best[0]: best = (score, T)
    if best is None: sys.exit('the points with xyz are all in one line; add some away from it')
    T = best[1]
    for _ in range(20): gap = np.linalg.norm(move(T, A) - B, axis=1); w = 1 / (1 + (gap / tol) ** 2) ** 2; T = similarity(A, B, w)
    return T


def settle(t, T, seen):
    """Nudge the placement until the drawing's points land on their marks. Pixels are what a mark really knows; depth is not."""
    from scipy.optimize import least_squares
    from scipy.spatial.transform import Rotation as Ro
    k, R, s = T; c0 = s.copy(); size = max(np.linalg.norm(np.ptp([x for x, *_ in seen], 0)), 1e-9)

    def unpack(v): return k * math.exp(v[0]), Ro.from_rotvec(v[1:4]).as_matrix() @ R, v[4:] * size

    def put(v): q, Q, d = unpack(v); mid = np.mean([x for x, *_ in seen], 0); old = (mid - s) @ R / k; return q, Q, mid - q * Q @ old + d

    def miss(v): q, Q, d = put(v); return np.concatenate([pixel(t, t['cameras'][f], (x - d) @ Q / q) - p for x, f, p in seen])
    r = least_squares(miss, np.zeros(7), loss='soft_l1', f_scale=4, x_scale=[.01] * 7); return put(r.x), np.linalg.norm(miss(r.x).reshape(-1, 2), axis=1)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('track'); p.add_argument('marks'); p.add_argument('out'); p.add_argument('--tol', type=float, help='gap that counts as a disagreement, in marks.json units (default: 1%% of the spread of the points)')
    a = p.parse_args(); t = json.load(open(a.track)); m = json.load(open(a.marks)); unit = m.get('units', 'm'); d = 1 if unit == 'mm' else 3; pts = {}; unplaced = set(); show = lambda v: f'{v:.{d}f}'
    for n, q in m['points'].items():
        obs = {str(f): np.array(x, float) for f, x in q.get('obs', {}).items() if str(f) in t['cameras']}; gone = sorted(set(map(str, q.get('obs', {}))) - set(obs))
        unplaced |= set(gone)
        if len(obs) < 2: print(f'  {n}: needs marks in two placed frames, skipped'); continue
        X, miss, ang = triangulate(t, obs); near = min(np.linalg.norm(X - np.array(t['cameras'][f]['pos'])) for f in obs); pts[n] = {'X': X, 'miss': float(np.median(miss)), 'angle': ang, 'blur': near * max(1.5, np.median(miss)) / t['f'] / max(math.sin(math.radians(ang)), .01)}     # how far off a careful mark could still be
        if ang < 4: print(f'  {n}: seen from almost one spot ({ang:.1f} deg), so its depth is weak')
        if max(miss) > max(6, 4 * np.median(miss)): print(f'  {n}: mark in frame {list(obs)[int(np.argmax(miss))]} is {max(miss):.0f} px off the others, check it names the same spot')
    if unplaced: print('  marks ignored in frames that were never placed:', ', '.join(sorted(unplaced, key=int)))
    held = [n for n in pts if 'xyz' in m['points'][n]]; dist = m.get('distances', []); known = [q for q in dist if q.get('known') and all(x in pts for x in q['points'])]; span = lambda q: np.linalg.norm(pts[q['points'][0]]['X'] - pts[q['points'][1]]['X']); placed = False
    if len(held) >= 4:
        A, B = np.array([pts[n]['X'] for n in held]), np.array([m['points'][n]['xyz'] for n in held], float); size = np.linalg.norm(np.ptp(B, 0)); tol = a.tol or .01 * size; T = agree(A, B, tol); placed = True
        near = [n for n, x, b in zip(held, A, B) if np.linalg.norm(move(T, x) - b) <= tol + 2 * T[0] * pts[n]['blur']]; seen = [(np.array(m['points'][n]['xyz'], float), str(f), np.array(x, float)) for n in near for f, x in m['points'][n]['obs'].items() if str(f) in t['cameras']]
        if len(near) >= 4: T, px = settle(t, T, seen); print(f'\nThe drawing lands {np.median(px):.1f} px from the marks at the median, {np.percentile(px, 90):.1f} px for 90%, over {len(near)} points.')
        flat = np.linalg.svd(B - B.mean(0))[1]
        if flat[2] < .02 * flat[0]: print('  every point with xyz lies in one plane: add one well off it, or the view can tip')
        gap = move(T, A) - B; far = np.linalg.norm(gap, axis=1); good = far <= tol; weak = ~good & (far <= tol + 2 * T[0] * np.array([pts[n]['blur'] for n in held]))
        print(f'\nDrawing against footage, {unit}. {good.sum()} of {len(held)} readings agree to within {show(tol)}.')
        for i in np.argsort(-far): n = held[i]; print(f'  {"ok   " if good[i] else "weak " if weak[i] else "CHECK"} {n:34s} off by {show(far[i]):>7s}   x {gap[i][0]:+.{d}f}  y {gap[i][1]:+.{d}f}  z {gap[i][2]:+.{d}f}   seen over {pts[n]["angle"]:.0f} deg   {m["points"][n].get("from", "no source given")}')
        if good.sum() < 4: print('\nFewer than 4 agree, so the placement itself is not to be trusted. Re-check the marks first, then the readings.')
        if weak.any(): print('\nweak means: seen from too few angles to tell. Mark it in a frame taken from further to the side, or film it again.')
        if good.sum() >= 4 and not (good | weak).all(): print('\nCHECK means: read the drawing again at full zoom before touching the model. The drawing is right; the reading or the mark is wrong.')
    elif known: k = float(np.median([q['value'] / span(q) for q in known])); T = (k, np.eye(3), np.zeros(3)); print(f'size set from {len(known)} known distance(s); not placed on the drawing (that needs 4 points with xyz)')
    else: sys.exit('give 4 points their xyz from the drawing, or mark one distance "known"')
    if dist: print(f'\nDistances, {unit}')
    for q in dist:
        if all(x in pts for x in q['points']): s = T[0] * span(q); print(f'  {" to ".join(q["points"]):50s} drawing {show(q["value"])}  footage {show(s)}  ({100 * (s / q["value"] - 1):+.1f}%)  {q.get("from", "")}{"  sets the size" if q.get("known") and not placed else ""}')
    loose = [n for n in pts if n not in held]
    if loose: print(f'\nMeasured only, {unit}')
    for n in loose: print(f'  {n:34s} {np.round(move(T, pts[n]["X"]), d)}  (marks miss by {pts[n]["miss"]:.1f} px, seen over {pts[n]["angle"]:.0f} deg)')
    cams = {}
    for f, c in t['cameras'].items():
        R = np.array(c['R']) @ T[1].T; fw = R[2]; cams[f] = {'pos': move(T, c['pos']).tolist(), 'R': R.tolist(), 'yaw': math.atan2(fw[1], fw[0]), 'pitch': math.asin(np.clip(fw[2], -1, 1)), 'roll': 0.0}
    ground = {'type': 'ground', 'normal': [0, 0, 1], 'd': 0.0, 'origin': [0, 0, 0], 'u': [1, 0, 0], 'v': [0, 1, 0]}
    json.dump({'units': unit, 'on_drawing': placed, 'image_size': t['image_size'], 'extract_fps': t['extract_fps'], 'f': t['f'], 'k1': t['k1'], 'scale': T[0], 'surfaces': {'ground': ground}, 'points': {n: move(T, q['X']).tolist() for n, q in pts.items()}, 'cameras': cams}, open(a.out, 'w'), indent=1); print('\nwrote', a.out)


if __name__ == '__main__': main()
