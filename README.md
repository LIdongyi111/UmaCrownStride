# UmaAuto

赛马娘自动育成程序：**OCR/adb 采集 + UmaAi 决策 + 自动点击**，支持连续育成。

> 定位：只服务个人账号的日常凹分。不做透视、不做多开、不分发。

## 现状

- 台服 UAF 已验证手填链路可跑通（UmaAi 输出权重正确）
- 项目处于 **M0 骨架** 阶段

## 目录

```
docs/方案.md        设计文档（先读这个）
app/core/           adb · ocr · vision · state · umaai · planner · actor · flow
app/source/         采集器：ocr / packet 双通路
app/ui/             PySide6 界面
data/               cardDB · umaDB · events · skills · portraits
runtime/            截图缓存、日志、UmaAi 输出
```

## 运行环境

- Windows 10/11 x64
- Python 3.12
- MuMu 模拟器 12（adb 需在设置里开启调试）
- UmaAi release（UAF 版，`localfile` 模式）

## 安装

```powershell
python -m pip install -r requirements.txt
copy config.example.json config.json
# 按需修改 config.json 里的 adb 路径 / serial / umaai 目录
```

## 启动（M0 之后）

```powershell
python -m app
```

## 里程碑

| 阶段 | 内容 | 状态 |
|---|---|---|
| M0 | 骨架 + 三个探针（截屏 / OCR / 调 UmaAi） | 进行中 |
| M1 | 最小闭环：采训练 → 决策 → 点击 | 待做 |
| M2 | 比赛 / 事件 / 体力 / 技能 | 待做 |
| M3 | 全流程 + 重开 | 待做 |
| M4 | 抓包通路 + 事件库 | 待做 |
