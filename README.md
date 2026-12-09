# hyglgithub/skills

[hyglgithub](https://github.com/hyglgithub) 的 Claude Code 技能合集，同时是一个 Claude Code 插件市场（marketplace）。

按桶组织的 `SKILL.md` 技能集合：

- `skills/engineering/`、`skills/productivity/` — **已发布**，随插件安装
- `skills/in-progress/`、`skills/misc/`、`skills/deprecated/` — 不发布

## 技能列表

| 技能 | 分类 | 说明 |
|---|---|---|
| [`code-review`](./skills/engineering/code-review/SKILL.md) | engineering | 审查当前分支或工作区的代码改动，检查正确性、安全性和可维护性问题，输出分级报告 |
| [`git-commit`](./skills/productivity/git-commit/SKILL.md) | productivity | 生成符合 Conventional Commits 规范的提交信息并完成提交 |

## 安装

```bash
# 1. 添加市场（只需一次）
claude plugin marketplace add hyglgithub/skills

# 2. 安装插件（任选作用域：user / project / local）
claude plugin install hyglgithub-skills@hyglgithub -s user
```

## 更新

```bash
claude plugin update hyglgithub-skills@hyglgithub -s user
# 重启会话后生效
```

## 本地开发（热更新）

```bash
git clone https://github.com/hyglgithub/skills.git
cd skills
claude plugin marketplace add . --scope local
claude plugin install hyglgithub-skills@hyglgithub -s local
# 修改 SKILL.md 正文 → 下次调用即生效；改 description/新增技能需重开会话
```

提交前运行：

```bash
npm ci
npm run check
claude plugin validate . --strict
```

## 贡献

见 [CONTRIBUTING.md](./CONTRIBUTING.md)。核心规则：

1. 技能目录名必须与 SKILL.md 的 `name` 一致（kebab-case）
2. 新增 promoted 技能必须同步加入 `.claude-plugin/plugin.json` 的 `skills` 数组
3. 提交前必须通过 `npm run check`

## License

[MIT](./LICENSE) © 2026 hyglgithub
