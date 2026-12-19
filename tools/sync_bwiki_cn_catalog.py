"""同步 Bilibili Wiki「简中赛马娘一览」与「简中协助卡一览」全量图鉴与本地图标到项目 data/。

输出文件：
  - data/cn_umas.json        全部简中赛马娘（含星级、成长率、10 项适性、隐藏赛、本地图标路径）
  - data/cn_cards.json       全部简中协助卡（含稀有度 SSR/SR/R、类型、称号、角色名、本地图标路径）
  - data/uma_icons/<id>.png  赛马娘 200px 官方头像
  - data/cards/<id>.png      协助卡 200px 官方卡面（自动跳过已存在文件）

用法：
  python tools/sync_bwiki_cn_catalog.py                # 抓网页 + 生成 JSON + 下载全部缺失图标
  python tools/sync_bwiki_cn_catalog.py --no-download  # 仅抓网页并更新 JSON
"""

from __future__ import annotations

import argparse
import concurrent.futures
import html as html_lib
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
UMA_ICON_DIR = DATA_DIR / "uma_icons"
CARD_ICON_DIR = DATA_DIR / "cards"
OUT_UMAS = DATA_DIR / "cn_umas.json"
OUT_CARDS = DATA_DIR / "cn_cards.json"

UMA_URL = "https://wiki.biligame.com/umamusume/%E7%AE%80%E4%B8%AD%E8%B5%9B%E9%A9%AC%E5%A8%98%E4%B8%80%E8%A7%88"
CARD_URL = "https://wiki.biligame.com/umamusume/%E7%AE%80%E4%B8%AD%E5%8D%8F%E5%8A%A9%E5%8D%A1%E4%B8%80%E8%A7%88"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

STAT_SHORT = ("速", "耐", "力", "根", "智")
APT_MAP = {
    "草地": "turf",
    "泥地": "dirt",
    "短距离": "short",
    "英里": "mile",
    "中距离": "mid",
    "长距离": "long",
    "领跑": "front",
    "跟前": "pace",
    "前列": "pace",
    "居中": "late",
    "后追": "end",
    # 兼容繁/旧译
    "逃": "front",
    "先": "pace",
    "先行": "pace",
    "差": "late",
    "差行": "late",
    "追": "end",
}
TYPE_ICON_MAP = {
    "速度图标": ("spd", "速度"),
    "耐力图标": ("sta", "耐力"),
    "力量图标": ("pow", "力量"),
    "毅力图标": ("gut", "毅力"),
    "智力图标": ("wis", "智力"),
    "友人图标": ("frd", "友人"),
    "团队图标": ("grp", "团队"),
}


def curl_fetch(url: str, dst: Path | None = None, timeout: int = 60) -> bytes | None:
    cmd = ["curl.exe", "-sSL", "--max-time", str(timeout), "-H", f"User-Agent: {UA}"]
    cmd += ["-o", str(dst)] if dst is not None else ["-o", "-"]
    cmd.append(url)
    proc = subprocess.run(cmd, capture_output=True, timeout=timeout + 15)
    if proc.returncode != 0:
        raise RuntimeError(f"curl 失败({proc.returncode}): {url}")
    return None if dst is not None else (proc.stdout or b"")


def _pick_200px(block: str, img_pattern: str) -> str:
    m200 = re.search(rf'(https://patchwiki\.biligame\.com/[^\s"\'<>]*?200px-{img_pattern})', block)
    if m200:
        return m200.group(1)
    m150 = re.search(rf'(https://patchwiki\.biligame\.com/[^\s"\'<>]*?150px-{img_pattern})', block)
    if m150:
        return m150.group(1)
    m100 = re.search(rf'(https://patchwiki\.biligame\.com/[^\s"\'<>]*?100px-{img_pattern})', block)
    if m100:
        return m100.group(1)
    mraw = re.search(rf'(https://patchwiki\.biligame\.com/[^\s"\'<>]*?{img_pattern})', block)
    return mraw.group(1) if mraw else ""


def _split_title_name(full_name: str) -> tuple[str, str]:
    s = html_lib.unescape(full_name).strip()
    if s.startswith("简/"):
        s = s[2:]
    m = re.match(r"【([^】]+)】(.+)", s)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "", s


def _load_optional_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def parse_cn_umas(html_text: str) -> list[dict[str, Any]]:
    hidden_db = (_load_optional_json(DATA_DIR / "races" / "hidden_events.json")).get("characters") or {}
    uma_meta = (_load_optional_json(DATA_DIR / "uma" / "uma_catalog.json")).get("characters") or {}

    # 3★ / 2★ / 1★ 分别位于 3 个 <div class="resp-tab-content" ...> 中
    tab_splits = re.split(r'<div class="resp-tab-content"[^>]*>', html_text)
    if len(tab_splits) >= 4:
        star_sections = [(3, tab_splits[1]), (2, tab_splits[2]), (1, tab_splits[3])]
    else:
        star_sections = [(3, html_text)]

    seen: set[str] = set()
    items: list[dict[str, Any]] = []

    for stars, sec_html in star_splits_iter(star_sections):
        for chunk in sec_html.split('<span class="popup">')[1:]:
            # 1. ID 与图标 URL
            m_id = re.search(r"Chr[_\s]icon[_\s](\d+)[_\s](\d+)[_\s]\d+\.png", chunk)
            if not m_id:
                continue
            chara_id = m_id.group(1)
            uma_id = m_id.group(2)
            if uma_id in seen:
                continue
            seen.add(uma_id)

            # 2. 标题与名称
            m_link = re.search(r'<a\s+href="([^"]+)"\s+title="([^"]+)"', chunk)
            wiki_href = m_link.group(1) if m_link else ""
            raw_title = m_link.group(2) if m_link else ""
            title, name = _split_title_name(raw_title)
            if not name:
                mb = re.search(r"<b>([^<]+)</b>", chunk)
                name = html_lib.unescape(mb.group(1)).strip() if mb else uma_id
            full_name = f"【{title}】{name}" if title else name

            # 3. 成长率 5 项
            pcts = [int(x) for x in re.findall(r"<td>\s*(\d+)%\s*</td>", chunk)]
            growth = pcts[:5] if len(pcts) >= 5 else [0, 0, 0, 0, 0]
            bonuses = [f"{STAT_SHORT[i]} +{g}%" for i, g in enumerate(growth) if g > 0]

            # 4. 10 项适性
            apt = {
                "turf": "G", "dirt": "G",
                "short": "G", "mile": "G", "mid": "G", "long": "G",
                "front": "G", "pace": "G", "late": "G", "end": "G",
            }
            for cn_lbl, grade in re.findall(
                r'<div class="bq-syx">([^<]+)<span[^>]*><img[^>]*alt="([SABCDEFG])图标\.png"',
                chunk,
            ):
                k = APT_MAP.get(cn_lbl.strip())
                if k:
                    apt[k] = grade

            # 5. 图标 URL
            icon_url = _pick_200px(chunk, rf"Chr_icon_{chara_id}_{uma_id}_\d+\.png")

            # 6. 关联已有英文名与隐藏赛
            meta_entry = uma_meta.get(uma_id) or {}
            hidden_entry = hidden_db.get(chara_id) or {}
            hidden_races = list(hidden_entry.get("races") or [])

            items.append({
                "id": uma_id,
                "chara_id": chara_id,
                "name": name,
                "title": title,
                "full_name": full_name,
                "en": meta_entry.get("name_en") or "",
                "stars": stars,
                "growth": growth,
                "bonuses": bonuses or ["无成长率"],
                "apt": apt,
                "hidden_races": hidden_races,
                "icon_file": f"data/uma_icons/{uma_id}.png",
                "icon_url": icon_url,
                "wiki_url": f"https://wiki.biligame.com{wiki_href}" if wiki_href.startswith("/") else wiki_href,
            })

    return items


def star_splits_iter(star_sections: list[tuple[int, str]]):
    for stars, sec in star_sections:
        yield stars, sec


def parse_cn_cards(html_text: str) -> list[dict[str, Any]]:
    seen: set[str] = set()
    items: list[dict[str, Any]] = []

    for chunk in html_text.split('<span class="popup">')[1:]:
        m_id = re.search(r"Support[_\s]thumb[_\s](\d+)\.png", chunk)
        if not m_id:
            continue
        card_id = m_id.group(1)
        if card_id in seen:
            continue
        seen.add(card_id)

        m_link = re.search(r'<a\s+href="([^"]+)"\s+title="([^"]+)"', chunk)
        wiki_href = m_link.group(1) if m_link else ""
        raw_title = m_link.group(2) if m_link else ""
        title, name = _split_title_name(raw_title)
        full_name = f"【{title}】{name}" if title else name

        m_rar = re.search(r'alt="(SSR|SR|R)\.png"', chunk)
        rarity = m_rar.group(1) if m_rar else ("SSR" if card_id.startswith("3") else "SR" if card_id.startswith("2") else "R")

        m_type = re.search(r'alt="([^"]+图标)\.png"', chunk)
        type_key, type_cn = TYPE_ICON_MAP.get(m_type.group(1) if m_type else "", ("spd", "速度"))

        icon_url = _pick_200px(chunk, rf"Support_thumb_{card_id}\.png")

        items.append({
            "id": card_id,
            "name": name,
            "title": title,
            "full_name": full_name,
            "rarity": rarity,
            "type": type_key,
            "type_cn": type_cn,
            "display_title": f"{rarity} {type_cn} · 【{title}】" if title else f"{rarity} {type_cn}",
            "icon_file": f"data/cards/{card_id}.png",
            "icon_url": icon_url,
            "wiki_url": f"https://wiki.biligame.com{wiki_href}" if wiki_href.startswith("/") else wiki_href,
        })

    # 按稀有度 (SSR > SR > R) + ID 倒序（新卡在前）排序
    rar_rank = {"SSR": 0, "SR": 1, "R": 2}
    items.sort(key=lambda c: (rar_rank.get(c["rarity"], 9), -int(c["id"])))
    return items


def download_missing_icons(tasks: list[tuple[str, Path]], workers: int = 10) -> tuple[int, int, int]:
    todo = [(u, p) for u, p in tasks if u and not (p.exists() and p.stat().st_size > 800)]
    skipped = len(tasks) - len(todo)
    if not todo:
        return 0, 0, skipped

    ok = 0
    fail = 0

    def _one(pair: tuple[str, Path]) -> bool:
        url, dst = pair
        dst.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(2):
            try:
                curl_fetch(url, dst, timeout=40)
                if dst.exists() and dst.stat().st_size > 800:
                    return True
                dst.unlink(missing_ok=True)
            except Exception:
                dst.unlink(missing_ok=True)
            time.sleep(0.3)
        return False

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for idx, res in enumerate(pool.map(_one, todo), 1):
            if res:
                ok += 1
            else:
                fail += 1
            if idx % 30 == 0 or idx == len(todo):
                print(f"  [icon] {idx}/{len(todo)} (ok={ok}, fail={fail})", flush=True)
    return ok, fail, skipped


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="同步 B站 Wiki 简中赛马娘与协助卡全量图鉴")
    ap.add_argument("--uma-html", type=Path, default=None, help="可选：使用本地缓存的简中赛马娘一览 HTML")
    ap.add_argument("--card-html", type=Path, default=None, help="可选：使用本地缓存的简中协助卡一览 HTML")
    ap.add_argument("--no-download", action="store_true", help="仅解析生成 JSON，不下载图标")
    ap.add_argument("--workers", type=int, default=10, help="图标并发下载线程数")
    args = ap.parse_args(argv)

    uma_html = args.uma_html.read_text(encoding="utf-8") if args.uma_html else curl_fetch(UMA_URL).decode("utf-8", "replace")
    card_html = args.card_html.read_text(encoding="utf-8") if args.card_html else curl_fetch(CARD_URL).decode("utf-8", "replace")

    umas = parse_cn_umas(uma_html)
    cards = parse_cn_cards(card_html)
    print(f"[parse] 简中赛马娘：{len(umas)} 位 | 简中协助卡：{len(cards)} 张")

    now = datetime.now().isoformat(timespec="seconds")
    OUT_UMAS.parent.mkdir(parents=True, exist_ok=True)
    OUT_UMAS.write_text(
        json.dumps(
            {"source": UMA_URL, "synced_at": now, "count": len(umas), "items": umas},
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    OUT_CARDS.write_text(
        json.dumps(
            {"source": CARD_URL, "synced_at": now, "count": len(cards), "items": cards},
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(f"[ok] 已写入 {OUT_UMAS} 和 {OUT_CARDS}")

    if not args.no_download:
        UMA_ICON_DIR.mkdir(parents=True, exist_ok=True)
        CARD_ICON_DIR.mkdir(parents=True, exist_ok=True)
        print("[download] 开始补齐赛马娘 200px 图标…")
        u_ok, u_fail, u_skip = download_missing_icons(
            [(u["icon_url"], UMA_ICON_DIR / f"{u['id']}.png") for u in umas],
            workers=args.workers,
        )
        print(f"[ok] 赛马娘图标：新下 {u_ok} / 已有 {u_skip} / 失败 {u_fail}")

        print("[download] 开始补齐协助卡 200px 卡面…")
        c_ok, c_fail, c_skip = download_missing_icons(
            [(c["icon_url"], CARD_ICON_DIR / f"{c['id']}.png") for c in cards],
            workers=args.workers,
        )
        print(f"[ok] 协助卡卡面：新下 {c_ok} / 已有 {c_skip} / 失败 {c_fail}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
