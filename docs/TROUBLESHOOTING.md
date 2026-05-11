# Troubleshooting

## rookiepy 装不上 / "rookiepy is not installed"

**症状**：`notebooklm login --browser-cookies chrome` 报错说 rookiepy 没装。

**根因**：rookiepy 依赖 pyo3，最高只支持 Python 3.12。如果 pipx 默认用了 3.13/3.14，编译会失败。

**修复**：
```bash
pipx uninstall notebooklm-py
pipx install --python /usr/local/bin/python3.12 \
  "notebooklm-py[browser,cookies] @ git+https://github.com/win4r/notebooklm-py@v0.3.4-hermes.4"
~/.local/pipx/venvs/notebooklm-py/bin/playwright install chromium
```

`install.sh` 已经走这条路径，正常装应该不会遇到。

---

## NotebookLM 加 PDF/URL 失败 / 变成 reCAPTCHA 或 "Checking your browser"

**症状**：`notebooklm source add <url>` 成功了但 title 变成 "Checking your browser - reCAPTCHA" 或 "Sage Journals: Discover world-class research"。

**根因**：目标网站（Royal Society / SAGE 等）对自动化访问有反爬，NotebookLM 抓到的是验证页不是论文。

**修复**：换 PDF 镜像。优先级：
1. 作者个人网站（如 `helenfisher.com`）
2. 大学仓库（如 `adultattachmentlab.human.cornell.edu`）
3. PubMed Central (`pmc.ncbi.nlm.nih.gov`)
4. 第三方 PDF 镜像（researchgate 经常临时挂掉）

---

## Cookie 过期 / "Authentication expired or invalid"

**症状**：之前还好好的 `notebooklm ask` 突然报认证过期。

**根因**：Google session cookie 15-30 分钟过期。

**修复**：
```bash
notebooklm login --browser-cookies chrome
```

**长效**：把这行加到 `~/.zshrc`，SDK 会自动续期：
```
export NOTEBOOKLM_REFRESH_CMD="notebooklm login --browser-cookies chrome"
```

前提是 Chrome 还登着 notebooklm.google.com。

---

## Fish Audio Plus 订阅 ≠ API Credit

**症状**：明明买了 Plus，API 调用还是说额度不够。

**根因**：Fish Audio 有两套独立账户——Plus 订阅给网页用，API 调用必须单独充值。

**修复**：去 [fish.audio/app/billing](https://fish.audio/app/billing) 充 API credit。

**查询余额**：
```bash
curl -s -H "Authorization: Bearer $FISH_API_KEY" https://api.fish.audio/wallet/self/api-credit
```

---

## JSON 内嵌引号导致 speak.py 解析失败

**症状**：脚本 JSON 跑 speak.py 时报 `json.decoder.JSONDecodeError: Expecting ',' delimiter`。

**根因**：text 字段里有未转义的 ASCII 双引号。

**修复**：用 `md_to_script.py` 从 ob md 生成 JSON 时会自动处理；或者把内嵌的 `"` 换成中文「」/ `" "`。

`workflow/md_to_script.py` 用全角冒号 `：` 分隔 speaker 和 text，避开了这个问题。

---

## RSS feed 校验失败 / hash 不一致

**症状**：publish 之后 60 秒跑 hash 比对，本地 mp3 和 feed 里的不一致。

**可能原因**：
1. GitHub Pages 还在部署——等 60s 再校验
2. CDN 边缘缓存——`curl -H "Cache-Control: no-cache"` 绕过
3. `publish.py` 上传了别的文件——检查 `~/podcast/` 里的 mp3 文件名是否对得上

---

## speak.py 没输出 timeline.json

**症状**：跑完 speak.py 只有 mp3，没有 `Vol.N.timeline.json`。

**根因**：用了 upstream 原版 speak.py，没应用本仓库的 patch。

**修复**：
```bash
cd ~/podcast-stack
cp skill_overrides/speak.py ~/.claude/skills/personalized-podcast/scripts/speak.py
```

或者直接重跑 `./install.sh`。
