# skills

自用 Claude Code 技能仓库，每个技能是一个可单独安装的插件。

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
