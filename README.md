# skills

自用 Claude Code 技能仓库，公开只是为换机器时能随时安装。每个技能是一个可单独安装的插件。

- 仓库：`hyglgithub/skills`
- marketplace：`hyglgithub`

## 插件

| 插件 | 说明 |
|---|---|
| `browser-automation` | 浏览器自动化：优先 playwright-cli，可接管已登录浏览器 |
| `replicate-web-ui` | 复刻网页 UI 为可用的静态页面 |

## 新机器安装

```bash
claude plugin marketplace add hyglgithub/skills
claude plugin install browser-automation@hyglgithub -s user
claude plugin install replicate-web-ui@hyglgithub -s user
```

## 更新

```bash
claude plugin marketplace update hyglgithub
claude plugin update browser-automation@hyglgithub -s user
# 重启会话
```

## 目录结构

```
.claude-plugin/
  marketplace.json              # 市场清单，每个技能一条
skills/
  browser-automation/
    SKILL.md                    # 技能本体，名称 = 目录名
    .claude-plugin/plugin.json  # 该技能的插件清单
    scripts/
  replicate-web-ui/
    ...
README.md
```

规则：`skills/<技能名>/SKILL.md` 是技能本体；技能名 = 目录名 = 插件名。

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

不需要手动写版本号，提交 SHA 就是版本；更新时先 `claude plugin marketplace update hyglgithub`。

## 提醒

`~/.claude/skills/` 里同名的本地技能会和插件重复加载。确认插件可用后，可以把原始目录删掉。
