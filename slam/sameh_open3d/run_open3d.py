#!/usr/bin/env python3
"""Open3D Reconstruction System (Choi et al. 2015) auf OpenLORIS-Scene, ohne ROS, Windows und Linux.

Ein Aufruf = ein Lauf:  Daten vorbereiten -> Fragmente (RGB-D-Odometrie) -> Registrierung mit Loop Closure
-> Verfeinerung -> TSDF-Integration -> Trajektorie und Punktwolke in base_link -> run_info.json.

Beispiele
  python slam/sameh_open3d/run_open3d.py --out results/sameh_open3d --tag full
  python slam/sameh_open3d/run_open3d.py --out results/sameh_open3d --tag 300 --frames 300
  python slam/sameh_open3d/run_open3d.py --out experiments_open3d/cafe1-1/noloop/run1 --config noloop --no-cloud

Bezugsrahmen: Open3D liefert T_cam0_cam(i) (optischer Kamera-Frame). Gespeichert wird
  T_base0_base(i) = T_bc * T_cam0_cam(i) * T_bc^-1,   T_bc = base_link <- d400_color_optical_frame (trans_matrix.yaml).
Die Linksmultiplikation dreht die WELT in base_link (z nach oben, Boden z = 0), die Rechtsmultiplikation den KOERPER.
"""
import argparse, json, os, platform, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import open3d as o3d
from scipy.ndimage import maximum_filter, minimum_filter
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from data.openloris import K_color, T_base_color, find_sequence, read_index   # noqa: E402

CANDIDATES = [os.environ.get('OPEN3D_EXAMPLES', ''), ROOT / 'open3d_src/examples/python', Path.home() / 'SLAM/Open3D/examples/python']


def find_examples():
    for c in CANDIDATES:
        if c and (Path(c) / 'reconstruction_system/run_system.py').is_file():
            return Path(c)
    sys.exit('Open3D-Beispielskripte (Tag v0.19.0) nicht gefunden: siehe README, oder OPEN3D_EXAMPLES setzen.')


def prepare(seq, out, frames, edge, offset):
    """color/ und depth/ im Layout des Reconstruction Systems; Originalzeitstempel der Farbbilder separat."""
    rgb, dep = read_index(seq / 'color.txt'), read_index(seq / 'aligned_depth.txt')
    td = np.array([d[0] for d in dep]); pairs = []
    for t, f in rgb:
        k = int(np.argmin(np.abs(td - t)))
        if abs(td[k] - t) <= 0.02: pairs.append((t, f, dep[k][1]))
    pairs = pairs[:frames] if frames else pairs
    (out / 'color').mkdir(parents=True); (out / 'depth').mkdir()

    def one(a):
        i, (_, f, d) = a; dst = out / 'color' / f'{i:06d}{Path(f).suffix.lower()}'
        try: os.link(seq / f, dst)
        except OSError: shutil.copy2(seq / f, dst)
        z = cv2.imread(str(seq / d), cv2.IMREAD_UNCHANGED).astype(np.float32)
        if edge:                                         # fliegende Pixel: Tiefe schwankt in 3x3 um mehr als edge * z
            spread = maximum_filter(z, 3) - minimum_filter(np.where(z > 0, z, np.inf), 3)
            z[(z > 0) & (spread > edge * z)] = 0
        if offset:                                       # 1/z_korr = 1/z - a
            den = 1 - offset * z / 1000; z = np.where(den > 0.2, z / np.maximum(den, 0.2), 0)
        cv2.imwrite(str(out / 'depth' / f'{i:06d}.png'), np.clip(z + 0.5, 0, 65535).astype(np.uint16))
    with ThreadPoolExecutor(os.cpu_count()) as ex: list(ex.map(one, enumerate(pairs)))
    h, w = cv2.imread(str(seq / pairs[0][1])).shape[:2]; K = K_color(seq)
    o3d.io.write_pinhole_camera_intrinsic(str(out / 'intrinsic.json'), o3d.camera.PinholeCameraIntrinsic(w, h, K[0, 0], K[1, 1], K[0, 2], K[1, 2]))
    return np.array([p[0] for p in pairs])


def stage(ex, cfg, flags, log):
    t = time.perf_counter()
    with open(log, 'a', encoding='utf-8', errors='replace') as f:
        rc = subprocess.run([sys.executable, '-u', str(ex / 'reconstruction_system/run_system.py'), '--config', str(cfg), *flags], stdout=f,
                            stderr=subprocess.STDOUT, env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'MPLBACKEND': 'Agg'}).returncode
    if rc: sys.exit(f'Open3D {flags} fehlgeschlagen (Code {rc}), siehe {log}')
    dt = time.perf_counter() - t; print(f'  {" ".join(flags):<12} {dt:7.1f} s', flush=True); return round(dt, 1)


def drop_scene_loops(ws, conf, ex):
    """entfernt alle unsicheren Kanten (Loop Closures) des Szenen-Posengraphen"""
    for n in ('global_registration.json', 'global_registration_optimized.json'):
        p = ws / 'scene' / n; g = o3d.io.read_pose_graph(str(p)); h = o3d.pipelines.registration.PoseGraph()
        for v in g.nodes: h.nodes.append(v)
        for e in g.edges:
            if not e.uncertain: h.edges.append(e)
        if n.endswith('optimized.json'):                 # Kette: Knoten allein aus den Odometriekanten
            T = np.eye(4)
            for e in sorted(h.edges, key=lambda e: e.source_node_id): T = e.transformation @ T; h.nodes[e.target_node_id].pose = np.linalg.inv(T)
        o3d.io.write_pose_graph(str(p), h)


def graph_stats(ws, nf, stamps):
    """Odometrie-Ausfaelle und Loop Closures aus den Posengraphen"""
    fails, intra = [], 0
    for k, p in enumerate(sorted((ws / 'fragments').glob('fragment_[0-9]*.json'))):
        for e in o3d.io.read_pose_graph(str(p)).edges:
            if e.uncertain: intra += 1
            elif np.array_equal(e.transformation, np.eye(4)): fails.append(k * nf + e.target_node_id)   # compute_rgbd_odometry: success = False -> Identitaet
    raw = o3d.io.read_pose_graph(str(ws / 'scene/global_registration.json')); opt = o3d.io.read_pose_graph(str(ws / 'scene/refined_registration_optimized.json'))
    lc = [(e.source_node_id, e.target_node_id) for e in opt.edges if e.uncertain]
    gap = lambda s, t: float(stamps[min(t * nf, len(stamps) - 1)] - stamps[min((s + 1) * nf, len(stamps)) - 1])
    return {'fragments': len(opt.nodes), 'odometry_failures': len(fails), 'odometry_failed_frames': fails, 'loop_edges_within_fragments': intra,
            'scene_loop_candidates': sum(e.uncertain for e in raw.edges), 'scene_loop_closures': len(lc),
            'scene_loop_closures_over_10s': sum(gap(s, t) > 10 for s, t in lc), 'scene_loops_fragments_gap_s': [[s, t, round(gap(s, t), 2)] for s, t in lc]}


def export(ws, T_bc, stamps, out, tag, cloud):
    L = [l for l in (ws / 'scene/trajectory.log').read_text().splitlines() if l.strip()]
    T = np.array([[[float(x) for x in l.split()] for l in L[k + 1:k + 5]] for k in range(0, len(L), 5)])
    if len(T) != len(stamps): print(f'  WARNUNG: {len(T)} Posen fuer {len(stamps)} Bilder')
    B = T_bc @ T @ np.linalg.inv(T_bc); q = Rotation.from_matrix(B[:, :3, :3]).as_quat()
    with open(out / f'trajectory_{tag}.tum', 'w', newline='\n') as f:
        f.write('# timestamp tx ty tz qx qy qz qw  (Pose von base_link, Welt = base_link beim ersten Bild)\n')
        for t, p, r in zip(stamps, B[:, :3, 3], q): f.write(f'{t:.6f} ' + ' '.join(f'{v:.6f}' for v in (*p, *r)) + '\n')
    if cloud:
        m = o3d.io.read_triangle_mesh(str(ws / 'scene/integrated.ply')); p = o3d.geometry.PointCloud(m.vertices); p.colors = m.vertex_colors
        p.transform(T_bc); p = p.voxel_down_sample(0.02)
        o3d.io.write_point_cloud(str(out / ('pointcloud.ply' if tag == 'full' else f'pointcloud_{tag}.ply')), p)
    return len(T)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', required=True); ap.add_argument('--tag', default='full'); ap.add_argument('--config', default='default')
    ap.add_argument('--sequence', default='cafe1-1'); ap.add_argument('--frames', type=int, default=0, help='nur die ersten N Bilder (0 = alle)')
    ap.add_argument('--no-cloud', action='store_true'); ap.add_argument('--work', help='Arbeitsordner (Standard: <out>/_tmp_<tag>)')
    ap.add_argument('--keep', action='store_true', help='Arbeitsordner behalten'); ap.add_argument('--fragments', help='Arbeitsordner eines frueheren Laufs: dessen Fragmente wiederverwenden')
    a = ap.parse_args()
    if not o3d.__version__.startswith('0.19'): sys.exit(f'Open3D 0.19.0 noetig (gefunden {o3d.__version__}); 0.20.0 lieferte leere Karten.')
    if int(cv2.__version__.split('.')[0]) >= 5: sys.exit('OpenCV < 5 noetig: 5.1 bricht in findEssentialMat ab.')
    cfg = json.loads((HERE / 'configs.json').read_text(encoding='utf-8'))[a.config]; examples, seq = find_examples(), find_sequence(a.sequence)
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); ws = Path(a.work).resolve() if a.work else out / f'_tmp_{a.tag}'
    if ws.exists(): shutil.rmtree(ws)
    log = out / f'slam_{a.tag}.log'; log.unlink(missing_ok=True); data = ws / 'data'; ex = ws / 'examples'
    shutil.copytree(examples / 'reconstruction_system', ex / 'reconstruction_system'); shutil.copy2(examples / 'open3d_example.py', ex)
    if (term := cfg.get('odometry_term')):
        p = ex / 'reconstruction_system/make_fragments.py'; s = p.read_text(encoding='utf-8'); assert 'FromHybridTerm' in s
        p.write_text(s.replace('FromHybridTerm', f'From{term}Term'), encoding='utf-8')
    print(f'== {a.sequence} [{a.config}]: Daten vorbereiten'); t0 = time.perf_counter()
    stamps = prepare(seq, data, a.frames, cfg.get('edge_filter', 0), cfg.get('disparity_offset_per_m', 0)); prep = time.perf_counter() - t0
    conf = {'name': f'{a.sequence} {a.config}', 'path_dataset': str(data), 'path_intrinsic': str(data / 'intrinsic.json'), 'depth_scale': 1000.0, 'depth_min': 0.3,
            'voxel_size': 0.05, 'depth_diff_max': 0.07, 'n_frames_per_fragment': 100, 'n_keyframes_per_n_frame': 5, 'preference_loop_closure_odometry': 0.1,
            'preference_loop_closure_registration': 5.0, 'icp_method': 'color', 'global_registration': 'ransac', 'python_multi_threading': True, **cfg['open3d']}
    cj = ws / 'config.json'; cj.write_text(json.dumps(conf, indent=2)); tm = {}
    if a.fragments: shutil.copytree(Path(a.fragments).resolve() / 'data/fragments', data / 'fragments')
    else: tm['make_fragments_s'] = stage(ex, cj, ['--make'], log)
    tm['register_s'] = stage(ex, cj, ['--register'], log)
    if not cfg.get('scene_loop_closure', True): drop_scene_loops(data, conf, ex)
    tm['refine_s'] = stage(ex, cj, ['--refine'], log)
    if not a.no_cloud: tm['integrate_s'] = stage(ex, cj, ['--integrate'], log)
    n = export(data, T_base_color(seq), stamps, out, a.tag, not a.no_cloud); st = graph_stats(data, conf['n_frames_per_fragment'], stamps); wall = sum(tm.values())
    info = {'method': f'Open3D {o3d.__version__} Reconstruction System (Choi et al. 2015), RGB-D, offline, ohne ROS', 'config': a.config, 'config_note': cfg['note'],
            'parameters': {k: v for k, v in conf.items() if not k.startswith('path') and k != 'name'}, 'edge_filter': cfg.get('edge_filter', 0),
            'disparity_offset_per_m': cfg.get('disparity_offset_per_m', 0), 'odometry_term': cfg.get('odometry_term', 'Hybrid'), 'sequence': a.sequence, 'frames': len(stamps),
            'wall_time_s': round(wall, 1), 'time_per_frame_ms': round(1000 * wall / len(stamps), 1), 'preparation_s': round(prep, 1), 'stages': tm, 'fragments_reused': bool(a.fragments),
            'tracking_losses': st['odometry_failures'] + len(stamps) - n, 'poses': n, 'hardware': f'{cpu_name()}, {os.cpu_count()} Threads | nur CPU', 'os': platform.platform(), **st}
    (out / f'run_info_{a.tag}.json').write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding='utf-8')
    if not a.keep: shutil.rmtree(ws, ignore_errors=True)
    print(json.dumps({k: v for k, v in info.items() if k not in ('parameters', 'odometry_failed_frames')}, indent=2, ensure_ascii=False))


def cpu_name():
    try:
        if os.name == 'nt':
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k: return winreg.QueryValueEx(k, 'ProcessorNameString')[0].strip()
        return re.search(r'model name\s*:\s*(.+)', Path('/proc/cpuinfo').read_text())[1]
    except Exception: return platform.processor() or platform.machine()


if __name__ == '__main__':
    main()
