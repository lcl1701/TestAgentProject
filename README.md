# 软件测试AI智能体

基于 **FastAPI + Vue 3 + LangChain + RAG** 构建的软件测试领域 AI 智能体平台，支持用户登录、多模型切换、知识库增强问答。

## 技术架构

```
┌─────────────────────────────────────────────────────────┐
│                    Vue 3 前端 (Port 3000)                │
│   Element Plus · Vue Router · Pinia · Axios · SSE       │
│   ┌──────────┐  ┌──────────┐  ┌──────────────────┐     │
│   │ 登录/注册 │  │ 路由守卫  │  │ Token 拦截器      │     │
│   └──────────┘  └──────────┘  └──────────────────┘     │
└────────────────────────┬────────────────────────────────┘
                         │ HTTP / SSE (JWT Bearer Token)
┌────────────────────────▼────────────────────────────────┐
│                  FastAPI 后端 (Port 8000)                │
│                                                         │
│   ┌──────────────────────────────────────────────┐      │
│   │            JWT 认证中间件 (auth.py)           │      │
│   │   Token 验证 · 用户鉴权 · 路由保护            │      │
│   └─────────────────────┬────────────────────────┘      │
│                         │                               │
│   ┌─────────┐  ┌────────┐  ┌────────┐  ┌────────┐     │
│   │ 对话路由 │  │用例路由 │  │报告路由 │  │知识库   │     │
│   └────┬────┘  └───┬────┘  └───┬────┘  └───┬────┘     │
│        │           │           │            │           │
│   ┌────▼───────────▼───────────▼────────────▼─────┐    │
│   │           LangChain Agent 层                    │    │
│   │   TestCaseAgent · DefectAgent · ReportAgent    │    │
│   └────────────────────┬──────────────────────────┘    │
│                        │                                │
│   ┌────────────────────▼──────────────────────────┐    │
│   │             RAG 检索增强链                      │    │
│   │   文档加载 → 切分 → 向量化 → 语义检索           │    │
│   └─────────┬────────────────────┬────────────────┘    │
│             │                    │                      │
│   ┌─────────▼──────┐   ┌────────▼────────┐             │
│   │ ChromaDB 向量库 │   │  LLM 多模型适配  │             │
│   │ (知识库检索)    │   │ OpenAI/智谱/通义/DeepSeek │     │
│   └────────────────┘   └─────────────────┘             │
│                                                         │
│   ┌─────────────────────────────────────────────┐      │
│   │          SQLite + SQLAlchemy 用户数据库       │      │
│   │   用户注册 · 登录 · 密码管理 · 会话持久化     │      │
│   └─────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────┘
```

## 核心功能

| 功能模块 | 说明 |
|---------|------|
| 用户认证 | 注册/登录、JWT Token 鉴权、修改密码，所有业务接口需登录后访问 |
| 智能对话 | 基于 RAG 知识库增强的测试问答，支持 SSE 流式输出 |
| 测试用例生成 | 基于需求描述自动生成专业测试用例（功能/接口/性能/安全/兼容性） |
| 缺陷分析 | 智能缺陷根因分析、影响评估、修复建议 |
| 测试报告生成 | 自动生成测试总结、日报、周报、终报，支持 Markdown 导出 |
| 知识库管理 | 上传测试文档（PDF/Word/TXT/Markdown/CSV），构建领域知识 |

## 支持的模型

| 提供商 | 说明 | 配置项 | 是否需要 API Key |
|--------|------|--------|:---:|
| OpenAI | GPT-4o / GPT-3.5，效果最佳 | `OPENAI_API_KEY` | 是 |
| 智谱AI | GLM-4-Flash，国产高性价比 | `ZHIPU_API_KEY` | 是 |
| 通义千问 | Qwen-Turbo，阿里云 | `DASHSCOPE_API_KEY` | 是 |
| DeepSeek | DeepSeek-V3，推理能力强，性价比高 | `DEEPSEEK_API_KEY` | 是 |
| Ollama | 本地部署，数据隐私好 | 需先启动 Ollama 服务 | 否 |

项目支持在前端顶部栏实时切换模型，无需重启服务。

---

## 环境要求

| 依赖 | 最低版本 | 说明 |
|------|---------|------|
| Python | 3.11+ | 后端运行环境（推荐 3.12） |
| Node.js | 18+ | 前端构建工具链 |
| npm | 9+ | 随 Node.js 安装 |

---

## 配置说明

### 1. 创建 .env 配置文件

进入 `backend` 目录，复制配置模板：

```bash
cd backend
cp .env.example .env
```

### 2. 配置项详解

打开 `.env` 文件，按需修改以下配置：

#### 模型提供商选择

```ini
# 默认使用的模型提供商，可选值: openai / zhipu / dashscope / deepseek / ollama
DEFAULT_PROVIDER=openai
```

#### 大模型 API Key（至少配置一个）

```ini

# DeepSeek（兼容 OpenAI 接口，推理能力强，性价比高）
# 注册地址：https://platform.deepseek.com
DEEPSEEK_API_KEY=your-deepseek-key
# 如需自定义 base_url 可填写，留空则使用官方默认地址 https://api.deepseek.com
DEEPSEEK_BASE_URL=
DEEPSEEK_MODEL=deepseek-chat

# OpenAI（推荐，效果最好）
OPENAI_API_KEY=sk-your-openai-key
OPENAI_BASE_URL=                # 如果使用代理或中转地址，填在这里
OPENAI_MODEL=gpt-4o-mini

# 智谱AI（国内访问方便，性价比高）
# 注册地址：https://open.bigmodel.cn
ZHIPU_API_KEY=your-zhipu-key
ZHIPU_MODEL=glm-4-flash

# 通义千问（阿里云）
# 注册地址：https://dashscope.console.aliyun.com
DASHSCOPE_API_KEY=your-dashscope-key
DASHSCOPE_MODEL=qwen-turbo


# Ollama 本地部署（不需要 API Key，但需要先安装 Ollama）
# 安装地址：https://ollama.com
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:7b
```

#### Embedding 模型配置

```ini
# Embedding 提供商: local / openai / dashscope
# local: 使用本地 sentence-transformers 模型（推荐，免费且离线可用）
# openai: 使用 OpenAI text-embedding-3-small（需要 OPENAI_API_KEY）
# dashscope: 使用通义 text-embedding-v3（需要 DASHSCOPE_API_KEY）
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=shibing624/text2vec-base-chinese
```

#### JWT 认证配置

```ini
# JWT 密钥 —— 生产环境务必修改为随机字符串！
# 可用命令生成：python -c "import secrets; print(secrets.token_hex(32))"
JWT_SECRET_KEY=please-change-this-to-a-random-secret-key-in-production

# Token 有效期（分钟），默认 1440 = 24 小时
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=1440
```

#### RAG 知识库配置

```ini
# 文档切分块大小（字符数）
CHUNK_SIZE=1000
# 切分重叠大小，保证上下文连贯
CHUNK_OVERLAP=200
# 语义检索返回的最相关结果数
TOP_K=5
```

### 3. 最小化配置（快速体验）

如果只想快速跑起来体验，只需要配置以下两项：

```ini
DEFAULT_PROVIDER=openai          # 或其他你有 Key 的提供商
OPENAI_API_KEY=sk-your-key       # 填入你的 API Key
```

其余配置保持默认即可。

---

## 启动指南

### 第一步：启动后端

```bash
# 进入后端目录
cd backend

# 方式一：使用一键启动脚本（推荐）
# 脚本会自动创建虚拟环境、安装依赖、启动服务
# Windows:
run.bat
# Linux / macOS:
bash run.sh

# 方式二：手动启动
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

启动成功后你会看到类似输出：

```
INFO:     🚀 软件测试AI智能体 v1.0.0 启动中...
INFO:     📦 当前模型提供商: openai
INFO:     数据库初始化完成
INFO:     Uvicorn running on http://0.0.0.0:8000
```

后端启动后：

- 访问 **http://localhost:8000/docs** 查看 Swagger API 文档
- 访问 **http://localhost:8000/api/health** 验证服务健康状态

### 第二步：启动前端

```bash
# 进入前端目录（新开一个终端窗口）
cd frontend

# Windows:
run.bat

# 或手动:
npm install
npm run dev
```

前端启动后：

- 访问 **http://localhost:3000** 进入应用
- 首次访问会自动跳转到登录页面

### 第三步：注册并使用

1. 在登录页点击「注册」Tab，填写用户名和密码完成注册
2. 注册成功后自动登录，跳转到智能对话页面
3. 先到「知识库管理」上传你的测试文档（可选）
4. 开始使用各功能模块

> 注意：本地 Embedding 模型（`shibing624/text2vec-base-chinese`）首次使用时会自动下载（约 400MB），请耐心等待。如果下载失败，可以将 `EMBEDDING_PROVIDER` 改为 `openai` 或 `dashscope`。

---

## Docker 一键部署（推荐生产环境）

使用 Docker Compose 可以一键构建并启动前后端服务，无需手动安装 Python / Node.js 环境。

### 环境要求

| 依赖 | 最低版本 | 说明 |
|------|---------|------|
| Docker | 20+ | 容器运行时 |
| Docker Compose | v2+ | 服务编排（Docker Desktop 自带） |

### 部署步骤

#### 1. 准备配置文件

```bash
# 进入项目根目录
cd TestAgentProject

# 复制后端配置模板
cp backend/.env.example backend/.env
```

编辑 `backend/.env`，至少填入一个大模型的 API Key（配置方式与本地部署完全相同）。

#### 2. 一键启动

```bash
docker compose up -d --build
```

这条命令会自动完成以下工作：

- 构建后端镜像（Python 3.11 + 安装全部依赖）
- 构建前端镜像（Node 编译 → Nginx 运行）
- 启动两个容器，后端运行在 8000 端口，前端 Nginx 运行在 80 端口
- 创建 Docker Volume 持久化数据库、向量库和上传文件

启动完成后：

- 访问 **http://localhost** 进入前端应用（Nginx 自动代理 API 请求到后端）
- 访问 **http://localhost:8000/docs** 查看后端 API 文档

#### 3. 常用运维命令

```bash
# 查看服务状态
docker compose ps

# 查看日志
docker compose logs -f            # 全部日志
docker compose logs -f backend    # 仅后端日志
docker compose logs -f frontend   # 仅前端日志

# 重启服务
docker compose restart

# 停止服务（数据保留在 Volume 中）
docker compose down

# 停止并删除数据卷（慎用！会清除数据库和知识库）
docker compose down -v

# 重新构建（代码更新后）
docker compose up -d --build
```

### 架构说明

```
         ┌───────────┐
         │  浏览器    │
         └─────┬─────┘
               │ :80
    ┌──────────▼──────────┐
    │   frontend (Nginx)  │
    │  ┌───────────────┐  │
    │  │ 静态文件 (Vue) │  │
    │  └───────────────┘  │
    │  /api/* → proxy     │
    └──────────┬──────────┘
               │ :8000 (容器内网络)
    ┌──────────▼──────────┐
    │  backend (FastAPI)  │
    │  ┌───────────────┐  │
    │  │  AI Agent 层   │  │
    │  │  RAG 管道      │  │
    │  │  SQLite DB     │  │
    │  └───────────────┘  │
    └─────────────────────┘
               │
    ┌──────────▼──────────┐
    │  Docker Volume       │
    │  (app.db + chroma    │
    │   + uploads)         │
    └─────────────────────┘
```

前端 Nginx 容器同时承担两个职责：为浏览器提供 Vue 静态文件，以及将 `/api/*` 请求反向代理到后端容器。这样浏览器只需要访问一个地址，不存在跨域问题。

### 自定义端口

如果需要修改对外暴露的端口，编辑 `docker-compose.yml`：

```yaml
services:
  frontend:
    ports:
      - "你希望的前端端口:80"    # 例如 "8080:80"
  backend:
    ports:
      - "你希望的后端端口:8000" # 例如 "9000:8000"
```

修改后重新 `docker compose up -d` 即可生效。

---

## 项目结构

```
TestAgentProject/
├── backend/                          # FastAPI 后端
│   ├── app/
│   │   ├── main.py                   # 应用入口 & 路由注册
│   │   ├── config.py                 # 全局配置（读取 .env）
│   │   ├── auth.py                   # JWT 认证工具 & FastAPI 依赖
│   │   ├── models/
│   │   │   ├── database.py           # SQLAlchemy 异步引擎 & SQLite 连接
│   │   │   ├── user.py               # 用户 ORM 模型 & Pydantic Schema
│   │   │   ├── schemas.py            # 业务数据模型（对话/用例/报告等）
│   │   │   └── llm.py                # 多模型适配层（OpenAI/智谱/通义/DeepSeek/Ollama）
│   │   ├── agents/
│   │   │   ├── testcase_agent.py     # 测试用例生成 Agent
│   │   │   ├── defect_agent.py       # 缺陷分析 Agent
│   │   │   └── report_agent.py       # 测试报告生成 Agent
│   │   ├── rag/
│   │   │   ├── loader.py             # 文档加载（PDF/Word/TXT/MD/CSV）
│   │   │   ├── splitter.py           # 文档智能切分
│   │   │   ├── store.py              # ChromaDB 向量存储管理
│   │   │   └── chain.py              # RAG 检索增强生成链
│   │   ├── prompts/
│   │   │   └── testing_prompts.py    # 测试领域专用 Prompt 模板
│   │   └── routers/
│   │       ├── auth.py               # 认证路由（注册/登录/用户信息）
│   │       ├── chat.py               # 智能对话路由
│   │       ├── testcase.py           # 测试用例生成路由
│   │       ├── defect.py             # 缺陷分析路由
│   │       ├── report.py             # 测试报告路由
│   │       └── knowledge.py          # 知识库管理路由
│   ├── data/                         # 数据目录（自动创建）
│   │   ├── app.db                    # SQLite 用户数据库
│   │   ├── chroma_db/                # ChromaDB 向量数据库
│   │   └── uploads/                  # 上传的文档
│   ├── requirements.txt              # Python 依赖清单
│   ├── Dockerfile                    # 后端容器镜像
│   ├── .dockerignore                 # Docker 构建排除
│   ├── .env.example                  # 配置模板
│   └── run.bat / run.sh              # 一键启动脚本
│
├── frontend/                         # Vue 3 前端
│   ├── src/
│   │   ├── App.vue                   # 主布局（侧边栏 + 顶栏 + 用户菜单）
│   │   ├── main.js                   # 应用入口
│   │   ├── api/
│   │   │   └── index.js              # API 封装（含 Token 拦截器）
│   │   ├── stores/
│   │   │   └── auth.js               # 认证状态管理
│   │   ├── router/
│   │   │   └── index.js              # 路由配置 & 导航守卫
│   │   ├── views/
│   │   │   ├── LoginView.vue         # 登录/注册页面
│   │   │   ├── ChatView.vue          # 智能对话
│   │   │   ├── TestCaseView.vue      # 测试用例生成
│   │   │   ├── DefectView.vue        # 缺陷分析
│   │   │   ├── ReportView.vue        # 测试报告生成
│   │   │   └── KnowledgeView.vue     # 知识库管理
│   │   └── assets/
│   │       └── main.scss             # 全局样式
│   ├── package.json                  # 前端依赖
│   ├── vite.config.js                # Vite 构建配置（含 API 代理）
│   ├── Dockerfile                    # 前端容器镜像（多阶段构建）
│   ├── nginx.conf                    # Nginx 反向代理配置
│   ├── .dockerignore                 # Docker 构建排除
│   └── run.bat                       # 一键启动脚本
│
├── docker-compose.yml                # Docker Compose 服务编排
└── README.md                         # 本文档
```

---

## 使用指南

### 1. 注册与登录

应用使用 JWT Token 认证机制。首次使用需要注册账号：

- 访问登录页，切换到「注册」Tab
- 填写用户名（3-50位字母/数字/下划线）和密码（至少6位）
- 注册成功后自动登录，Token 有效期默认 24 小时
- Token 过期后需重新登录

### 2. 构建知识库（可选但推荐）

知识库是 RAG 的核心，上传的文档会增强 AI 的回答质量：

1. 进入「知识库管理」页面
2. 上传测试相关文档，支持的格式：PDF、Word (.docx)、TXT、Markdown、CSV
3. 系统自动完成：文档解析 → 文本切分 → 向量化 → 存入 ChromaDB
4. 可在页面右侧查看已上传文件和向量库统计
5. 使用语义检索功能测试知识库效果

推荐上传的文档类型：公司测试规范、历史测试用例库、缺陷知识库、需求文档、API 接口文档。

### 3. 智能对话

- 在聊天界面直接输入测试相关问题
- 开启「RAG 知识库」开关：AI 会优先从你上传的文档中检索相关内容来回答
- 关闭后切换为「通用模式」：AI 基于自身知识回答
- 支持 SSE 流式输出，实时显示 AI 回复

### 4. 测试用例生成

- 输入需求描述（如"用户登录功能"）
- 选择测试类型（功能/接口/性能/安全/兼容性）、优先级、生成数量
- AI 自动生成包含前置条件、操作步骤、预期结果的结构化测试用例
- 支持导出为 JSON 文件

### 5. 缺陷分析

- 描述缺陷现象、粘贴错误日志、填写测试环境
- 选择分析类型：根因分析 / 影响评估 / 修复建议
- AI 输出分析结果，包含严重程度、根因、修复建议、补充测试用例建议

### 6. 测试报告生成

- 填写项目名称、测试概要、指标数据（JSON 格式）
- 选择报告类型：测试总结 / 日报 / 周报 / 终报
- AI 生成包含执行统计、缺陷分析、风险评估、结论建议的完整报告
- 支持复制和下载 Markdown 文件

---

## API 接口一览

### 认证接口（无需登录）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/register` | 用户注册，返回 Token |
| POST | `/api/auth/login` | 用户登录，返回 Token |

### 认证接口（需登录）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/auth/me` | 获取当前用户信息 |
| PUT | `/api/auth/me` | 更新用户信息（昵称/邮箱） |
| POST | `/api/auth/change-password` | 修改密码 |

### 业务接口（均需登录，Header 携带 `Authorization: Bearer <token>`）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat/send` | 普通对话 |
| POST | `/api/chat/stream` | 流式对话 (SSE) |
| POST | `/api/testcase/generate` | 生成测试用例 |
| POST | `/api/testcase/generate/stream` | 流式生成测试用例 |
| POST | `/api/defect/analyze` | 缺陷分析 |
| POST | `/api/defect/analyze/stream` | 流式缺陷分析 |
| POST | `/api/report/generate` | 生成测试报告 |
| POST | `/api/report/generate/stream` | 流式生成报告 |
| POST | `/api/knowledge/upload` | 上传知识库文档 |
| POST | `/api/knowledge/upload/batch` | 批量上传文档 |
| POST | `/api/knowledge/search` | 知识库语义检索 |
| GET | `/api/knowledge/stats` | 知识库统计 |
| DELETE | `/api/knowledge/document/{filename}` | 删除指定文档 |
| DELETE | `/api/knowledge/clear` | 清空知识库 |

### 公共接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/config/providers` | 获取可用模型列表 |

完整的 API 文档（含请求/响应示例）可在后端启动后访问 **http://localhost:8000/docs** 查看。

---

## 常见问题

### Q: 启动后端时报 `ModuleNotFoundError`

确保已激活虚拟环境，并安装了所有依赖：
```bash
# Windows
venv\Scripts\activate
pip install -r requirements.txt

# Linux / macOS
source venv/bin/activate
pip install -r requirements.txt
```

### Q: Embedding 模型下载失败

本地 Embedding 模型需要从 HuggingFace 下载。如果网络不通，有两个解决方案：

1. 设置 HuggingFace 镜像：`export HF_ENDPOINT=https://hf-mirror.com`
2. 改用在线 Embedding：在 `.env` 中设置 `EMBEDDING_PROVIDER=openai` 或 `dashscope`

### Q: 前端访问后端 API 报跨域错误

开发环境下 Vite 已配置代理（`vite.config.js`），确保前端运行在 3000 端口、后端运行在 8000 端口。生产部署时后端 CORS 配置已允许所有来源（`allow_origins=["*"]`），可按需收紧。

### Q: Ollama 模型连接失败

确保 Ollama 服务已启动并拉取了模型：
```bash
# 启动 Ollama 服务
ollama serve
# 拉取模型（另开终端）
ollama pull qwen2.5:7b
```

### Q: 注册时提示"用户名已存在"

每个用户名只能注册一次，请换一个用户名或登录已有账号。

---

## 扩展建议

- 接入更多 LLM（百度文心、Moonshot）
- 支持图片/截图上传（OCR 识别缺陷截图）
- 对接 Jira / 禅道 / Tapd 等项目管理工具
- 添加测试用例导出为 Excel / XMind 格式
- 引入 LangGraph 实现更复杂的多 Agent 编排
- 添加 WebSocket 实时通知
- 部署为 Docker 容器化方案
