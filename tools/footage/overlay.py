#!/usr/bin/env python3
"""Draw the model's edges over the real frames, seen from where the phone was.

    python overlay.py work/solution.json work/frames out/ 12 31 60 --model example/build/model.blend
    ... --only Bed_,Liv_Stair        # just objects whose names start with these
    ... --real 1.5                   # third picture rendered with the model's own materials and light
    ... --hide Roof_,Overlay_        # leave these out, such as a roof that hides the room

Writes out/check_012.jpg and so on: the frame, the frame with the model's edges in red, the model alone.
A .stl, .obj, .ply or .glb has to be in the same place and units as the xyz in marks.json.
The model file is only read, never saved.
"""
import argparse, json, os, subprocess, sys, tempfile
import cv2, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def straighten(im, s):
    """Take the lens's curve out of the frame, so straight model edges land on straight walls."""
    h, w = im.shape[:2]; y, x = np.mgrid[0:h, 0:w].astype('f'); u, v = (x - w / 2) / s['f'], (y - h / 2) / s['f']; k = 1 + s['k1'] * (u * u + v * v)
    return cv2.remap(im, u * k * s['f'] + w / 2, v * k * s['f'] + h / 2, cv2.INTER_LINEAR)


def edges(path, f):
    """Where the facing direction or the object changes."""
    out = None
    for kind in ('facing', 'object'):
        a = cv2.imread(os.path.join(path, f'{kind}_{f:03d}.png')).astype(int); e = np.zeros(a.shape[:2], bool)
        e[:, 1:] |= abs(a[:, 1:] - a[:, :-1]).max(2) > 14; e[1:] |= abs(a[1:] - a[:-1]).max(2) > 14; out = e if out is None else out | e
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('solution'); p.add_argument('frames'); p.add_argument('out'); p.add_argument('ids', nargs='+', type=int); p.add_argument('--model', required=True); p.add_argument('--only', default=''); p.add_argument('--hide', default=''); p.add_argument('--real', type=float, metavar='EXPOSURE', help='third picture as a proper render with the model\'s own materials; try 0.5 outside, 2 inside'); p.add_argument('--width', type=int, default=700, help='width of each picture in the sheet')
    a = p.parse_args(); s = json.load(open(a.solution)); ids = [i for i in a.ids if str(i) in s['cameras']]; gone = sorted(set(a.ids) - set(ids)); os.makedirs(a.out, exist_ok=True)
    if gone: print('never placed, left out:', *gone)
    if not ids: sys.exit('none of those frames has a camera')
    if not s.get('on_drawing', True): sys.exit('this solution has a size but is not placed on the drawing: give 4 points their xyz in marks.json and run fit.py again')
    with tempfile.TemporaryDirectory() as tmp:
        blend = a.model.endswith('.blend'); job = {'solution': os.path.abspath(a.solution), 'ids': ids, 'out': tmp, 'model': None if blend else os.path.abspath(a.model), 'only': [x for x in a.only.split(',') if x], 'hide': [x for x in a.hide.split(',') if x], 'real': a.real}
        json.dump(job, open(os.path.join(tmp, 'job.json'), 'w')); r = subprocess.run(['blender', '-b', *([a.model] if blend else ['--factory-startup']), '--python-exit-code', '3', '-P', os.path.join(HERE, 'views_in_blender.py'), '--', os.path.join(tmp, 'job.json')], capture_output=True, text=True)
        if r.returncode: sys.exit((r.stdout + r.stderr)[-2500:])
        print(*[l[6:] for l in r.stdout.splitlines() if l.startswith('NOTE: ')], sep='\n')
        for f in ids:
            frame = straighten(cv2.imread(os.path.join(a.frames, f'f_{f:03d}.jpg')), s); e = edges(tmp, f); thick = cv2.dilate(e.astype('uint8'), np.ones((max(2, round(frame.shape[1] / 700)),) * 2)) > 0; over = frame.copy(); over[thick] = (40, 40, 255)
            k = a.width / frame.shape[1]; row = [cv2.resize(i, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) for i in (frame, over, cv2.imread(os.path.join(tmp, f'look_{f:03d}.png')))]; gap = np.full((row[0].shape[0], 8, 3), 255, 'uint8')
            name = os.path.join(a.out, f'check_{f:03d}.jpg'); cv2.imwrite(name, np.hstack([row[0], gap, row[1], gap, row[2]]), [cv2.IMWRITE_JPEG_QUALITY, 90]); print(name)


if __name__ == '__main__': main()
