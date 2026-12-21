#!/usr/bin/env python3
"""Work out where the camera was, from a clip or a folder of photos. No marking by hand.

    python track.py clip.mp4 work                 # frames in work/frames, cameras in work/track.json
    python track.py photos/ work                  # overlapping photos of a part
    python track.py clip.mp4 work --fps 8         # more frames, when too few were placed

The result has no size and no direction yet: fit.py gives it both from points read off a drawing.
Needs ffmpeg, pycolmap, opencv and numpy (the project's .venv has them).
"""
import argparse, glob, json, os, shutil, subprocess, sys
import cv2, numpy as np

PHOTO = ('.jpg', '.jpeg', '.png')


def shrink(im, long):
    k = long / max(im.shape[:2]); return im if k >= 1 else cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)


def sharpness(im): return cv2.Laplacian(cv2.cvtColor(shrink(im, 640), cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()


def from_clip(clip, frames, fps, long):
    """Read several frames for each one kept, and keep the sharpest: blur is what loses a camera."""
    probe = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', clip], capture_output=True, text=True, check=True).stdout)
    v = next(s for s in probe['streams'] if s['codec_type'] == 'video')
    if v.get('color_transfer') in ('smpte2084', 'arib-std-b67'): print('HDR clip: colours will look washed out. Cameras are fine; film with HDR off if colour matters.')
    raw = frames + '_raw'; shutil.rmtree(raw, ignore_errors=True); os.makedirs(raw); n = 4
    subprocess.run(['ffmpeg', '-v', 'error', '-i', clip, '-vf', f'fps={fps * n}:round=up,scale=w={long}:h={long}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=area', '-q:v', '2', os.path.join(raw, '%06d.jpg')], check=True)
    files = sorted(glob.glob(os.path.join(raw, '*.jpg'))); times = {}
    for k in range(0, len(files), n):
        ims = [cv2.imread(f) for f in files[k:k + n]]; best = int(np.argmax([sharpness(i) for i in ims])); m = k // n + 1
        cv2.imwrite(os.path.join(frames, f'f_{m:03d}.jpg'), shrink(ims[best], long), [cv2.IMWRITE_JPEG_QUALITY, 95]); times[m] = round((k + best) / (fps * n), 3)
    shutil.rmtree(raw); return times


def from_photos(folder, frames, long):
    files = sorted(f for f in glob.glob(os.path.join(folder, '*')) if f.lower().endswith(PHOTO)); names = {}
    if not files: sys.exit(f'no photos in {folder}')
    for m, f in enumerate(files, 1): cv2.imwrite(os.path.join(frames, f'f_{m:03d}.jpg'), shrink(cv2.imread(f), long), [cv2.IMWRITE_JPEG_QUALITY, 95]); names[m] = os.path.basename(f)
    sizes = {cv2.imread(f).shape[:2] for f in glob.glob(os.path.join(frames, '*.jpg'))}
    if len(sizes) > 1: sys.exit(f'photos of different sizes or turned different ways: {sizes}. Use one lens, no zoom, and hold the phone one way.')
    return names


def solve(frames, work, pairs):
    import pycolmap as pc
    pc.logging.minloglevel = 2; pc.set_random_seed(0); db = os.path.join(work, 'track.db'); out = os.path.join(work, 'sparse')
    if os.path.exists(db): os.remove(db)
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out); n = len(os.listdir(frames))
    pc.extract_features(db, frames, camera_mode=pc.CameraMode.SINGLE, reader_options=pc.ImageReaderOptions(camera_model='SIMPLE_RADIAL'))
    if pairs == 'all' or (pairs == 'auto' and n <= 160): pc.match_exhaustive(db)
    else: pc.match_sequential(db, pairing_options=pc.SequentialPairingOptions(overlap=15, quadratic_overlap=True))
    models = pc.incremental_mapping(db, frames, out)
    if not models: sys.exit('nothing placed. The clip needs slow walking, sharp frames and things with detail in view; otherwise mark points by hand with the blender-anything skill.')
    return sorted(models.values(), key=lambda m: -m.num_reg_images())


def save(m, path, info):
    """One connected piece of the clip as a track file. Returns the frames it holds."""
    cam = next(iter(m.cameras.values())); f, cx, cy, k1 = cam.params; cams = {}
    for im in m.images.values():
        if not im.has_pose: continue
        T = im.cam_from_world(); R = T.rotation.matrix(); cams[int(im.name[2:-4])] = {'R': R.tolist(), 'pos': (-R.T @ T.translation).tolist()}     # rows of R: right, down, forward
    np.savez_compressed(path[:-5] + '_points.npz', xyz=np.array([q.xyz for q in m.points3D.values()]), rgb=np.array([q.color for q in m.points3D.values()]))
    json.dump({**info, 'image_size': [cam.width, cam.height], 'f': f, 'k1': k1, 'cameras': {str(k): cams[k] for k in sorted(cams)}}, open(path, 'w'), indent=1)
    print(f'{os.path.basename(path)}: {len(cams)} of {len(info["frame_is"])} frames placed ({min(cams)} to {max(cams)}), {len(m.points3D)} points, typical miss {m.compute_mean_reprojection_error():.2f} px, focal {f:.0f} px at {cam.width}x{cam.height}'); return set(cams)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('source'); p.add_argument('work'); p.add_argument('--fps', type=float, default=5); p.add_argument('--long', type=int, default=1600, help='longest side of the frames, in pixels'); p.add_argument('--pairs', choices=['auto', 'all', 'near'], default='auto', help='match every frame with every other, or only with its neighbours')
    a = p.parse_args(); frames = os.path.join(a.work, 'frames'); shutil.rmtree(frames, ignore_errors=True); os.makedirs(frames)
    video = os.path.isfile(a.source); label = from_clip(a.source, frames, a.fps, a.long) if video else from_photos(a.source, frames, a.long)
    models = [m for k, m in enumerate(solve(frames, a.work, a.pairs)) if k == 0 or m.num_reg_images() >= 12]; info = {'source': os.path.abspath(a.source), 'extract_fps': a.fps if video else None, 'frame_is': label}; done = set()
    for k, m in enumerate(models, 1): done |= save(m, os.path.join(a.work, 'track.json' if k == 1 else f'track_{k}.json'), info)
    lost = [k for k in label if k not in done]
    if lost: print('not placed anywhere:', ' '.join(map(str, lost)))
    if len(models) > 1: print(f'the clip broke into {len(models)} pieces, one file each. Each can be used alone with fit.py. To join them try --fps {a.fps * 1.6:.0f} or --pairs all, or film the gap again more slowly.')


if __name__ == '__main__': main()
