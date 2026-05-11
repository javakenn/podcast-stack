# 播客制作工作流

> 「说不清的事」播客的标准 8 步流程。所有素材以 Obsidian 为 source of truth。

---

## 目录约定

```
ob 工作区: ~/Library/Mobile Documents/iCloud~md~obsidian/.../播客/
├── scripts/                          # 脚本源（可编辑）
│   └── Vol.00N-<标题>.md
├── 简介/                              # 每集简介（含时间戳、经典靠山）
│   └── Vol.00N-<标题>-简介.md
├── 播客选题库.md                       # 候选 + 已制作选题
├── 播客制作工作流.md                   # 本文件的同步副本
└── 亲密关系-播客讨论稿.md              # 第一期遗留稿

本地输出: ~/podcast/
├── Vol.N-<日期>-<标题>.mp3
└── Vol.N.timeline.json               # speak.py 输出的逐段时间戳
```

---

## 脚本 .md 格式

```markdown
---
title: 标题
vol: N
date: YYYY-MM-DD
source_notebook: "亲密关系 (NotebookLM)"
status: draft|published
voices:
  A: K叔
  B: S姐
---

**K叔**：第一段台词。

**S姐**：回应。
```

- frontmatter 含元信息
- 对话用 `**K叔**：` / `**S姐**：` 开头（中文全角冒号）
- 段落之间空一行

---

## 标准 8 步

### 1. 选题 → 脚本（Claude）

1. 从 `播客选题库.md` 挑一条
2. 用 `notebooklm ask` 查 NotebookLM 拿深度素材
3. Claude 写脚本，存到 `播客/scripts/Vol.00N-<标题>.md`

### 2. 用户审稿 / 修改（可选）

直接在 ob 里改 md。`**K叔**：` / `**S姐**：` 格式不能变。

### 3. 转 JSON

```bash
~/.personalized-podcast/venv/bin/python \
  ~/.personalized-podcast/workflow/md_to_script.py \
  "<path-to-vol-md>" \
  --out ~/.personalized-podcast/scripts_output/Vol.N.json
```

### 4. TTS

```bash
~/.personalized-podcast/venv/bin/python \
  ~/.claude/skills/personalized-podcast/scripts/speak.py \
  --script ~/.personalized-podcast/scripts_output/Vol.N.json \
  --title "Vol.00N 标题"
```

输出 `~/podcast/Vol.N-<日期>-<标题>.mp3` + `Vol.N.timeline.json`。

### 5. 试听 + 发布 RSS

```bash
open "~/podcast/Vol.N-....mp3"
~/.personalized-podcast/venv/bin/python \
  ~/.claude/skills/personalized-podcast/scripts/publish.py \
  --mp3 "~/podcast/Vol.N-....mp3" \
  --title "Vol.00N 标题" \
  --description "..."
```

### 6. 线上 hash 校验

60 秒后比对本地 mp3 与 feed.xml 里的 enclosure URL，shasum 一致才算发布成功。

### 7. 生成简介

Claude 读 `Vol.N.timeline.json` + 脚本，挑 5-7 个精彩段，按 `INTRO_FORMAT.md` 格式写 `播客/简介/Vol.00N-<标题>-简介.md`。

### 8. 更新选题库

把对应选题从「候选选题」移到「已制作选题」段。

---

## 改稿重生成流程

1. 用户在 ob 改 `scripts/Vol.00N-*.md`
2. 跟 Claude 说"重做 Vol.N"
3. 自动跑：md→json → speak.py → 替换同名 mp3 → publish.py → 校验 → 重写简介里的时间戳

---

## 时间戳来源

- **Vol.007+**：`speak.py`（已 patch）直接输出 `Vol.N.timeline.json`，包含每段对话的精确 start_ms / end_ms
- **Vol.001-006**：用 `estimate_timeline.py` 按字符数 + 平均语速估算（±10 秒）

---

## 标题命名规范

- 文件名 / 路径：`Vol.001-标题.md`（3 位零填充 + 连字符）
- frontmatter `title` / H1 / feed.xml `<title>` / publish.py `--title`：`Vol.001 标题`（3 位零填充 + 空格）

---

## 自定义工作流脚本

| 脚本 | 作用 |
|---|---|
| `~/.personalized-podcast/workflow/md_to_script.py` | ob md → speak.py JSON |
| `~/.personalized-podcast/workflow/script_to_md.py` | JSON → ob md（补档） |
| `~/.personalized-podcast/workflow/estimate_timeline.py` | 给老集按字符估算时间戳 |

## skill 本地 patch

| | |
|---|---|
| `~/.claude/skills/personalized-podcast/scripts/speak.py` | 已 patch — 输出 `Vol.N.timeline.json` 与 mp3 同目录 |
| `~/.claude/skills/personalized-podcast/PROMPT.zh.md` | K叔 / S姐 双人对谈风格（替换 upstream PROMPT） |

不期待 upstream 升级。修改在本仓库 `skill_overrides/` 里维护，`install.sh` 会复制覆盖。
