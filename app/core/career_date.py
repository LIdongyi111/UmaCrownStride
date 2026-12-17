"""回合号 → 日志里的游戏日期（可用时替代日期 OCR）。

用户 2026-12-15：日志记回合开始的日期。日期 OCR 在老局出现过「典級1月後半」
「經些一3月後半」这类误读；回合号是可控的，所以日志优先用这张表，同时保留 OCR 原文。

0..11 新手級出道前；12..23 新手級7月前半..12月後半；
24..47 經典級1月前半..12月後半；48..71 資深級1月前半..12月後半；
72..77 是 URA 決勝系列賽（72 = 預賽，73..77 = 決勝）。
72+ 的赛程表没有普通比赛；不再回退 OCR（URA 画面没有日期，OCR 会读成
「決勝系列賽 舉辦中」之类，不是日期，_verify_run 的 DATE_RE 只认 URA...）。
"""

from __future__ import annotations

_STAGE = ["新手級", "經典級", "資深級"]


def date_label(turn) -> str | None:
    try:
        turn = int(turn)
    except (TypeError, ValueError):
        return None
    if 0 <= turn <= 11:
        return "新手級出道前"
    if turn < 0 or turn > 71:
        if 72 <= turn <= 77:
            return "URA決勝系列賽 預賽" if turn == 72 else "URA決勝系列賽 決勝"
        return None
    year = turn // 24
    within = turn % 24
    month = within // 2 + 1
    half = "前半" if within % 2 == 0 else "後半"
    return f"{_STAGE[year]}{month}月{half}"


def label_or_ocr(turn, ocr: str | None) -> str:
    return date_label(turn) or (ocr or "?")
