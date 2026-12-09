# 贡献指南

## 新增技能

1. 选择合适的桶：`skills/engineering/` 或 `skills/productivity/`（这两桶会发布）；
   草稿放 `skills/in-progress/`，杂项放 `skills/misc/`（不发布）。
2. 创建 `skills/<bucket>/<skill-name>/SKILL.md`，目录名必须是 kebab-case。
3. 编写 frontmatter：

   ```yaml
   ---
   name: <skill-name>        # 必须与目录名完全一致
   description: <一句话说明，包含用户可能的触发词>
   ---
   ```

   - `name` 与 `description` 均为必填的非空字符串
   - `description` 不超过 1024 字符
   - 值中包含 `: ` 等 YAML 特殊字符时请加引号

4. 若是 promoted 桶（engineering / productivity），把 `./skills/<bucket>/<skill-name>`
   加入 `.claude-plugin/plugin.json` 的 `skills` 数组。
5. 在所属桶的 `README.md` 技能列表中补一行。

## 提交前检查

```bash
npm ci
npm run check
claude plugin validate . --strict
```

`npm run check` 会校验：

- 所有 SKILL.md 的 frontmatter 可解析、无重复键
- `name` 与目录名一致
- `plugin.json` / `marketplace.json` 的版本与 `package.json` 一致

## 发布新版本

1. 修改 `package.json` 的 `version`
2. 运行 `npm run sync-version`
3. 运行 `npm run check`
4. 提交：`git commit -m "chore: release vX.Y.Z"`

## 隐私与安全

- 不提交密钥、token、个人隐私数据
- 不提交本机绝对路径
- 不复制来源不明或无 License 的第三方技能
