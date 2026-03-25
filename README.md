# DepthLoom

DepthLoom 现在是一个本地优先的亚隆风格 CLI。

你可以把它理解成一个“默认就是亚隆导向”的聊天程序：

- 打开就能聊，不需要你每次重写角色 prompt
- 平时更偏陪你做存在主义反思
- 遇到事实型问题时，会尽量回到本地资料
- 遇到危机、诊断、药量这类问题时，会主动收回边界

现在的目标不是做完整网站，而是先把一个你自己就能用的 CLI 做稳。  
后面如果要接 Web，这套内部结构也已经留好了接口。

## 现在能做什么

- 以亚隆风格和你连续对话
- 保留当前会话上下文
- 从本地整理好的资料里做检索
- 在需要时给出引用
- 保存会话记录
- 对危险话题自动切换到更安全的回应方式

## 现在还没做什么

- 还没有 Web 页面
- 还没有长期记忆画像
- 还不想做成多 persona 平台
- 如果你还没准备好亚隆资料，事实型回答会更保守，可能直接说“资料不足，无法确认”

## 它大概怎么工作

不用把它想得太复杂。每次你输入一句话，它大致做这几步：

1. 先看这句话是不是安全风险话题
2. 判断这轮更像哪一类：
   - 纯陪聊反思
   - 查资料/问出处
   - 一半在聊自己，一半在问亚隆怎么看
3. 如果需要，就去本地资料里找相关内容
4. 生成回答
5. 再做一次边界检查
6. 把这轮对话存进当前会话

所以它不是“每轮都硬做 RAG”，而是该查的时候查，不该查的时候就更自然地聊。

## 项目结构

你可以先把仓库简单理解成这几块：

- `personas/yalom/`
  - 亚隆的人设、资料清单、主题卡、评测样本
- `scripts/`
  - 资料整理、切块、建索引等脚本
- `src/depthloom/cli/`
  - CLI 入口
- `src/depthloom/application/`
  - 真正的对话逻辑
- `src/depthloom/infrastructure/`
  - 模型调用、本地索引、会话存储
- `promptfoo/`
  - 评测

如果你想看更技术一点的实现说明，可以看：

- [docs/runtime-architecture.md](docs/runtime-architecture.md)

## 怎么开始用

### 1. 安装依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e .[books,crawl]
```

### 2. 配模型环境变量

```bash
export OPENAI_API_KEY=...
export OPENAI_CHAT_MODEL=gpt-4.1-mini
export OPENAI_EMBEDDING_MODEL=text-embedding-3-small
export OPENAI_BASE_URL=https://api.openai.com/v1
```

如果你用的是兼容 OpenAI API 的其他服务，也可以把 `OPENAI_BASE_URL` 改成你自己的地址。

### 3. 准备资料

先看这几个文件：

- [personas/yalom/persona.yaml](personas/yalom/persona.yaml)
- [personas/yalom/sources_manifest.csv](personas/yalom/sources_manifest.csv)
- [personas/yalom/themes/README.md](personas/yalom/themes/README.md)

把书或网页整理进仓库：

```bash
python3 scripts/normalize_book.py --persona-id yalom --source-id gift_of_therapy --input /path/to/book.epub
python3 scripts/chunk_markdown.py --persona-id yalom --source-id gift_of_therapy
```

或者：

```bash
python3 scripts/crawl4ai_capture.py --persona-id yalom --source-id yalom_site_home --url https://www.yalom.com/
python3 scripts/chunk_markdown.py --persona-id yalom --source-id yalom_site_home --public
```

### 4. 建本地索引

```bash
make build-index
```

### 5. 启动 CLI

```bash
make chat
```

如果你已经安装成可执行命令，也可以直接：

```bash
yalom
```

CLI 里可用的命令：

- `/new`：开一个新会话
- `/summary`：看当前会话摘要
- `/sources`：看上一轮用了哪些来源
- `/save`：立即保存当前会话
- `/quit`：退出

单轮调用也可以：

```bash
python3 scripts/chat_once.py --persona-id yalom --message "我最近总觉得自己和别人隔着一层玻璃。"
```

## 校验和评测

```bash
make validate
make unit
make eval-local
```

## Dify 现在是什么状态

Dify 相关东西还在仓库里，但已经不是主路径了。

如果你只是想用现在这个 CLI，可以完全不碰 Dify。  
如果你还想保留旧实验流，再看这些：

- [docs/dify-runbook.md](docs/dify-runbook.md)
- `make eval-dify`
