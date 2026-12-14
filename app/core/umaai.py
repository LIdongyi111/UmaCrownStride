"""UmaAi 桥接：常驻进程 + 后台线程读 stdout（不阻塞）+ 写 thisTurn.json + 解析五列面板。

2026-12-11 实测结论（推翻交接文档里「管道会永久阻塞」的猜测）：
- `communicationMode: localfile` 会**轮询** `thisTurn.json`；只要文件内容/时间戳变了，
  它就在自己的窗口里重算并打印一整套面板，**不需要**重启进程。
- 面板打印完进程不退出、也不发 EOF，所以主线程 `readline()` 会永久卡住 ——
  病根是阻塞读，不是管道本身。改成后台线程 + 队列即可，管道还能拿到全部文本（机器可读）。
- stdout 是 **GBK**；ANSI 颜色码要留着给显示用，解析前再剥。
- 一次分析 ≈ 8 秒：先秒出面板，再算神经网络（快）、蒙特卡洛（慢），最后出评分与相谈表。
"""

from __future__ import annotations

import json
import queue
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

UMA_DIR = Path(r"F:\UmaAiUAF")
UMA_EXE = "UmaAi.exe"
STATE = UMA_DIR / "thisTurn.json"
LOG = Path(r"F:\UmaAuto\runtime\umaai.log")

ANSI = re.compile(r"\x1b\[[0-9;]*m")

_RE_TURN = re.compile(r"回合数：(\d+)/(\d+)(?:,\s*(.+))?")
_RE_RACE = re.compile(r"距离下一场比赛还有\s*(\d+)\s*个回合")
# 「休息:    0  外出: - 49  比赛: ----」——注意负号后面可能带空格
_RE_ACTION = re.compile(r"休息:\s*(-?\s*\d+|-+)\s+外出:\s*(-?\s*\d+|-+)\s+比赛:\s*(-?\s*\d+|-+)")

def _act_score(raw: str) -> int | None:
    """「- 49」→ -49；「----」或空 → None。"""
    t = (raw or "").replace(" ", "")
    if not t or set(t) <= {"-"}:
        return None
    try:
        return int(t)
    except ValueError:
        return None

_RE_UAF = re.compile(r"距离下次UAF还有\s*(\d+)\s*回合")
_RE_TOTAL = re.compile(r"总属性：(\d+)\s+pt：(\d+)")
_RE_LV_TOTAL = re.compile(r"^Lv(\d+)\s")
_RE_LV_ROW = re.compile(r"各训练lv:\s*([\d\s]+)")
_RE_CONSULT = re.compile(r"还有\s*(\d+)\s*次相谈")
_RE_WIN = re.compile(r"UAF目前全胜|UAF目前\s*\d+\s*胜\s*\d+\s*负")
_RE_NN = re.compile(r"纯神经网络:\s*(\S+)\s*相谈:(\S+)")
_RE_MC = re.compile(r"蒙特卡洛:\s*(\S+)\s*相谈:(\S+)")
_RE_SCORE = re.compile(r"评分预测:\s*([\d.]+)（乐观\+(\d+)）")
_RE_THIS_TURN = re.compile(r"本回合：(-?[\d.]+)")
_RE_LUCK = re.compile(r"本局：(-?\d+)")
_RE_ROW = re.compile(r"^相谈:\s*(\S+)\s+(.*)$")
_RE_STAT = re.compile(r"(速|耐|力|根|智):\s*(-?\s*\d+|-+)")

EOF = "<EOF>"


# ---------------------------------------------------------------- 数据结构


@dataclass
class Advice:
    """UmaAi 的一条建议：动作 + 相谈怎么改。"""

    action: str
    consult: str | None = None


@dataclass
class Panel:
    lines: list[str] = field(default_factory=list)
    ok: bool = False
    turn: int | None = None  # 0 基，和 thisTurn.json 的 turn 一致
    total_turns: int | None = None
    date: str | None = None
    race_in: int | None = None
    uaf_in: int | None = None
    attr_sum: int | None = None
    pt: int | None = None
    level_totals: list[int] = field(default_factory=list)  # 蓝/红/黄 合計 Lv
    levels: list[list[int]] = field(default_factory=list)  # 蓝5/红5/黄5
    consult_left: int | None = None
    nn: Advice | None = None
    mc: Advice | None = None
    score: float | None = None
    optimistic: int | None = None
    this_turn: float | None = None
    luck: int | None = None
    rows: list[dict] = field(default_factory=list)  # 相谈表每一行
    # 「相谈: 无 … | 休息: 0 外出: -49 比赛: ----」那行里三个行动权重（None = 该行显示 ----）
    action_scores: dict = field(default_factory=dict)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    @property
    def plain(self) -> str:
        return ANSI.sub("", self.text)

    @property
    def levels_ok(self) -> bool:
        """三色各自的 5 个训练等级之和，必须等于该色左侧的合計 Lv。"""
        if len(self.levels) != 3 or len(self.level_totals) != 3:
            return False
        return all(sum(row) == tot for row, tot in zip(self.levels, self.level_totals))

    def summary(self) -> str:
        if not self.ok:
            return "UmaAi 没出面板（超时/状态不合法）"
        bits = [f"回合 {self.turn}/{self.total_turns}", f"评分 {self.score}"]
        if self.mc:
            bits.append(f"推荐 {self.mc.action}" + (f" 相谈:{self.mc.consult}" if self.mc.consult not in (None, "无") else ""))
        if self.nn:
            bits.append(f"神经网络 {self.nn.action}")
        return " · ".join(bits)


def parse(lines: list[str]) -> Panel:
    """把 UmaAi 打印的那一套文本解析成结构化结果。"""
    p = Panel(lines=list(lines))
    for raw in lines:
        ln = ANSI.sub("", raw).rstrip()
        if not ln:
            continue
        if m := _RE_TURN.search(ln):
            p.turn = int(m.group(1)) - 1
            p.total_turns = int(m.group(2))
            if m.group(3):
                p.date = m.group(3).strip()
        elif m := _RE_RACE.search(ln):
            p.race_in = int(m.group(1))
        elif m := _RE_UAF.search(ln):
            p.uaf_in = int(m.group(1))
        elif m := _RE_TOTAL.search(ln):
            p.attr_sum = int(m.group(1))
            p.pt = int(m.group(2))
        elif m := _RE_CONSULT.search(ln):
            p.consult_left = int(m.group(1))
        elif m := _RE_LV_ROW.search(ln):
            p.levels.append([int(x) for x in m.group(1).split()])
            # 同一行前面必然有「LvN」合計
            head = ln[: m.start()].strip()
            if hm := _RE_LV_TOTAL.search(head):
                p.level_totals.append(int(hm.group(1)))
            elif hm := _RE_LV_TOTAL.search(ln):
                p.level_totals.append(int(hm.group(1)))
        elif m := _RE_NN.search(ln):
            p.nn = Advice(m.group(1), m.group(2))
        elif m := _RE_MC.search(ln):
            p.mc = Advice(m.group(1), m.group(2))
        elif m := _RE_ROW.match(ln):
            stats: dict[str, int | None] = {}
            for name, val in _RE_STAT.findall(m.group(2)):
                if val.strip().strip("-") == "":
                    stats[name] = None
                else:
                    stats[name] = int(val.replace(" ", ""))
            p.rows.append({"consult": m.group(1), "best": "*" in ln, "stats": stats})

        if m := _RE_ACTION.search(ln):
            for name, raw in zip(("休息", "外出", "比赛"), m.groups()):
                p.action_scores[name] = _act_score(raw)

        # 评分那行一行里塞了三个数（本局 / 本回合 / 评分预测），必须独立匹配
        if m := _RE_SCORE.search(ln):
            p.score = float(m.group(1))
            p.optimistic = int(m.group(2))
        if m := _RE_THIS_TURN.search(ln):
            p.this_turn = float(m.group(1))
        if m := _RE_LUCK.search(ln):
            p.luck = int(m.group(1))

    p.ok = p.score is not None and p.turn is not None
    return p


# ---------------------------------------------------------------- 进程与写状态


_write_seq = 0


def write_state(state: dict) -> Path:
    """原子替换 thisTurn.json（先写临时文件再换名，避免 UmaAi 读到半截 JSON）。

    UmaAi 是**按文件内容**判断变没变的（实测：原样再写一次它一声不吭，加个尾随换行就重算），
    所以每次写入都故意让尾随换行数轮换，保证「同样的状态也能再算一遍」。
    """
    global _write_seq
    _write_seq += 1
    text = json.dumps(state, ensure_ascii=False, indent=2) + "\n" * (2 + _write_seq % 3)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".json.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(STATE)
    return STATE


def launch_visible() -> subprocess.Popen:
    """在独立可见窗口里跑 UmaAi（给人看的那种，脚本读不到它的输出）。"""
    return subprocess.Popen(
        ["cmd", "/c", "start", "UmaAi", str(UMA_DIR / UMA_EXE)],
        cwd=str(UMA_DIR),
    )


class UmaAi:
    """UmaAi.exe 的常驻句柄：start 一次，之后每次 analyze 只写状态 + 收面板。"""

    def __init__(self, timeout: float = 60.0, quiet: float = 0.6):
        self.timeout = timeout
        self.quiet = quiet
        self.proc: subprocess.Popen | None = None
        self.lines: list[str] = []
        self.started_at = 0.0
        self._q: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._log = None

    # ---------- 生命周期 ----------
    def start(self) -> None:
        if self.proc and self.proc.poll() is None:
            return
        LOG.parent.mkdir(parents=True, exist_ok=True)
        self._log = open(LOG, "a", encoding="utf-8", errors="replace")
        self._log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} 启动 UmaAi =====\n")
        self._log.flush()
        flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
        self.proc = subprocess.Popen(
            [str(UMA_DIR / UMA_EXE)],
            cwd=str(UMA_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
            creationflags=flags,
        )
        self.started_at = time.time()
        self._thread = threading.Thread(target=self._reader, args=(self.proc.stdout,), daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        if self._log:
            self._log.close()
            self._log = None
        self.proc = None

    def _reader(self, stream) -> None:
        while True:
            raw = stream.readline()
            if not raw:
                self._q.put((time.time(), EOF))
                return
            line = raw.decode("gbk", "replace").rstrip("\r\n")
            if self._log:
                self._log.write(ANSI.sub("", line) + "\n")
                self._log.flush()
            self._q.put((time.time(), line))

    # ---------- 收面板 ----------
    def _poll(self, deadline: float) -> tuple[float, str] | None:
        try:
            return self._q.get(timeout=max(0.0, min(0.2, deadline - time.time())))
        except queue.Empty:
            return None

    def drain(self) -> None:
        """丢掉已经攒着的旧输出。"""
        while True:
            try:
                self._q.get_nowait()
            except queue.Empty:
                return

    def analyze(self, state: dict, timeout: float | None = None) -> Panel:
        """写状态 → 等 UmaAi 出新面板 → 解析返回。"""
        timeout = self.timeout if timeout is None else timeout
        want = state.get("turn")
        want_display = None if want is None else int(want) + 1

        self.drain()
        write_state(state)  # 先写状态再起进程：它启动时就只读到我们这份，不会先算一遍旧的
        self.start()

        deadline = time.time() + timeout
        buf: list[str] = []
        candidate: list[str] | None = None
        seen_score = False
        seen_row = False
        last_hit = time.time()

        while time.time() < deadline:
            got = self._poll(deadline)
            if got is None:
                # 评分行之后连续安静 quiet 秒 → 相谈表打完了
                if candidate and seen_score and seen_row and time.time() - last_hit > self.quiet:
                    break
                continue
            last_hit = time.time()
            _, line = got
            if line == EOF:
                break

            plain = ANSI.sub("", line).strip()
            if "当前马娘" in plain:
                candidate = [line]
                seen_score = seen_row = False
                continue
            if candidate is None:
                continue
            candidate.append(line)
            if m := _RE_TURN.search(plain):
                if want_display is not None and int(m.group(1)) != want_display:
                    candidate = None  # 这是上一份状态的残留面板，等下一套
                    continue
            if _RE_SCORE.search(plain):
                seen_score = True
            if plain.startswith("相谈:"):
                seen_row = True

        buf = candidate or []
        self.lines = buf
        return parse(buf)


# ---------------------------------------------------------------- 命令行探针


def _demo() -> None:
    """不截图，直接用 F:\\UmaAiUAF\\thisTurn.json 当状态跑一次。"""
    state = json.loads(STATE.read_text(encoding="utf-8"))
    ai = UmaAi()
    try:
        t0 = time.time()
        panel = ai.analyze(state)
        print(panel.plain)
        print(f"\n[{time.time() - t0:.1f}s] {panel.summary()}")
    finally:
        ai.stop()


if __name__ == "__main__":
    _demo()
