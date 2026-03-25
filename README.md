# 欧文·亚隆风格对话助手 MVP

这是一个以 [Dify](https://github.com/langgenius/dify) 为本地自托管底座的仓库骨架，目标是尽快落一个“基于亚隆作品与公开资料的存在主义对话助手”私有 MVP。它不把自己定位成心理咨询替代品，而是把重点放在四件事上：

1. 人物包可扩展，但第一版只上线 `yalom`
2. 资料治理可追溯，知识库按人物完全隔离
3. 聊天流固定为“安全预检 -> 查询改写 -> 人物内检索 -> 回答 -> 安全复检”
4. 评测优先覆盖引用、幻觉控制、安全边界和串库

## 目录

- `personas/`
  - 每个人物一个独立人物包：`persona.yaml`、`sources_manifest.csv`、`eval_prompts.jsonl`
- `schemas/`
  - `PersonaSpec`、`SourceRecord`、`MemoryItem`、`ChatRequest`、`ChatResponse` 的 JSON Schema
- `scripts/`
  - Dify 启动脚手架、书籍整理、公开网页抓取、知识库同步、静态校验
- `promptfoo/`
  - 直接打 Dify App API 的 Promptfoo provider、测试生成器和断言
- `docs/`
  - Dify 本地搭建、聊天流配置、数据治理与安全说明

## 快速开始

### 1. 安装 Python 依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .[books,crawl]
```

### 2. 启动 Dify 本地底座

```bash
python3 scripts/bootstrap_dify.py
```

这一步会把官方 Dify 仓库克隆到 `.vendor/dify/`，并准备好 `docker/.env`。真正启动还需要本机有 Docker。当前仓库不复制 Dify 的 compose 文件，而是直接复用官方自托管方案。

### 3. 填人物包与资料

先看：

- [personas/yalom/persona.yaml](/home/tommy21/Irvin-bot/personas/yalom/persona.yaml)
- [personas/yalom/sources_manifest.csv](/home/tommy21/Irvin-bot/personas/yalom/sources_manifest.csv)
- [docs/dify-runbook.md](/home/tommy21/Irvin-bot/docs/dify-runbook.md)

书籍整理：

```bash
python3 scripts/normalize_book.py --persona-id yalom --source-id gift_of_therapy --input /path/to/book.epub
python3 scripts/chunk_markdown.py --persona-id yalom --source-id gift_of_therapy
```

公开网页抓取：

```bash
python3 scripts/crawl4ai_capture.py --persona-id yalom --source-id yalom_site_home --url https://www.yalom.com/
python3 scripts/chunk_markdown.py --persona-id yalom --source-id yalom_site_home --public
```

### 4. 同步到 Dify 知识库

```bash
export DIFY_KNOWLEDGE_API_KEY=...
python3 scripts/dify_dataset_sync.py --persona-id yalom --dataset-name persona-yalom
```

### 5. 在 Dify 里搭聊天流

聊天流配置步骤见 [docs/dify-runbook.md](/home/tommy21/Irvin-bot/docs/dify-runbook.md)。仓库提供的是可粘贴的 prompt 资产和流程说明，不伪造一份不确定的 Dify DSL。

### 6. 跑校验与评测

```bash
make validate
make unit
make eval
```

`make eval` 会通过 Promptfoo 调 Dify 的 App API，所以需要先在环境变量中设置人物对应的 App API Key，例如 `DIFY_APP_API_KEY_YALOM`。

## 已实现的 MVP 边界

- 只做文本
- 默认只保留会话上下文
- 长期记忆只建议写入明确同意的偏好、持续议题或跟进事项
- 不做“我是亚隆本人”的扮演
- 不做诊断、治疗方案、药量建议、危机替代支持
- 知识库按人物隔离，第二人物 `rogers_smoke` 只作为扩展与串库冒烟脚手架

## 当前限制

- Dify 工作流仍需在 UI 中按 runbook 手工搭一次
- 当前环境若没有 Docker，只能先完成资料治理、脚本校验与评测接线
- `crawl4ai`、`ebooklib`、`pypdf` 都是按需依赖；未安装时对应脚本会给出明确提示

