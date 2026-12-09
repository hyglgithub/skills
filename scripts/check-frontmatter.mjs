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
