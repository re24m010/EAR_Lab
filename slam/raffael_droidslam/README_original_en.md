# DROID-SLAM (RGB-D) on OpenLORIS-Scene `cafe1-1`, native Windows + CUDA

Second visual SLAM method in the EAR Lab comparison, next to RTAB-Map. DROID-SLAM [1] is a
learned SLAM: a recurrent network estimates dense optical flow, and differentiable
bundle adjustment turns it into camera poses and depth. Here it runs in **RGB-D mode**, so the
D435i depth is a prior in the bundle adjustment, and the trajectory is therefore metric and not
normalised. Pretrained weights `droid.pth` from the authors are used; there is no fine-tuning.

## Results (full sequence, 1708 frames, 56.9 s)

| Metric (evo, SE(3) aligned, no scale) | DROID-SLAM | RTAB-Map (for comparison) |
|---|---|---|
| APE XY RMSE / max | **0.444 m** / 0.669 m | 0.670 m / 1.078 m |
| RPE translation (Δ 1 m) | 0.162 m | 0.177 m |
| RPE rotation (Δ 1 m) | 0.97° | 1.55° |
| Sim(3) scale | 1.103 | 1.144 |
| Runtime | **93 s** (18.3 frames/s, RTX 4080 SUPER, 4.8 GB VRAM) | 1529 s (CPU) |
| Keyframes | 125 | 1708 graph nodes |

* **Tracking losses.** DROID-SLAM has no "lost" state: every frame gets a pose (coverage 100 %).
* **Scale.** DROID-SLAM uses depth as well and still underestimates the travelled distance by about 10 %. RTAB-Map shows the same effect (1.14).
  So the bias is not specific to one method. It most likely comes from the sensor data (depth or camera calibration of
  this sequence), while wheel odometry matches the ground truth (1.01).
* **Return leg.** Drift accumulates on the return leg here too (APE over time: `evaluation/plots`), but it is smaller
  than for RTAB-Map. DROID-SLAM has no explicit bag-of-words loop closure. Its backend connects frames by
  proximity in the pose graph and runs a global bundle adjustment at the end.

## Folder layout

```text
scripts/
  build.ps1           build: VS environment, CUDA 12.8, lietorch + droid_backends (pip) + JIT workaround
  build_jit.py        Windows workaround, see below
  run.ps1 / run_droid.py   SLAM run: RGB-D pairing, 512x288, base_link conversion, point cloud
  evaluate.ps1        evo metrics + 10 cm slab -> 5 cm occupancy grid (same scripts as RTAB-Map)
  evaluate.py, slice_grid.py, plot_all_trajectories.py   copies from the RTAB-Map folder
DROID-SLAM/           princeton-vl/DROID-SLAM @ 2dfd39f (with Windows patches, see below)
weights/droid.pth     pretrained weights (not in git: tools/download_model.sh or gdown)
results/droid_cafe1-1_full/
  trajectory_tum.txt  all 1708 frames, base_link, TUM
  keyframes_tum.txt   keyframes only
  cloud.ply           sensor depth of the keyframes with DROID poses (<= 3 m, 2 cm voxels, radius filter)
  map/                occupancy grid (own frame + ground-truth frame), 300 dpi figures
  evaluation/         metrics.csv, summary.json, evo/*.zip, plots/
  run_metadata.json   runtime, GPU, VRAM, parameters
```

## Installation (Windows 10/11, NVIDIA GPU ≥ 8 GB, tested on an RTX 4080 SUPER, driver 621)

1. Visual Studio 2022 Build Tools (C++), Git, Python 3.12.
2. CUDA Toolkit **12.8**. The compiler and headers are enough; the driver is not touched:
   ```powershell
   winget install Nvidia.CUDA --version 12.8 --override "-s nvcc_12.8 cudart_12.8 cublas_dev_12.8 cusparse_dev_12.8 cusolver_dev_12.8 curand_dev_12.8 cufft_dev_12.8 nvrtc_dev_12.8 nvtx_12.8 thrust_12.8"
   ```
3. Python environment and source code:
   ```powershell
   git clone --recursive https://github.com/princeton-vl/DROID-SLAM.git   # then apply the patches below
   python -m venv .venv
   .venv\Scripts\python -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128
   .venv\Scripts\python -m pip install torch_scatter -f https://data.pyg.org/whl/torch-2.7.0+cu128.html
   .venv\Scripts\python -m pip install -r requirements.txt ninja
   ```
4. Eigen 3.4.0 (headers only) to `thirdparty_win\eigen-3.4.0`
   (https://gitlab.com/libeigen/eigen/-/archive/3.4.0/eigen-3.4.0.zip).
5. Weights: `.venv\Scripts\gdown 1PpqVt1H4maBa_GbPJp4NwxRsd9jk-elh -O weights\droid.pth`
6. Build (about 30–40 min):
   `powershell -ExecutionPolicy Bypass -File scripts\build.ps1` → it must finish with `[OK] GPU test`.

### Windows patches (the original targets Linux only)

| Problem | Fix |
|---|---|
| The Eigen snapshot bundled with DROID-SLAM cannot be compiled by nvcc+MSVC (`Block::operator=`) | Eigen 3.4.0 via `DROID_EIGEN_DIR` (both `setup.py`) |
| The pip/setuptools-built `lietorch_backends.pyd` crashes on **every** GPU op (access violation); the same sources built with `torch.utils.cpp_extension.load` work | `build_jit.py` rebuilds both extensions that way and replaces the `.pyd` files |
| Compile time | gencode limited to sm_86/sm_89 (RTX 30xx/40xx) |

## Running

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run.ps1              # full sequence, ~1.5 min
powershell -ExecutionPolicy Bypass -File scripts\evaluate.ps1         # metrics + map
powershell -ExecutionPolicy Bypass -File scripts\run.ps1 -Frames 300  # short test
```

## Method details

* Image size 512×288 (848×480 scaled down, multiple of 8), intrinsics scaled accordingly. Depth resized with nearest neighbour.
* Parameters are the defaults of the authors' TUM RGB-D script (`filter_thresh 1.5`, `keyframe_thresh 2.0`,
  `frontend_window 25`, `backend_thresh 20`), synchronous mode.
* Pose conversion `T_world_base = T_bc · T_c0←ci · T_bc⁻¹` with `T_bc` = `trans_matrix.yaml`
  (base_link ← d400_color_optical_frame). The world frame is base_link at the first frame, the same convention as RTAB-Map.
* Point cloud: the D435i depth of the 125 keyframes (decimation 2, ≤ 3 m), transformed with the optimised
  DROID poses, 2 cm voxels, radius filter r = 0.1 m / k = 5. The filters match the RTAB-Map export, so the maps are
  comparable. The dense DROID depth is not used.

## References

[1] Z. Teed and J. Deng, "DROID-SLAM: Deep Visual SLAM for Monocular, Stereo, and RGB-D Cameras,"
*Advances in Neural Information Processing Systems (NeurIPS)*, 2021.

[2] X. Shi et al., "Are We Ready for Service Robots? The OpenLORIS-Scene Datasets for Lifelong SLAM," ICRA 2020.
