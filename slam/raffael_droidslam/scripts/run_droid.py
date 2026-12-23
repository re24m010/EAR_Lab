#!/usr/bin/env python3
"""DROID-SLAM (RGB-D mode) on OpenLORIS-Scene cafe1-1, native Windows + CUDA.

Outputs (results/droid_cafe1-1_<full|N>/):
  trajectory_tum.txt  every input frame, frame base_link, TUM (timestamp x y z qx qy qz qw)
  keyframes_tum.txt   DROID keyframes only (same frame)
  cloud.ply           sensor depth of all keyframes fused with the optimised DROID poses
                      (depth <= 3 m, depth decimation 2, 2 cm voxels, radius outlier filter)
  run_metadata.json   runtime, keyframes, GPU, parameters

World frame = base_link at the first frame (same convention as the RTAB-Map run), so
z is up and the floor is at z = 0.  The camera extrinsic T_base_link<-d400_color_optical
comes from OpenLORIS trans_matrix.yaml.
"""
import argparse, json, re, sys, time, platform
from pathlib import Path
import numpy as np
import cv2
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'DROID-SLAM' / 'droid_slam'))

# OpenLORIS D435i colour intrinsics (sensors.yaml, d400_color_optical_frame), 848x480
FX, FY, CX, CY = 611.45098876953125, 611.4857177734375, 433.2039794921875, 249.4730224609375
W0, H0 = 848, 480


def read_index(p):
    rows = []
    for line in Path(p).read_text().splitlines():
        s = line.split()
        if len(s) >= 2 and not s[0].startswith('#'):
            rows.append((float(s[0]), s[1]))
    return rows


def pair_frames(src, max_diff=0.035):
    rgb, dep = read_index(src / 'color.txt'), read_index(src / 'aligned_depth.txt')
    dt = np.array([d[0] for d in dep]); out = []
    for t, f in rgb:
        j = int(np.argmin(np.abs(dt - t)))
        if abs(dt[j] - t) <= max_diff:
            out.append((t, src / f, src / dep[j][1]))
    return out


def load_T_base_cam(trans_yaml):
    """T_base_link<-d400_color_optical_frame from OpenLORIS trans_matrix.yaml."""
    txt = Path(trans_yaml).read_text()
    m = re.search(r'parent_frame:\s*base_link\s*child_frame:\s*d400_color_optical_frame.*?data:\s*\[([^\]]+)\]', txt, re.S)
    return np.array([float(x) for x in m.group(1).replace('\n', ' ').split(',')]).reshape(4, 4)


def quat_xyzw_to_R(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def R_to_quat_xyzw(R):
    from scipy.spatial.transform import Rotation
    return Rotation.from_matrix(R).as_quat()


def to_matrix(p7):
    T = np.eye(4); T[:3, :3] = quat_xyzw_to_R(p7[3:]); T[:3, 3] = p7[:3]; return T


def write_tum(path, stamps, Ts):
    with open(path, 'w') as f:
        f.write('#timestamp x y z qx qy qz qw\n')
        for t, T in zip(stamps, Ts):
            q = R_to_quat_xyzw(T[:3, :3])
            f.write(f'{t:.6f} {T[0,3]:.6f} {T[1,3]:.6f} {T[2,3]:.6f} {q[0]:.8f} {q[1]:.8f} {q[2]:.8f} {q[3]:.8f}\n')


def write_ply(path, xyz, rgb):
    head = (f'ply\nformat binary_little_endian 1.0\nelement vertex {len(xyz)}\n'
            'property float x\nproperty float y\nproperty float z\n'
            'property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n')
    v = np.empty(len(xyz), dtype=[('x', '<f4'), ('y', '<f4'), ('z', '<f4'), ('r', 'u1'), ('g', 'u1'), ('b', 'u1')])
    v['x'], v['y'], v['z'] = xyz.T; v['r'], v['g'], v['b'] = rgb.T
    with open(path, 'wb') as f:
        f.write(head.encode('ascii')); f.write(v.tobytes())


def build_cloud(frames, kf_idx, T_world_cam, max_range, voxel, decim, nr, nk):
    v, u = np.mgrid[0:H0:decim, 0:W0:decim]
    pts, cols = [], []
    for i, T in zip(kf_idx, T_world_cam):
        _, rgbf, depf = frames[i]
        d = cv2.imread(str(depf), cv2.IMREAD_UNCHANGED)[::decim, ::decim].astype(np.float32) / 1000.0
        c = cv2.imread(str(rgbf))[::decim, ::decim, ::-1]
        m = (d > 0.1) & (d <= max_range)
        z = d[m]
        P = np.stack([(u[m] - CX) / FX * z, (v[m] - CY) / FY * z, z], 1)
        pts.append(P @ T[:3, :3].T + T[:3, 3]); cols.append(c[m])
    P = np.concatenate(pts); C = np.concatenate(cols)
    # voxel grid: keep the centroid / mean colour of each 2 cm voxel
    key = np.floor(P / voxel).astype(np.int64)
    _, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    Pv = np.zeros((len(cnt), 3)); Cv = np.zeros((len(cnt), 3))
    np.add.at(Pv, inv, P); np.add.at(Cv, inv, C.astype(np.float64))
    Pv /= cnt[:, None]; Cv /= cnt[:, None]
    # radius outlier removal (same setting as rtabmap-export --noise_radius 0.1 --noise_k 5)
    from scipy.spatial import cKDTree
    n = cKDTree(Pv).query_ball_point(Pv, r=nr, return_length=True, workers=-1)
    keep = n > nk
    return Pv[keep], Cv[keep].astype(np.uint8), int(len(P)), int(len(cnt))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dataset', default=str(Path.home() / 'Desktop' / 'cafe1-1'))
    ap.add_argument('--frames', type=int, default=0, help='0 = whole sequence')
    ap.add_argument('--weights', default=str(ROOT / 'weights' / 'droid.pth'))
    ap.add_argument('--image-size', type=int, nargs=2, default=[288, 512], help='H W, multiples of 8')
    ap.add_argument('--buffer', type=int, default=1024)
    # DROID parameters (defaults of evaluation_scripts/test_tum.py)
    ap.add_argument('--filter_thresh', type=float, default=1.5)
    ap.add_argument('--keyframe_thresh', type=float, default=2.0)
    ap.add_argument('--frontend_thresh', type=float, default=12.0)
    ap.add_argument('--frontend_window', type=int, default=25)
    ap.add_argument('--backend_thresh', type=float, default=20.0)
    ap.add_argument('--cloud-max-range', type=float, default=3.0)
    a = ap.parse_args()

    src = Path(a.dataset)
    frames = pair_frames(src)
    if a.frames > 0:
        frames = frames[:a.frames]
    tag = str(a.frames) if a.frames > 0 else 'full'
    out = ROOT / 'results' / f'droid_cafe1-1_{tag}'
    out.mkdir(parents=True, exist_ok=True)
    T_bc = load_T_base_cam(src / 'trans_matrix.yaml')

    from droid import Droid
    args = argparse.Namespace(
        weights=a.weights, buffer=a.buffer, image_size=a.image_size, disable_vis=True, stereo=False,
        upsample=False, beta=0.3, filter_thresh=a.filter_thresh, warmup=12, keyframe_thresh=a.keyframe_thresh,
        frontend_thresh=a.frontend_thresh, frontend_window=a.frontend_window, frontend_radius=2, frontend_nms=1,
        backend_thresh=a.backend_thresh, backend_radius=2, backend_nms=3, motion_damping=0.5,
        frontend_device='cuda', backend_device='cuda', asynchronous=False)
    H, W = a.image_size
    sx, sy = W / W0, H / H0
    K = torch.as_tensor([FX * sx, FY * sy, CX * sx, CY * sy])

    def stream(with_depth):
        for i, (t, rgbf, depf) in enumerate(frames):
            img = cv2.resize(cv2.imread(str(rgbf)), (W, H), interpolation=cv2.INTER_AREA)
            img = torch.from_numpy(img).permute(2, 0, 1)[None]
            if with_depth:
                d = cv2.imread(str(depf), cv2.IMREAD_UNCHANGED).astype(np.float32) / 1000.0
                d = cv2.resize(d, (W, H), interpolation=cv2.INTER_NEAREST)
                yield i, img, torch.from_numpy(d), K.clone()
            else:
                yield i, img, K.clone()

    droid = Droid(args)
    torch.cuda.reset_peak_memory_stats()
    t0 = time.perf_counter()
    for i, img, d, k in stream(True):
        droid.track(i, img, depth=d, intrinsics=k)
        if i % 200 == 0:
            print(f'frame {i}/{len(frames)}  keyframes={droid.video.counter.value}', flush=True)
    t_track = time.perf_counter() - t0
    n_kf = int(droid.video.counter.value)
    traj = droid.terminate(stream(False))          # [N,7] T_world<-cam (tx ty tz qx qy qz qw)
    t_total = time.perf_counter() - t0
    torch.cuda.synchronize()

    # keyframes after global BA (video.poses are T_cam<-world)
    kf_idx = droid.video.tstamp[:n_kf].long().cpu().numpy()
    from lietorch import SE3
    kf_pose = SE3(droid.video.poses[:n_kf]).inv().data.cpu().numpy()

    # optical camera frame (first frame = world)  ->  base_link world
    T_cb = np.linalg.inv(T_bc)
    def to_base(T_wc):   # T_world_base = T_bc * T_c0<-ci * T_cb  (world = base_link at frame 0)
        return T_bc @ T_wc @ T_cb
    stamps = [f[0] for f in frames]
    write_tum(out / 'trajectory_tum.txt', stamps, [to_base(to_matrix(p)) for p in traj])
    write_tum(out / 'keyframes_tum.txt', [stamps[i] for i in kf_idx], [to_base(to_matrix(p)) for p in kf_pose])

    # point cloud in the base_link world: T_world_cam = T_bc * T_c0<-ci
    t1 = time.perf_counter()
    xyz, rgb, n_raw, n_vox = build_cloud(frames, kf_idx, [T_bc @ to_matrix(p) for p in kf_pose],
                                         a.cloud_max_range, 0.02, 2, 0.1, 5)
    write_ply(out / 'cloud.ply', xyz, rgb)
    t_cloud = time.perf_counter() - t1

    meta = {
        'slam': 'DROID-SLAM (RGB-D mode), princeton-vl/DROID-SLAM @ 2dfd39f, weights droid.pth',
        'dataset': 'OpenLORIS-Scene cafe1-1', 'dataset_path': str(src), 'frames': len(frames),
        'keyframes': n_kf, 'image_size_hw': a.image_size,
        'tracking_time_s': round(t_track, 2), 'slam_wall_time_seconds': round(t_total, 2),
        'effective_processing_fps': round(len(frames) / t_total, 2),
        'cloud_time_s': round(t_cloud, 2), 'gpu': torch.cuda.get_device_name(0),
        'gpu_peak_memory_gb': round(torch.cuda.max_memory_allocated() / 1e9, 2),
        'torch': torch.__version__, 'cuda': torch.version.cuda, 'python': platform.python_version(),
        'trajectory': 'trajectory_tum.txt (base_link, TUM, all frames)',
        'point_cloud': f'cloud.ply (keyframe sensor depth <= {a.cloud_max_range} m, decimation 2, '
                       f'voxel 0.02 m, radius filter r=0.1 m k=5; {n_raw} raw -> {n_vox} voxels -> {len(xyz)} pts)',
        'camera_extrinsic': 'trans_matrix.yaml: T_base_link<-d400_color_optical_frame',
        'droid_parameters': {k: v for k, v in vars(args).items() if k not in ('weights',)},
        'tracking_losses': 'not applicable: DROID-SLAM has no explicit lost state (dense optical-flow BA, every frame gets a pose)',
    }
    (out / 'run_metadata.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print(json.dumps(meta, indent=2))


if __name__ == '__main__':
    torch.multiprocessing.set_start_method('spawn')
    main()
