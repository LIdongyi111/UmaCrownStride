"""UmaAi (UAF) 端到端训练与导出流水线：Selfplay → PyTorch 训练 → ONNX 导出 → 可选部署与回归验证。

用法示例：
  # 冒烟闭环（无 C++ 自编译时自动基于真实样例/合成特征验证 训练→ONNX导出→UmaAi推理）
  python tools/train_pipeline.py --smoke

  # 使用自编译 UmaSelfplay.exe 生成数据 → 训练 → 导出 ONNX → 部署到 runtime/umaai_bin/db/model.onnx
  python tools/train_pipeline.py --selfplay --max-files 4 --samples-per-file 128 --steps 200 --deploy

  # 仅对已有数据目录训练并导出
  python tools/train_pipeline.py --data F:\\UmaAuto\\runtime\\selfplay\\run1 --steps 1000 --savename my_uaf_v1
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import umaai  # noqa: E402

TRAIN_DIR = ROOT / "umaai_src" / "training"
TRAIN_PY = ROOT / ".venv-train" / "Scripts" / "python.exe"
BIN_DIR = ROOT / "runtime" / "umaai_bin"
SELFPLAY_EXE = BIN_DIR / "UmaSelfplay.exe"


def _train_python() -> Path:
    if TRAIN_PY.exists():
        return TRAIN_PY
    raise FileNotFoundError(
        f"未找到训练虚拟环境：{TRAIN_PY}\n"
        "请先创建 .venv-train 并安装 PyTorch cu128 与 requirements-train.txt。"
    )


def _run(cmd: list[str], cwd: Path) -> None:
    print(f"[cmd] ({cwd}) {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=str(cwd))
    if proc.returncode != 0:
        raise RuntimeError(f"命令执行失败 (rc={proc.returncode}): {' '.join(cmd)}")


def _make_smoke_npz(py: Path, out_npz: Path, n_samples: int = 64) -> Path:
    out_npz.parent.mkdir(parents=True, exist_ok=True)
    code = (
        "import numpy as np; "
        f"x = np.random.randn({n_samples}, 1121).astype(np.float32); "
        f"p = np.random.dirichlet(np.ones(53), size={n_samples}).astype(np.float32); "
        f"v = np.column_stack([np.full({n_samples}, 38000.0), np.zeros({n_samples}), np.full({n_samples}, 38000.0)]).astype(np.float32); "
        "label = np.concatenate([p, v], axis=1); "
        f"np.savez({str(out_npz)!r}, x=x, label=label); "
        "print('[smoke] generated synthetic npz:', x.shape, label.shape)"
    )
    _run([str(py), "-c", code], cwd=ROOT)
    return out_npz


def run_selfplay(
    out_dir: Path,
    *,
    threads: int,
    max_files: int,
    samples_per_file: int,
    search_n: int,
    max_depth_full_prob: float = 1.0,
    card_rand_type: int = 2,
    fixed_uma_id: int = 0,
    fixed_uma_stars: int = 5,
    fixed_cards: list[int] | None = None,
    fixed_blue: list[int] | None = None,
) -> Path:
    if not SELFPLAY_EXE.exists():
        raise FileNotFoundError(
            f"未找到 {SELFPLAY_EXE}。请先运行 tools/build_umaai.ps1 编译 UmaSelfplay.exe。"
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    sp_cfg = BIN_DIR / "selfplayConfig.json"
    cfg: dict[str, object] = {
        "threadNum": threads,
        "threadNumInner": 1,
        "maxFileNum": max_files,
        "sampleNumEachFile": samples_per_file,
        "modelPath": "./db/model.onnx",
        "batchsize": min(256, max(16, search_n)),
        "exportDataDir": str(out_dir.resolve()),
        "searchN": search_n,
        "searchGroupSize": min(1024, search_n),
        "searchCpuct": 1.0,
        "policyDelta": 100.0,
        "maxDepth_fullProb": max_depth_full_prob,
        "cardRandType": card_rand_type,
    }
    if card_rand_type == 0:
        if fixed_uma_id and int(fixed_uma_id) > 0:
            cfg["fixedUmaId"] = int(fixed_uma_id)
        if 1 <= int(fixed_uma_stars) <= 5:
            cfg["fixedUmaStars"] = int(fixed_uma_stars)
        if isinstance(fixed_cards, list) and len(fixed_cards) == 6 and all(int(x) > 0 for x in fixed_cards):
            cfg["fixedCards"] = [int(x) for x in fixed_cards]
        if isinstance(fixed_blue, list) and len(fixed_blue) == 5:
            cfg["fixedZhongmaBlue"] = [max(0, min(18, int(x))) for x in fixed_blue]
    sp_cfg.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[selfplay] 写入配置 → {sp_cfg}")
    _run([str(SELFPLAY_EXE)], cwd=BIN_DIR)
    npz_files = list(out_dir.glob("*.npz"))
    if not npz_files:
        raise RuntimeError(f"Selfplay 结束但未在 {out_dir} 生成任何 .npz 文件")
    print(f"[selfplay] 已生成 {len(npz_files)} 个 .npz 文件 → {out_dir}")
    return out_dir


def verify_with_umaai(onnx_path: Path, state_path: Path | None = None) -> None:
    """用 UmaAi.exe 对导出的 model.onnx 做真实推理冒烟（使用临时副本目录，不破坏现有目录）。"""
    rt = umaai.resolve_runtime()
    src_engine = BIN_DIR if (BIN_DIR / "UmaAi.exe").exists() else rt["uma_dir"]
    if not (src_engine / "UmaAi.exe").exists():
        print(f"[warn] 未找到 UmaAi.exe（{src_engine}），跳过引擎推理校验")
        return

    sample_state = state_path
    if sample_state is None:
        for cand in (ROOT / "runtime" / "state.json", umaai.DEFAULT_UMA_DIR / "thisTurn.json"):
            if cand.exists():
                sample_state = cand
                break
    if sample_state is None or not sample_state.exists():
        print("[warn] 未找到可用的状态 JSON（state.json / thisTurn.json），跳过引擎推理校验")
        return

    sandbox = ROOT / "runtime" / "train_smoke_engine"
    if sandbox.exists():
        shutil.rmtree(sandbox)
    (sandbox / "db").mkdir(parents=True, exist_ok=True)
    for fn in ("UmaAi.exe", "onnxruntime.dll", "DirectML.dll"):
        p = src_engine / fn
        if p.exists():
            shutil.copy2(p, sandbox / fn)
    for fn in ("umaDB.json", "cardDB.json", "text_data.json", "roleplay.json"):
        for db_root in (src_engine / "db", ROOT / "umaai_src" / "db"):
            if (db_root / fn).exists():
                shutil.copy2(db_root / fn, sandbox / "db" / fn)
                break
    shutil.copy2(onnx_path, sandbox / "db" / "model.onnx")
    (sandbox / "aiConfig.json").write_text(
        json.dumps(
            {
                "radicalFactor": 2,
                "searchSingleMax": 256,
                "maxDepth": 8,
                "communicationMode": "localfile",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    state = json.loads(sample_state.read_text(encoding="utf-8"))
    ai = umaai.UmaAi(timeout=45.0, uma_dir=sandbox)
    try:
        t0 = time.time()
        panel = ai.analyze(state)
        if not panel.ok:
            raise RuntimeError(f"UmaAi 加载导出 ONNX 后未输出有效面板（检查 {umaai.LOG}）")
        print(f"[ok] UmaAi 实测加载自训 ONNX 成功 ({time.time() - t0:.1f}s): {panel.summary()}")
    finally:
        ai.stop()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="UmaAi (UAF) 自博弈 → 训练 → ONNX 导出流水线")
    ap.add_argument("--smoke", action="store_true", help="小规模端到端冒烟验证")
    ap.add_argument("--selfplay", action="store_true", help="先运行 UmaSelfplay.exe 生成训练数据")
    ap.add_argument("--data", type=str, default=None, help="已有训练数据目录或 .npz 文件")
    ap.add_argument("--val-data", type=str, default=None, help="可选验证数据目录或 .npz 文件")
    ap.add_argument("--savename", type=str, default=None, help="模型保存名（saved_models/<savename>）")
    ap.add_argument("--modeltype", type=str, default="ems", help="模型架构（model.py 中 ModelDic 键名）")
    ap.add_argument("--modelparam", nargs="+", type=int, default=[1, 64, 1, 128, 128], help="模型维度参数")
    ap.add_argument("--steps", type=int, default=200, help="训练步数（--maxstep）")
    ap.add_argument("--batchsize", type=int, default=128, help="训练 batchsize")
    ap.add_argument("--lrscale", type=float, default=1.0, help="学习率倍率（默认 1.0）")
    ap.add_argument("--wdscale", type=float, default=1.0, help="权重衰减防过拟合倍率（默认 1.0）")
    ap.add_argument("--gpu", type=int, default=0, help="GPU 编号（-1 表示 CPU）")
    ap.add_argument("--new", action="store_true", help="从头新建权重而非续训")
    ap.add_argument("--threads", type=int, default=4, help="Selfplay 线程数")
    ap.add_argument("--max-files", type=int, default=2, help="Selfplay 生成文件数")
    ap.add_argument("--samples-per-file", type=int, default=64, help="每个 .npz 文件的样本数")
    ap.add_argument("--search-n", type=int, default=256, help="Selfplay 每步搜索次数")
    ap.add_argument("--max-depth-full-prob", type=float, default=1.0, help="Selfplay 推演到底概率（0~1）")
    ap.add_argument("--card-rand-type", type=int, default=2, help="Selfplay 卡组随机方式（0=固定卡组, 1~2=随机）")
    ap.add_argument("--fixed-uma-id", type=int, default=0, help="固定卡组模式指定马娘 ID（6 位如 102401）")
    ap.add_argument("--fixed-uma-stars", type=int, default=5, help="固定卡组模式马娘星级（1~5）")
    ap.add_argument("--fixed-cards", nargs=6, type=int, default=None, help="固定卡组模式 6 张支援卡 ID*10+突破（如 301884）")
    ap.add_argument("--fixed-blue", nargs=5, type=int, default=None, help="固定卡组模式种马 5 维蓝因子（如 18 0 0 0 0）")
    ap.add_argument("--deploy", action="store_true", help="将导出的 model.onnx 部署到 runtime/umaai_bin/db/model.onnx")
    ap.add_argument("--verify-engine", action="store_true", help="用 UmaAi.exe 沙盒实测加载导出后的 model.onnx")
    args = ap.parse_args(argv)

    py = _train_python()
    stamp = time.strftime("%Y%m%d_%H%M%S")
    savename = args.savename or (f"smoke_{stamp}" if args.smoke else f"uaf_{stamp}")

    if args.smoke:
        steps = 4
        batchsize = 16
        modeltype = "ems"
        modelparam = [1, 64, 1, 128, 128]
        new_flag = True
        verify_engine = True
    else:
        steps = args.steps
        batchsize = args.batchsize
        modeltype = args.modeltype
        modelparam = args.modelparam
        new_flag = args.new
        verify_engine = args.verify_engine

    # 1. 数据准备
    data_path: Path
    if args.selfplay or (args.smoke and SELFPLAY_EXE.exists() and not args.data):
        print("[stage 1/4] AI 自我对练攒题中…", flush=True)
        sp_out = ROOT / "runtime" / "selfplay" / savename
        data_path = run_selfplay(
            sp_out,
            threads=2 if args.smoke else args.threads,
            max_files=2 if args.smoke else args.max_files,
            samples_per_file=16 if args.smoke else args.samples_per_file,
            search_n=32 if args.smoke else args.search_n,
            max_depth_full_prob=0.25 if args.smoke else args.max_depth_full_prob,
            card_rand_type=args.card_rand_type,
            fixed_uma_id=args.fixed_uma_id,
            fixed_uma_stars=args.fixed_uma_stars,
            fixed_cards=args.fixed_cards,
            fixed_blue=args.fixed_blue,
        )
    elif args.data:
        print(f"[stage 1/4] 复用已有样本目录：{args.data}", flush=True)
        data_path = Path(args.data).resolve()
    elif args.smoke:
        print("[stage 1/4] 生成冒烟验证样本…", flush=True)
        smoke_npz = ROOT / "runtime" / "selfplay" / savename / "smoke_synthetic.npz"
        data_path = _make_smoke_npz(py, smoke_npz, n_samples=64)
    else:
        raise ValueError("请指定 --data <路径> 或 --selfplay 或 --smoke")

    val_path = Path(args.val_data).resolve() if args.val_data else data_path

    # 2. PyTorch 训练
    print("[stage 2/4] 显卡学习神经网络中…", flush=True)
    train_cmd = [
        str(py),
        "train.py",
        "--tdatadir", str(data_path),
        "--vdatadir", str(val_path),
        "--savename", savename,
        "--modeltype", modeltype,
        "--modelparam", *[str(x) for x in modelparam],
        "--maxstep", str(steps),
        "--savestep", str(max(1, steps)),
        "--infostep", str(max(1, min(steps, 100))),
        "--batchsize", str(batchsize),
        "--lrscale", str(args.lrscale),
        "--wdscale", str(args.wdscale),
        "--gpu", str(args.gpu),
    ]
    if new_flag:
        train_cmd.append("--new")
    _run(train_cmd, cwd=TRAIN_DIR)

    # 3. 导出 ONNX 并数值验证
    print("[stage 3/4] 打包导出 ONNX 脑子并做数值核验…", flush=True)
    ckpt_path = ROOT / "umaai_src" / "saved_models" / savename / "model.pth"
    onnx_out = ROOT / "runtime" / "models" / f"{savename}.onnx"
    _run(
        [
            str(py),
            "export_onnx.py",
            "--checkpoint", str(ckpt_path),
            "--out", str(onnx_out),
        ],
        cwd=TRAIN_DIR,
    )

    # 4. 可选沙盒推理验证与部署
    print("[stage 4/4] 沙盒体检与部署脑子…", flush=True)
    if verify_engine:
        verify_with_umaai(onnx_out)

    # 5. 可选部署到 custom 引擎
    if args.deploy:
        dst = BIN_DIR / "db" / "model.onnx"
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            backup = dst.with_name(f"model_backup_{stamp}.onnx")
            shutil.copy2(dst, backup)
            print(f"[deploy] 备份旧模型 → {backup}")
        shutil.copy2(onnx_out, dst)
        print(f"[deploy] 已部署新模型 → {dst}")

    print(f"[done] 训练与导出闭环完成！ONNX 模型：{onnx_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
