"""查看/切换 UmaAuto 使用的 UmaAi 引擎配置（official / custom / 自定义目录）。

用法：
    python tools/umaai_profile.py --show
    python tools/umaai_profile.py --use official
    python tools/umaai_profile.py --use custom
    python tools/umaai_profile.py --dir F:\\UmaAuto\\runtime\\umaai_bin --model F:\\UmaAuto\\runtime\\models\\v1.onnx
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import umaai  # noqa: E402


def _read_json_preview(path: Path) -> str:
    if not path.exists():
        return "(不存在)"
    try:
        raw = path.read_text(encoding="utf-8-sig")
        # 兼容 aiConfig.json 中的 // 注释
        cleaned = "\n".join(ln.split("//", 1)[0] for ln in raw.splitlines())
        obj = json.loads(cleaned)
        return json.dumps(obj, ensure_ascii=False)
    except Exception as exc:
        return f"(读取失败: {exc})"


def show_status(profile_file: Path | None = None) -> None:
    rt = umaai.resolve_runtime(profile_file=profile_file)
    model_path: Path = rt["model_path"]
    model_info = (
        f"{model_path} ({model_path.stat().st_size / 1024 / 1024:.2f} MB)"
        if model_path.exists()
        else f"{model_path} (不存在)"
    )
    exe_path: Path = rt["exe_path"]
    print(f"Profile   : {rt['name']} (source={rt['source']})")
    print(f"UMA_DIR   : {rt['uma_dir']} ({'OK' if rt['uma_dir'].exists() else 'MISSING'})")
    print(f"EXE       : {exe_path} ({'OK' if exe_path.exists() else 'MISSING'})")
    print(f"MODEL     : {model_info}")
    print(f"aiConfig  : {_read_json_preview(rt['ai_config_path'])}")
    print(f"weightCfg : {_read_json_preview(rt['weight_config_path'])}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="查看或切换 UmaAi 引擎运行配置")
    ap.add_argument("--show", action="store_true", help="显示当前生效配置")
    ap.add_argument("--use", choices=("official", "custom"), help="切换预设：official=F:\\UmaAiUAF, custom=runtime/umaai_bin")
    ap.add_argument("--dir", type=str, help="指定自定义引擎目录")
    ap.add_argument("--exe", type=str, default=None, help="指定可执行文件名（默认 UmaAi.exe）")
    ap.add_argument("--model", type=str, default=None, help="可选：绑定要自动同步到 db/model.onnx 的模型路径")
    ap.add_argument("--clear-model", action="store_true", help="清除外部 model_path 绑定")
    ap.add_argument("--profile-file", type=str, default=None, help="自定义 profile JSON 路径（测试用）")
    args = ap.parse_args(argv)

    pf = Path(args.profile_file) if args.profile_file else None
    prof = umaai.load_profile(pf)
    changed = False

    if args.use == "official":
        prof["name"] = "official"
        prof["uma_dir"] = str(umaai.DEFAULT_UMA_DIR)
        changed = True
    elif args.use == "custom":
        prof["name"] = "custom"
        prof["uma_dir"] = str(umaai.CUSTOM_UMA_DIR)
        changed = True

    if args.dir:
        prof["name"] = prof.get("name") if args.use else "custom"
        prof["uma_dir"] = str(Path(args.dir).resolve())
        changed = True
    if args.exe:
        prof["exe_name"] = args.exe
        changed = True
    if args.clear_model:
        prof.pop("model_path", None)
        changed = True
    elif args.model:
        prof["model_path"] = str(Path(args.model).resolve())
        changed = True

    if changed:
        saved = umaai.save_profile(prof, pf)
        print(f"[ok] 已保存引擎配置 → {saved}")

    show_status(pf)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
