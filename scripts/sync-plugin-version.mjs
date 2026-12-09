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
