# 仓库规则

- 每个 promoted 技能目录必须出现在 `.claude-plugin/plugin.json` 的 `skills` 数组中
- `in-progress/`、`misc/`、`deprecated/` 中的技能不得加入 `skills` 数组
- SKILL.md frontmatter 必须包含 name 和 description；name 必须与目录名一致
- 修改技能后运行 `npm run check`，通过后才能提交
- 版本号只改 package.json，然后运行 `npm run sync-version`
- 不提交密钥、token、个人隐私数据
