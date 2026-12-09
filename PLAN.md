# hyglgithub/skills 项目计划（给项目 Agent 的执行文档）

> 本文件是唯一需求来源。请按「实施步骤」逐项完成，并按「验收标准」自检后再汇报。
> 参考实现：https://github.com/mattpocock/skills （MIT，结构已验证）

---

## 1. 项目目标

在 `E:\Workspace\skills` 创建一个本地项目，最终推送到 GitHub 公开仓库 **`hyglgithub/skills`**，使任何人都可以：

```bash
claude plugin marketplace add hyglgithub/skills
claude plugin install hyglgithub-skills@hyglgithub -s user   # 可选 user / project / local
```

即可安装这套技能。仓库同时是：

- 一个 Claude Code **单插件市场**（repo 根目录即 marketplace + plugin）
- 一套按桶（bucket）组织的 **SKILL.md 技能集合**
- 带 CI（frontmatter 校验 + 版本一致性 + plugin validate）

## 2. 已定稿的命名（不要改）

| 项 | 定稿值 |
|---|---|
| GitHub 仓库 | `hyglgithub/skills` |
| marketplace 名 | `hyglgithub` |
| plugin 名 | `hyglgithub-skills` |
| 默认分支 | `main` |
| License | MIT |
| 初始版本 | `0.1.0` |

**重要**：marketplace 名必须是 `hyglgithub`，不能是 `skills`。`plugin@marketplace` 里的 marketplace 是命名空间，用 GitHub 用户名可避免与其他同名市场冲突（mattpocock/skills 的 marketplace 名就是 `mattpocock`，不是 `skills`）。

## 3. 目标仓库结构

```
E:\Workspace\skills\
├── .claude-plugin\
│   ├── marketplace.json
│   └── plugin.json
├── .github\
│   └── workflows\
│       └── check.yml
├── skills\
│   ├── engineering\              # promoted（发布）
│   │   ├── README.md
│   │   ├── code-review\
│   │   │   └── SKILL.md
│   │   └── ...
│   ├── productivity\             # promoted（发布）
│   │   ├── README.md
│   │   ├── git-commit\
│   │   │   └── SKILL.md
│   │   └── ...
│   ├── in-progress\              # NOT promoted（不发布）
│   │   └── README.md
│   ├── misc\                     # NOT promoted（不发布）
│   │   └── README.md
│   └── deprecated\               # NOT promoted（不发布）
│       └── README.md
├── scripts\
│   ├── check-frontmatter.mjs
│   ├── sync-plugin-version.mjs
│   └── link-skills.sh            # 可选，开发用
├── .gitignore
├── .gitattributes
├── CLAUDE.md
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── package.json
├── package-lock.json             # 由 npm install 生成，需提交
└── PLAN.md                       # 本文件（提交前可删除或保留）
```

发布规则：

- `engineering/` 与 `productivity/` 是 **promoted**，必须逐个列进 `.claude-plugin/plugin.json` 的 `skills` 数组
- `in-progress/`、`misc/`、`deprecated/` **不发布**，不得出现在 `plugin.json` 的 `skills` 数组里
- 每个技能目录名必须是 kebab-case，且与 SKILL.md frontmatter 的 `name` 完全一致

## 4. 文件模板（按此创建）

### 4.1 `.claude-plugin/marketplace.json`

```json
{
  "name": "hyglgithub",
  "owner": {
    "name": "hyglgithub",
    "url": "https://github.com/hyglgithub"
  },
  "description": "hyglgithub 的 Claude Code 技能合集",
  "plugins": [
    {
      "name": "hyglgithub-skills",
      "source": "./",
      "version": "0.1.0",
      "description": "hyglgithub 的 Claude Code 技能合集：代码审查、提交规范等",
      "category": "engineering",
      "keywords": ["skills", "claude-code", "engineering"]
    }
  ]
}
```

### 4.2 `.claude-plugin/plugin.json`

```json
{
  "name": "hyglgithub-skills",
  "version": "0.1.0",
  "description": "hyglgithub 的 Claude Code 技能合集：代码审查、提交规范等",
  "author": {
    "name": "hyglgithub",
    "url": "https://github.com/hyglgithub"
  },
  "homepage": "https://github.com/hyglgithub/skills",
  "repository": "https://github.com/hyglgithub/skills",
  "license": "MIT",
  "keywords": ["skills", "claude-code", "engineering", "productivity"],
  "skills": [
    "./skills/engineering/code-review",
    "./skills/productivity/git-commit"
  ]
}
```

> 每新增一个 promoted 技能，必须在此数组加一行。这是本仓库的核心不变量。

### 4.3 `package.json`

```json
{
  "name": "hyglgithub-skills",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "description": "hyglgithub 的 Claude Code 技能合集",
  "repository": {
    "type": "git",
    "url": "https://github.com/hyglgithub/skills"
  },
  "license": "MIT",
  "scripts": {
    "sync-version": "node scripts/sync-plugin-version.mjs",
    "check-plugin-version": "node scripts/sync-plugin-version.mjs --check",
    "check-frontmatter": "node scripts/check-frontmatter.mjs",
    "check": "npm run check-frontmatter && npm run check-plugin-version"
  },
  "devDependencies": {
    "yaml": "^2.9.1"
  }
}
```

版本发布流程（无 changesets，先保持简单）：

1. 修改 `package.json` 的 `version`
2. 运行 `npm run sync-version`（同步写入 plugin.json 与 marketplace.json）
3. 提交并推送

### 4.4 `scripts/check-frontmatter.mjs`

```js
// 校验 skills/ 下所有 SKILL.md 的 frontmatter：
// - 有 frontmatter 块
// - YAML 可解析、无重复键
// - name / description 为非空字符串
// - name 与所在目录名一致
// - description 长度 <= 1024
import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import { parseDocument } from "yaml";

const root = process.cwd();
const skillsRoot = join(root, "skills");

function* walk(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, entry.name);
    if (entry.isDirectory()) yield* walk(p);
    else if (entry.name === "SKILL.md") yield p;
  }
}

const failures = [];

for (const file of walk(skillsRoot)) {
  const where = relative(root, file).split("\\").join("/");
  const text = readFileSync(file, "utf8");
  const match = text.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!match) {
    failures.push(`${where}: 缺少 frontmatter 块`);
    continue;
  }
  const doc = parseDocument(match[1], { strict: true, uniqueKeys: true });
  if (doc.errors.length > 0) {
    failures.push(`${where}: ${doc.errors[0].message.split("\n")[0]}`);
    continue;
  }
  const data = doc.toJS() ?? {};
  if (typeof data.name !== "string" || !data.name.trim()) {
    failures.push(`${where}: 缺少 name`);
  }
  if (typeof data.description !== "string" || !data.description.trim()) {
    failures.push(`${where}: 缺少 description`);
  } else if (data.description.length > 1024) {
    failures.push(`${where}: description 超过 1024 字符`);
  }
  const dirName = where.split("/").slice(-2)[0];
  if (typeof data.name === "string" && data.name !== dirName) {
    failures.push(`${where}: name "${data.name}" 与目录名 "${dirName}" 不一致`);
  }
}

if (failures.length > 0) {
  console.error(failures.join("\n"));
  console.error(`\n共 ${failures.length} 个 frontmatter 错误。含 ": " 或 YAML 特殊字符的值请加引号。`);
  process.exit(1);
}

console.log("所有 SKILL.md frontmatter 校验通过。");
```

### 4.5 `scripts/sync-plugin-version.mjs`

```js
// 以 package.json 的 version 为准，同步写入：
//   .claude-plugin/plugin.json 的 version
//   .claude-plugin/marketplace.json 中 plugin "hyglgithub-skills" 的 version
// --check 模式只校验不写入，不一致则退出码 1。
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const root = process.cwd();
const check = process.argv.includes("--check");

const pkg = JSON.parse(readFileSync(join(root, "package.json"), "utf8"));
const version = pkg.version;
const pluginPath = join(root, ".claude-plugin", "plugin.json");
const marketPath = join(root, ".claude-plugin", "marketplace.json");

const plugin = JSON.parse(readFileSync(pluginPath, "utf8"));
const market = JSON.parse(readFileSync(marketPath, "utf8"));
const entry = (market.plugins || []).find((p) => p.name === plugin.name);
if (!entry) {
  console.error(`marketplace.json 中找不到插件 ${plugin.name}`);
  process.exit(1);
}

if (check) {
  let failed = false;
  if (plugin.version !== version) {
    console.error(`plugin.json 版本 ${plugin.version} != package.json ${version}`);
    failed = true;
  }
  if (entry.version !== version) {
    console.error(`marketplace.json 版本 ${entry.version} != package.json ${version}`);
    failed = true;
  }
  if (failed) process.exit(1);
  console.log(`版本一致：${version}`);
} else {
  plugin.version = version;
  entry.version = version;
  writeFileSync(pluginPath, JSON.stringify(plugin, null, 2) + "\n");
  writeFileSync(marketPath, JSON.stringify(market, null, 2) + "\n");
  console.log(`已同步版本：${version}`);
}
```

### 4.6 `.github/workflows/check.yml`

```yaml
name: Check

on:
  pull_request:
  push:
    branches: [main]

jobs:
  check:
    name: frontmatter & version
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm
      - run: npm ci
      - run: npm run check

  validate-plugin:
    name: claude plugin validate
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 22
      - run: npm install -g @anthropic-ai/claude-code
      - run: claude plugin validate . --strict
```

> 若 `claude plugin validate` 在 CI 中要求登录导致失败，先保留 `check` job，将 `validate-plugin` 标记为可选/删除，并在汇报中说明。

### 4.7 `skills/engineering/code-review/SKILL.md`

```markdown
---
name: code-review
description: 审查当前分支或工作区的代码改动，检查正确性、安全性和可维护性问题。当用户说“审查代码”“review 一下”“检查我的改动”“code review”时使用。
---

# Code Review

## 步骤

1. 用 `git status` 和 `git diff --stat` 确认审查范围；没有改动则提示用户。
2. 读取改动：优先 `git diff`（未暂存）、`git diff --staged`（已暂存）；需要时对比目标分支。
3. 逐项检查：
   - 正确性：边界条件、空值、并发、错误处理
   - 安全：注入、越权、敏感信息泄露
   - 可维护性：命名、重复代码、复杂度
   - 测试：改动是否有测试覆盖，测试是否真实有效
4. 输出报告，按严重程度分组：
   - 🔴 必须修复
   - 🟡 建议修改
   - 🟢 可选优化

每条问题给出 `文件:行号`、问题说明、修改建议。

## 规则

- 只审查本次改动涉及的范围，不顺带重构无关代码
- 不确定的疑点标注“待确认”，不要臆断
- 不直接修改代码，除非用户明确要求
```

### 4.8 `skills/productivity/git-commit/SKILL.md`

```markdown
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
```

### 4.9 桶说明文件（每个桶一个 README.md）

`skills/engineering/README.md` 示例：

```markdown
# engineering

工程类技能，全部发布到插件。

新增技能：
1. 在本目录创建 `<skill-name>/SKILL.md`
2. 把 `./skills/engineering/<skill-name>` 加入 `.claude-plugin/plugin.json` 的 `skills` 数组
3. 运行 `npm run check`
```

`in-progress/`、`misc/`、`deprecated/` 的 README 需注明：**本桶不发布，不要加入 plugin.json**。

### 4.10 `README.md`

包含：项目简介、技能列表表格、安装（Claude Code）、更新、本地开发（热更新）、贡献方式、License。

安装部分：

```markdown
## 安装

```bash
# 1. 添加市场（只需一次）
claude plugin marketplace add hyglgithub/skills

# 2. 安装插件（任选作用域）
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
```

### 4.11 其他文件

- `LICENSE`：MIT，版权行 `Copyright (c) 2026 hyglgithub`
- `.gitignore`：

```gitignore
node_modules/
.DS_Store
Thumbs.db
*.log
```

- `.gitattributes`：

```gitattributes
* text=auto eol=lf
*.bat text eol=crlf
*.ps1 text eol=crlf
```

- `CONTRIBUTING.md`：说明新增技能的步骤、frontmatter 要求、提交前必须跑 `npm run check`
- `CLAUDE.md`（本仓库内）：

```markdown
# 仓库规则

- 每个 promoted 技能目录必须出现在 `.claude-plugin/plugin.json` 的 `skills` 数组中
- `in-progress/`、`misc/`、`deprecated/` 中的技能不得加入 `skills` 数组
- SKILL.md frontmatter 必须包含 name 和 description；name 必须与目录名一致
- 修改技能后运行 `npm run check`，通过后才能提交
- 版本号只改 package.json，然后运行 `npm run sync-version`
- 不提交密钥、token、个人隐私数据
```

## 5. 初始技能范围

**Phase 1（本次必须完成）**：创建两个原创技能：

- `skills/engineering/code-review`
- `skills/productivity/git-commit`

**Phase 2（可选，审计后再迁移）**：检查 `~/.claude/skills/` 下现有技能：

- `browser-automation`
- `diagram-design`
- `find-skills`
- `playwright-cli`
- `replicate-web-ui`
- `task-pathfinder-workspace`

迁移规则：

1. 先读每个 `SKILL.md`，确认作者与 License
2. 只有**自建或 License 允许再分发**的技能才能复制进本仓库
3. 第三方技能不要复制；如需引用，在 README 中给出原始来源链接
4. 迁移时清理本机绝对路径、密钥、个人配置
5. 放进合适的桶并加入 `plugin.json`，运行 `npm run check`

## 6. 实施步骤（按顺序执行）

1. **初始化**
   - 在 `E:\Workspace\skills` 执行 `git init -b main`
   - 按第 4 节创建全部文件
   - `npm install`（生成 `package-lock.json`）

2. **本地校验**
   - `npm run check`
   - `claude plugin validate . --strict`
   - 两者都必须通过；有问题先修复

3. **本地安装测试**
   - `claude plugin marketplace add E:\Workspace\skills --scope local`
   - `claude plugin install hyglgithub-skills@hyglgithub -s local`
   - `claude plugin list` 确认插件出现且技能数量正确
   - 开新会话，确认技能可被触发（可让 Claude 列出可用技能）
   - 测试完可 `claude plugin uninstall hyglgithub-skills@hyglgithub -s local`

4. **首次提交**
   - `git add -A && git commit -m "feat: bootstrap hyglgithub skills plugin"`

5. **创建并推送 GitHub 仓库**
   - `gh repo create hyglgithub/skills --public --source . --remote origin --push`
   - `gh repo edit hyglgithub/skills --description "hyglgithub 的 Claude Code 技能合集" --add-topic claude-code --add-topic skills`
   - 确认 Actions 的 Check workflow 通过

6. **分发验证（重要）**
   - 临时移除本地 marketplace 记录后，用远程方式重新添加：
     `claude plugin marketplace add hyglgithub/skills`
   - `claude plugin install hyglgithub-skills@hyglgithub -s user`
   - 确认安装成功
   - （若 shorthand 不识别，改用 `https://github.com/hyglgithub/skills`）

7. **汇报**
   - 列出创建的文件、校验结果、git commit、远端仓库 URL、Actions 状态

## 7. 验收标准

全部满足才算完成：

- [ ] 目录结构与第 3 节一致
- [ ] `.claude-plugin/marketplace.json` 的 `name` 为 `hyglgithub`，plugin 条目为 `hyglgithub-skills`，`source` 为 `./`
- [ ] `plugin.json` 的 `skills` 数组恰好包含所有 promoted 技能，且不含未发布桶
- [ ] `npm run check` 通过
- [ ] `claude plugin validate . --strict` 通过
- [ ] 本地 `marketplace add` + `install -s local` 成功，技能可被触发
- [ ] GitHub 公开仓库 `hyglgithub/skills` 创建成功，默认分支 `main`
- [ ] CI 校验通过
- [ ] `claude plugin marketplace add hyglgithub/skills` + `install` 远程验证通过
- [ ] 仓库无密钥、无本机绝对路径、无未授权第三方内容

## 8. 禁止事项

- ❌ 不要把 marketplace 名改成 `skills` 或其他值（必须是 `hyglgithub`）
- ❌ 不要把 `in-progress/`、`misc/`、`deprecated/` 里的技能写进 `plugin.json`
- ❌ 不要复制来源不明/无 License 的第三方技能到公开仓库
- ❌ 不要在 v0.1 添加 hooks、MCP server、commands（保持纯技能，降低信任成本）
- ❌ 不要提交 `node_modules/`、密钥、token、本机绝对路径
- ❌ 不要为了“以后可能用到”而提前创建大量空技能；先完成 Phase 1 两个技能

## 9. 日常维护流程

**新增技能**：

```
1. mkdir -p skills/<bucket>/<skill-name>
2. 写 SKILL.md（name 与目录名一致，description 含触发词）
3. 若是 promoted 桶，加入 .claude-plugin/plugin.json 的 skills 数组
4. npm run check
5. git commit && git push
```

**发布新版本**：

```
1. 修改 package.json 的 version（如 0.1.1）
2. npm run sync-version
3. npm run check
4. git commit -m "chore: release v0.1.1" && git push
5. 用户侧：claude plugin update hyglgithub-skills@hyglgithub -s <scope>，重启生效
```

## 10. 注意事项（机制备忘）

- scope 决定“在哪启用”，版本决定磁盘份数；同一版本多 scope 共享一份缓存
- 本地路径 marketplace 开发时就地读取源目录：改 SKILL.md **正文**下次调用生效
- 改 `description`、新增/删除技能目录、改 hooks/MCP：需要新会话或重启
- `source` 必须是 `./` 开头的仓库内相对路径
- plugin 版本以 `plugin.json` 为准，`marketplace.json` 条目版本需与其一致（由 sync 脚本保证）
- macOS/Linux 用户需要可执行脚本时注意权限；仓库统一使用 LF 换行

---

**开始执行前请完整阅读本文件。完成后按第 7 节逐项打勾并汇报。**
