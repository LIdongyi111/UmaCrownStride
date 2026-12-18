"""将 train.py 产出的 model.pth 导出为与 UmaAi (BACKEND_ONNX / DirectML) 完全兼容的 model.onnx。

要点：
- 输入张量名 `input`、输出张量名 `output`（与 UmaSimulator/NeuralNet/Model_onnx.cpp 严格一致）。
- 支持动态 batch 维（UmaAi.exe 会同时使用 batchSize=1 和 batchSize=256）。
- 默认 opset 17 + legacy exporter（dynamo=False），确保兼容 OnnxRuntime 1.17.3 + DirectML 1.13.1。
- 导出后自动使用 onnxruntime 在 batch=1 和 batch=8 下对比 PyTorch 输出，验证最大误差 < 1e-4。
"""

from __future__ import annotations

import argparse
import inspect
import os
import sys
from pathlib import Path

import numpy as np
import torch

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from config import Game_Input_C, Game_Output_C  # noqa: E402
from model import ModelDic  # noqa: E402


def load_checkpoint(ckpt_path: Path, device: torch.device) -> tuple[torch.nn.Module, dict]:
    if not ckpt_path.exists():
        raise FileNotFoundError(f"Checkpoint not found: {ckpt_path}")
    try:
        modeldata = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    except TypeError:
        modeldata = torch.load(ckpt_path, map_location="cpu")
    model_type = modeldata["model_type"]
    model_param = modeldata["model_param"]
    model = ModelDic[model_type](*model_param).to(device)
    model.load_state_dict(modeldata["state_dict"])
    model.eval()
    return model, modeldata


def export_model_to_onnx(
    ckpt_path: Path,
    out_path: Path,
    *,
    opset: int = 17,
    verify: bool = True,
    atol: float = 1e-4,
) -> dict:
    device = torch.device("cpu")
    model, meta = load_checkpoint(ckpt_path, device)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    dummy = torch.randn(4, Game_Input_C, dtype=torch.float32, device=device)
    export_kwargs = dict(
        export_params=True,
        opset_version=opset,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes={"input": {0: "batch"}, "output": {0: "batch"}},
    )
    if "dynamo" in inspect.signature(torch.onnx.export).parameters:
        export_kwargs["dynamo"] = False

    with torch.no_grad():
        torch.onnx.export(model, dummy, str(out_path), **export_kwargs)

    info = {
        "checkpoint": str(ckpt_path),
        "onnx_path": str(out_path),
        "size_bytes": out_path.stat().st_size,
        "model_type": meta["model_type"],
        "model_param": list(meta["model_param"]),
        "totalstep": int(meta.get("totalstep", 0)),
        "opset": opset,
        "input_c": Game_Input_C,
        "output_c": Game_Output_C,
        "verified": False,
        "max_abs_diff": None,
    }

    if verify:
        import onnx
        import onnxruntime as ort

        onnx_model = onnx.load(str(out_path))
        onnx.checker.check_model(onnx_model)

        sess = ort.InferenceSession(str(out_path), providers=["CPUExecutionProvider"])
        in_meta = sess.get_inputs()[0]
        out_meta = sess.get_outputs()[0]
        if in_meta.name != "input" or out_meta.name != "output":
            raise RuntimeError(f"Unexpected tensor names: in={in_meta.name}, out={out_meta.name}")

        max_diff = 0.0
        for bs in (1, 8):
            x_np = np.random.randn(bs, Game_Input_C).astype(np.float32)
            with torch.no_grad():
                pt_out = model(torch.from_numpy(x_np)).numpy()
            ort_out = sess.run(["output"], {"input": x_np})[0]
            if ort_out.shape != (bs, Game_Output_C):
                raise RuntimeError(f"Unexpected output shape {ort_out.shape} for batch={bs}")
            diff = float(np.max(np.abs(pt_out - ort_out)))
            max_diff = max(max_diff, diff)
            if diff > atol:
                raise RuntimeError(f"ONNX numerical mismatch at batch={bs}: max_diff={diff:.6g} > {atol}")

        info["verified"] = True
        info["max_abs_diff"] = max_diff

    return info


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Export UmaAi PyTorch checkpoint (.pth) to model.onnx")
    ap.add_argument("--checkpoint", type=str, default=None, help="Path to model.pth (overrides --savename)")
    ap.add_argument("--savename", type=str, default="tf_3_256_4_2", help="Model dir name under ../saved_models/")
    ap.add_argument("--out", type=str, default=None, help="Output .onnx path (default: <ckpt_dir>/model.onnx)")
    ap.add_argument("--opset", type=int, default=17, help="ONNX opset version (default: 17 for ORT 1.17/DirectML)")
    ap.add_argument("--no-verify", action="store_true", help="Skip onnxruntime numerical verification")
    args = ap.parse_args(argv)

    if args.checkpoint:
        ckpt_path = Path(args.checkpoint).resolve()
    else:
        ckpt_path = (SCRIPT_DIR.parent / "saved_models" / args.savename / "model.pth").resolve()

    out_path = Path(args.out).resolve() if args.out else ckpt_path.with_name("model.onnx")

    info = export_model_to_onnx(ckpt_path, out_path, opset=args.opset, verify=not args.no_verify)
    print(
        f"[ok] Exported ONNX: {info['onnx_path']} ({info['size_bytes'] / 1024 / 1024:.2f} MB) | "
        f"type={info['model_type']}{tuple(info['model_param'])} step={info['totalstep']} "
        f"opset={info['opset']} verified={info['verified']} max_diff={info['max_abs_diff']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
