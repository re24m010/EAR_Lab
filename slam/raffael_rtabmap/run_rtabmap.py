#!/usr/bin/env python3
"""RTAB-Map (RGB-D) auf OpenLORIS-Scene unter Windows ohne ROS ausfuehren.

Ein Aufruf = ein Lauf:  Daten vorbereiten (Hardlinks) -> rtabmap-rgbd_dataset -> Trajektorie
und Punktwolke exportieren -> Kennzahlen aus Log und Datenbank lesen -> run_info.json.

Beispiele
  python slam/raffael_rtabmap/run_rtabmap.py --out results/raffael_rtabmap --tag full
  python slam/raffael_rtabmap/run_rtabmap.py --out results/raffael_rtabmap --tag 300 --frames 300
  python slam/raffael_rtabmap/run_rtabmap.py --out experiments/noloop/run1 --config noloop --no-cloud

Die Konfigurationen stehen in configs.json; jede enthaelt nur Abweichungen von den
RTAB-Map-Standardwerten.
"""
import argparse, json, os, platform, shutil, sqlite3, struct, subprocess, sys, time, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from data.openloris import find_sequence, read_index, T_base_color   # noqa: E402

BIN_CANDIDATES = [os.environ.get('RTABMAP_BIN', ''), str(ROOT / 'RTABMap_OpenLORIS_VSCode/build/bin')]


def find_bin():
    for b in BIN_CANDIDATES:
        if b and (Path(b) / 'rtabmap-rgbd_dataset.exe').exists():
            return Path(b)
    sys.exit('rtabmap-rgbd_dataset.exe nicht gefunden: Umgebungsvariable RTABMAP_BIN setzen (siehe README).')


def big_stack(binp, name, mb=64):
    """Kopie der EXE mit groesserer Stack-Reserve im PE-Header. Unter Windows sind 1 MB Standard (Linux: 8 MB);
    mit Zwischenknoten (> 1000 Graphknoten) bricht RTAB-Map sonst beim Graph-Export mit 0xC00000FD ab."""
    dst = binp / f'{name}_stack{mb}m.exe'
    if not dst.exists():
        b = bytearray((binp / f'{name}.exe').read_bytes())
        pe = struct.unpack_from('<I', b, 0x3C)[0]
        assert b[pe:pe + 4] == b'PE\0\0' and struct.unpack_from('<H', b, pe + 24)[0] == 0x20B   # PE32+
        struct.pack_into('<Q', b, pe + 24 + 72, mb * 1024 * 1024)
        dst.write_bytes(b)
    return dst


def link(src, dst):
    if not dst.exists():
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)


def prepare(seq_dir, disparity_offset):
    """rgb_sync/depth_sync im Layout des rgbd_dataset-Werkzeugs. disparity_offset a [1/m]:
    1/Z_korr = 1/Z_mess - a  (0 = Originaltiefe, dann nur Hardlinks)."""
    name = seq_dir.name + (f'_corr{disparity_offset:.4f}' if disparity_offset else '')
    final = ROOT / 'data/prepared' / name
    out = final.with_name(f'{name}.tmp{os.getpid()}')      # erst fertig bauen, dann atomar umbenennen (parallele Laeufe)
    rgb, depth = read_index(seq_dir / 'color.txt'), read_index(seq_dir / 'aligned_depth.txt')
    td = np.array([d[0] for d in depth])
    pairs = []
    for t, f in rgb:
        k = int(np.argmin(np.abs(td - t)))
        if abs(td[k] - t) <= 0.02:
            pairs.append((t, f, depth[k][1]))
    done = out / 'pairs.json'
    if not (final / 'pairs.json').exists():
        (out / 'rgb_sync').mkdir(parents=True, exist_ok=True); (out / 'depth_sync').mkdir(exist_ok=True)

        def one(p):
            t, f, d = p
            link(seq_dir / f, out / 'rgb_sync' / f'{t:.6f}.png')
            dst = out / 'depth_sync' / f'{t:.6f}.png'
            if not disparity_offset:
                return link(seq_dir / d, dst)
            z = cv2.imread(str(seq_dir / d), cv2.IMREAD_UNCHANGED).astype(np.float32) / 1000.0
            den = 1.0 - disparity_offset * z
            zc = np.where((z > 0) & (den > 0.2), z / np.maximum(den, 0.2), 0.0)
            cv2.imwrite(str(dst), np.clip(zc * 1000.0 + 0.5, 0, 65535).astype(np.uint16))
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(one, pairs))
        link(seq_dir / 'groundtruth.txt', out / 'groundtruth.txt')
        np.savetxt(out / 'T_base_color.txt', T_base_color(seq_dir)[:3], fmt='%.12g')
        done.write_text(json.dumps({'pairs': len(pairs), 'disparity_offset_per_m': disparity_offset}))
        try:
            out.rename(final)
        except OSError:                                     # ein paralleler Lauf war schneller
            shutil.rmtree(out, ignore_errors=True)
    return final, len(pairs)


def run(cmd, log, cwd=None):
    with open(log, 'w', encoding='utf-8', errors='replace') as f:
        return subprocess.run([str(c) for c in cmd], stdout=f, stderr=subprocess.STDOUT, cwd=cwd).returncode


def tool_poses_to_base_link(src, dst):
    """rgbd_dataset schreibt alle optimierten Posen (auch Zwischenknoten) im "RGBD-SLAM motion capture"-Format 1,
    d. h. Welt- und Koerperachsen sind in Kamerakonvention gedreht (rtabmap: Graph.cpp, exportPoses).
    Hier wird diese Drehung exakt rueckgaengig gemacht: P_base = t1 * t2 * P_datei * t2^-1."""
    t1 = np.array([[0, 0, 1.], [0, -1, 0], [1, 0, 0]]); t2 = np.array([[0, 0, 1.], [-1, 0, 0], [0, -1, 0]])
    d = np.loadtxt(src, comments='#')
    R = t1 @ t2 @ Rotation.from_quat(d[:, 4:8]).as_matrix() @ t2.T
    p = d[:, 1:4] @ (t1 @ t2).T
    q = Rotation.from_matrix(R).as_quat()
    with open(dst, 'w') as f:
        f.write('# timestamp tx ty tz qx qy qz qw  (Pose von base_link, Welt = base_link beim ersten Frame)\n')
        for t, a, b in zip(d[:, 0], p, q):
            f.write(f'{t:.6f} ' + ' '.join(f'{v:.6f}' for v in (*a, *b)) + '\n')
    return len(d)


def parse_stats(con):
    """Statistik je Frame aus der Datenbank (die Konsolenausgabe verliert am Prozessende den letzten Puffer)."""
    rows = []
    for sid, blob in con.execute('SELECT id, data FROM Statistics ORDER BY id'):
        txt = zlib.decompressobj().decompress(blob).decode('ascii', 'ignore').strip('\0')
        d = {}
        for item in txt.split(';'):
            k, _, v = item.rpartition(':')
            try:
                d[k.strip('/ ')] = float(v.replace(',', '.'))
            except ValueError:
                pass
        rows.append(d)
    get = lambda k: np.array([r.get(k, np.nan) for r in rows])
    inl, odo, slam = get('Odometry/Inliers'), get('Odometry/TotalTime/ms'), get('Timing/Total/ms')
    proc = slam[np.isfinite(slam)]
    return {'frames_logged': len(rows), 'inliers_median': float(np.nanmedian(inl[1:])), 'inliers_min': float(np.nanmin(inl[1:])),
            'odometry_ms_mean': round(float(np.nanmean(odo)), 2),
            'odometry_ms_std': round(float(np.nanstd(odo)), 2),
            'mapping_ms_mean_per_update': round(float(proc.mean()), 2) if len(proc) else None,
            'mapping_ms_max': round(float(proc.max()), 2) if len(proc) else None,
            'odometry_keyframes': int(np.nansum(get('Odometry/KeyFrameAdded')))}


def parse_db(db):
    con = sqlite3.connect(f'file:{db.as_posix()}?mode=ro', uri=True)
    n, nk, nm = con.execute('SELECT COUNT(*), SUM(weight>=0), COUNT(DISTINCT map_id) FROM Node').fetchone()
    lc = con.execute('SELECT l.from_id,l.to_id,l.type,a.stamp,b.stamp FROM Link l JOIN Node a ON a.id=l.from_id '
                     'JOIN Node b ON b.id=l.to_id WHERE l.type IN (1,2,3)').fetchall()
    st = parse_stats(con); con.close()
    uniq = {(min(a, b), max(a, b), t): (sa, sb) for a, b, t, sa, sb in lc}      # jeder Link steht evtl. doppelt in der DB
    cnt = lambda t: sum(1 for k in uniq if k[2] == t)
    return {'nodes_total': n, 'nodes_keyframes': nk, 'odometry_resets': nm - 1, **st,
            'loop_closures_global': cnt(1), 'loop_closures_local_space': cnt(2), 'loop_closures_local_time': cnt(3),
            'loop_links_type_t1_t2': [[k[2], round(v[0], 3), round(v[1], 3)] for k, v in uniq.items()]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', required=True)
    ap.add_argument('--tag', default='full', help='Suffix der Ausgabedateien (trajectory_<tag>.tum)')
    ap.add_argument('--config', default='default', help='Name in configs.json')
    ap.add_argument('--sequence', default='cafe1-1')
    ap.add_argument('--frames', type=int, default=0, help='nur die ersten N Frames (0 = alle)')
    ap.add_argument('--no-cloud', action='store_true')
    ap.add_argument('--keep-db', action='store_true')
    a = ap.parse_args()
    cfg = json.loads((HERE / 'configs.json').read_text(encoding='utf-8'))[a.config]
    params, offset = dict(cfg['parameters']), cfg.get('disparity_offset_per_m', 0.0)
    binp, seq = find_bin(), find_sequence(a.sequence)
    data, n = prepare(seq, offset)
    n = min(n, a.frames) if a.frames else n
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    tmp = out / f'_tmp_{a.tag}'; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
    log = out / f'slam_{a.tag}.log'
    cmd = [big_stack(binp, 'rtabmap-rgbd_dataset'), '--max_frames', a.frames, '--max_time_diff', '0.03',
           '--openloris_local_transform', data / 'T_base_color.txt', '--output', tmp, '--output_name', 'rtabmap']
    for k, v in params.items():
        cmd += [f'--{k}', v]
    t0 = time.perf_counter(); rc = run(cmd + [data], log); wall = time.perf_counter() - t0
    db = tmp / 'rtabmap.db'
    if rc or not (tmp / 'rtabmap_poses.txt').exists():
        sys.exit(f'RTAB-Map fehlgeschlagen (Code {rc:#x}), siehe {log}')
    n_poses = tool_poses_to_base_link(tmp / 'rtabmap_poses.txt', out / f'trajectory_{a.tag}.tum')
    exp = big_stack(binp, 'rtabmap-export')
    if not a.no_cloud:
        if run([exp, '--cloud', '--opt', 2, '--max_range', 3, '--decimation', 2, '--voxel', 0.02, '--noise_radius', 0.1,
                '--noise_k', 5, '--output', 'cloud', '--output_dir', tmp, db], tmp / 'exp2.log'):
            sys.exit('Punktwolken-Export fehlgeschlagen')
        shutil.copy(tmp / 'cloud_cloud.ply', out / ('pointcloud.ply' if a.tag == 'full' else f'pointcloud_{a.tag}.ply'))
    # Frames ohne gueltige Odometrie legt RTAB-Map NICHT in der Datenbank ab -> Verlust = Frames ohne Pose
    info = {'method': 'RTAB-Map 0.25.1 (RGB-D, standalone, ohne ROS)', 'config': a.config, 'config_note': cfg['note'],
            'parameters_non_default': params, 'disparity_offset_per_m': offset, 'sequence': a.sequence, 'frames': n,
            'wall_time_s': round(wall, 2), 'time_per_frame_ms': round(1000 * wall / n, 2),
            'tracking_losses': n - n_poses, 'hardware': f'{platform.processor()} | nur CPU', 'os': platform.platform(), 'poses': n_poses, **parse_db(db)}
    (out / f'run_info_{a.tag}.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    if a.keep_db:
        shutil.move(str(db), out / f'rtabmap_{a.tag}.db')
    shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({k: v for k, v in info.items() if k != 'loop_links_type_t1_t2'}, indent=2))


if __name__ == '__main__':
    main()
