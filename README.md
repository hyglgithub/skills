# skills

自用 Claude Code 技能仓库，每个技能是一个可单独安装的插件。

| 插件 | 说明 |
|---|---|
| `browser-automation` | 浏览器自动化：优先 playwright-cli，可接管已登录浏览器 |
| `diagram-design` | 生成架构图、流程图、数据可视化等（HTML/SVG/PNG） |
| `find-skills` | 发现并安装可用的 agent skills |
| `playwright-cli` | 用 Playwright 自动化浏览器、测试网页与 Playwright 测试 |
| `replicate-web-ui` | 复刻网页 UI 为可用的静态页面 |

## 新机器安装

```bash
claude plugin marketplace add hyglgithub/skills
claude plugin install browser-automation@hyglgithub -s user
# 其他插件同理：diagram-design@hyglgithub、find-skills@hyglgithub 等
```

## 更新

```bash
claude plugin marketplace update hyglgithub
claude plugin update browser-automation@hyglgithub -s user
# 重启会话
```
