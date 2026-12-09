# hyglgithub/skills（自用）

把我在用的 Claude Code 技能放一个仓库，公开只是为换机器时能随时安装。不对外、不搞流程、不搞 CI。

- 仓库：`hyglgithub/skills`
- marketplace 名：`hyglgithub`
- plugin 名：`hyglgithub-skills`

---

## 目录结构

```
skills\
├── .claude-plugin\
│   ├── marketplace.json
│   └── plugin.json
├── skills\
│   ├── browser-automation\
│   │   └── SKILL.md（及该技能自带的其他文件）
│   ├── diagram-design\
│   ├── find-skills\
│   ├── playwright-cli\
│   ├── replicate-web-ui\
│   ├── task-pathfinder-workspace\
│   └── 以后新增的...
└── README.md
```

规则就一条：`skills\<技能名>\SKILL.md` 是技能本体；技能名 = 目录名。

半成品、别人的技能都直接放进来，不用分类。

---

## 两个清单文件

### `.claude-plugin/marketplace.json`

```json
{
  "name": "hyglgithub",
  "owner": {
    "name": "hyglgithub"
  },
  "plugins": [
    {
      "name": "hyglgithub-skills",
      "source": "./"
    }
  ]
}
```

### `.claude-plugin/plugin.json`

```json
{
  "name": "hyglgithub-skills",
  "version": "0.1.0",
  "description": "hyglgithub 自用技能集",
  "author": {
    "name": "hyglgithub"
  },
  "skills": [
    "./skills/browser-automation",
    "./skills/diagram-design",
    "./skills/find-skills",
    "./skills/playwright-cli",
    "./skills/replicate-web-ui",
    "./skills/task-pathfinder-workspace"
  ]
}
```

以后每加一个技能，就在 `skills` 数组加一行。

不想被加载的技能（比如还没弄好的），放 `skills/_wip/` 下，**不要**写进这个数组。

---

## `README.md`（给自己看的，就这么短）

```markdown
# skills

自用 Claude Code 技能仓库。

## 新机器安装

```bash
claude plugin marketplace add hyglgithub/skills
claude plugin install hyglgithub-skills@hyglgithub -s user
```

## 更新

```bash
claude plugin update hyglgithub-skills@hyglgithub -s user
# 重启会话
```
```

---

## 实施步骤（给项目 Agent）

1. 在 `E:\Workspace\skills` 建好上面的目录和两个 json 文件（README 可后补）。

2. 把现有技能原样复制进来：

```bash
cp -r ~/.claude/skills/* E:/Workspace/skills/skills/
```

   复制时保留技能目录里原有的 LICENSE、README、脚本等，不要删改作者署名。

3. 检查复制进来的技能里有没有本机绝对路径或密钥（比如 token、密码），有就改成占位符。

4. 本地测试：

```bash
claude plugin marketplace add E:/Workspace/skills
claude plugin install hyglgithub-skills@hyglgithub -s user
claude plugin list
```

   开新会话确认技能出现在可用技能里。

5. 推送：

```bash
cd E:/Workspace/skills
git init -b main
git add -A
git commit -m "init"
gh repo create hyglgithub/skills --public --source . --remote origin --push
```

6. 远程验证（可选）：在另一台机器或清掉本地记录后执行

```bash
claude plugin marketplace add hyglgithub/skills
claude plugin install hyglgithub-skills@hyglgithub -s user
```

---

## 之后加技能（三步）

1. 把技能目录放进 `skills\`（或放 `skills\_wip\` 暂不加载）
2. `plugin.json` 的 `skills` 数组加一行
3. `git add -A && git commit -m "add xxx" && git push`

其他机器更新：`claude plugin update hyglgithub-skills@hyglgithub -s user`，重启生效。

---

## 两个小提醒

- 如果以后插件安装成功，`~/.claude/skills/` 里同名的技能会重复加载，确认没问题后可以把原始目录删掉（这一步先别自动做，等确认）。
- 公开仓库里放别人的技能，最好保留其原始 LICENSE/作者信息，避免以后有人引用时扯皮；个人使用没人管，但留着不费事。
