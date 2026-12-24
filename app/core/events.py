"""赛马娘育成 · 事件选择（事件库 + 选项收益 + 决策 + 点击）。

本模块把 MaaUma-Base 里「事件选择」那条链路移植成自包含的一层，只依赖本项目的
`app/core/adb.py`（点击）与 `app/core/ocr.py`（Windows OCR），不引入任何新依赖。

移植来源（只读，未修改）
------------------------
MaaUma-Base 0.4.25（GNU GPL v3，https://github.com/Chuanye-0v0/MaaUma-Base）
`pacer/backend/core/auto_trainer/` 下：
    larc_event_library.py            事件库检索 / 收益打分主流程
    larc_event_choice.py             选项价值函数（体力、干劲、羁绊、技能启发）
    event_choice_route.py            事件页「点哪个坐标」的流程与保护
    larc_event_catalog.py            事件目录（事件→选项效果的展示文本）
    larc_additional_training_event.py 「追加的自主训练」家族规则
    event_options.py                 选项按钮的视觉定位
`pacer/backend/core/`：
    event_titles.py                  标题归一化与「一处编辑」容错比较
    event_text_match.py              选项文本对齐（只在库里有本地化选项文本时可用）
    support_card_knowledge.py        事件库数据结构与 option_consequences()

移植原则
--------
1. 只做「认事件 → 查库 → 给选项打分 → 点一下」，不搬运 MaaUma 的运行态、会话、GUI。
2. 库里没有依据时**绝不假装有依据**：`decide()` 必须返回 `source="heuristic"` 并写明原因，
   绝不静默选第一个选项。
3. 库里每个字段都在下面的「数据字段字典」里逐项注明含义；含义没确认的明确写
   「未确认，仅透传」，不做猜测。
4. 只读：本模块不写事件库、不 commit、默认不点真机（`choose_adb(dry_run=True)`）。

================================================================================
数据字段字典（data/events/support_library.json，schema_version = uma.support_knowledge.v1）
================================================================================
顶层（`EventLibrary.raw` / `.meta`）
  schema_version            数据格式版本，固定 "uma.support_knowledge.v1"；变了就不要按本文件解析。
  dataset_version           构建时间戳（UTC ISO8601），用来区分两批数据。
  scope                     数据集范围标签 "cn_named_supports_pre_uaf_larc_end"：
                            国服译名 + 2024-02-13（UAF 前）边界。
  boundary_master_ref       构建时用的游戏 master 数据 commit / 指纹，未确认具体仓库，仅透传。
  skill_library_version     技能库（data/skills/cn_larc_end）版本时间戳。
  skill_library_scope       技能库范围标签 "cn_named_larc_end_pre_uaf"（国服名 + UAF 前）。
  sources                   二次来源清单：GameTora 各 JSON 的 URL（卡片/事件/分支/奖励码/繁中名）。
  codec_source              游戏原始表「编码/解码」参数（from GameTora 前端 JS）：
                            reward_index_offset / title_index_offset / choice_index_offset 是
                            原始数组里各字段的下标偏移，*_xor_key 是解码异或密钥；只用来解释
                            `raw_source_event` / `raw_rewards`，本模块不参与计算，仅透传。
  cards                     支援卡列表，见下。
  events                    事件列表，见下。
  chains                    连续事件/外出链列表，见下。
  support_effect_definitions 支援卡 35 种效果定义（id/name_ja/name_tw/name_en/desc_*/calc/symbol），
                            本模块不用于事件收益，仅透传。
  limitations               数据局限性说明（4 条），见 data/events/README.md。

cards[]（一张支援卡；`EventLibrary.cards` 以 card_id 为键）
  card_id                   游戏内支援卡 ID（字符串数字），如 "10001"。
  character_id              这张卡对应的角色 ID，如 "1001"（特别周）。事件归属用它做范围判断。
  name_zh_cn                卡面全名（国服）"[特雷森学园]特别周"。
  character_name_zh_cn      角色名（国服）"特别周"；OCR 名言牌后可用它反查角色。
  name_ja                   日文卡面全名。
  rarity                    稀有度：SSR / SR / R。
  type                      训练类型：speed/stamina/power/guts/intelligence/friend/group
                            （friend=友人卡，group=团队卡）。
  release_jp                日服实装日期（YYYY-MM-DD）。
  aliases                   别名列表（国服中文别称，如"根城"），匹配用户输入用。
  training_hint_skills      该卡训练时给的启发技能池（每项同 skills[] 结构）。
  event_skill_declarations_source_current
                            当前卡面公开数据里声明的"事件技能"（同上结构），来源为公开卡表。
  support_effects_reference 卡效果的原始数值表（数组，含义依赖 support_effect_definitions），
                            未确认每一格的具体语义，仅透传。
  unique_effect_reference   固有（unique）效果引用，未确认，仅透传；可为 null。
  event_ids                 属于这张卡的事件 event_id 列表。
  chain_ids                 属于这张卡的链 chain_id 列表。
  sources                   该卡的数据来源 URL。
  cn_release_status         国服是否已实装：全部为 "unknown"（数据里没有确认），不要当"已实装"用。
  raw_historical            游戏原始卡表的一行（id/chara_id/rarity/effect_table_id/...），
                            未确认全部字段语义，仅透传。
  art_reference             立绘资源引用 {image_path,image_url,image_status}，未确认，仅透传。
  training_hint_pool_source 训练启发池的取法说明字符串，仅透传。
  training_hint_skills_outside_scope 超出技能库范围的启发技能，仅透传。
  event_reward_skills       该卡事件能给的技能（同上结构），用于"这个事件值不值得留"。

events[]（一个事件；`EventLibrary.events` 以 event_id 为键）
  event_id                  内部主键："support:<卡ID>:story:<剧情ID>"。
  story_id                  游戏剧情 ID（8 位），同一剧情被多张卡共享时会有多条 event。
  support_card_id           触发该事件的支援卡 ID；共享事件也挂在某张卡上。
  owner_character_id        事件归属角色 ID，用于"是不是自家卡"的范围判断。
  titles                    {ja, ja_source, zh_cn, zh_tw}：日文事件名 / 日文原名 / 国服名 / 台服名。
                            ja_source 与 ja 相同，是"未翻译回填"的痕迹，仅透传。
  kind                      事件类别：
                              shared_random = 支援卡共享随机事件（谁带这张卡都可能出）
                              continuous    = 该卡专属连续事件的其中一段（看 stage/chain_id）
                              outings       = 外出事件（连续链）
                              friend_setup  = 友人卡事件
                              group_setup   = 团队卡事件
  stage                     连续事件段号（1 起），非连续事件为 null。
  chain_id                  所属链 ID，非连续事件为 null。
  is_choice                 是否「有选项要选」（False=自动过场，不用点选项）。
  options                   选项列表，见下。
  next_event_ids            后续事件 event_id 列表（链内的下一段）。
  source_metadata           原始事件表的附加元信息（如 [9,[["pre_first_anni",[…]]]]），
                            未确认结构，仅透传。
  selected_history_period   这批数值取的是哪个历史档位："current_source_no_later_variant"
                            （当前来源、无后续变体）或 "pre_2024_wedding"（2024 婚活前的旧档）。
  story_binding             身份绑定依据，固定 "exact_story_id_and_owner"
                            （剧情 ID + 归属角色都对上才算同一个事件）。
  effect_region             收益数值的地区来源 "jp_reference"：日服参考值。
  effects_are_observed      收益是否是本机实测（全部 false）——所以只能当参考，不能当收益回执。
  sources                   该事件的数据来源 URL。
  raw_source_event          游戏原始事件行（编码后的数组），未解码语义，仅透传。

options[]（一个选项）
  index                     1 起的选项序号；对应画面上「上/中/下」的顺序（见 option_order_basis）。
  option_id                 内部主键 "…:option:<index>"。
  texts                     {ja, zh_cn}：日文选项原文；zh_cn 在国服数据里**全部为 null**
                            （2,524/2,524），所以别指望用中文选项文字反查事件。
  branches                  结果分支列表（有随机分支时多于一枝），见下。
  chain_transition          选了这个选项后连续事件的走向：
                              continue          = 链继续（后面还有段）
                              complete          = 链正常走完
                              end               = 链被中断（后续事件不再来）
                              outcome_dependent = 结果决定是否中断（概率未知）
  option_order_basis        序号可信度依据，固定 "same_card_story_and_matching_option_count"：
                            同一张卡/同一剧情且画面选项数一致时，才可认为画面上/中/下 = index 1/2/3。
  cn_option_text_verified   国服选项文字是否人工核对过（全部 false）。
  opens_chain_ids           选了它会开启的链 ID。
  closes_chain_ids          选了它会关闭的链 ID。
  conditional_closes_chain_ids 有条件关闭的链 ID（条件未整理）。

branches[]（选项的一个结果分支）
  branch_id                 分支主键 "option_<i>:branch_<j>"。
  effects                   效果列表，见下。
  skills                    本分支涉及的技能（同 skills[] 结构，是 effects 里技能类的展开）。
  chain_end                 本分支是否结束连续事件（True 时后续事件不再来）。
  outing_unlock              本分支是否解锁外出。
  notes                     整理者的备注文本（多为空）。
  unknown_rewards           没能解析的奖励原始码列表（非空=这个分支还有未定价收益）。
  probability               该分支发生概率；1=必定，null=未知（未知时**不许**当成 50/100 用）。
  effect_basis              "fixed_reference_if_triggered_and_selected"（触发并选中就给，参考值）
                            或 "outcome_unknown"（结果未知）。
  raw_rewards               原始奖励码数组（如 ["gu","+15"]、["bo","+5"]），仅透传。

effects[]（一个具体效果；`op` 只有 add/set 两种）
  kind                      效果类型：
                              speed/stamina/power/guts/wit = 五项属性加点
                              skill_points  = 技能 Pt
                              energy        = 体力（比赛外叫体力，训练页的叫"体力"）
                              max_energy    = 体力上限
                              mood          = 干劲（±1 级）
                              bond          = 羁绊（对象的羁绊条）
                              skill_hint    = 技能启发（提升某个技能的启发等级）
                              grant_skill   = 直接授予技能（可能是负面技能）
                              chain_end     = 结束连续事件（布尔标记）
                              outing_unlock = 解锁外出（布尔标记）
  op                        add=数值累加；set=置位（只出现在 chain_end/outing_unlock 上）。
  value                     数值或布尔；grant_skill 时为 null。
  base_value                未打折的原始参考值（event 加成前），仅透传/参考。
  source_code               游戏原始奖励码缩写，对应关系为**推断**（由 kind 配对反推）：
                              bo=bond, en=energy, me=max_energy, mo=mood,
                              sp=speed, st=stamina, po=power, gu=guts, in=wit(智力),
                              5s=五项全加, sk=技能。未在数据里声明，标"推断"。
  owner_character_id        羁绊效果的归属角色 ID（只有 bond 效果有）。
  owner_id                  羁绊效果的归属 ID（支援卡 ID，只有 bond 效果有）。
  skill_id                  技能稳定 ID（"cn:技能名"）；技能类效果才有。
  db_id                     游戏技能 ID（数字字符串）；技能类效果才有。
  name_zh_cn                技能国服名；技能类效果才有。
  link_status               技能是否已连到技能库："linked" 或 null（未连）。
                            注意：没有链上技能库的条目**不要**当成技能存在。

skills[]（branches[].skills 里的一项，即"本分支给了/提了哪个技能"）
  db_id                     游戏技能 ID（数字字符串）。
  skill_id                  稳定技能 ID "cn:国服技能名"。
  name_zh_cn                国服技能名。
  name_ja                   日文技能名。
  rarity                    技能稀有度：normal / gold（金技能）。
  skill_kind                purchasable=可买技能 / negative=负面技能。
  status                    与技能库的连接状态 "linked" / 其它（没连上就不可信）。
  relations                 技能关系 {upper: 上位技能, negative_variants: 负面变体, …}，
                            用来判断"拿这个启发会不会影响目标技能路线"。
  operation                 hint=给启发 / random_hint=随机启发 / grant_skill=直接授予。
  hint_level_gain           启发等级增量（operation=hint 时才有意义）。
  raw_reward                原始奖励码（如 ["sk","+1",200762]），仅透传。
  probability               该技能出现的概率（只有 8 条登记了，其余没有这个键=未登记）。

chains[]（`EventLibrary.chains` 以 chain_id 为键）
  chain_id                  链主键 "support:<卡ID>:outings" / ":continuous"。
  card_id                   所属卡 ID。
  kind                      continuous=连续事件链；outings=外出链。
  event_ids                 链上按顺序的事件 event_id。
  stage_count               链的总段数。
  order_basis               顺序依据 "public_card_event_sequence_with_historical_story_ids"。
  completion_probability    整链完成概率：null=未知（不要假设一定能走完）。
  future_rewards_are_guaranteed 后续段奖励是否保证（false=只是"可能"）。

data/events/bwiki_cn_titles_v1.json（只做身份诊断，绝不打分）
  format                    格式标签 "uma.event_knowledge.cn_titles.v1"。
  source_url                BWIKI「模块:事件简体数据库内容」raw 地址。
  cn_release_status         国服实装状态，值为 "unknown"。
  by_title                  {国服事件名: [剧情ID, …]}，共 5,744 个标题 / 14,247 条对应关系。
  title_id_count            标题→剧情 ID 的条目总数。

================================================================================
用法
================================================================================
    from app.core.events import parse_event, decide, choose_adb

    ev = parse_event(r"F:\\UmaAuto\\runtime\\img\\after_confirm.png")
    if ev["is_event"]:
        d = decide(ev, context={"vitality": 72, "max_vitality": 110})
        print(d["source"], d["pick"], d["reason"])

    adb = Adb(AdbConfig())
    plan = choose_adb(adb, dry_run=True)    # 只给坐标，不点
    print(plan["tap"])

命令行：`python tools/choose_event.py --image runtime/img/after_confirm.png`
"""

from __future__ import annotations

import difflib
import json
import re
import time
import unicodedata
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

__all__ = [
    "parse_event",
    "decide",
    "decide_with_strategy",
    "resolve_fixed_choice",
    "export_ui_events_catalog",
    "choose_adb",
    "default_library",
    "EventLibrary",
    "title_key",
    "compare_title",
    "script_hint",
    "title_variant_report",
]

# ---------------------------------------------------------------------------
# 路径与常量
# ---------------------------------------------------------------------------

# 项目根：本文件在 <root>/app/core/events.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVENT_DATA_DIR = PROJECT_ROOT / "data" / "events"
SUPPORT_LIBRARY_PATH = EVENT_DATA_DIR / "support_library.json"
BWIKI_TITLES_PATH = EVENT_DATA_DIR / "bwiki_cn_titles_v1.json"
# 真机截图落盘目录（choose_adb 用；和项目其它截图放一起）
RUNTIME_EVENT_DIR = PROJECT_ROOT / "runtime" / "events"

# 所有几何计算都在 720×1280 基准坐标系里做，输出再换回原图像素。
BASE_W, BASE_H = 720, 1280

# 事件类型条（标题上方那条小字）的容错片段。
# 台服是「培育賽馬娘事件」，国服是「养成优俊少女事件」/「育成赛马娘事件」，
# 支援卡事件是「協助卡事件」/「协助卡事件」。OCR 常吃掉中间几个字，
# 所以额外收录「馬娘事」「优俊」这类短片段——只在画面上部才允许命中，避免误判正文。
_HEADER_SUPPORT = (
    "協助卡事件", "协助卡事件", "支援卡事件", "輔助卡事件", "辅助卡事件",
)
_HEADER_CHARACTER = (
    "培育賽馬娘事件", "培育赛马娘事件", "育成賽馬娘事件", "育成赛马娘事件",
    "养成优俊少女事件", "養成優俊少女事件", "赛马娘事件", "賽馬娘事件",
    "优俊少女事件", "優俊少女事件", "馬娘事件", "马娘事件",
    "馬娘事", "马娘事", "優俊", "优俊",
)
# 底部/右下角控件标签（只用于拼 layout 描述，不参与决策）
_LABEL_OPTION_EFFECT = ("選項效果", "选项效果")
_LABEL_SKIP = ("SKIP", "SKⅠP", "SK1P")
_LABEL_SHORTEN = ("縮短版", "缩短版")
# 名牌/标题区里不该被当成"内容"的 UI 文字
_UI_LABELS = set(_LABEL_OPTION_EFFECT) | set(_LABEL_SHORTEN) | {"履歷", "履历", "SKIP", "詳情", "详情"}

# 事件名归一化后用来识别「追加的自主训练」家族（移植自 larc_additional_training_event.py）
_ADDITIONAL_TRAINING_TITLES = (
    "追加的自主训练", "额外的自主训练", "額外的自主訓練", "追加の自主トレ",
)

# 五维属性效果 kind → 内部属性名（数据里 wit 就是智力，wisdom 是 MaaUma 的另一套写法）
_STAT_KINDS = {
    "speed": "speed",
    "stamina": "stamina",
    "power": "power",
    "guts": "guts",
    "wit": "wit",
    "wisdom": "wit",
}
_STAT_CN = {
    "speed": "速度",
    "stamina": "耐力",
    "power": "力量",
    "guts": "根性",
    "wit": "智力",
    "skill_points": "技能Pt",
    "energy": "体力",
    "max_energy": "体力上限",
    "mood": "干劲",
    "bond": "羁绊",
}

# 打分权重（全部是**人工估计**，单位「分」，可用 context["weights"] 覆盖）
DEFAULT_WEIGHTS = {
    # 1 点属性 = 1 分；训练一次通常 +20~+30 点，事件选项常见 +10~+20。
    "stat": 1.0,
    # 1 点技能 Pt = 1.2 分（技能需要 Pt，稀有技能 120~200 Pt）。
    "skill_points": 1.2,
    # 1 点体力 = 4 分：把 +10 体力折成约 40 分，和「+20 点属性」量级可比。
    "energy": 4.0,
    # 1 级干劲 = 25 分（干劲影响训练收益，跨回合价值高，故权重大）。
    "mood": 25.0,
    # 1 点羁绊 = 2 分；羁绊上限 100，但决定性阈值在 60/80，所以不线性抬到很高。
    "bond": 2.0,
    # 体力上限：不直接计分（未来才能兑现，属真·未定价），单独记录。
    "max_energy": 0.0,
    # 技能启发：目标技能 12 分、普通启发 2 分、负面技能 -6 分（移植 MaaUma 的 12/2 口径）。
    "skill_hint_target": 12.0,
    "skill_hint_generic": 2.0,
    "skill_negative": -6.0,
    # 结束连续事件：-8 分（后续段/外出/技能路径的期望损失，经验值，非精确）。
    "chain_end": -8.0,
    # 解锁外出：+3 分（外出本身有收益，但本模块不展开计算）。
    "outing_unlock": 3.0,
}

# 事件名匹配档位 → 置信度基数（exact 完全相同、normalized 归一化后相同、alias 人工别名命中、
# one_edit 单字错、fuzzy 相似度兜底）。数字是人工设定，只用来表达"这一档有多可信"。
_MATCH_CONFIDENCE = {"exact": 0.90, "normalized": 0.88, "alias": 0.80, "one_edit": 0.70, "fuzzy": 0.50}

# 人工维护的「台服/国服译名别名表」：{观测到的标题: 库里的规范标题}。
# **默认是空的**：跨服译名必须由人确认过一次才能加进来，本模块不猜。
# 加法的唯一正确姿势：先确认两边确实是同一个事件（剧情 ID/截图对比），再写成一行：
#     TITLE_ALIASES = {"宴會要開始了": "宴会要开始啦"}   # 前提：人工确认过是同一事件
# 键和值都按 title_key() 归一化后比较，所以标点/空格/繁简以外的差异都可以照原样写。
TITLE_ALIASES: dict[str, str] = {}

# Windows OCR 可选：没有 winsdk/没装语言包时退化成纯视觉解析（标题读不到，只能走启发式）。
try:  # pragma: no cover - 取决于环境
    from app.core.ocr import ocr_image, ocr_region
except Exception:  # noqa: BLE001 - 环境缺 OCR 时不影响事件库/决策
    ocr_image = None
    ocr_region = None


# ---------------------------------------------------------------------------
# 一、文本归一化（与 MaaUma event_titles.py 同口径，保证同一套判重逻辑）
# ---------------------------------------------------------------------------

def title_key(value) -> str:
    """把事件名/选项文本归一化成比较键。

    做四件事：NFKC 全半角统一 → casefold 大小写折叠 → 去掉空白 →
    去掉标点/符号/分隔符/格式字符（含 ！？。、·…「」 等）。
    例："宴會要開始了！" → "宴會要開始了"；"Vol.1 《克己的彼岸》" → "vol1克己的彼岸"。
    """
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    return "".join(
        c for c in text
        if not c.isspace()
        and unicodedata.category(c)[0] not in {"P", "S", "Z"}
        and unicodedata.category(c) != "Cf"
    )


def compare_title(observed, reference, *, allow_typo=False, options_verified=False):
    """比较「OCR 读到的标题」和「库里的标题」。

    返回 None（不匹配）或 {'mode','observed_title','catalog_title','edits'[,'edit_kind']}
      mode         exact=原文完全一致；normalized=归一化后一致；one_edit=允许一处字错
      edits        编辑距离（0 或 1）
      edit_kind    one_edit 时是 substitution/missing_character/extra_character

    单字容错（移植 MaaUma 的保守规则）：只在**长标题**（≥8 字，或已用选项数/选项文字复核
    过则 ≥6 字）、且数字与「第N段」这类阶段词完全一致时才允许，避免把
    「第1段」和「第2段」认成同一个事件。
    """
    left, right = title_key(observed), title_key(reference)
    if not left or not right:
        return None
    if left == right:
        return {
            "mode": "exact" if observed == reference else "normalized",
            "observed_title": observed,
            "catalog_title": reference,
            "edits": 0,
        }
    if not allow_typo:
        return None
    if "".join(c for c in left if c.isdigit()) != "".join(c for c in right if c.isdigit()):
        return None
    stage = r"第[一二三四五六七八九十百]+|[一二三四五六七八九十]+(?:段目|章|话|階段)"
    if re.findall(stage, left) != re.findall(stage, right):
        return None
    minimum = 6 if options_verified else 8
    if min(len(left), len(right)) < minimum or abs(len(left) - len(right)) > 1:
        return None
    if len(left) == len(right):
        if sum(a != b for a, b in zip(left, right)) != 1:
            return None
        edit = "substitution"
    else:
        short, long = sorted((left, right), key=len)
        index = next((i for i, (a, b) in enumerate(zip(short, long)) if a != b), len(short))
        # 多出的是前缀/后缀 → 可能只是另一段的标题，不是 OCR 错字
        if not 0 < index < len(short) or short[index:] != long[index + 1:]:
            return None
        edit = "missing_character" if len(left) < len(right) else "extra_character"
    return {
        "mode": "one_edit",
        "observed_title": observed,
        "catalog_title": reference,
        "edits": 1,
        "edit_kind": edit,
    }


def _levenshtein(a: str, b: str) -> int:
    """编辑距离（只用于相似度兜底的二次筛选，标题都很短，O(n*m) 足够）。"""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _cjk_count(text: str) -> int:
    """数中文/日文汉字假名的个数（判断一行 OCR 是不是"正文"而不是边框噪音）。"""
    return sum(1 for c in str(text) if "\u4e00" <= c <= "\u9fff" or "\u3040" <= c <= "\u30ff")


@lru_cache(maxsize=1)
def _traditional_only_chars() -> frozenset[str]:
    """从事件库自带的 zh_tw / zh_cn 标题里**统计**出"繁体专有字"。

    口径：出现在台服名里、却在全部 1,537 条国服名里一次都没出现过的汉字。
    这是数据自身的对照结果，**不是**完整的繁简转换表（那要 opencc，属于新依赖，不加），
    只用来回答"这行标题看着像繁体吗"。语料只有 1537 条标题，所以有噪音
    （比如「半」在这批标题里恰好只出现在台服名中），故只当提示、不当判据。
    """
    try:
        lib = default_library()
    except (OSError, ValueError):
        return frozenset()
    tw: set[str] = set()
    cn: set[str] = set()
    for event in lib.events.values():
        titles = event.get("titles") or {}
        for field, bucket in (("zh_tw", tw), ("zh_cn", cn)):
            value = titles.get(field)
            if isinstance(value, str):
                bucket.update(c for c in value if "\u4e00" <= c <= "\u9fff")
    return frozenset(tw - cn)


def script_hint(text: str | None) -> str:
    """猜一行文字是繁体中文 / 简体中文 / 日文（只是提示，**不参与打分**）。

    返回 "traditional" | "simplified" | "ja" | "unknown"。
    判据：有假名 → ja；含 ≥2 个繁体专有字且占比 ≥30% → traditional；
    有汉字 → simplified；否则 unknown。
    """
    s = str(text or "")
    if not s:
        return "unknown"
    if any("\u3040" <= c <= "\u30ff" for c in s):
        return "ja"
    cjk = [c for c in s if "\u4e00" <= c <= "\u9fff"]
    if not cjk:
        return "unknown"
    only = _traditional_only_chars()
    hits = [c for c in cjk if c in only]
    if len(hits) >= 2 and len(hits) / len(cjk) >= 0.3:
        return "traditional"
    return "simplified"


_QUOTES = "《》「」『』〈〉【】[]{}()（）\"'“”‘’"


def _clean_text(text: str) -> str:
    """清理 OCR 文本两端的噪音（图标/选框常被 OCR 成 `《` `C)` `'` 之类的杂字）。"""
    s = str(text or "").strip().strip(_QUOTES + " 　")
    # 开头连续的非正文符号：只在后面确实是中文正文时才剥掉
    while len(s) >= 2 and (s[0] in _QUOTES or s[0] in "|/\\·-—~`^*_+=<>:;") and _cjk_count(s[1:]) >= 2:
        s = s[1:]
    while len(s) >= 2 and s[-1] in _QUOTES and _cjk_count(s[:-1]) >= 2:
        s = s[:-1]
    # 形如 "C)或許…" 的开头拉丁杂字：正文是中文时才丢
    m = re.match(r"^[A-Za-z)）(（\]】|]{1,3}(?=[\u4e00-\u9fff])", s)
    if m and _cjk_count(s) >= 3:
        s = s[m.end():]
    return s.strip()


# ---------------------------------------------------------------------------
# 二、事件库：加载 support_library.json，提供按事件名/选项数检索
# ---------------------------------------------------------------------------

class EventLibrary:
    """事件库只读视图。

    参数
    ----
    payload : dict
        `support_library.json` 解析后的字典（字段含义见模块顶部「数据字段字典」）。
    bwiki : dict | None
        可选，`bwiki_cn_titles_v1.json` 的 payload；只用于"认得出名字但没有效果数据"的诊断。

    属性
    ----
    meta      顶层元信息（schema_version/dataset_version/sources/limitations…）
    cards     {card_id: card dict}
    events    {event_id: event dict}
    chains    {chain_id: chain dict}
    by_title  {title_key: [event_id, …]}（索引 zh_cn / zh_tw / ja 三种标题）
    """

    def __init__(self, payload: dict, *, bwiki: dict | None = None):
        if payload.get("schema_version") != "uma.support_knowledge.v1":
            raise ValueError("事件库格式不认识（schema_version 不符），请检查 data/events/support_library.json")
        self.raw = payload
        self.meta = {k: v for k, v in payload.items() if k not in {"cards", "events", "chains"}}
        self.cards = {c["card_id"]: c for c in payload.get("cards") or []}
        self.events = {e["event_id"]: e for e in payload.get("events") or []}
        self.chains = {c["chain_id"]: c for c in payload.get("chains") or []}
        self._bwiki_payload = bwiki
        self._bwiki_index: dict[str, list[str]] | None = None
        # 标题索引：三种语言的标题都进同一张表（同一事件会有 2~3 个键指向同一 event_id）
        self.by_title: dict[str, list[str]] = {}
        for eid, ev in self.events.items():
            for variant in _title_variants(ev):
                self.by_title.setdefault(title_key(variant), []).append(eid)

    # -- 构造 ---------------------------------------------------------------
    @classmethod
    def load(cls, path: Path | str | None = None, *, bwiki_path: Path | str | None = None) -> "EventLibrary":
        """从磁盘加载事件库（默认 data/events/support_library.json）。"""
        lib_path = Path(path or SUPPORT_LIBRARY_PATH)
        raw = json.loads(lib_path.read_text(encoding="utf-8"))
        bwiki = None
        bw = Path(bwiki_path or BWIKI_TITLES_PATH)
        if bw.is_file():
            try:
                bwiki = json.loads(bw.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                bwiki = None
        return cls(raw, bwiki=bwiki)

    # -- 便捷查询 -----------------------------------------------------------
    @property
    def choice_events(self) -> list[dict]:
        """只要「有选项」的事件（is_choice=True），决策用得到的就是这些。"""
        return [e for e in self.events.values() if e.get("is_choice")]

    def card_of(self, event: dict) -> dict:
        """事件所属的支援卡字典（缺卡时返回 {}）。"""
        return self.cards.get(str(event.get("support_card_id") or ""), {})

    def bwiki_index(self) -> dict[str, list[str]]:
        """国服官名 → 剧情 ID（懒加载，只用于身份诊断，不参与打分）。"""
        if self._bwiki_index is None:
            payload = self._bwiki_payload or {}
            self._bwiki_index = {
                title_key(name): [str(sid) for sid in (ids or [])]
                for name, ids in (payload.get("by_title") or {}).items()
            }
        return self._bwiki_index

    def bwiki_lookup(self, title: str | None) -> dict:
        """用「国服官方事件名表」查这个标题对应的剧情 ID。

        返回 {'status': 'exact'|'fuzzy'|'unknown', 'title', 'story_ids', 'ratio'}
          status    exact=国服名完全一致；fuzzy=只找到疑似的国服名（台服/OCR 差异）
          story_ids 对应的游戏剧情 ID 列表（前缀 50=角色事件、8=支援卡事件）
          ratio     fuzzy 时的相似度（0~1）
        """
        if not title:
            return {"status": "unknown", "title": None, "story_ids": [], "ratio": None}
        index = self.bwiki_index()
        key = title_key(title)
        if key in index:
            return {"status": "exact", "title": title, "story_ids": index[key], "ratio": 1.0}
        # 台服/国服名字常常差一两个字（例：宴會要開始了！ vs 宴会要开始啦!），
        # 用相似度找最像的一条，并要求它明显领先第二名，否则算认不出。
        scored = []
        for cand_key, ids in index.items():
            if not cand_key or abs(len(cand_key) - len(key)) > 3:
                continue
            if cand_key[0] != key[0]:
                continue
            ratio = difflib.SequenceMatcher(None, key, cand_key).ratio()
            if ratio >= 0.7:
                scored.append((ratio, cand_key, ids))
        if not scored:
            return {"status": "unknown", "title": title, "story_ids": [], "ratio": None}
        scored.sort(key=lambda row: -row[0])
        best = scored[0]
        if len(scored) > 1 and best[0] - scored[1][0] < 0.08:
            return {"status": "unknown", "title": title, "story_ids": [], "ratio": best[0]}
        return {"status": "fuzzy", "title": best[1], "story_ids": best[2], "ratio": round(best[0], 3)}

    # -- 事件匹配 -----------------------------------------------------------
    def match(self, event: dict, context: dict | None = None) -> dict:
        """把 parse_event() 的结果对到库里的一条事件。

        event    parse_event() 的返回（用到 title / options 数量 / category / header）
        context  决策上下文（用到 deck_card_ids / allow_out_of_deck）

        返回
          status     'matched'       唯一身份对上，可以按库打分
                     'ambiguous'     同名/近名候选落在不同剧情上，拒绝猜
                     'scope_mismatch' 认出来是「角色（育成）事件」，支援卡事件库不覆盖
                     'count_mismatch' 名字对得上但选项数不一致，拒绝猜
                     'unmatched'     库里没有这个名字
          mode       exact / normalized / one_edit / fuzzy（命中档位）
          field      命中的是哪一个标题字段：zh_cn（国服名）/ zh_tw（台服名）/ ja（日文名）。
                     命中 zh_tw = 客户端与库里的台服译名一致；只命中 zh_cn = 走的是国服名。
                     这是自动发现「台服 vs 国服译名差异」的证据，不做任何换算。
          event      命中的事件字典（status=matched 时）
          alternatives 其它候选（事件名或剧情 ID）
          story_ids  候选涉及的游戏剧情 ID
          notes      中文诊断信息（会原样进 decide 的 reason）
          bwiki      国服官方名表的诊断结果（status/mode 之外的第二份证据）
        """
        context = context or {}
        out = {
            "status": "unmatched",
            "mode": None,
            "field": None,
            "observed_title": event.get("title"),
            "event": None,
            "alternatives": [],
            "story_ids": [],
            "notes": [],
            "bwiki": None,
        }
        title = event.get("title")
        count = len(event.get("options") or [])
        if not title:
            out["notes"].append("标题区没读到事件名（OCR 为空），无法用事件库匹配")
            return out

        # 1) 角色（育成）事件：支援卡事件库天然不覆盖，先定性再返回，避免误配到同名的卡事件
        if event.get("category") == "character":
            out["status"] = "scope_mismatch"
            out["notes"].append(
                "事件类型条（OCR 片段）=%r → 判为育成马娘的角色事件；"
                "本事件库只含支援卡事件，没有角色事件的效果数据"
                % (event.get("header") or "角色事件")
            )
            if event.get("script") == "traditional":
                only = _traditional_only_chars()
                hits = "、".join(sorted({c for c in str(title) if c in only})[:4])
                if hits:
                    out["notes"].append(
                        "标题含繁体专有字（%s），判为台服译名；国服官方名表是简体，"
                        "两边名字天生对不上（这不是库缺失）" % hits
                    )
                else:
                    out["notes"].append(
                        "标题看着是繁体（含台服特有写法）；国服官方名表是简体，"
                        "两边名字天生对不上（这不是库缺失）"
                    )
            out["bwiki"] = self.bwiki_lookup(title)
            return out

        # 2) 按标题找候选
        hits = self._title_hits(title)
        if not hits:
            out["bwiki"] = self.bwiki_lookup(title)
            note = "事件库里没有这个事件名（国服/台服译名可能不同）"
            bw = out["bwiki"]
            if bw["status"] == "exact":
                note += "；但国服官方事件名表里有完全同名条目（story_id=%s），说明国服确实有这个事件，" \
                        "只是不在支援卡事件库范围内" % ",".join(bw["story_ids"])
            elif bw["status"] == "fuzzy":
                note += "；国服官方名表里疑似对应「%s」（相似度 %.2f，story_id=%s），" \
                        "属于译名差异而非库缺失" % (bw["title"], bw["ratio"], ",".join(bw["story_ids"]))
            out["notes"].append(note)
            return out

        # 3) 选项数必须一致（库里 2 选项 933 条、3 选项 27 条、1 选项 574 条）
        same_count = [h for h in hits if len(self.events[h["event_id"]].get("options") or []) == count]
        if not same_count:
            out["status"] = "count_mismatch"
            out["notes"].append(
                "事件名命中 %d 条，但画面有 %d 个选项，候选事件的选项数是 %s —— 拒绝按序号硬套"
                % (len(hits), count, sorted({len(self.events[h["event_id"]].get("options") or [])
                                             for h in hits}))
            )
            out["alternatives"] = [h["event_id"] for h in hits[:5]]
            return out

        # 4) 给了卡组就先按卡组收窄（同名事件可能分属不同卡的连续链）
        deck_set = {str(c) for c in (context.get("deck_card_ids") or [])}
        if deck_set:
            in_deck = [
                h for h in same_count
                if str(self.events[h["event_id"]].get("support_card_id") or "") in deck_set
            ]
            if in_deck and len({str(self.events[h["event_id"]]["story_id"]) for h in in_deck}) == 1:
                out["notes"].append(
                    "同名候选 %d 条，按当前卡组收窄到在卡组里的那张卡" % len(same_count)
                )
                same_count = in_deck

        # 5) 同一剧情 ID 才算同一个事件（共享事件会被多张卡各存一条）
        story_ids = sorted({str(self.events[h["event_id"]]["story_id"]) for h in same_count})
        out["story_ids"] = story_ids
        out["alternatives"] = [h["event_id"] for h in same_count[:8]]
        if len(story_ids) > 1:
            out["status"] = "ambiguous"
            out["mode"] = min((h["mode"] for h in same_count), key=lambda m: list(_MATCH_CONFIDENCE).index(m))
            out["notes"].append(
                "事件名对上了但落在 %d 个不同剧情上（story_id=%s），身份不唯一，不做推测"
                % (len(story_ids), ",".join(story_ids))
            )
            out["bwiki"] = self.bwiki_lookup(title)
            return out

        best = min(same_count, key=lambda h: (list(_MATCH_CONFIDENCE).index(h["mode"]), -(h.get("ratio") or 0)))
        lib_event = self.events[best["event_id"]]
        out.update(status="matched", mode=best["mode"], field=best.get("field"),
                   event=lib_event, match=best)

        # 6) 卡组范围：知道卡组就核对，不知道就降置信度（不阻断）
        deck = context.get("deck_card_ids")
        card_id = str(lib_event.get("support_card_id") or "")
        if deck:
            if card_id not in {str(c) for c in deck}:
                out["notes"].append(
                    "命中的是支援卡 %s 的事件，但它不在当前卡组里"
                    "（共享事件仍可能随机出现，故不直接否决，置信度下调）" % card_id
                )
                out["deck_in_deck"] = False
            else:
                out["deck_in_deck"] = True
        else:
            out["notes"].append("没提供卡组（context.deck_card_ids），无法确认这张卡在不在场")
        out["bwiki"] = self.bwiki_lookup(title)
        return out

    def _title_hits(self, title: str) -> list[dict]:
        """按「人工别名 → 完全相同 → 一处字错 → 相似度兜底」四档找候选。

        返回 [{'event_id','mode','ratio','reference','field'} …]。
        """
        key = title_key(title)
        # 档 0：人工别名表（跨服/特殊译名，必须人工确认过才会出现在这里）
        alias_map = {title_key(k): title_key(v) for k, v in TITLE_ALIASES.items()}
        alias_key = alias_map.get(key)
        if alias_key:
            hits = []
            for eid in self.by_title.get(alias_key, []):
                ev = self.events[eid]
                titles = ev.get("titles") or {}
                field = next((f for f in ("zh_cn", "zh_tw", "ja")
                              if isinstance(titles.get(f), str) and title_key(titles[f]) == alias_key), None)
                hits.append({"event_id": eid, "mode": "alias", "ratio": None,
                             "reference": titles.get(field) or title, "field": field})
            if hits:
                return hits
        # 档 1：归一化后完全相同
        exact = []
        for eid in self.by_title.get(key, []):
            ev = self.events[eid]
            field = next((f for f in ("zh_cn", "zh_tw", "ja")
                          if isinstance((ev.get("titles") or {}).get(f), str)
                          and title_key(ev["titles"][f]) == key), None)
            exact.append({"event_id": eid, "mode": "exact", "ratio": 1.0,
                          "reference": title, "field": field})
        if exact:
            # 原文完全一致还能再分成 exact / normalized
            return exact

        # 档 2：一处编辑（OCR 单字错），只在长标题上放行
        one_edit: dict[str, dict] = {}
        for eid, ev in self.events.items():
            for variant in _title_variants(ev):
                cmp = compare_title(title, variant, allow_typo=True)
                if cmp and cmp["mode"] == "one_edit":
                    one_edit[eid] = {
                        "event_id": eid,
                        "mode": "one_edit",
                        "ratio": None,
                        "reference": variant,
                        "field": _title_field(ev, variant),
                        "edit_kind": cmp.get("edit_kind"),
                    }
                    break
        if one_edit:
            return list(one_edit.values())

        # 档 3：相似度兜底（台服 vs 国服译名差异走这一档）
        best: dict[str, dict] = {}
        for eid, ev in self.events.items():
            for variant in _title_variants(ev):
                cand = title_key(variant)
                if not cand or abs(len(cand) - len(key)) > 3:
                    continue
                ratio = difflib.SequenceMatcher(None, key, cand).ratio()
                dist = _levenshtein(key, cand)
                if ratio < 0.72 or dist > max(2, len(key) // 3):
                    continue
                row = {"event_id": eid, "mode": "fuzzy", "ratio": round(ratio, 4),
                       "reference": variant, "field": _title_field(ev, variant)}
                if eid not in best or row["ratio"] > best[eid]["ratio"]:
                    best[eid] = row
        if not best:
            return []
        ranked = sorted(best.values(), key=lambda r: -r["ratio"])
        # 前两名太接近且属于不同剧情 → 不许猜（移植 MaaUma 的 0.15/0.10 间隔规则）
        if len(ranked) > 1:
            stories = {str(self.events[ranked[0]["event_id"]]["story_id"])}
            for row in ranked[1:]:
                if ranked[0]["ratio"] - row["ratio"] >= 0.10:
                    break
                if str(self.events[row["event_id"]]["story_id"]) not in stories:
                    return []
        return ranked[:8]


def _title_variants(event: dict) -> list[str]:
    """取一个事件的所有标题写法（国服 / 台服 / 日文，去重后保留顺序）。"""
    titles = event.get("titles") or {}
    values = []
    for field in ("zh_cn", "zh_tw", "ja"):
        value = titles.get(field)
        if isinstance(value, str) and value and value not in values:
            values.append(value)
    return values


def _title_field(event: dict, reference: str) -> str | None:
    """判断某个标题写法来自哪个字段：zh_cn（国服）/ zh_tw（台服）/ ja（日文）。

    用途：命中 zh_tw 说明"客户端与库里的台服名一致"；命中 zh_cn 说明走的是国服名。
    这是**自动发现台服 vs 国服译名差异**的抓手。
    """
    titles = event.get("titles") or {}
    key = title_key(reference)
    for field in ("zh_cn", "zh_tw", "ja"):
        value = titles.get(field)
        if isinstance(value, str) and value and title_key(value) == key:
            return field
    return None


def title_variant_report(library: EventLibrary | None = None, *, limit: int = 10) -> dict:
    """统计「国服名 vs 台服名」的差异，用来**量化台服/国服译名分歧**。

    做法：事件库对每个事件同时存了 zh_cn 和 zh_tw，逐条比相似度。
      identical  归一化后完全一样（两边名字相同，跨服直接可用）
      near       相似度 ≥0.6（多半是繁简/个别用词差异，模糊匹配能兜住）
      far        相似度 <0.6（是两个不同译名，模糊匹配兜不住，必须人工映射）

    返回 {'total','identical','near','far','far_samples':[{event_id,zh_cn,zh_tw,ratio}]}
    这件事回答的是"台服事件名和国服对不上"到底有多少条、对不上的是哪些。
    """
    lib = library or default_library()
    counts = {"total": 0, "identical": 0, "near": 0, "far": 0}
    far_samples: list[dict] = []
    for event in lib.events.values():
        titles = event.get("titles") or {}
        cn, tw = titles.get("zh_cn"), titles.get("zh_tw")
        if not isinstance(cn, str) or not isinstance(tw, str) or not cn or not tw:
            continue
        counts["total"] += 1
        a, b = title_key(cn), title_key(tw)
        if a == b:
            counts["identical"] += 1
            continue
        ratio = difflib.SequenceMatcher(None, a, b).ratio()
        if ratio >= 0.6:
            counts["near"] += 1
        else:
            counts["far"] += 1
            if len(far_samples) < limit:
                far_samples.append({
                    "event_id": event.get("event_id"),
                    "zh_cn": cn,
                    "zh_tw": tw,
                    "ratio": round(ratio, 3),
                })
    counts["far_samples"] = far_samples
    return counts


@lru_cache(maxsize=1)
def default_library() -> EventLibrary:
    """进程内单例：默认事件库（首次调用约 0.15s / 十兆级 JSON）。"""
    return EventLibrary.load()


# ---------------------------------------------------------------------------
# 三、视觉层：读图、找选项按钮、给按钮配色分档
# ---------------------------------------------------------------------------

def _imread(path: Path | str) -> np.ndarray | None:
    """读图（优先命中内存 FrameStore，未命中再走 fromfile + imdecode）。"""
    from app.core import frame_store
    return frame_store.read_bgr(path)


def _to_base(img: np.ndarray) -> tuple[np.ndarray, float, float]:
    """统一到 720×1280 基准坐标系。

    返回 (基准图, sx, sy)，其中 sx = 原图宽/720、sy = 原图高/1280。
    换算是双向线性的：基准坐标 = 原图坐标 / sx；原图坐标 = 基准坐标 × sx。
    （1440×2560 时 sx=sy=2。）
    """
    h, w = img.shape[:2]
    if (w, h) == (BASE_W, BASE_H):
        return img, 1.0, 1.0
    sx, sy = w / BASE_W, h / BASE_H
    return cv2.resize(img, (BASE_W, BASE_H), interpolation=cv2.INTER_AREA), sx, sy


def _detect_option_rows(base: np.ndarray) -> list[tuple[int, int, int, int]]:
    """在基准图里找「整行选项按钮」，返回 [(x0,y0,x1,y1)]（基准坐标系）。

    做法（移植 MaaUma event_options.detect_event_option_layout）：
      1. 只在 y∈[25%,72%]、x∈[2%,98%] 的主区域找，避开顶栏和底部按钮；
      2. 选项按钮是近白色圆角长条 → HSV 里取「低饱和 + 高亮度」掩码；
      3. 横向闭运算把文字孔洞连起来，取外轮廓；
      4. 只保留「宽 > 0.65 屏宽、高 > 2% 屏高」的框；
      5. 竖直方向间距超过 1.5% 屏高就认为是下一个按钮（否则是同一个按钮被切成两半，合并）。

    这套规则对「两选项竖排」和「三选项竖排」都成立；单选项事件也能找到一个。
    """
    h, w = base.shape[:2]
    x_off, y_off = int(w * 0.02), int(h * 0.25)
    crop = base[y_off:int(h * 0.72), x_off:int(w * 0.98)]
    if crop.size == 0:
        return []
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = ((hsv[:, :, 1] < 80) & (hsv[:, :, 2] > 170)).astype("uint8") * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 21), np.uint8), iterations=1)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = [cv2.boundingRect(c) for c in contours]
    boxes = [b for b in boxes if b[2] > w * 0.65 and b[3] > h * 0.02]
    boxes.sort(key=lambda b: b[1])
    merged: list[list[int]] = []
    for box in boxes:
        if not merged:
            merged.append(list(box))
            continue
        prev = merged[-1]
        if box[1] - (prev[1] + prev[3]) > h * 0.015:
            merged.append(list(box))
        else:  # 同一个按钮被文字切开：并成一条
            x0, y0 = min(prev[0], box[0]), prev[1]
            x1 = max(prev[0] + prev[2], box[0] + box[2])
            y1 = max(prev[1] + prev[3], box[1] + box[3])
            merged[-1] = [x0, y0, x1 - x0, y1 - y0]
    rows = []
    for x, y, bw, bh in merged:
        x0, y0 = x_off + x, y_off + y
        x1, y1 = x0 + bw, y0 + bh
        # 结构过滤：够宽、高度像一条按钮、横向居中
        if bw < w * 0.60 or not (h * 0.025 <= bh <= h * 0.11):
            continue
        if abs((x0 + x1) / 2 - w / 2) > w * 0.06:
            continue
        rows.append((x0, y0, x1, y1))
    rows.sort(key=lambda r: r[1])
    if len(rows) < 2:
        return rows
    # 多行时要求「间距/高度都规矩」，否则更像别的列表而不是选项按钮
    gaps = [b[1] - a[3] for a, b in zip(rows, rows[1:])]
    heights = [r[3] - r[1] for r in rows]
    if not all(h * 0.004 <= g <= h * 0.06 for g in gaps):
        return []
    if max(heights) - min(heights) > 0.25 * max(heights):
        return []
    return rows


def _row_kind(base: np.ndarray, rect: tuple[int, int, int, int]) -> str:
    """给选项按钮一个**纯视觉**配色分档（不是游戏语义，不代表推荐）。

    取值：green / amber / blue / red / white / other / unknown
      green  绿系边框（常见于「正面/普通」选项按钮）
      amber  黄橙系边框（常见于第二选项，示例截图第二个就是）
      blue   蓝系
      red    红系（往往是危险/中止类）
      white  近白无彩色（边框取不到色，填充也接近白）
      other  其它色相

    做法（实测有效的那一种）：颜色信息在**按钮边框**上（示例里第一条 H=43 绿、
    第二条 H=23 黄），而按钮内部是近白填充。所以从外框上下各向外探 10px，
    取第一个「饱和且够亮」的像素当边框色；5 个采样列里至少 3 列落在同一色相桶才认。
    取不到边框色时退回"填充色偏色"判断（绿白/黄白），再不行给 white。

    注意：这个字段只回答"这个按钮长什么颜色"，与收益/风险**无关**。
    """
    x0, y0, x1, y1 = rect
    h, w = base.shape[:2]
    hsv = cv2.cvtColor(base, cv2.COLOR_BGR2HSV)
    hues: list[int] = []
    for frac in (0.15, 0.3, 0.5, 0.7, 0.85):
        x = int(min(w - 1, max(0, x0 + (x1 - x0) * frac)))
        for y in list(range(y0 - 1, max(y0 - 10, 0), -1)) + list(range(y1 + 1, min(y1 + 10, h))):
            hue, sat, val = hsv[y, x]
            if sat >= 90 and val >= 120:
                hues.append(int(hue))
                break

    def bucket(hue: int) -> str:
        if 35 <= hue <= 95:
            return "green"
        if 15 <= hue < 35:
            return "amber"
        if 95 < hue <= 130:
            return "blue"
        if hue < 15 or hue >= 150:
            return "red"
        return "other"

    if hues:
        counts: dict[str, int] = {}
        for hue in hues:
            counts[bucket(hue)] = counts.get(bucket(hue), 0) + 1
        best = max(counts, key=lambda k: counts[k])
        if counts[best] >= 3:
            return best
    # 退路：看填充色的通道偏色（淡绿白 vs 淡黄白）
    strips = [
        base[y0 + 7:y0 + 13, x0 + 40:x1 - 40],
        base[max(y0 + 14, y1 - 13):y1 - 7, x0 + 40:x1 - 40],
    ]
    strips = [s for s in strips if s.size]
    if not strips:
        return "unknown"
    pixels = np.concatenate([s.reshape(-1, 3) for s in strips]).astype(np.float32)
    b, g, r = (float(v) for v in np.median(pixels, axis=0))
    if g - b >= 4 and g >= r:
        return "green"
    if r - b >= 4 and r >= g:
        return "amber"
    return "white"


# ---- OCR 辅助 -------------------------------------------------------------

def _ocr_lines(path: Path | str) -> list[dict]:
    """整图 OCR，返回 [{'text','x','y','w','h','cx','cy'}]（原图像素坐标）。

    没有 Windows OCR（winsdk/语言包缺失）时返回空列表——此时 parse_event 只能靠视觉
    几何判界面，标题/选项文字为 None，decision 会显式标注"没读到文字"。
    """
    if ocr_image is None:
        return []
    try:
        lines = ocr_image(path)
    except Exception:  # noqa: BLE001 - OCR 失败不该让整条链路崩
        return []
    return [
        {
            "text": ln.text,
            "x": int(ln.x), "y": int(ln.y), "w": int(ln.w), "h": int(ln.h),
            "cx": int(ln.x + ln.w / 2), "cy": int(ln.y + ln.h / 2),
        }
        for ln in lines
    ]


def _ocr_box(path: Path | str, box: tuple[float, float, float, float], scale: int = 3) -> list[dict]:
    """按比例框（0~1 相对坐标）裁剪并放大 OCR，返回原图像素坐标的行。"""
    if ocr_region is None:
        return []
    h_img, w_img = _image_size(path)
    l, t, r, b = (int(box[0] * w_img), int(box[1] * h_img), int(box[2] * w_img), int(box[3] * h_img))
    if r - l < 8 or b - t < 8:
        return []
    try:
        lines = ocr_region(path, (l, t, r, b), scale)
    except Exception:  # noqa: BLE001
        return []
    return [
        {
            "text": ln.text,
            "x": int(ln.x), "y": int(ln.y), "w": int(ln.w), "h": int(ln.h),
            "cx": int(ln.x + ln.w / 2), "cy": int(ln.y + ln.h / 2),
        }
        for ln in lines
    ]


_SIZE_CACHE: dict[str, tuple[int, int]] = {}


def _image_size(path: Path | str) -> tuple[int, int]:
    """读图尺寸（走 cv2 解码，兼容中文路径；带缓存，OCR 前的多次调用共用）。"""
    key = str(path)
    if key not in _SIZE_CACHE:
        img = _imread(path)
        _SIZE_CACHE[key] = (0, 0) if img is None else (img.shape[0], img.shape[1])
    return _SIZE_CACHE[key]


def _read_header(lines: list[dict]) -> tuple[str | None, str]:
    """读事件类型条（画面上部那行小字），返回 (原文, 类别)。

    类别 category：
      character = 育成马娘自己的角色事件（台服「培育賽馬娘事件」/ 国服「养成优俊少女事件」）
      support   = 支援卡事件（「協助卡事件」/「协助卡事件」）
      unknown   = 没读到/认不出

    只在画面上部 33% 找，避免把正文里出现的"赛马娘事件"当成标题条。
    """
    upper = [ln for ln in lines if ln["cy"] < BASE_H * 0.33]
    for line in upper:
        text = line["text"].replace(" ", "")
        for frag in _HEADER_SUPPORT:
            if frag in text:
                return _clean_text(text), "support"
        for frag in _HEADER_CHARACTER:
            if frag in text:
                return _clean_text(text), "character"
    return None, "unknown"


def _common_suffix(values: list[str]) -> str | None:
    """求多条候选文本的**最长公共后缀**（用于标题 OCR 的交叉校验）。

    例：720p 读到「宴會要開始了！」，1440p 读到「生一、宴會要開始了！」
    （开头混进了标题条左边的小图标）→ 公共后缀 =「宴會要開始了！」，前面的杂字被丢掉。
    只有 1 条候选时直接返回它；公共后缀太短（<3 字或不到较短候选的一半）时返回较长的候选，
    避免把两条无关文本切出一个残句。
    """
    values = [v for v in values if v]
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    shortest = min(values, key=len)
    suffix = ""
    for i in range(1, len(shortest) + 1):
        tail = shortest[-i:]
        if all(v.endswith(tail) for v in values):
            suffix = tail
        else:
            break
    if len(suffix) >= 3 and len(suffix) >= len(shortest) * 0.5:
        return suffix
    return max(values, key=len)


def _read_title(path: Path | str, lines: list[dict]) -> str | None:
    """读事件标题（标题条上的大字）。

    优先级：
      1. 标题条区域（y 17%~25%）两次 OCR 交叉校验：一次宽框（0.05~0.95）、一次窄框
         （0.18~0.95，躲开标题条左边的小图标），再取最长公共后缀去掉开头杂字；
      2. 整图 OCR 里"类型条下一行"的兜底；
      3. 最上部最宽的一行（再兜底）。
    会剔掉类型条本身和 UI 标签（選項效果/SKIP/縮短版…）。
    """
    def _is_label(text: str) -> bool:
        t = text.replace(" ", "")
        if any(any(frag in t for frag in group) for group in (_HEADER_SUPPORT, _HEADER_CHARACTER)):
            return True
        return any(label in t for label in _UI_LABELS)

    # 1) 标题条 OCR，两个框位交叉校验
    runs: list[str] = []
    for box in ((0.05, 0.170, 0.95, 0.250), (0.145, 0.170, 0.95, 0.250)):
        for scale in (3, 2):
            candidates = [
                ln for ln in _ocr_box(path, box, scale)
                if _cjk_count(ln["text"]) >= 2 and not _is_label(ln["text"])
            ]
            if candidates:
                best = max(candidates, key=lambda ln: (_cjk_count(ln["text"]), ln["w"]))
                cleaned = _clean_text(best["text"])
                if _cjk_count(cleaned) >= 2:
                    runs.append(cleaned)
                break
    title = _common_suffix(runs)
    if title:
        return title

    # 2) 整图 OCR 兜底："类型条"后紧跟的一行
    for i, line in enumerate(lines):
        t = line["text"].replace(" ", "")
        if any(any(frag in t for frag in group) for group in (_HEADER_SUPPORT, _HEADER_CHARACTER)):
            for nxt in lines[i + 1:i + 4]:
                if _cjk_count(nxt["text"]) >= 2 and not _is_label(nxt["text"]):
                    return _clean_text(nxt["text"])
    # 3) 再兜底：整图里最像标题的一行（在上部、够长、不是标签）
    upper = [ln for ln in lines if ln["cy"] < BASE_H * 0.30 and 2 <= _cjk_count(ln["text"]) <= 30]
    if upper:
        return _clean_text(max(upper, key=lambda ln: ln["w"])["text"])
    return None


def _read_option_text(path: Path | str, lines: list[dict], rect: tuple[int, int, int, int]) -> str | None:
    """读某个选项按钮上的文字。

    先复用整图 OCR（命中的行只要中心落在按钮框里就行，最省一次 OCR），
    没命中再单独裁这个按钮放大 OCR。
    """
    x0, y0, x1, y1 = rect
    inside = [
        ln for ln in lines
        if y0 <= ln["cy"] <= y1 and x0 <= ln["cx"] <= x1 and _cjk_count(ln["text"]) >= 1
    ]
    if inside:
        best = max(inside, key=lambda ln: (_cjk_count(ln["text"]), ln["w"]))
        return _clean_text(best["text"]) or None
    # 单独裁剪 OCR：留 8px 边，放大 2 倍
    h_img, w_img = _image_size(path)
    if w_img == 0:
        return None
    box = ((x0 + 55) / w_img, (y0 + 6) / h_img, (x1 - 55) / w_img, (y1 - 6) / h_img)
    candidates = [ln for ln in _ocr_box(path, box, 2) if _cjk_count(ln["text"]) >= 1]
    if not candidates:
        return None
    return _clean_text(max(candidates, key=lambda ln: (_cjk_count(ln["text"]), ln["w"]))["text"]) or None


def _read_speaker(path: Path | str, lines: list[dict], rows: list[tuple[int, int, int, int]],
                  image_h: int) -> str | None:
    """读说话人名牌（角色名）。

    名牌一般在选项下方、屏幕左侧（本例在「選項效果」按钮同一水平高度）。
    取「選項效果」按钮的 y 为中心，往左 55% 宽、上下各留一段去 OCR。
    读不到就返回 None —— 不猜（游戏里白字绿底的名牌 Windows OCR 基本读不出）。
    """
    anchor = next(
        (ln for ln in lines if any(label == ln["text"].replace(" ", "") for label in _LABEL_OPTION_EFFECT)),
        None,
    )
    if anchor is not None:
        cy = anchor["cy"]
    elif rows:
        cy = rows[-1][3] + int(BASE_H * 0.09)
    else:
        cy = int(image_h * 0.72)
    h_img, w_img = _image_size(path)
    if w_img == 0:
        return None
    top = max(0.0, (cy - 55) / h_img)
    bottom = min(1.0, (cy + 45) / h_img)
    candidates = []
    for scale in (4, 3):
        for line in _ocr_box(path, (0.03, top, 0.55, bottom), scale):
            text = _clean_text(line["text"])
            if _cjk_count(text) < 2 or len(text) > 12:
                continue
            if any(label in text for label in _UI_LABELS):
                continue
            # 名牌不会跨在选项按钮上
            if any(r[1] - 4 <= line["cy"] <= r[3] + 4 for r in rows):
                continue
            candidates.append(text)
        if candidates:
            break
    if not candidates:
        return None
    # 同一段文字多尺度会出现多次，取出现次数最多的
    return max(set(candidates), key=candidates.count)


def _find_label(lines: list[dict], labels: tuple[str, ...]) -> bool:
    """OCR 行里是否出现某个 UI 标签（用于判断按钮在不在）。"""
    for line in lines:
        text = line["text"].replace(" ", "").upper()
        if any(label.upper() in text for label in labels):
            return True
    return False


def _layout_name(rows: list[tuple[int, int, int, int]], *, option_effect: bool,
                 skip: bool, shorten: bool) -> str:
    """拼一句 layout 描述（结构化字符串，便于日志/回归比对）。

    形如 "dialog_two_vertical+option_effect+skip+shorten"：
      dialog_<n>_vertical  底部对话框 + <n> 个竖排整行选项（n=1/2/3/4/5）
      single_row           只有一个宽按钮（通常是"继续/确定"而不是选项）
      none                 没找到选项按钮
      +option_effect      右下角有「選項效果」按钮
      +skip / +shorten    底部有 SKIP / 縮短版
    """
    if not rows:
        return "none"
    if len(rows) > 5:
        return "unknown"
    return "dialog_%d_vertical" % len(rows) + (
        "+option_effect" if option_effect else ""
    ) + ("+skip" if skip else "") + ("+shorten" if shorten else "")


# ---------------------------------------------------------------------------
# 四、parse_event：一张截图 → 结构化事件
# ---------------------------------------------------------------------------

def parse_event(image_path: Path | str) -> dict:
    """识别当前截图是不是「事件对话框」，并解析出标题/说话人/选项。

    参数
    ----
    image_path : 截图路径（PNG/JPG 均可，720×1280 或任意同比例分辨率）

    返回 dict
    ----
    is_event : bool
        是不是事件对话框。判据＝找到 1~5 条规整的整行按钮，且（选项数≥2 或 读到标题/类型条/
        选项效果按钮）。找不到按钮、或按钮间距/高度不规整一律 False。
    title : str | None
        **事件名**（标题条上的大字，如「宴會要開始了！」）。注意：不是角色名；
        角色名在 speaker。读不到时为 None。
    speaker : str | None
        **说话人/事件归属角色名**（选项下方绿色名牌上的字，如「里見光鑽」）。
        Windows OCR 读不出白字绿底，经常是 None；读不到不代表没有。
    options : list[dict]
        选项列表，按画面从上到下排（index=1 是最上面那个）。每项：
          index   int     序号（1 起；与事件库 option.index 的对应关系见 option_order_basis）
          text    str|None 按钮上的文字（OCR，可能少字；读不到为 None）
          rect    (x0,y0,x1,y1) **原图像素坐标**的按钮外框；点击点 = 框中心。
                            用途：点击、调试可视化、跨分辨率换算。
          kind    str|None 「纯视觉配色分档」green/amber/blue/red/white/other，
                            只描述 UI 颜色，**不代表推荐/收益/风险**；
                            用途是调试与启发式提示，参与决策时只作极弱信号。
          center  (x,y)   原图像素坐标的按钮中心（点击用，等于 rect 的中心）
          width/height    int 按钮宽高（原图像素，便于校验分辨率是否一致）
    layout : str
        对话框形态描述，如 "dialog_two_vertical+option_effect+skip+shorten"
        （含义见 `_layout_name`）。

    额外字段（便于排错，不影响上面的契约）
    ----
    category : "character" | "support" | "unknown"
        事件类别：character=育成马娘角色事件；support=支援卡事件；unknown=没读到类型条。
        决定「事件库能不能覆盖」：本库只有支援卡事件。
    header : str | None   类型条原文（如「培育賽馬娘事件」）。OCR 常只读到片段
                          （本例是「馬娘事」），所以它只作类别证据，不作事件身份。
    script : "traditional" | "simplified" | "ja" | "unknown"
        标题看起来是繁体/简体/日文（`script_hint()` 的结论）。用途：判断当前是台服还是国服
        客户端、解释"为什么国服名对不上"。只是提示，**不参与打分**。
    option_effect_button : bool  右下角有没有「選項效果」按钮。
    screen_size : (w,h)   原图尺寸。
    basis : list[str]     判定依据（option_rows/title_ocr/header/option_effect_button）。
    ocr_lines : list[dict] 整图 OCR 原始行（text/x/y/w/h），排错用。
    """
    path = Path(image_path)
    img = _imread(path)
    if img is None:
        raise RuntimeError(f"读不到截图: {path}")
    h_img, w_img = img.shape[:2]
    if w_img > h_img:
        # 事件对话框是竖屏的；横屏图（模拟器横置/截图方式不对）直接判否，不做拉伸猜测
        return {
            "is_event": False, "title": None, "speaker": None, "options": [], "layout": "none",
            "category": "unknown", "header": None, "script": "unknown",
            "option_effect_button": False, "screen_size": (w_img, h_img),
            "basis": ["landscape_image"], "ocr_lines": [],
        }
    base, sx, sy = _to_base(img)

    # --- 1) 视觉：找选项按钮（基准坐标） -------------------------------------
    rows_base = _detect_option_rows(base)
    # 换回原图坐标（点击必须用原图坐标）：原图 = 基准 × 缩放比
    rows = [
        (int(round(x0 * sx)), int(round(y0 * sy)), int(round(x1 * sx)), int(round(y1 * sy)))
        for x0, y0, x1, y1 in rows_base
    ]

    # --- 1.5) 极速非事件早退：无选项框时只 OCR 顶部类型条窄带，避免每帧 500ms 整图 OCR ---
    if not rows_base:
        hx0, hy0 = 0, int(round(145 * sy))
        hx1, hy1 = w_img, min(h_img, int(round(295 * sy)))
        try:
            hdr_raw = ocr_region(path, (hx0, hy0, hx1, hy1), scale=1) if ocr_region is not None else []
        except Exception:  # noqa: BLE001
            hdr_raw = []
        hdr_lines = [
            {"text": ln.text, "x": ln.x, "y": ln.y, "w": ln.w, "h": ln.h, "cx": ln.cx, "cy": ln.cy}
            for ln in hdr_raw
        ]
        fast_header, fast_cat = _read_header(hdr_lines)
        if not fast_header:
            return {
                "is_event": False, "title": None, "speaker": None, "options": [], "layout": "none",
                "category": "unknown", "header": None, "script": "unknown",
                "option_effect_button": False, "screen_size": (w_img, h_img),
                "basis": ["fast_no_options_no_header"], "ocr_lines": [],
            }

    # --- 2) OCR：类型条 / 标题 / 选项文字 / 名牌 -----------------------------
    lines = _ocr_lines(path)
    header, category = _read_header(lines)
    title = _read_title(path, lines)
    option_effect = _find_label(lines, _LABEL_OPTION_EFFECT)
    skip = _find_label(lines, _LABEL_SKIP)
    shorten = _find_label(lines, _LABEL_SHORTEN)
    speaker = _read_speaker(path, lines, rows, h_img) if rows or option_effect else None

    options = []
    for i, (rect_orig, rect_base) in enumerate(zip(rows, rows_base), 1):
        text = _read_option_text(path, lines, rect_orig)
        kind = _row_kind(base, rect_base)
        x0, y0, x1, y1 = rect_orig
        options.append({
            "index": i,                                   # 序号：画面从 1（最上面）开始
            "text": text,                                 # 按钮文字（OCR，可能不完整）
            "rect": (x0, y0, x1, y1),                     # 原图像素外框；用途=点击/调试
            "kind": kind,                                 # 视觉配色分档（不是游戏语义）
            "center": ((x0 + x1) // 2, (y0 + y1) // 2),    # 点击点
            "width": x1 - x0,                             # 宽度（原图像素）
            "height": y1 - y0,                            # 高度（原图像素）
        })

    # --- 3) 判界面：是不是事件对话框 -----------------------------------------
    basis = []
    if rows:
        basis.append("option_rows")
    if title:
        basis.append("title_ocr")
    if header:
        basis.append("header")
    if option_effect:
        basis.append("option_effect_button")
    is_event = bool(rows) and bool(
        len(rows) >= 2 or (title and (option_effect or header))
    )
    if rows and len(rows) == 1 and not (title or header or option_effect):
        # 只有一个白条可能是别处的按钮（"继续""确定"），没有旁的证据就不算事件
        is_event = False

    return {
        "is_event": is_event,
        "title": title,
        "speaker": speaker,
        "options": options,
        "layout": _layout_name(rows, option_effect=option_effect, skip=skip, shorten=shorten),
        # 以下为排错/上下文辅助字段
        "category": category,
        "header": header,
        "script": script_hint(title),   # 标题看着像繁体/简体/日文（只是提示，不参与打分）
        "option_effect_button": option_effect,
        "screen_size": (w_img, h_img),
        "basis": basis,
        "ocr_lines": lines,
    }


# ---------------------------------------------------------------------------
# 五、选项打分：把库里的 effects 折成一个可比较的分
# ---------------------------------------------------------------------------

def _weights(context: dict) -> dict:
    """合并默认权重与 context["weights"] 覆盖。"""
    weights = dict(DEFAULT_WEIGHTS)
    override = context.get("weights")
    if isinstance(override, dict):
        for key, value in override.items():
            if key in weights and isinstance(value, (int, float)):
                weights[key] = float(value)
    return weights


def _stat_weights(context: dict) -> dict:
    """五维属性权重：默认 1.0，可用 context["stat_weights"] 单独调（如耐力已经够了就调低）。"""
    base = {stat: 1.0 for stat in ("speed", "stamina", "power", "guts", "wit")}
    override = context.get("stat_weights")
    if isinstance(override, dict):
        for stat, value in override.items():
            if stat in base and isinstance(value, (int, float)):
                base[stat] = float(value)
    return base


def _energy_value(amount: float, context: dict, weights: dict) -> tuple[float, str]:
    """把「体力±N」折成分，并处理溢出（体力满了回血是浪费）。

    返回 (分数, 依据说明)
      - context 给了 vitality(0~100 的体力条百分比) 与 max_vitality 时，只算"能真正装进去"的部分；
      - 没给就假设不溢出（会在依据里写明）。
    """
    max_vitality = context.get("max_vitality")
    vitality = context.get("vitality")
    if isinstance(vitality, (int, float)) and isinstance(max_vitality, (int, float)) and max_vitality > 0:
        current = max_vitality * float(vitality) / 100.0
        after = min(max_vitality, max(0.0, current + amount))
        usable = after - current
        note = f"体力{amount:+.0f}（实际可用{usable:+.0f}，体力条 {float(vitality):.0f}%）"
        return usable * weights["energy"], note
    return amount * weights["energy"], f"体力{amount:+.0f}（没给当前体力，按不溢出估算）"


def _hint_value(effect: dict, context: dict, weights: dict) -> tuple[float, str]:
    """技能启发/授予技能的分数。

    - 目标技能（context["target_skills"] 里点名）→ skill_hint_target
    - 已经学会的技能 → 0（学会的启发没用）
    - 负面技能（名字带 ×/#，或 skill_kind=negative）→ skill_negative
    - 其它 → skill_hint_generic
    target_skills 支持三种写法：游戏 db_id（"200762"）、带前缀的 skill_id（"cn:大胃储备"）、国服名。
    """
    names = {str(v) for v in (
        effect.get("skill_id"), effect.get("db_id"), effect.get("name_zh_cn"),
        str(effect.get("skill_id") or "").split(":")[-1],
    ) if v}
    targets = {str(v) for v in (context.get("target_skills") or [])}
    learned = {str(v) for v in (context.get("learned_skills") or [])}
    label = effect.get("name_zh_cn") or effect.get("skill_id") or "技能"
    if names & learned:
        return 0.0, f"「{label}」已学会（无价值）"
    if names & targets:
        return weights["skill_hint_target"], f"目标技能「{label}」的启发"
    if "×" in label or "#" in label:
        return weights["skill_negative"], f"负面技能「{label}」"
    return weights["skill_hint_generic"], f"「{label}」启发（非目标技能，估值很低）"


def _branch_value(branch: dict, context: dict, weights: dict, stat_weights: dict) -> dict:
    """给一个结果分支（branches[] 的一项）打分。

    返回 {'score', 'components', 'effects', 'unknown_effects', 'notes'}
      score            该分支的参考分（分值口径见 DEFAULT_WEIGHTS，全部是人工估计）
      components       {组件: 小计分}，便于解释"为什么高"
      effects          逐条效果 + 本次折算的分（_value/_basis），原样回报库里的数据
      unknown_effects  没法定价的效果（如体力上限、未知奖励）
      notes            中文解释
    """
    comps: dict[str, float] = {}
    unknown: list[dict] = []
    notes: list[str] = []
    effects_out: list[dict] = []
    has_chain_end_effect = False

    for effect in branch.get("effects") or []:
        kind = effect.get("kind")
        value = effect.get("value")
        amount = value if isinstance(value, (int, float)) and not isinstance(value, bool) else None
        entry = dict(effect)
        entry["_value"] = None
        entry["_basis"] = ""
        if kind in _STAT_KINDS and amount is not None:
            stat = _STAT_KINDS[kind]
            gain = amount * weights["stat"] * stat_weights[stat]
            comps[stat] = comps.get(stat, 0.0) + gain
            entry["_value"] = gain
            entry["_basis"] = f"{_STAT_CN[stat]}{amount:+.0f} × 权重{weights['stat'] * stat_weights[stat]:.2f}"
        elif kind == "skill_points" and amount is not None:
            gain = amount * weights["skill_points"]
            comps["skill_points"] = comps.get("skill_points", 0.0) + gain
            entry["_value"] = gain
            entry["_basis"] = f"技能Pt{amount:+.0f} × {weights['skill_points']}"
        elif kind == "energy" and amount is not None:
            gain, basis = _energy_value(amount, context, weights)
            comps["energy"] = comps.get("energy", 0.0) + gain
            entry["_value"] = gain
            entry["_basis"] = basis
        elif kind == "mood" and amount is not None:
            gain = amount * weights["mood"]
            comps["mood"] = comps.get("mood", 0.0) + gain
            entry["_value"] = gain
            entry["_basis"] = f"干劲{amount:+.0f}级 × {weights['mood']}"
        elif kind == "bond" and amount is not None:
            gain = amount * weights["bond"]
            comps["bond"] = comps.get("bond", 0.0) + gain
            entry["_value"] = gain
            entry["_basis"] = f"羁绊{amount:+.0f} × {weights['bond']}"
        elif kind in {"skill_hint", "grant_skill"}:
            gain, basis = _hint_value(effect, context, weights)
            comps["skill"] = comps.get("skill", 0.0) + gain
            entry["_value"] = gain
            entry["_basis"] = basis
        elif kind == "chain_end":
            has_chain_end_effect = True
            gain = weights["chain_end"]
            comps["chain"] = comps.get("chain", 0.0) + gain
            entry["_value"] = gain
            entry["_basis"] = "结束连续事件（后续段/技能路径的期望损失，经验估值）"
        elif kind == "outing_unlock":
            gain = 0.0 if context.get("outing_unlocked") is True else weights["outing_unlock"]
            comps["outing"] = comps.get("outing", 0.0) + gain
            entry["_value"] = gain
            entry["_basis"] = "已解锁外出，本次无额外价值" if gain == 0 else "解锁外出"
        elif kind in {"max_energy", "max_vitality"}:
            # 体力上限只影响未来的"可装体力"，本模块不给它定价（避免把未来收益算成现价）
            unknown.append(entry)
            entry["_basis"] = "体力上限：未来收益未定价（不计分，仅提示）"
            notes.append(f"体力上限{amount:+.0f} 未定价")
        else:
            unknown.append(entry)
            entry["_basis"] = "未识别的效果类型，未定价"
            notes.append(f"未识别效果 kind={kind!r}")
        effects_out.append(entry)

    # 分支级 chain_end 标记（与 effect 级重复时不重复扣分）
    if branch.get("chain_end") and not has_chain_end_effect:
        comps["chain"] = comps.get("chain", 0.0) + weights["chain_end"]
        notes.append("分支标记 chain_end=true，扣连续事件分")
    if branch.get("outing_unlock") and "outing" not in comps:
        comps["outing"] = comps.get("outing", 0.0) + (
            0.0 if context.get("outing_unlocked") is True else weights["outing_unlock"]
        )
    for raw in branch.get("unknown_rewards") or []:
        unknown.append({"kind": "unknown_reward", "raw": raw})
        notes.append(f"未整理的原始奖励码 {raw!r}")
    if branch.get("effect_basis") == "outcome_unknown":
        notes.append("分支结果未知（outcome_unknown）")

    score = round(sum(comps.values()), 4)
    return {
        "score": score,
        "components": {k: round(v, 4) for k, v in comps.items()},
        "effects": effects_out,
        "unknown_effects": unknown,
        "notes": notes,
    }


def _score_option(option: dict, context: dict, weights: dict, stat_weights: dict) -> dict:
    """给一个选项打分（把它的所有分支合成一个期望分）。

    分支处理（移植 MaaUma 的口径）：
      - 所有分支 probability 都是数字且和为 1 → 按概率加权（reference_probabilities）
      - 否则 → 取**最差**的已知分支（worst_known_branch），概率未知时不许乐观
    返回 {'score','components','branch_basis','unguaranteed','unknown_effects','effects','note'}
    """
    branches = option.get("branches") or [{}]
    values = [_branch_value(b, context, weights, stat_weights) for b in branches]
    probs = [b.get("probability") for b in branches]
    known = (
        len(branches) > 1
        and all(isinstance(p, (int, float)) for p in probs)
        and abs(float(sum(probs)) - 1.0) < 1e-6
    )
    if known:
        score = sum(v["score"] * float(p) for v, p in zip(values, probs))
        comps: dict[str, float] = {}
        for v, p in zip(values, probs):
            for key, sub in v["components"].items():
                comps[key] = comps.get(key, 0.0) + sub * float(p)
        chosen = values
        branch_basis = "reference_probabilities"   # 库给了可信概率 → 加权期望
    else:
        worst = min(values, key=lambda v: v["score"])
        score = worst["score"]
        comps = dict(worst["components"])
        chosen = [worst]
        branch_basis = ("unconditional" if len(branches) == 1
                        else "worst_known_branch_probability_unknown")
    unknown = [u for v in values for u in v["unknown_effects"]]
    unguaranteed = bool(unknown) or any(b.get("effect_basis") == "outcome_unknown" for b in branches)
    chain_transition = option.get("chain_transition")
    note_bits = []
    for v in chosen:
        note_bits.extend(v["notes"])
    if chain_transition == "end":
        note_bits.append("选中后连续事件中断（chain_transition=end）")
    elif chain_transition == "outcome_dependent":
        note_bits.append("是否中断取决于结果（概率未知）")
    return {
        "score": round(score, 4),
        "components": {k: round(v, 4) for k, v in comps.items()},
        "branch_basis": branch_basis,
        "unguaranteed": unguaranteed,
        "unknown_effects": unknown,
        "effects": [e for v in chosen for e in v["effects"]],
        "chain_transition": chain_transition,
        "note": "；".join(dict.fromkeys(note_bits)),
    }


# ---------------------------------------------------------------------------
# 六、decide：匹配事件库 + 打分 + 选出选项（库不覆盖时显式走启发式）
# ---------------------------------------------------------------------------

def _confidence(match_mode: str | None, *, margin: float, deck_in_deck: bool | None,
                winner_unguaranteed: bool, ambiguous: bool = False) -> float:
    """置信度公式（0~1，人工标定，全部写在这一个函数里便于复核）：

        base    = 事件名命中档位（exact .90 / normalized .88 / one_edit .70 / fuzzy .50）
        scope   = 卡组核对过且在场 ×1.0；给了卡组但不在场 ×0.7；没给卡组 ×0.85
        margin  = (第一名-第二名) 分差换算到 0~1，按 15 分一档 → ×(0.6+0.4×档)
        penalty = 赢家带未定价收益/概率未知 ×0.75；身份歧义 ×0.5
    最终夹到 [0.05, 0.98]。
    """
    if ambiguous:
        return 0.1
    base = _MATCH_CONFIDENCE.get(match_mode or "", 0.4)
    if deck_in_deck is True:
        scope = 1.0
    elif deck_in_deck is False:
        scope = 0.7
    else:
        scope = 0.85
    norm = min(1.0, max(0.0, margin / 15.0))
    conf = base * scope * (0.6 + 0.4 * norm)
    if winner_unguaranteed:
        conf *= 0.75
    return round(min(0.98, max(0.05, conf)), 2)


def _heuristic_pick(options: list[dict], context: dict, *, notes: list[str]) -> dict:
    """事件库用不上时的启发式（顺序固定，每一步都写清依据）。

    规则 1  用户指定（context["prefer_index"]，1 起）→ 直接采纳，置信度 0.9。
    规则 2  「追加的自主训练」家族：只有这一族的效果能靠公开资料确定（上排 体力-5+上次训练
            属性+5，下排 体力+5）。体力<100 选下排回体力，否则选上排拿属性。置信度 0.3。
    规则 3  只有一个选项 → 就是它（无可选）。
    规则 4  兜底：选**最上面**的选项，但必须显式标成"没有依据的保守回退"，
            置信度 0.15，needs_review=True，reason 里写清为什么不能瞎选。
    """
    scores: dict[int, dict] = {}
    for opt in options:
        scores[opt["index"]] = {
            "score": None,
            "text": opt.get("text"),
            "kind": opt.get("kind"),
            "note": "启发式模式：没有库内收益数据，不打分",
        }

    # 规则 1：用户指定
    manual = context.get("prefer_index", context.get("manual_choice"))
    if isinstance(manual, int) and not isinstance(manual, bool) and 1 <= manual <= len(options):
        for idx in scores:
            scores[idx]["note"] = "用户指定" if idx == manual else "用户指定了别的选项"
        return {
            "pick": manual,
            "confidence": 0.9,
            "reason": "按 context.prefer_index 的用户指定选第 %d 个选项（不依赖事件库）" % manual,
            "scores": scores,
            "needs_review": False,
        }

    # 规则 2：追加的自主训练家族
    title = title_key(context.get("_title") or "")
    family = {title_key(t) for t in _ADDITIONAL_TRAINING_TITLES}
    if title and title in family and len(options) == 2:
        vitality = context.get("vitality")
        if isinstance(vitality, (int, float)) and vitality < 100:
            pick, why = 2, "体力条 %.0f%%（未满）→ 选下排 +5 体力" % float(vitality)
        else:
            pick, why = 1, "体力没缺（或未知）→ 选上排 上次训练属性+5"
        for idx in scores:
            scores[idx]["note"] = "追加的自主训练家族规则（公开资料确认的效果）"
        notes.append("该标题属于「追加的自主训练」家族，用家族规则而非事件库打分")
        return {
            "pick": pick,
            "confidence": 0.3,
            "reason": "事件库不含这族数据，改用「追加的自主训练」家族规则：" + why,
            "scores": scores,
            "needs_review": True,
        }

    # 规则 3：只有一个选项
    if len(options) == 1:
        scores[1]["note"] = "画面上只有一个选项（无可选）"
        return {
            "pick": 1,
            "confidence": 0.2,
            "reason": "画面上只有一个选项，直接点它（没有收益依据）",
            "scores": scores,
            "needs_review": True,
        }

    # 规则 4：保守回退 —— 明确声明"无依据"
    pick = 1
    for idx in scores:
        scores[idx]["note"] = (
            "没有依据时的保守回退：选最上面的选项（与 MaaUma 默认 choice=top 一致）"
            if idx == pick else "没有被选中：无依据时按保守回退处理"
        )
    return {
        "pick": pick,
        "confidence": 0.15,
        "reason": "事件库没有这一事件的收益数据，无法比较选项收益；按保守回退点最上面的选项"
                  "（不是因为它更好，只是因为没有依据时不做更冒险的选择）",
        "scores": scores,
        "needs_review": True,
    }


def decide(event: dict, *, library: EventLibrary | None = None,
           context: dict | None = None) -> dict:
    """给事件里的每个选项打分，选一个。

    参数
    ----
    event : dict
        `parse_event()` 的返回（至少要用 is_event/title/options/category）。
    library : EventLibrary | None
        事件库；None 时用 `default_library()`（data/events/support_library.json）。
    context : dict | None
        局面信息，全部可选，缺省时退化为中性假设：
          vitality          float  当前体力条百分比（0~100）。给了才能正确计算回体力溢出。
          max_vitality      float  体力上限（默认 110）。
          deck_card_ids     list   本次育成的 6 张支援卡 card_id；用于核对"命中的卡在不在场"。
          target_skills     list   目标技能（db_id / "cn:技能名" / 国服名都行），决定技能启发值。
          learned_skills    list   已学会的技能（同格式），学会的技能启发值算 0。
          stat_weights      dict   {speed/stamina/power/guts/wit: 倍数}，调高缺的属性。
          weights           dict   覆盖 DEFAULT_WEIGHTS 里的打分权重（见该常量注释）。
          outing_unlocked   bool   外出是否已解锁（True 时 outing_unlock 不再加分）。
          prefer_index      int    用户指定选第几个（1 起），走启发式规则 1。
          manual_choice     int    prefer_index 的别名。

    返回 dict
    ----
    pick : int | None
        要点的选项序号（1 起，对应 event["options"] 的顺序）；不是事件时 None。
    reason : str
        中文理由，**必须能看出依据**：命中了库里哪个事件（含命中档位）、
        每个选项的关键收益、为什么选它；库不覆盖时明确写"没有库内依据"。
    scores : dict[int, dict]
        每个选项的明细：
          score       float|None  参考分（None=启发式模式没打分）
          components  dict        {组件: 小计}
          effects     list        逐条效果 + _value/_basis（库里 original effect 原样带出）
          unknown_effects list   没法定价的效果（体力上限、未知奖励码…）
          unguaranteed bool      有没有"不是保证到手"的收益
          branch_basis str       分支合成方式（reference_probabilities / worst_known_branch…）
          note        str        一句话说明
          text/kind   OCR 文本与视觉配色（来自 parse_event）
    confidence : float
        0~1，公式见 `_confidence`。**低置信度就是"别太信"**，不是装饰。
    source : "library" | "heuristic"
        依据来源。library=真的用事件库收益算过分；heuristic=库没覆盖，走了启发式。
        绝不会有第三种含糊写法。
    额外字段
    ----
    matched : dict | None
        命中详情 {'event_id','story_id','mode','card_id','title_zh_cn','options'}。
    identity : dict
        身份证据：observed_title / bwiki 诊断 / 歧义候选 / scope。
    warnings : list[str]
        需要注意的地方（卡组未提供、模糊匹配、未定价收益、台服译名差异…）。
    needs_review : bool
        建议人工复核（低置信度或库不覆盖时为 True）。
    """
    context = dict(context or {})
    options = list(event.get("options") or [])
    base_out = {
        "pick": None,
        "reason": "",
        "scores": {},
        "confidence": 0.0,
        "source": "heuristic",
        "matched": None,
        "identity": {},
        "warnings": [],
        "needs_review": True,
    }
    if not event.get("is_event") or not options:
        base_out["reason"] = "这不是事件对话框（或没找到可点的选项按钮），不产生决策"
        return base_out

    lib = library or default_library()
    match = lib.match(event, context)
    identity = {
        "observed_title": event.get("title"),
        "category": event.get("category"),
        "header": event.get("header"),
        "matched_field": match.get("field"),
        "bwiki": match.get("bwiki"),
        "alternatives": match.get("alternatives") or [],
        "story_ids": match.get("story_ids") or [],
    }
    warnings: list[str] = list(match.get("notes") or [])
    base_out["identity"] = identity

    # ---- A. 事件库命中：按库里的 effects 打分 -------------------------------
    if match["status"] == "matched":
        lib_event = match["event"]
        weights = _weights(context)
        stat_weights = _stat_weights(context)
        scored: dict[int, dict] = {}
        for option in lib_event.get("options") or []:
            result = _score_option(option, context, weights, stat_weights)
            scored[int(option["index"])] = {
                **result,
                "text": (options[int(option["index"]) - 1].get("text")
                         if int(option["index"]) - 1 < len(options) else None),
                "kind": (options[int(option["index"]) - 1].get("kind")
                         if int(option["index"]) - 1 < len(options) else None),
                "library_text": (option.get("texts") or {}).get("zh_cn")
                                or (option.get("texts") or {}).get("ja"),
            }
        order = sorted(scored, key=lambda idx: (-scored[idx]["score"], idx))
        pick = order[0]
        margin = scored[order[0]]["score"] - (scored[order[1]]["score"] if len(order) > 1 else 0.0)
        conf = _confidence(
            match["mode"],
            margin=margin,
            deck_in_deck=match.get("deck_in_deck"),
            winner_unguaranteed=bool(scored[pick]["unguaranteed"]),
        )
        # 选中的选项如果打平，明确说清"按序号取了上面那个"
        tie = len(order) > 1 and abs(scored[pick]["score"] - scored[order[1]]["score"]) < 1e-9
        title_zh = (lib_event.get("titles") or {}).get("zh_cn") or (lib_event.get("titles") or {}).get("ja")
        reason = (
            "事件库命中「%s」（story_id=%s，命中档位 %s%s）→ 按库里的日服参考收益打分："
            % (title_zh, lib_event.get("story_id"), match["mode"],
               "，命中字段 " + match["field"] if match.get("field") else "")
        )
        for idx in order:
            bits = ["第%d个=%.2f分" % (idx, scored[idx]["score"])]
            if scored[idx]["components"]:
                bits.append("(" + "、".join("%s%+.1f" % (k, v) for k, v in scored[idx]["components"].items()) + ")")
            if scored[idx]["unguaranteed"]:
                bits.append("[含未定价/非保证收益]")
            reason += "；".join(bits) + " "
        reason += "→ 选第%d个" % pick
        if tie:
            reason += "（与其它选项同分，按序号取最上面的）"
        if scored[pick]["note"]:
            reason += "。" + scored[pick]["note"]
        if match["mode"] == "fuzzy":
            warnings.append("事件名是相似度兜底匹配（比值 %.2f），台服/国服译名可能不一致，建议复核"
                            % (scored and match.get("match", {}).get("ratio") or 0.0))
        if match.get("bwiki", {}).get("status") == "fuzzy":
            warnings.append("国服官方名表里疑似对应「%s」，说明存在译名差异"
                            % match["bwiki"]["title"])
        for idx, row in scored.items():
            if row["unguaranteed"]:
                warnings.append("第%d个选项含未定价/非保证收益（不能当成一定到手）" % idx)

        base_out.update(
            pick=pick,
            reason=reason.strip(),
            scores=scored,
            confidence=conf,
            source="library",
            matched={
                "event_id": lib_event.get("event_id"),
                "story_id": lib_event.get("story_id"),
                "mode": match["mode"],
                "field": match.get("field"),
                "card_id": lib_event.get("support_card_id"),
                "title_zh_cn": title_zh,
                "option_count": len(lib_event.get("options") or []),
            },
            warnings=list(dict.fromkeys(warnings)),
            needs_review=conf < 0.5,
        )
        return base_out

    # ---- B. 事件库没覆盖：显式走启发式 --------------------------------------
    notes: list[str] = list(warnings)
    context["_title"] = event.get("title")
    heuristic = _heuristic_pick(options, context, notes=notes)
    prefix = {
        "scope_mismatch": "事件库不覆盖这类事件",
        "ambiguous": "事件库里同名候选不唯一，拒绝按名字硬套",
        "count_mismatch": "事件名疑似命中但选项数对不上，拒绝按名字硬套",
        "unmatched": "事件库里没有这个事件",
    }.get(match["status"], "事件库匹配失败")
    reasons = [prefix + "（匹配状态 %s）" % match["status"]]
    reasons.extend(match.get("notes") or [])
    bw = match.get("bwiki") or {}
    if bw.get("status") == "exact":
        reasons.append("国服官方名表有同名事件 story_id=%s，但库里没有它的效果数据"
                       % ",".join(bw.get("story_ids") or []))
    elif bw.get("status") == "fuzzy":
        reasons.append("国服官方名表疑似对应「%s」（相似度 %.2f，story_id=%s）"
                       % (bw.get("title"), bw.get("ratio"), ",".join(bw.get("story_ids") or [])))
    reasons.append("选项文本：" + " / ".join(
        "第%d个=%s" % (o["index"], o.get("text") or "（没读到）") for o in options))
    reasons.append(heuristic["reason"])
    base_out.update(
        pick=heuristic["pick"],
        reason="。".join(r.strip("。") for r in reasons if r) + "。",
        scores=heuristic["scores"],
        confidence=heuristic["confidence"],
        source="heuristic",
        matched=None,
        warnings=list(dict.fromkeys(warnings + [
            "没有事件库依据：source=heuristic，置信度 %.2f" % heuristic["confidence"],
        ])),
        needs_review=bool(heuristic.get("needs_review", True)),
    )
    return base_out


# ---------------------------------------------------------------------------
# 七、choose_adb：真机上「截图 → 解析 → 决策 → 点」
# ---------------------------------------------------------------------------

def choose_adb(adb, *, dry_run: bool = True, context: dict | None = None,
               library: EventLibrary | None = None, settle: float = 0.8) -> dict:
    """真机流程：截图 → parse_event → decide → （可选）点击。

    参数
    ----
    adb : app.core.adb.Adb
        必须已配置好 path/serial（默认构造即可，内部会自己 connect）。
    dry_run : bool
        **默认 True**：只截图、只解析、只返回"将要点的坐标"，绝不点。
        False 时才真的调 adb.tap()。
    context : dict | None
        同 `decide(context=...)`（体力、卡组、目标技能…）。
    library : EventLibrary | None
        事件库，None 用默认库。
    settle : float
        点击后等待秒数（透传给 adb.tap）。

    返回 dict
    ----
    image   : str   本次截图落盘路径（runtime/events/event_<时间戳>.png）
    event   : dict  parse_event 的结果
    decision: dict  decide 的结果
    tap     : dict | None  {'x','y','index'} —— 将要/已经点的坐标（不是事件时为 None）
    tapped  : bool  是否真的点了（dry_run 时恒为 False）
    """
    RUNTIME_EVENT_DIR.mkdir(parents=True, exist_ok=True)
    shot = RUNTIME_EVENT_DIR / ("event_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    adb.screenshot(shot)
    event = parse_event(shot)
    decision = decide(event, library=library, context=context)

    tap = None
    pick = decision.get("pick")
    if isinstance(pick, int) and 1 <= pick <= len(event.get("options") or []):
        center = event["options"][pick - 1]["center"]
        tap = {"x": int(center[0]), "y": int(center[1]), "index": pick}

    tapped = False
    if tap is not None and not dry_run:
        adb.tap(tap["x"], tap["y"], settle=settle)
        tapped = True

    return {
        "image": str(shot),
        "event": event,
        "decision": decision,
        "tap": tap,
        "tapped": tapped,
    }


# ---------------------------------------------------------------------------
# 八、策略联动：用户固定选项（国服/台服双译名互通）+ 全量 UI 事件库导出
# ---------------------------------------------------------------------------

def _summarize_option_effects(option: dict) -> str:
    """把 support_library.json 单个选项的 branches 效果压成给人类看的简短中文摘要。"""
    branches = option.get("branches") or []
    if not branches:
        return "无效果记录"
    b = branches[0]
    parts: list[str] = []
    for eff in b.get("effects") or []:
        kind = eff.get("kind")
        val = eff.get("value")
        if kind in _STAT_KINDS and isinstance(val, (int, float)):
            parts.append(f"{_STAT_CN[_STAT_KINDS[kind]]}{val:+.0f}")
        elif kind in ("skill_points", "energy", "max_energy", "mood", "bond") and isinstance(val, (int, float)):
            parts.append(f"{_STAT_CN[kind]}{val:+.0f}")
        elif kind in ("skill_hint", "grant_skill"):
            sname = eff.get("name_zh_cn") or eff.get("skill_id") or "技能"
            parts.append(f"技能「{sname}」")
        elif kind == "outing_unlock":
            parts.append("解锁外出")
        elif kind == "chain_end":
            parts.append("中断连续事件")
    if b.get("chain_end") and "中断连续事件" not in parts:
        parts.append("中断连续事件")
    if b.get("outing_unlock") and "解锁外出" not in parts:
        parts.append("解锁外出")
    if len(branches) > 1:
        parts.append(f"(含{len(branches)}个随机分支)")
    return " / ".join(parts[:6]) if parts else "随机或特殊效果"


_KIND_LABEL_CN = {
    "continuous": "连续事件",
    "outings": "外出事件",
    "shared_random": "随机事件",
    "friend_setup": "随机事件",
    "group_setup": "随机事件",
}


@lru_cache(maxsize=1)
def export_ui_events_catalog() -> dict[str, list[dict]]:
    """从 `support_library.json` 导出全部 354 张支援卡的真实事件列表供桌面 UI 搜索与固定。"""
    try:
        lib = default_library()
    except Exception:  # noqa: BLE001
        return {}
    by_card: dict[str, list[dict]] = {}
    for ev in lib.events.values():
        if not ev.get("is_choice"):
            continue
        cid = str(ev.get("support_card_id") or "").strip()
        if not cid:
            continue
        titles = ev.get("titles") or {}
        name_cn = str(titles.get("zh_cn") or titles.get("zh_tw") or titles.get("ja") or "").strip()
        name_tw = str(titles.get("zh_tw") or "").strip()
        if not name_cn:
            continue
        opts_txt: list[str] = []
        for opt in ev.get("options") or []:
            idx = int(opt.get("index") or (len(opts_txt) + 1))
            opts_txt.append(f"选 {idx}：{_summarize_option_effects(opt)}")
        if not opts_txt:
            continue
        entry = {
            "name": name_cn,
            "nameTw": name_tw,
            "storyId": str(ev.get("story_id") or ""),
            "type": _KIND_LABEL_CN.get(str(ev.get("kind") or ""), "随机事件"),
            "stage": ev.get("stage"),
            "options": opts_txt,
        }
        by_card.setdefault(cid, []).append(entry)

    # 排序：连续事件按段号 → 外出事件 → 随机事件
    order_map = {"连续事件": 0, "外出事件": 1, "随机事件": 2}
    for cid, items in by_card.items():
        items.sort(key=lambda x: (order_map.get(x["type"], 9), int(x.get("stage") or 99), x["name"]))
    return by_card


def resolve_fixed_choice(
    event: dict,
    card_event_choices: dict | None,
    *,
    library: EventLibrary | None = None,
    deck_card_ids: list | None = None,
) -> dict | None:
    """按用户 UI 固定表匹配当前事件（支持用国服名配置、在台服自动按 story_id/zh_tw 命中）。"""
    if not isinstance(card_event_choices, dict) or not card_event_choices:
        return None
    title = str(event.get("title") or "").strip()
    options = list(event.get("options") or [])
    if not title or not options:
        return None
    opt_count = len(options)
    deck_set = {str(c) for c in (deck_card_ids or [])}

    # 先把配置表拆成优先级两组：当前卡组内的卡优先，其余卡次之
    ordered_cards = sorted(
        card_event_choices.items(),
        key=lambda kv: (0 if str(kv[0]) in deck_set else 1, str(kv[0])),
    )

    # 1) 尝试通过事件库把当前事件解析到 story_id / 全语种标题（打通台服 ↔ 国服译名）
    matched_story_ids: set[str] = set()
    matched_title_keys: set[str] = {title_key(title)}
    matched_card_id: str | None = None
    try:
        lib = library or default_library()
        m = lib.match(event, {"deck_card_ids": list(deck_set)} if deck_set else {})
        if m.get("status") == "matched" and m.get("event"):
            lev = m["event"]
            if lev.get("story_id"):
                matched_story_ids.add(str(lev["story_id"]))
            if lev.get("support_card_id"):
                matched_card_id = str(lev["support_card_id"])
            for v in _title_variants(lev):
                k = title_key(v)
                if k:
                    matched_title_keys.add(k)
        else:
            # 即使卡组不匹配或同名多候选，也收集同标题条目的全部双服译名辅助对照
            for h in lib._title_hits(title):
                lev = lib.events.get(h["event_id"])
                if not lev:
                    continue
                if len(lev.get("options") or []) != opt_count:
                    continue
                if lev.get("story_id"):
                    matched_story_ids.add(str(lev["story_id"]))
                for v in _title_variants(lev):
                    k = title_key(v)
                    if k:
                        matched_title_keys.add(k)
    except Exception:  # noqa: BLE001
        pass

    # 若已知命中卡 ID，把它排最前
    if matched_card_id:
        ordered_cards.sort(key=lambda kv: (0 if str(kv[0]) == matched_card_id else 1))

    for cid, ev_map in ordered_cards:
        if not isinstance(ev_map, dict):
            continue
        for cfg_key, raw_choice in ev_map.items():
            try:
                choice = int(raw_choice)
            except (TypeError, ValueError):
                continue
            if not (1 <= choice <= opt_count):
                continue
            ck = title_key(cfg_key)
            if not ck:
                continue
            if str(cfg_key).strip() in matched_story_ids or ck in matched_title_keys:
                return {
                    "pick": choice,
                    "card_id": str(cid),
                    "matched_key": str(cfg_key),
                    "via": "story_or_bilingual_title",
                }
            if compare_title(title, cfg_key, allow_typo=True, options_verified=True) is not None:
                return {
                    "pick": choice,
                    "card_id": str(cid),
                    "matched_key": str(cfg_key),
                    "via": "title_one_edit",
                }
            # 兼容 OCR 偶发吃掉标题框最左侧 1~2 个字（例如「射穿的是……」读成「穿的是」、「意外的自主訓練」读成「外的自主訓練」）
            obs_k = title_key(title)
            if len(obs_k) >= 3 and 1 <= len(ck) - len(obs_k) <= 2 and ck.endswith(obs_k):
                return {
                    "pick": choice,
                    "card_id": str(cid),
                    "matched_key": str(cfg_key),
                    "via": "leading_char_clip",
                }
    return None


def decide_with_strategy(
    event: dict,
    *,
    context: dict | None = None,
    strategy: dict | None = None,
    library: EventLibrary | None = None,
) -> dict:
    """结合 `runtime/strategy_config.json` 做出最终事件决策：
    1) 用户在界面手动固定的选项永远最高优先（双服译名自动互通）；
    2) 未固定事件按 `event_default_policy` 处理：
       - `smart`（默认）：调用 MaaUma 事件库收益打分 + 追加自主训练规则 + 兜底选 1；
       - `first`：直接选第 1 个选项；
       - `manual_pause`：返回 `action="pause"` 触发安全停手，等待人工操作。
    """
    from app.core.strategy_config import load_strategy_config

    cfg = strategy if isinstance(strategy, dict) else load_strategy_config()
    ctx = dict(context or {})
    options = list(event.get("options") or [])
    title = event.get("title") or "未命名事件"

    if not event.get("is_event") or not options:
        return {
            "action": "none",
            "pick": None,
            "source": "none",
            "reason": "不是有选项的事件对话框",
        }

    # 1. 用户手动固定选项优先
    fixed = resolve_fixed_choice(
        event,
        cfg.get("card_event_choices"),
        library=library,
        deck_card_ids=ctx.get("deck_card_ids"),
    )
    if fixed is not None:
        return {
            "action": "tap",
            "pick": fixed["pick"],
            "source": "user_fixed",
            "reason": (
                f"命中用户固定选项（卡 {fixed['card_id']} · 「{fixed['matched_key']}」"
                f" → 固定选第 {fixed['pick']} 项，匹配方式 {fixed['via']}）"
            ),
            "fixed": fixed,
        }

    # 2. 未固定事件的默认策略
    policy = str(cfg.get("event_default_policy") or "smart").strip().lower()
    if policy == "manual_pause":
        return {
            "action": "pause",
            "pick": None,
            "source": "manual_pause",
            "reason": f"遇到未固定事件「{title}」，按策略（遇未配置事件暂停）安全停手",
        }

    if policy == "first":
        return {
            "action": "tap",
            "pick": 1,
            "source": "policy_first",
            "reason": f"未固定事件「{title}」，按策略（一律选第 1 项）选第 1 个选项",
        }

    # 默认 smart：走 MaaUma 事件库收益打分 + 启发式兜底
    d = decide(event, library=library, context=ctx)
    pick = d.get("pick") or 1
    return {
        "action": "tap",
        "pick": int(pick),
        "source": d.get("source") or "heuristic",
        "confidence": d.get("confidence"),
        "reason": d.get("reason") or f"智能决策选第 {pick} 项",
        "decision": d,
    }
