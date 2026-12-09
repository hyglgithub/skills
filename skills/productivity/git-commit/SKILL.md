---
name: git-commit
description: 生成符合 Conventional Commits 规范的提交信息并完成提交。当用户说“提交代码”“commit 一下”“帮我写 commit message”时使用。
---

# Git Commit

## 步骤

1. 用 `git status` 和 `git diff --staged` 了解已暂存的变更；若没有暂存内容，先询问用户要暂存哪些文件。
2. 归纳变更类型：`feat` / `fix` / `docs` / `refactor` / `test` / `chore` / `perf` / `build` / `ci`。
3. 生成提交信息：
   - 标题：`<type>(<scope>): <简述>`，不超过 72 字符
   - 正文（可选）：说明动机与影响，每行不超过 100 字符
4. 执行提交：`git commit -m "<标题>"`（有正文时追加 `-m "<正文>"`）。
5. 输出 commit hash 和标题。

## 规则

- 不自动 push
- 不提交密钥、大文件、构建产物
- 发现多个不相关变更时，建议拆分提交
