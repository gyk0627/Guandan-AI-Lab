"""把性能测试工具打成一个独立包：GuanDan-Benchmark-v1.zip。

包内只放「跑测试需要的代码」：tools 的测试入口与实现模块、game_engine / players / training /
evaluation（players/neural.py 会 import evaluation.head_to_head）、基线 JSON、一份硬件验收文档，
以及（默认）那份 5000 局数据与 v3 模型——这样 `run --preset standard`、`scaling` 都能开箱即跑。

用法：
    python -m tools.package_benchmark                      # 输出 dist/GuanDan-Benchmark-v1.zip
    python -m tools.package_benchmark --no-data            # 不打包 92MB 的 npz（quick 仍可用）
    python -m tools.package_benchmark --no-model           # 不打包 0.7MB 的模型（scaling 需加 --seats）
    python -m tools.package_benchmark --out <zip 路径>     # 输出到别处（比如工作区根目录）
"""

from __future__ import annotations

import argparse
import shutil
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
VERSION = "v1"
PACKAGE_NAME = "GuanDan-Benchmark"
DEFAULT_OUT = REPO / "dist" / f"{PACKAGE_NAME}-{VERSION}.zip"
STAGING = REPO / ".test_tmp" / "benchmark_pkg"

# tools 里属于「测试工具」的文件（不含打包/发布/界面/数据采集脚本）
TOOL_FILES = [
    "tools/benchmark.py",
    "tools/benchmark_suite.py",
    "tools/scaling_test.py",
    "tools/roofline_probe.py",
    "tools/dataloading_test.py",
    "tools/batch_ablation.py",
    "tools/train_speed.py",
    "tools/gpu_metrics.py",
    "tools/resource_sampler.py",
    "tools/_sampler.ps1",
    "tools/_gpu_engine.ps1",
]

# 其它需要原样带走的源码目录
SOURCE_DIRS = ["game_engine", "players", "training"]
EVALUATION_FILES = ["evaluation/head_to_head.py", "evaluation/benchmark_v1_baseline.json"]
DOC_FILES = ["docs/HARDWARE.md"]

MODEL_FILE = "models/bc_games_20261103_v3.pt"
DATA_FILE = "training/data/games_20261103_v3.npz"

REQUIREMENTS = """# 运行性能测试工具包需要的东西
numpy
torch
# 可选：Linux 下采 CPU 占用/内存更准；没有它 resource_sampler 会退回到读 /proc
psutil
"""

LAUNCHER = r"""@echo off
rem GuanDan Benchmark: measure this machine (CPU sim, GPU inference, training, export, pipeline).
rem Double-click to run. Extra args are passed through, e.g.:
rem   run_benchmark.bat --preset quick
rem   run_benchmark.bat --preset standard --compare auto
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [setup] No .venv found here. Creating one with the system Python...
  where python >nul 2>nul
  if errorlevel 1 (
    echo [ERROR] Python not found in PATH. Install Python 3.13 first: https://www.python.org/downloads/
    pause
    exit /b 1
  )
  python -m venv .venv
  if errorlevel 1 (
    echo [ERROR] Could not create .venv. Is Python 3.13 installed correctly?
    if exist ".venv" rmdir /s /q ".venv"
    pause
    exit /b 1
  )
  echo [setup] Installing numpy and torch into .venv, first time may take a few minutes...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo [ERROR] pip install failed. Check network or proxy, then run this bat again.
    echo [HINT] For a GPU torch build on Windows, see https://pytorch.org/get-started/locally/
    if exist ".venv" rmdir /s /q ".venv"
    pause
    exit /b 1
  )
)

rem no args: run the standard suite and compare with the baseline
if "%~1"=="" goto :default

rem first arg starts with '-': treat everything as options to "run"
set "FIRST=%~1"
if "%FIRST:~0,1%"=="-" goto :prepend_run
goto :passthrough

:default
".venv\Scripts\python.exe" -X utf8 -u -m tools.benchmark run --preset standard --compare auto
goto :done

:prepend_run
".venv\Scripts\python.exe" -X utf8 -u -m tools.benchmark run %*
goto :done

:passthrough
".venv\Scripts\python.exe" -X utf8 -u -m tools.benchmark %*
goto :done

:done
echo.
echo Done. Press any key to close.
pause
"""

LAUNCHER_SH = """#!/bin/sh
# GuanDan Benchmark: measure this machine (CPU sim, GPU inference, training, export, pipeline).
# Usage:
#   bash run_benchmark.sh                         # first run builds .venv, then standard suite + compare
#   bash run_benchmark.sh --preset quick          # 20-second smoke test
#   bash run_benchmark.sh scaling --configs 1,2,4,7,14,28,56,112 --games 60
#   bash run_benchmark.sh list
set -e
cd "$(dirname "$0")"

VENV_PY=".venv/bin/python"
[ -f "$VENV_PY" ] || VENV_PY=".venv/Scripts/python.exe"

if [ ! -f "$VENV_PY" ]; then
  echo "[setup] No .venv found here. Creating one with the system Python..."
  BASE_PY=""
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "import sys; assert sys.version_info >= (3, 10)" >/dev/null 2>&1; then
      BASE_PY="$candidate"
      break
    fi
  done
  if [ -z "$BASE_PY" ]; then
    echo "[ERROR] python3 (3.10+) not found. Install it first: sudo apt install python3 python3-venv python3-pip"
    exit 1
  fi
  if ! "$BASE_PY" -m venv .venv; then
    echo "[ERROR] Could not create .venv. On Ubuntu you may need: sudo apt install python3-venv"
    rm -rf .venv
    exit 1
  fi
  VENV_PY=".venv/bin/python"
  [ -f "$VENV_PY" ] || VENV_PY=".venv/Scripts/python.exe"
  echo "[setup] Installing numpy and torch into .venv, first time may take a few minutes..."
  "$VENV_PY" -m pip install --upgrade pip >/dev/null 2>&1 || true
  if ! "$VENV_PY" -m pip install -r requirements.txt; then
    echo "[ERROR] pip install failed. Check network or proxy, then run this script again."
    echo "[HINT] Old GPUs (V100/P100, sm_70/sm_60) need a matching torch build; see README section 6."
    rm -rf .venv
    exit 1
  fi
fi

if [ "$#" -eq 0 ]; then
  exec "$VENV_PY" -X utf8 -u -m tools.benchmark run --preset standard --compare auto
fi
case "$1" in
  -*) exec "$VENV_PY" -X utf8 -u -m tools.benchmark run "$@" ;;
  *)  exec "$VENV_PY" -X utf8 -u -m tools.benchmark "$@" ;;
esac
"""

README = """# GuanDan Benchmark 测试工具包（v1）

这是 GuanDan AI Lab 的「机器性能测试」独立包：把仓库里 `tools/benchmark.py` 那套测试入口
连同它依赖的引擎代码、数据集和模型打在一起，拷到任意一台机器上就能跑，不需要克隆整个仓库。

## 一、里面有什么

| 路径 | 内容 |
|---|---|
| `tools/` | 统一入口 `benchmark.py` + 实现模块（`benchmark_suite.py` / `scaling_test.py` / `roofline_probe.py` / `dataloading_test.py` / `batch_ablation.py` / `train_speed.py`）+ 采样辅助 |
| `game_engine/`、`players/`、`training/`、`evaluation/` | 跑测试需要的规则引擎、策略、训练/导出代码（没有界面、exe、测试套件） |
| `training/data/games_20261103_v3.npz` | 5000 局 / 478,895 条决策的离线数据（`--no-data` 打包时没有） |
| `models/bc_games_20261103_v3.pt` | v3 行为克隆模型（`--no-model` 打包时没有；`scaling` 默认用它） |
| `evaluation/benchmark_v1_baseline.json` | 2026-11-03 笔记本 v1 基线，用于 `--compare` |
| `docs/HARDWARE.md` | 硬件验收流程与判据（含 56 核服务器的档位） |

## 二、怎么跑

Linux / Ubuntu 服务器（推荐，最简单的是一条命令）：

```bash
bash run_benchmark.sh                    # 第一次自动建 .venv 并装依赖，然后跑 standard + 对比基线（约 3 分钟）
bash run_benchmark.sh --preset quick     # 20 秒体检：CPU 模拟 + GPU 推理
bash run_benchmark.sh list               # 列出全部预设与子命令
bash run_benchmark.sh scaling --configs 1,2,4,7,14,28,56,112 --games 60
bash run_benchmark.sh roofline
```

等价的手动步骤（不想用脚本时）：

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt          # numpy + torch + psutil；V100 等老卡先看第六节
python -m tools.benchmark list
python -m tools.benchmark run --preset quick
python -m tools.benchmark run --preset standard --compare auto
python -m tools.benchmark scaling --configs 1,2,4,7,14,28,56,112 --games 60
python -m tools.benchmark roofline
```

Windows：**双击 `run_benchmark.bat` 就行**——第一次它会自动用系统 Python 建 `.venv`、装 `requirements.txt`（numpy + torch，可能要几分钟），之后直接跑。
不带参数时默认跑 `run --preset standard --compare auto`（约 3 分钟，算完自动和基线对比）；
想跑别的就带参数：`run_benchmark.bat --preset quick`、`run_benchmark.bat scaling --configs 1,2,4,7,14,28,56,112 --games 60`。
前提是这台机器上装有 Python 3.10+（推荐 3.13；Ubuntu 24.04 自带的 3.12 也可）且命令 `python` 可用；没有的话先装：https://www.python.org/downloads/

## 三、预设与子命令

- `run --preset quick|standard|full|custom`：quick=CPU+推理（20 秒）；standard=五项全跑（约 3 分钟）；
  full=五项、更大样本（约 10 分钟，给买/租机器用）；custom 要再给 `--modules`。
- `compare <当前报告> <基线报告>`：逐项对比，`--compare auto` 默认比 `evaluation/benchmark_v1_baseline.json`；
  判定规则：变化 ≥10% 才说「更快/变慢」，±10% 内一律「持平」。
- `scaling`：多进程自我对弈（1/2/4/7/14/28/56/112），找并行拐点。
- `roofline`：GEMM TFLOPS、拷贝带宽、脊点与训练步的算力/带宽利用率。
- `dataloading`：组批并行 vs 同步，判断数据准备是否卡 GPU。
- `batch`：batch 大小消融（吞吐 vs 短程一致率）。
- `train-profile`：真跑 N 轮训练，逐轮拆 数据准备 / GPU 计算 / 显存峰值。
- `list`：列出预设与子命令。

## 四、数据与模型说明

- 默认包已内置 `training/data/games_20261103_v3.npz` 与 `models/bc_games_20261103_v3.pt`，
  `standard` / `scaling` / `roofline` 等开箱即跑。
- 如果拿到的是 `--no-data` 的轻量包：`run --preset quick` 仍可用；`train` / `batch` / `roofline` /
  `dataloading` / `train-profile` 需要 `training/data/*.npz`（从仓库复制一份，或用
  `python -m training.collect_data` + `python -m training.export_dataset` 现采）。
- `--no-model` 的包：`scaling` 加 `--seats heuristic,heuristic,heuristic,heuristic` 测纯 CPU 扩展性，
  或把 `.pt` 放进 `models/`。

## 五、注意

- 资源采样：Windows 用 `tools/_sampler.ps1`；Linux 自动走 `tools/resource_sampler.py`（`/proc` + `nvidia-smi`）。
- 报告与临时文件写在 `evaluation/`、`.test_tmp/`，可随时删。
- 基线是笔记本（18 逻辑核 + RTX 5060 Laptop 8GB）2026-11-03 的数，跨机器比只作量级参考；
  判定请按 `docs/HARDWARE.md` 的判据来。
- 本包不含 interface/（人机对战界面、exe）、`replay/`、测试套件与自对弈大文件。

## 六、老显卡（V100 / P100，sm_70 / sm_60）注意

新版 PyTorch 的官方轮子已经不带老架构：本机实测 `torch 2.11.0+cu128` 的 `torch.cuda.get_arch_list()` 是
`['sm_75','sm_80','sm_86','sm_90','sm_100','sm_120']`，**没有 `sm_70`（V100）也没有 `sm_60`（P100）**；
直接 `pip install torch` 装到最新版，跑推理会报 `no kernel image is available for execution on the device`。

8×V100 的机器请**先单独装带 sm_70 的 torch**，再跑脚本（`requirements.txt` 里的 `torch` 已满足，不会被升级）：

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu126
python3 -c "import torch; print(torch.__version__, torch.cuda.get_arch_list())"   # 输出里必须出现 sm_70
```

确认有 `sm_70` 之后，再 `bash run_benchmark.sh`（或手动 `pip install -r requirements.txt` 跳过已装的 torch）。
"""


def source_files() -> list[str]:
    """需要原样复制的仓库相对路径（不含数据/模型）。"""
    files = list(TOOL_FILES) + list(EVALUATION_FILES) + list(DOC_FILES)
    for directory in SOURCE_DIRS:
        files.extend(sorted(path.relative_to(REPO).as_posix() for path in (REPO / directory).glob("*.py")))
    return files


def payload_files(with_data: bool = True, with_model: bool = True) -> list[str]:
    """包内全部文件（仓库相对路径，含 README/requirements/launcher 四个生成物）。"""
    files = source_files()
    if with_model:
        files.append(MODEL_FILE)
    if with_data:
        files.append(DATA_FILE)
    return files


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_launcher(path: Path) -> None:
    """Windows 批处理：必须是 CRLF + 纯 ASCII（LF 的 .bat 在 cmd 下会被拆错）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="ascii", newline="\r\n") as handle:
        handle.write(LAUNCHER)


def _write_shell_launcher(path: Path) -> None:
    """Linux/macOS 启动脚本：LF + 纯 ASCII（CRLF 的 sh 会报 `\r: command not found`）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="ascii", newline="\n") as handle:
        handle.write(LAUNCHER_SH)


def build(output: Path = DEFAULT_OUT, with_data: bool = True, with_model: bool = True, keep: bool = False) -> dict:
    """生成独立包 zip，返回构建结果摘要。"""
    output = Path(output)
    staging = STAGING / PACKAGE_NAME
    output.parent.mkdir(parents=True, exist_ok=True)

    if STAGING.exists():
        shutil.rmtree(STAGING)
    staging.mkdir(parents=True)

    copied = 0
    missing = []
    for relative in payload_files(with_data=with_data, with_model=with_model):
        source = REPO / relative
        if not source.is_file():
            missing.append(relative)
            continue
        target = staging / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied += 1

    if missing:
        raise SystemExit("缺少文件，无法打包：\n  " + "\n  ".join(missing))

    _write_text(staging / "README.md", README)
    _write_text(staging / "requirements.txt", REQUIREMENTS)
    _write_launcher(staging / "run_benchmark.bat")
    _write_shell_launcher(staging / "run_benchmark.sh")

    generated = {"README.md", "requirements.txt", "run_benchmark.bat", "run_benchmark.sh"}
    entries = sorted(
        path.relative_to(staging).as_posix()
        for path in staging.rglob("*")
        if path.is_file()
    )

    if output.exists():
        output.unlink()

    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for relative in entries:
            archive.write(staging / relative, f"{PACKAGE_NAME}/{relative}")

    if not keep:
        shutil.rmtree(STAGING, ignore_errors=True)

    return {
        "path": str(output),
        "size_bytes": output.stat().st_size,
        "files": len(entries),
        "generated": sorted(generated),
        "with_data": with_data,
        "with_model": with_model,
    }


def describe(result: dict) -> str:
    megabytes = result["size_bytes"] / 1024 / 1024
    return (
        f"已生成 {result['path']}\n"
        f"  大小：{megabytes:.1f} MB（{result['size_bytes']} 字节）\n"
        f"  文件：{result['files']} 个（含数据={result['with_data']}，含模型={result['with_model']}）"
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="打包性能测试工具（GuanDan-Benchmark）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 zip 路径")
    parser.add_argument("--no-data", action="store_true", help="不打包 training/data/*.npz（约 92MB）")
    parser.add_argument("--no-model", action="store_true", help="不打包 models/*.pt（约 0.7MB）")
    parser.add_argument("--keep", action="store_true", help="保留解包好的临时目录（调试用）")
    args = parser.parse_args(argv)

    result = build(
        output=Path(args.out),
        with_data=not args.no_data,
        with_model=not args.no_model,
        keep=args.keep,
    )
    print(describe(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
