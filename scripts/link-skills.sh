#!/usr/bin/env bash
# 开发用：把本仓库的 promoted 技能链接到 ~/.claude/skills/，
# 方便在不安装插件的情况下本地调试（修改后直接在个人 skill 中生效）。
# 用法：bash scripts/link-skills.sh
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target_dir="${HOME}/.claude/skills"
mkdir -p "$target_dir"

for bucket in engineering productivity; do
  for skill_dir in "$repo_root/skills/$bucket"/*/; do
    [ -f "${skill_dir}SKILL.md" ] || continue
    name="$(basename "$skill_dir")"
    link="$target_dir/$name"
    if [ -e "$link" ] && [ ! -L "$link" ]; then
      echo "跳过 $name：$link 已存在且不是符号链接"
      continue
    fi
    ln -sfn "$skill_dir" "$link"
    echo "已链接 $name -> $skill_dir"
  done
done
