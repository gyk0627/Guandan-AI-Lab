"""性能测试工具包（GuanDan-Benchmark-v1.zip）的清单与打包结构。

这些测试不碰 92MB 的数据文件：数据/模型是否进包只看 payload 清单，构建用小体积开关验证。
"""

import zipfile

from tools import package_benchmark


def test_payload_carries_the_entry_engines_baseline_and_data():
    files = set(package_benchmark.payload_files(with_data=True, with_model=True))
    for expected in (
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
        "game_engine/game_state.py",
        "players/neural.py",
        "training/train_bc.py",
        "training/self_play.py",
        "evaluation/head_to_head.py",
        "evaluation/benchmark_v1_baseline.json",
        "docs/HARDWARE.md",
        "models/bc_games_20261103_v3.pt",
        "training/data/games_20261103_v3.npz",
    ):
        assert expected in files, expected
    # 不该带进去的：界面、打包/发布脚本、测试、数据采集
    for unwanted in ("interface/index.html", "tools/package_exe.py", "tools/package_benchmark.py",
                     "tests/test_benchmark_cli.py", "replay/game_logger.py"):
        assert unwanted not in files, unwanted


def test_light_payload_drops_the_heavy_files_but_keeps_the_entry():
    files = set(package_benchmark.payload_files(with_data=False, with_model=False))
    assert "training/data/games_20261103_v3.npz" not in files
    assert "models/bc_games_20261103_v3.pt" not in files
    assert "tools/benchmark.py" in files
    assert "evaluation/benchmark_v1_baseline.json" in files


def test_build_writes_a_zip_with_readme_requirements_and_ascii_launcher(workdir):
    out = workdir / "pack.zip"
    result = package_benchmark.build(output=out, with_data=False, with_model=False)
    assert out.exists()
    assert result["size_bytes"] == out.stat().st_size
    assert result["with_data"] is False and result["with_model"] is False

    with zipfile.ZipFile(out) as archive:
        names = set(archive.namelist())
        launcher = archive.read("GuanDan-Benchmark/run_benchmark.bat")
        launcher_sh = archive.read("GuanDan-Benchmark/run_benchmark.sh")
        readme = archive.read("GuanDan-Benchmark/README.md").decode("utf-8")

    assert "GuanDan-Benchmark/tools/benchmark.py" in names
    assert "GuanDan-Benchmark/README.md" in names
    assert "GuanDan-Benchmark/requirements.txt" in names
    assert "GuanDan-Benchmark/run_benchmark.bat" in names
    assert "GuanDan-Benchmark/run_benchmark.sh" in names
    assert "GuanDan-Benchmark/evaluation/benchmark_v1_baseline.json" in names
    # .bat 必须是纯 ASCII + CRLF（LF 的批处理在 cmd 下会被拆错）
    assert b"\r\n" in launcher
    assert all(byte < 128 for byte in launcher)
    # .sh 必须是纯 ASCII + LF（CRLF 的 sh 会报 \r: command not found）
    assert b"\r" not in launcher_sh
    assert all(byte < 128 for byte in launcher_sh)
    assert b"-m venv .venv" in launcher_sh
    assert b"pip install -r requirements.txt" in launcher_sh
    assert b"run --preset standard --compare auto" in launcher_sh
    assert b'run "$@"' in launcher_sh
    # 双击即用：缺 venv 时自己建、自己装依赖；不带参数默认跑 standard 并对比基线；
    # 带 --preset quick 这类选项时自动补上 run 子命令
    assert b"python -m venv .venv" in launcher
    assert b"pip install -r requirements.txt" in launcher
    assert b"run --preset standard --compare auto" in launcher
    assert b"%~dp0" in launcher
    assert b":prepend_run" in launcher
    assert "python -m tools.benchmark" in readme
    assert "quick" in readme and "scaling" in readme
