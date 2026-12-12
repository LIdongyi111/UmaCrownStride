"""`SupportIdentityMatcher` 的本地实现（身份用本项目自己的头像模板认）。

为什么要自己写这一层
--------------------
抄过来的 `support_slot_recognizer` 负责**人头的位置和个数**（固定 5 槽 / Hough / 白环 /
羁绊条锚点 / 提示徽章），它把「这个人是谁」交给我们注入的 `identity_matcher`
（上游注释：`An explicitly bound identity matcher can be supplied by a caller with a
verified deck`）。上游那套 matcher 用的是他们自己的卡组与 150 张头像库；
我们用本项目 `data/portraits/*.png`（139 张）+ `runtime/deck.json` 确认过的卡组，
比较算法直接复用 `app/core/heads_geometry.py` 里已经调好的那套
（`_score_window` / `_match_identity` / `_read_role`），只是换成上游要求的接口形状。

返回对象要能 `.to_dict()`，键按上游 `slots._apply_identity_match` 读的那些给。
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from app.core import heads_geometry as geo


@dataclass
class IdentityMatch:
    status: str = "unknown"
    matched_card_id: str | None = None
    character_id: str | None = None
    character_name: str = "unknown"
    display_name: str = ""
    confidence: float = 0.0
    card_type: str = "unknown"
    role: str | None = None
    score: float = 0.0
    margin: float = 0.0
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "identity_state": "known_identity" if self.status == "known" else "unknown_identity",
            "matched_card_id": self.matched_card_id,
            "card_id": self.matched_card_id,
            "character_id": self.character_id,
            "character_name": self.character_name,
            "display_name": self.display_name or self.character_name,
            "card_name": self.display_name or self.character_name,
            "card_type": self.card_type,
            "type": self.card_type,
            "confidence": round(float(self.confidence), 4),
            "identity_confidence": round(float(self.confidence), 4),
            "source": "local_portrait_templates",
            "reason": self.reason,
            "unknown_reason": "" if self.status == "known" else self.reason,
            "role": self.role,
            "score": self.score,
            "margin": self.margin,
            "needs_manual_label": False,
            "evidence_sources": ["data/portraits", "runtime/deck.json"],
            "data_links": {"events": [], "skills": [], "hints": []},
            "manual_status": "unknown",
            "entity_kind": "support_card_when_known_else_character",
            "is_effective_support": self.status == "known",
            "stat_bonuses": {}, "event_hooks": [], "event_names": [], "skill_hints": [],
            "skill_hint_tags": [], "support_bonus_summary": {}, "training_bonus_summary": {},
            "identity_candidates": [],
            "event_skill_notes": "",
        }


class SupportIdentityMatcher:
    """只认「这个人是谁」，不参与人头计数（那是 recognizer 的活）。"""

    def __init__(self, candidates: list[int | str] | None = None,
                 types: dict[str, str] | None = None,
                 names: dict[str, str] | None = None):
        self.candidates = list(dict.fromkeys(str(c) for c in (candidates or []))) or None
        self.types = {str(k): v for k, v in (types or {}).items()}
        self.names = {str(k): v for k, v in (names or {}).items()}

    def match_slot(self, *, image: np.ndarray, bbox, slot_index: int = 0,
                   slot_payload: dict | None = None) -> IdentityMatch:
        if not isinstance(image, np.ndarray) or image.size == 0 or not bbox:
            return IdentityMatch(reason="no_image_or_bbox")
        x1, y1, x2, y2 = [int(v) for v in bbox[:4]]
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        # 实测：上游 slot 的 bbox 是**整屏坐标**，而传进来的 image 是 ROI 裁剪图，
        # 所以必须先减掉 ROI 偏移再开窗（不减的话每个格子都会裁到同一块边角，
        # 结果就是「五格全同一个身份」——正是我们踩过的坑）。
        from app.core.maa.support_slot_recognizer import SupportSlotRecognizer
        h_img, w_img = image.shape[:2]
        rx1, ry1, rx2, ry2 = SupportSlotRecognizer.compute_roi(720, 1280)
        if cx >= w_img or cy >= h_img:
            cx, cy = cx - rx1, cy - ry1
            x1, y1, x2, y2 = x1 - rx1, y1 - ry1, x2 - rx1, y2 - ry1
        radius = max(20, int(min(x2 - x1, y2 - y1) / 2))
        frame = image
        if frame.shape[2] == 4:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        role, role_score = (None, 0.0)   # 卡种徽章由 recognizer 自己读（slot['role']），这里不再重复
        pool = self.candidates
        if False and role and role_score and role_score >= 0.80:
            same = [c for c in (pool or []) if self.types.get(c) == role]
            if len(same) == 1:
                # 卡种徽章只指向一个人 → 直接采信（凉花那种 0.6 分的也能定下来）
                cid = same[0]
                return IdentityMatch(
                    status="known", matched_card_id=cid, character_id=cid,
                    character_name=self.names.get(cid, cid),
                    display_name=self.names.get(cid, cid),
                    confidence=float(role_score), card_type=role, role=role,
                    score=float(role_score), margin=1.0,
                    reason="card_type_badge_single_candidate",
                )
            if same:
                pool = same
        matched, score, margin = geo._match_identity(frame, cy, cx, radius, pool)
        if matched is None:
            return IdentityMatch(status="unknown", confidence=float(score or 0.0),
                                 card_type=role or self.types.get(str(matched), "unknown"),
                                 role=role, score=float(score or 0.0), margin=float(margin or 0.0),
                                 reason="portrait_score_below_threshold")
        cid = str(matched)
        return IdentityMatch(
            status="known", matched_card_id=cid, character_id=cid,
            character_name=self.names.get(cid, cid), display_name=self.names.get(cid, cid),
            confidence=float(score), card_type=self.types.get(cid, role or "unknown"),
            role=role, score=float(score), margin=float(margin),
            reason="portrait_template",
        )
