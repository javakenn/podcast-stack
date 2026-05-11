# Skill Overrides

这个目录里的文件会**覆盖** `zarazhangrui/personalized-podcast` upstream 同名文件。`install.sh` 在装完上游之后会自动 `cp` 过去。

不期待 upstream 跟进合并——这些是为「说不清的事」节目长期分叉的本地改动。

| 文件 | 用途 |
|---|---|
| `speak.py` | patched — 多输出一份 `Vol.N.timeline.json`（每段对白的 start_ms / end_ms） |
| `PROMPT.zh.md` | K叔 / S姐 双主播对话风格，节目名「说不清的事」 |

## 同步回 ob 工作区

如果你在某台机器上改了 patch 想同步回这个仓库：

```bash
cp ~/.claude/skills/personalized-podcast/scripts/speak.py ~/podcast-stack/skill_overrides/speak.py
cp ~/.claude/skills/personalized-podcast/PROMPT.zh.md ~/podcast-stack/skill_overrides/PROMPT.zh.md
cd ~/podcast-stack && git diff
```

## 升级 upstream（不推荐）

如果你哪天想合并 upstream 新功能：

```bash
cd ~/.claude/skills/personalized-podcast
git fetch origin main
git merge origin/main
# 解决 speak.py 冲突时优先保留本地 patch（timeline.json 输出）
# 然后把合并后的版本拷回这个仓库
cp scripts/speak.py ~/podcast-stack/skill_overrides/speak.py
```
