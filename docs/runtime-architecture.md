# Runtime Architecture

这份文档偏实现说明，给后续继续开发或接 Web 时参考。

## 一句话结构

当前主路径是：

`CLI -> ChatService -> Safety / Retrieval / Session -> OpenAI-compatible provider + local index + file session store`

## 分层

### 1. `domain`

只放核心数据结构：

- `ChatRequest`
- `ChatResponse`
- `SessionState`
- `ConversationTurn`
- `RetrievedDocument`
- `RetrievalResult`

这些类型不关心 CLI，也不关心未来是不是 HTTP。

### 2. `application`

这里是主要业务逻辑：

- `ChatService`
  - 串起整条对话链路
- `SafetyService`
  - 识别危机、诊断、药量、伤害等问题
- `RetrievalService`
  - 根据模式去查主题卡和证据块
- `SessionService`
  - 维护会话历史和摘要

### 3. `infrastructure`

这里放“怎么连外部东西”：

- `OpenAICompatibleProvider`
  - 接聊天模型和 embedding 模型
- `LocalIndexBuilder`
  - 把主题卡和 chunk 资料编成本地索引
- `LocalIndexStore`
  - 做本地向量检索
- `FileSessionStore`
  - 把 session 存到磁盘

### 4. `interfaces`

现在只有 CLI：

- `depthloom.cli.yalom`

后面如果接 Web，只需要新增 transport 层，不用重写 `ChatService`。

## 对话主链路

每轮流程固定为：

1. 读取当前 session
2. 判断是否安全问题
3. 路由到 `reflective / factual / mixed / safety`
4. 根据模式检索主题卡和/或证据块
5. 组 prompt 调模型
6. 做 postcheck
7. 写入 transcript
8. 视情况更新 session summary

## 检索策略

### `reflective`

- 优先主题卡
- 最多补少量证据
- 目标是让对话自然，不像引用机器人

### `factual`

- 只依赖证据块
- 证据不够就直接说“资料不足，无法确认”

### `mixed`

- 先用主题卡定调
- 再用少量证据补强

## 本地索引

当前索引文件放在 `personas/<persona>/index/`，主要包括：

- `themes_meta.jsonl`
- `themes_embeddings.npy`
- `evidence_meta.jsonl`
- `evidence_embeddings.npy`
- `manifest.json`

主题卡来自 `personas/<persona>/themes/*.md`。  
证据块来自 `personas/<persona>/knowledge/chunks/**/*.jsonl`。

## 会话存储

当前会话保存在：

- `sessions/<persona>/<session_id>/session.json`
- `sessions/<persona>/<session_id>/transcript.jsonl`

设计上已经把存储抽成 `FileSessionStore`，后面接 Web 时可以替换成数据库实现。

## Dify 的位置

Dify 仍然保留在仓库里，但已经降级成 legacy：

- 资料同步到 Dify 知识库
- Dify app 评测
- 旧 runbook

主产品不再依赖 Dify UI 才能运行。
