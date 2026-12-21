#!/usr/bin/env python3
"""Place the camera for single frames or photos, with no tracking: for a view that would not track, or a lone photo.

    python one_frame.py work/frames marks.json work/solution.json --lens ../other/work/track.json

Every frame with 5 or more marks that have xyz is placed on its own (marks.json as in fit.py, one mark per point is
enough). --lens takes the focal length from a clip off the same phone that tracked well; without it 0.85 of the long
side is assumed. Points must not all lie in one line; a few off the main wall steady it.
"""
import argparse, json, math, os, sys
import cv2, numpy as np
from scipy.optimize import least_squares

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('frames'); p.add_argument('marks'); p.add_argument('out'); p.add_argument('--lens')
a = p.parse_args(); m = json.load(open(a.marks)); lens = json.load(open(a.lens)) if a.lens else None; by = {}
for n, q in m['points'].items():
    if 'xyz' in q:
        for f, px in q['obs'].items(): by.setdefault(int(f), []).append((n, q['xyz'], px))
cams = {}; size = None
for f, L in sorted(by.items()):
    h, w = cv2.imread(os.path.join(a.frames, f'f_{f:03d}.jpg')).shape[:2]; size = [w, h]; fl = lens['f'] * max(w, h) / max(lens['image_size']) if lens else .85 * max(w, h)
    if len(L) < 5: print(f'frame {f}: {len(L)} points, needs 5'); continue
    X, P = np.array([x for _, x, _ in L], float), np.array([q for *_, q in L], float); mid = X.mean(0); K = np.array([[fl, 0, w / 2], [0, fl, h / 2], [0, 0, 1.]])
    best = None; f0 = fl
    for zoom, drop in [(z, d) for z in ((.9, .95, 1, 1.05, 1.1, 1.15, 1.2) if len(L) > 5 else (1,)) for d in ([()] + [(i,) for i in range(len(L))] if len(L) > 5 else [()])]:      # a phone crops a little differently in every clip, and one wrong mark must not spoil the start
        fl = f0 * zoom; K = np.array([[fl, 0, w / 2], [0, fl, h / 2], [0, 0, 1.]]); keep = [i for i in range(len(L)) if i not in drop]; ok, rv, tv = cv2.solvePnP(X[keep] - mid, P[keep], K, None, flags=cv2.SOLVEPNP_SQPNP)
        if not ok: continue
        far = lambda v: np.linalg.norm(cv2.projectPoints(X - mid, v[:3], v[3:6], K, None)[0][:, 0] - P, axis=1)
        r = least_squares(far, np.concatenate([rv[:, 0], tv[:, 0]]), loss='soft_l1', f_scale=3, x_scale='jac')
        if (cv2.Rodrigues(r.x[:3])[0] @ (X - mid).T)[2].min() + r.x[5] > 0 and (best is None or r.cost < best[0]): best = (r.cost, r.x, far(r.x), fl)
    if best is None: print(f'frame {f}: no camera fits these marks'); continue
    _, v, miss, fl = best; R = cv2.Rodrigues(v[:3])[0]; tv = v[3:6][:, None]
    cams[str(f)] = {'pos': (mid - R.T @ tv[:, 0]).tolist(), 'R': R.tolist()}; print(f'frame {f}: camera at {np.round(mid - R.T @ tv[:, 0], 2)}, focal {fl:.0f}, marks miss by {np.median(miss):.1f} px'); [print(f'   {e:5.1f} px  {n}') for e, (n, *_) in sorted(zip(miss, L), key=lambda t: -t[0])]
if not cams: sys.exit('nothing placed')
json.dump({'units': m.get('units', 'm'), 'on_drawing': True, 'image_size': size, 'extract_fps': None, 'f': fl, 'k1': 0.0, 'cameras': cams, 'points': {}, 'surfaces': {}}, open(a.out, 'w'), indent=1); print('wrote', a.out)
