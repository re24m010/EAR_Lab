#!/usr/bin/env python3
"""Windows workaround: (re)build DROID-SLAM's CUDA extensions with torch's JIT builder.

The setuptools/pip build of lietorch_backends compiles and imports on Windows, but every
GPU op crashes with an access violation.  The very same sources built with
torch.utils.cpp_extension.load() work, so this script builds `lietorch_backends` and
`droid_backends` that way (Eigen 3.4.0, sm_86/sm_89) and copies the resulting .pyd files
over the pip-built ones.  Run inside the VS x64 + CUDA environment (scripts/build.ps1 does that).
"""
import shutil, site, sys
from pathlib import Path
import torch
from torch.utils.cpp_extension import load

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'DROID-SLAM'
EIGEN = ROOT / 'thirdparty_win' / 'eigen-3.4.0'
OUT = ROOT / 'build_jit'
SITE = Path(site.getsitepackages()[-1])
LT = SRC / 'thirdparty' / 'lietorch' / 'lietorch'

specs = {
    'lietorch_backends': dict(
        sources=[LT / 'src/lietorch.cpp', LT / 'src/lietorch_gpu.cu', LT / 'src/lietorch_cpu.cpp'],
        includes=[LT / 'include', EIGEN], dest=SITE),
    'droid_backends': dict(
        sources=[SRC / 'src/droid.cpp', SRC / 'src/droid_kernels.cu',
                 SRC / 'src/correlation_kernels.cu', SRC / 'src/altcorr_kernel.cu'],
        includes=[EIGEN], dest=SRC),
}
names = sys.argv[1:] or list(specs)
for name in names:
    sp = specs[name]
    bdir = OUT / name; bdir.mkdir(parents=True, exist_ok=True)
    print(f'[JIT] building {name} ...', flush=True)
    load(name, sources=[str(s) for s in sp['sources']], extra_include_paths=[str(i) for i in sp['includes']],
         extra_cflags=['/O2'], extra_cuda_cflags=['-O3'], build_directory=str(bdir), verbose=False)
    pyd = bdir / f'{name}.pyd'
    for old in sp['dest'].glob(f'{name}*.pyd'):
        old.unlink()
    shutil.copy2(pyd, sp['dest'] / f'{name}.pyd')
    print(f'[JIT] installed {sp["dest"] / (name + ".pyd")}', flush=True)
