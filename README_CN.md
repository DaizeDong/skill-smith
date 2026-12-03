# skill-smith

<!-- generated:languages -->
[English](README.md) | **简体中文**
<!-- /generated:languages -->

用来创建 Claude Code skill，而且建出来的 skill 能一直保持更新：先调研，再按需生成仓库骨架，最后拿一次真实使用来验收。

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v3.1.0](https://img.shields.io/badge/Version-v3.1.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v1](https://img.shields.io/badge/Config%20Schema-v1-informational)](CONFIG.md)
<!-- /generated:badges -->

## 这是什么

skill-smith 是一个专门创建 skill 的 skill，可以一次建一个，也可以成批建。用它建的 skill 仓库都遵循同一套布局，这套布局的规范也放在这个仓库里。修已有的 skill 请用 [self-evolve](https://github.com/DaizeDong/self-evolve)，找现成的 skill 请用 [market-intel](https://github.com/DaizeDong/market-intel)。

布局里备了一份很全的文件目录，每个仓库按需要挑选。每个仓库都有 PHILOSOPHY.md、README 和 CHANGELOG；契约、任务声明和测试样例，要等代码里真有了对应的事实，才随那次改动一起加进来；可选文档（安装说明、数据说明、路线图、贡献指南等）等真有读者用得上时再写，并记进 `.skill-profile.json`。文档以英文为底，作者平时用别的语言写作时，README 和仓库列出的其他可配对文档还会各有一份该语言的完整版本，比如 README_CN.md，两份文档顶部都有语言切换。配置先在每个 skill 的 `config.schema.json` 里定义好，CONFIG.md 和 README 徽章都从各自的源头生成，真实配置靠带版本号的迁移跟上 schema。凡是入选的文件，都有读它的人或工具，有负责更新它的流程，同一个事实只在一处维护，所以放久了也不会失真。完整规范见 [repo-layout.md](skills/skill-smith/reference/repo-layout.md)，工作流程见 [SKILL.md](skills/skill-smith/SKILL.md)。

它不是评测框架，也不是 skill 市场或修复循环。

## 安装

<!-- generated:install -->
```text
/plugin install github:DaizeDong/skill-smith
```
<!-- /generated:install -->

要从源码检出使用，先用 `git config fleet.guards` 和 `fleet.style` 指向本机的 fleet-guards 与 fleet-style 检出，再执行：

```bash
git clone https://github.com/DaizeDong/skill-smith.git
cd skill-smith && git config core.hooksPath .githooks
python -m pip install PyYAML "jsonschema>=4.17" -e "$(git config --get fleet.guards)"
```

设置（fleet 检查和署名名单）放在私有伴生仓里，详见 [CONFIG.md](CONFIG.md)。

`skill_smith` Python 包（来源目录和运行时适配器）由 `pyproject.toml` 构建，用法见 [python-api.md](skills/skill-smith/reference/python-api.md)。

## 局限

- 验收只看一次真实使用，再加上 `check_conformance.py` 全部通过。这两项都证明不了它在那次使用之外同样好用。
- 技能库描述预算检查只反映宿主当前列出的 skill。
- 真实运行只写入私有的 `skill-smith-config` 伴生仓，布局见 [storage.contract.json](storage.contract.json)。伴生仓不在时，写入直接失败，fleet 检查以退出码 75 结束。

## 文档

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)（英文）
- [PHILOSOPHY.md](PHILOSOPHY.md)（英文）
- [ROADMAP.md](ROADMAP.md)（英文）
<!-- /generated:docs -->

## 致谢与引用

引用 skill-smith 请用 [CITATION.cff](CITATION.cff)（GitHub 上的 "Cite this repository"）。

## 许可

MIT 许可，见 [LICENSE](LICENSE)。
