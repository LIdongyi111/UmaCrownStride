# 事件库（移植自 MaaUma-Base，国服数据）

本目录是「赛马娘育成 · 事件选择」用到的离线事件数据。数据**原样拷贝**自
[MaaUma-Base](https://github.com/Chuanye-0v0/MaaUma-Base)（版本 0.4.25 windows-x64），
上游以 **GNU GPL v3** 发布，全文见本目录 `LICENSE-MaaUma-Base-GPL-3.0.txt`。

| 文件 | 字节 | SHA-256 | 源路径（相对 MaaUma-Base 根） |
| --- | --- | --- | --- |
| `support_library.json` | 11,981,410 | `AD4D68A5DFCC6E147A9D1E28CBBE1E2EB742DC6B69D2322557DADE95FFEA12D9` | `pacer/backend/data/support_knowledge/cn_larc_end/support_library.json` |
| `coverage.json` | 678 | `EE1DCCDF52C666CB122438391B398C85479157FA4BBE44EA74EE3C62DDEC8A73` | `pacer/backend/data/support_knowledge/cn_larc_end/coverage.json` |
| `bwiki_cn_titles_v1.json` | 341,949 | `E6ADFB73324DC88BD8D22C64AB747C76801968904D7A99BB9B88EB7CB172634B` | `pacer/backend/data/event_knowledge/bwiki_cn_titles_v1.json` |
| `LICENSE-MaaUma-Base-GPL-3.0.txt` | 35,823 | — | `LICENSE` |

拷贝未做任何字节修改（`Get-FileHash` 与源文件一致），只读使用，运行时不会写回。

## 上游二次来源

`support_library.json` 由 MaaUma-Base 构建脚本从下列公开数据整理而成（见文件内 `sources` 字段）：

- [GameTora](https://gametora.com/umamusume) 的 `support-cards` / `training_events/*`（SSR/SR/友人/团队/共享事件）/
  `dict/choice_texts_ja` / `dict/te_names_zh_tw` / `dict/evrew`：卡片元数据、事件分支、奖励代码、技能 ID。
- [BWIKI 国服数据库](https://wiki.biligame.com/umamusume/)（`模块:事件简体数据库内容`）：国服（简体）事件名与卡片名。
- `bwiki_cn_titles_v1.json` 同样来自 BWIKI 的国服事件名表格（`by_title`：国服事件名 → 剧情 ID 列表），
  **只有名字，没有效果数值**，本目录只用它做「事件身份诊断」，从不用于打分。

## 数据范围（`coverage.json` 摘录）

- 支援卡 354 张（SSR 182 / SR 71 / R 101），卡片名全部有国服译名。
- 事件记录 1,537 条，`title_id_count`（事件名→剧情 ID 条目）1,537，`chains` 259 条（连续事件 243 + 外出 16）。
- 事件选项 2,524 个；`is_choice=true`（真的要选）的事件 963 条 = 2 选项 933 + 3 选项 27 +
  单选项 3；其余 574 条是单选项的过场/自动事件（不用点选项）。
- 选项效果引用 8,057 条；技能奖励关联 1,025 条；`options.branches.unknown_rewards` 非空的分支 112 个。
- 边界：`2024-02-13 pre-UAF` 快照（`scope: cn_named_supports_pre_uaf_larc_end`）。
- 文件自带的四条 `limitations`（照抄）：社区整理的日服参考收益、不是国服实测；国服事件名按 ID 对齐、
  未翻译的选项保留日文与稳定顺序；事件触发/完成概率未知；历史边界是 2024-02-13。

## 覆盖边界（重要，决定了 `decide()` 何时必须走启发式）

1. **只覆盖「支援卡事件」**（`event_id` 形如 `support:<卡ID>:story:<8位剧情ID>`，剧情 ID 前缀 `8`）。
   育成马娘自己的**角色事件**（剧情 ID 前缀 `50`）**不在库内**，例如截图里的
   「宴會要開始了！/ 宴会要开始啦!」（`story_id 501068804`）。
2. 选项正文**只有日文**（`options.texts.zh_cn` 全部为 `null`，2,524/2,524），所以国服/台服客户端
   无法用选项文字去反查事件，只能靠「事件名 + 选项数 + 选项序号顺序」定身份
   （库内 `option_order_basis` 全部是 `same_card_story_and_matching_option_count`）。
3. 库里的收益是**日服参考值**（`effect_region: jp_reference`、`effects_are_observed: false`），
   不是国服实测；`decide()` 的分数是「参考估算」，不能当成已经到手的收益。

## 明确没有收录的数据

- MaaUma-Base 的 `pacer/backend/data/event_knowledge/umaassistant_personal_v1.json`
  （11,579 条含角色事件/选项/效果文本的候选库）**未收录**：该文件自带
  `license_note: "UmaAssistant UmaData permits personal use only; keep this cache local."`，
  许可只容许本地个人使用，不能随本项目再分发。它是目前唯一能覆盖角色事件效果的数据源，
  需要用户自行放回本地才可启用。
- `character_cn_title_overlay_v1.json` 等整理态覆盖层未收录：许可证未在包内声明。
