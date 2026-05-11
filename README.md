# podcast-stack

我（[@javakenn](https://github.com/javakenn)）个性化的 AI 双主播播客制作工作流——基于 [zarazhangrui/personalized-podcast](https://github.com/zarazhangrui/personalized-podcast) skill + Fish Audio TTS + NotebookLM 知识库 + Obsidian 工作区。

节目：**「说不清的事」** | 主播：K叔（沉稳）+ S姐（好奇） | 主线话题：亲密关系

> 这个仓库不是给别人用的发行版，是给我自己跨电脑同步的工作脚手架。但 fork 一份替换 voice IDs / API key / feed repo 就可以拿去用。

---

## 一键安装（macOS）

```bash
gh repo clone javakenn/podcast-stack ~/podcast-stack
cd ~/podcast-stack
./install.sh
```

装完之后还要做两件事：

1. 打开 `~/.personalized-podcast/.env` 填入 Fish Audio API key
2. 在 Chrome 里登录 Google，然后跑 `notebooklm login --browser-cookies chrome`

---

## 仓库结构

```
podcast-stack/
├── install.sh                    # 一键安装
├── config/
│   ├── config.zh.yaml            # 中文配置（K叔 + S姐 + 「说不清的事」）
│   ├── config.en.yaml            # 英文配置（Alex + Sam）
│   ├── config.example.yaml       # 模板（给 fork 的人用）
│   └── .env.example              # 凭证模板
├── skill_overrides/
│   ├── speak.py                  # patched 版本（输出 Vol.N.timeline.json）
│   └── PROMPT.zh.md              # 「说不清的事」对话风格 prompt
├── workflow/
│   ├── md_to_script.py           # ob md → speak.py JSON
│   ├── script_to_md.py           # JSON → ob md（补档老节目）
│   └── estimate_timeline.py      # 给老集按字符估算时间戳
└── docs/
    ├── WORKFLOW.md               # 8 步制作流程 + 改稿重做循环
    ├── INTRO_FORMAT.md           # 简介叙事钩子格式规范
    └── TROUBLESHOOTING.md        # 已知坑
```

---

## 制作一期的标准 8 步

1. 从 ob `播客/播客选题库.md` 挑选题（每条带"经典靠山"理论锚点）
2. 用 `notebooklm ask` 查 NotebookLM「亲密关系」知识库的深度素材
3. 写脚本到 `播客/scripts/Vol.00N-标题.md`（K叔 / S姐 对话）
4. `md_to_script.py` 转 JSON
5. `speak.py` 调 Fish Audio 合成 → `Vol.N.mp3` + `Vol.N.timeline.json`
6. `publish.py` 发布到 [feed](https://javakenn.github.io/podcast-feed/feed.xml) → 60 秒后 hash 校验
7. 读 timeline 挑 6 段精彩 → `播客/简介/Vol.00N-标题-简介.md`
8. 把选题从「候选」移到「已制作」

**改稿重做**：你在 ob 改 `scripts/Vol.00N-*.md` → 跟我说"重做 Vol.N" → 自动跑 4→5→6→7。

详见 `docs/WORKFLOW.md`。

---

## 关键约定

| | |
|---|---|
| **标题格式** | `Vol.001 XXXX`（3 位零填充 + 空格） |
| **简介风格** | 「有没有那种时刻——」叙事钩子风，不要学术摘要式 |
| **每条选题必标** | "经典靠山"（Jung / Fromm / Adler / Gottman / EFT 等理论锚点） |

详见 `docs/INTRO_FORMAT.md`。

---

## 已知坑

- `rookiepy` 不支持 Python 3.13+，pipx 装 `notebooklm-py` 必须用 Python 3.12（install.sh 已处理）
- NotebookLM 加 paywall URL（Royal Society / SAGE）会变成 reCAPTCHA ghost，用 PDF 镜像
- Fish Audio Plus 订阅 ≠ API credit，API 调用必须单独充值

详见 `docs/TROUBLESHOOTING.md`。

---

## 凭证与隐私

仓库**不包含**任何凭证。以下文件由 `.gitignore` 排除：

- `.env`（Fish Audio API key）
- `storage_state.json`（NotebookLM Google session）

新机器装完，凭证手动填一次即可。Voice IDs、邮箱、podcast-feed 仓库 URL 不算敏感（早已在公开 RSS 里出现）。

---

## 上游依赖

| | 用途 |
|---|---|
| [zarazhangrui/personalized-podcast](https://github.com/zarazhangrui/personalized-podcast) | TTS skill 基座 |
| [win4r/notebooklm-py](https://github.com/win4r/notebooklm-py) | NotebookLM CLI |
| [Fish Audio](https://fish.audio) | TTS 服务 |
| GitHub Pages | RSS 托管 |

上游不期待跟进——`skill_overrides/` 里的 patches 是本地长期分叉。

🤖 这个仓库是和 [Claude Code](https://claude.com/claude-code) 一起搭出来的。
