# data/uaf —— UAF（L'Arc）专用的小资源

| 文件 | 来源 | 用途 |
|---|---|---|
| `role_badges.json` | MaaUma-Base 0.4.25 `pacer/backend/assets/larc_support/role_badges.json`（GNU GPL v3） | 头像左上角**卡种徽章**的白字模板 + 色相：`speed/stamina/power/guts/wisdom/friend`。`app/core/heads_geometry.py::_read_role` 用它把身份候选先按卡种筛一遍 |
| （同级 `data/templates/bond_max.png`） | 同上 `assets/larc_support/bond_max.png`（GPL v3） | 羁绊满时条子上那个「MAX」字样模板。现在 `heads_geometry` 用的是「金色占比」近似判据，模板留着备用 |

## 为什么抄这两份

2026-12-11 夜实测：羁绊到第 4 格起头像会带**闪彩**（彩虹光圈）、羁绊条变**金色**、满羁绊写「**MAX**」。
原来那两道门（白环 ≥0.55 且**青色**羁绊段 ≥0.30）会把这类头像整个丢掉——
速格上「神鹰(MAX) + 大鸣大放」只认出大鸣，神鹰整整漏了一回合，UmaAi 的站位数据就是错的。

MaaUma 的 `core/larc_support_reader.py` 已经把这件事解决了（它的注释写着
`Friendship glow can replace the white rim`），所以直接照抄它的判定与资源，
而不是自己再发明一套阈值。

## 许可

上游 MaaUma-Base 以 **GNU GPL v3** 发布，全文见 `data/events/LICENSE-MaaUma-Base-GPL-3.0.txt`。
本目录的两个文件原样取自上游，未修改。
