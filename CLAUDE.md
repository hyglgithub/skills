# 仓库规则

自用 Claude Code 技能仓库，每个技能是一个独立插件。

## 目录结构

```
.claude-plugin/
  marketplace.json              # 市场清单，每个技能一条
skills/
  <技能名>/
    SKILL.md                    # 技能本体，名称 = 目录名
    .claude-plugin/plugin.json  # 该技能的插件清单
README.md
```

## 规则

- `skills/<技能名>/SKILL.md` 是技能本体；技能名 = 目录名 = 插件名
- 每个技能目录下必须有 `.claude-plugin/plugin.json`，至少包含 `name` 和 `description`
- `.claude-plugin/marketplace.json` 的 `plugins` 数组必须与 `skills/` 下的已发布技能一一对应
- 不提交密钥、token、本机绝对路径；示例路径用 `$HOME` 等占位
- 不需要手写版本号，提交 SHA 就是版本

## 加新技能

1. 把技能目录放进 `skills/<技能名>/`（保留它自带的文件）
2. 在 `skills/<技能名>/.claude-plugin/plugin.json` 写 `name` 和 `description`（name = 目录名）
3. 在 `.claude-plugin/marketplace.json` 的 `plugins` 数组加一条：

   ```json
   {
     "name": "<技能名>",
     "source": "./skills/<技能名>",
     "description": "<说明>"
   }
   ```

4. `git add -A && git commit -m "add <技能名>" && git push`
5. 本机安装：`claude plugin install <技能名>@hyglgithub -s user`

## 更新

```bash
claude plugin marketplace update hyglgithub
claude plugin update <技能名>@hyglgithub -s user
# 重启会话
```

## 提醒

`~/.claude/skills/` 里同名的本地技能会和插件重复加载。确认插件可用后，可以把原始目录删掉。
