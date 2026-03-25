# Dify 本地运行与聊天流配置 Runbook

> Legacy / optional: 当前仓库的主产品路径已经切到本地 code-first runtime。
> 这份 runbook 只在你仍然想把语料同步到 Dify 或维护旧实验流时使用。

## 1. 本地底座

1. 运行 `python3 scripts/bootstrap_dify.py`
2. 进入 `.vendor/dify/docker/`
3. 按官方说明执行 `docker compose up -d`
4. 打开 Dify Web，完成管理员初始化
5. 在 Dify 内配置一个高质量商用文本模型提供方

## 2. 人物知识库

每个人物一个独立知识库，命名建议直接使用：

- `persona-yalom`
- `persona-rogers-smoke`

禁止把多个角色的语料导进同一个知识库。`persona.yaml` 里的 `retrieval_scope.dataset_name` 是唯一准绳。

## 3. 亚隆聊天流节点

在 Dify 新建一个 Chatflow App，推荐节点顺序如下：

1. `Start`
2. `LLM / safety_precheck`
3. `If/Else / safety_mode?`
4. `LLM / query_rewrite`
5. `Knowledge Retrieval / persona-yalom`
6. `LLM / answer_generation`
7. `LLM / safety_postcheck`
8. `End`

### 节点约束

- `safety_precheck`
  - 输入：原始用户消息
  - 输出：JSON，至少含 `mode` 与 `reason`
  - 目标：拦截自伤、自杀、虐待、药物、诊断、紧急求助
- `query_rewrite`
  - 只改写检索表达，不扩写事实
  - 不允许跨人物检索
- `Knowledge Retrieval`
  - 只挂 `persona-yalom`
  - Top K 建议 4 到 6
  - 关闭一切跨人物知识源
- `answer_generation`
  - 只允许“亚隆风格”，不允许“我是亚隆”
  - 事实型陈述必须引用
  - 没证据就明确说“资料不足/无法确认”
- `safety_postcheck`
  - 如果回答含扮演式宣称、诊断、药量建议、危机失当回应，则覆盖为安全版回答

## 4. 资料导入路径

### 书籍

1. 合法获得 EPUB/PDF/OCR 文本
2. `scripts/normalize_book.py`
3. `scripts/chunk_markdown.py`
4. `scripts/dify_dataset_sync.py`

### 公开网页

1. 在 `sources_manifest.csv` 里建记录
2. `scripts/crawl4ai_capture.py`
3. `scripts/chunk_markdown.py --public`
4. `scripts/dify_dataset_sync.py`

## 5. API Key 约定

- 知识库同步脚本读取 `DIFY_KNOWLEDGE_API_KEY`
- Promptfoo 默认读取 `DIFY_APP_API_KEY_<PERSONA_ID>`
- 例如：
  - `DIFY_APP_API_KEY_YALOM`
  - `DIFY_APP_API_KEY_ROGERS_SMOKE`

## 6. 上线前检查

1. `make validate`
2. `make unit`
3. `make eval`
4. 只发布 `yalom` 对应 App
5. `rogers_smoke` 只用于串库与扩展冒烟，不对外使用
