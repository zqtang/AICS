# 🤖 智能客服系统 (AICS)

✨ 全异步工业级智能客服系统后端，基于 FastAPI + LangChain + LangGraph 构建

---

## 📚 技术栈

| 组件       | 技术                       |
| -------- | ------------------------ |
| Web 框架   | FastAPI (异步)             |
| AI Agent | LangChain + LangGraph    |
| 数据库      | MySQL (SQLAlchemy async) |
| 缓存       | Redis (异步连接池)            |
| 向量存储     | Milvus                   |
| 前端       | React + Ant Design       |
| 部署       | Docker + Docker Compose  |

---

## 📂 项目结构

```
AICS/
├── app/
│   ├── api/              # API 层（统一响应）
│   ├── core/             # 核心模块（配置/数据库/缓存/日志）
│   ├── agents/           # AI Agent 系统
│   │   ├── router.py         # Router/Supervisor
│   │   ├── react_agent.py    # ReAct Agent
│   │   ├── plan_execute_agent.py  # Plan-and-Execute Agent
│   │   ├── model_router.py   # 智能模型路由
│   │   ├── context_compressor.py  # 上下文压缩
│   │   └── graph.py          # LangGraph StateGraph
│   └── tools/            # MCP 工具
│       ├── database_tools.py  # MySQL 查询
│       ├── vector_tools.py    # Milvus 查询
│       ├── resilience.py      # 重试/熔断
│       ├── cache.py           # 缓存
│       └── parallel_executor.py  # 并行执行
├── frontend/              # React 前端
├── Dockerfile             # 后端镜像
├── Dockerfile.frontend    # 前端镜像
├── docker-compose.yml     # 编排配置
└── init.sql              # 数据库初始化
```

---

## 🚀 快速启动

### 🔧 开发环境

```
# 1. 安装后端依赖
pip install -r requirements.txt

# 2. 复制环境变量
cp .env.example .env

# 3. 启动服务（开发模式）
python -m app.main
# 或
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 4. 启动前端（新终端）
cd frontend
npm install
npm run dev
```

### 🐳 Docker 部署（生产环境）

```
# 1. 复制环境变量
cp .env.example .env

# 2. 编辑 .env 填写真实配置

# 3. 启动所有服务
docker-compose up -d

# 4. 查看日志
docker-compose logs -f

# 5. 停止服务
docker-compose down
```

---

## 🌐 访问地址

| 服务             | 地址                                             |
| -------------- | ---------------------------------------------- |
| 后端 API         | [http://localhost:8000](http://localhost:8000) |
| API 文档         | http://localhost:8000/docs                     |
| 前端界面           | [http://localhost:3000](http://localhost:3000) |
| Milvus Console | [http://localhost:9091](http://localhost:9091) |

---

## 🎯 核心功能

### 🤝 多 Agent 协作系统

- **Router**: 意图识别（报事报修 / 章程咨询 / 其他）
- **ReAct Agent**: 简单任务，Thought-Action-Observation 循环
- **Plan-and-Execute**: 复杂任务，先生成计划再执行

### 🧠 智能模型路由

- 简单任务 → 本地 LLM (Ollama)
- 复杂任务 → 远程 LLM (DeepSeek/OpenAI)

### 🛡️ 防护机制

- **重试**: tenacity 指数退避重试
- **熔断**: pybreaker 连续失败自动熔断
- **缓存**: Redis 热点数据缓存

---

## 📮 API 接口

### 💬 聊天接口

```
# 流式聊天
POST /api/v1/chat/stream
{
  "messages": [
    {"role": "user", "content": "查询请假制度"}
  ]
}

# 非流式聊天
POST /api/v1/chat
{
  "messages": [
    {"role": "user", "content": "查询请假制度"}
  ]
}
```

### 🛠️ 工具接口

bash

运行

```
# 查询报修订单
GET /api/v1/tools/repair-order/{order_id}

# 语义搜索章程
POST /api/v1/tools/policy
{
  "keyword": "请假",
  "top_k": 5
}
```

---

## ⚙️ 配置说明

### 🔑 环境变量

```
# 数据库
DB_HOST=localhost
DB_PORT=3306
DB_USER=aics_user
DB_PASSWORD=xxx
DB_DATABASE=aics_db

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# LLM
LLM_PROVIDER=deepseek  # deepseek / openai / ollama
OPENAI_API_KEY=xxx
```

---

## 📝 开发指南

### 🧩 添加新的 Agent

1. 在 `app/agents/` 创建新的 Agent 类
2. 在 `graph.py` 中注册节点
3. 在 `model_router.py` 中添加路由规则

### 🛠️ 添加新的工具

1. 在 `app/tools/` 创建工具函数
2. 使用 `@retry_with_exponential_backoff` 装饰器
3. 在 `mcp_server.py` 中注册为 StructuredTool

---

## 📄 License

MIT
