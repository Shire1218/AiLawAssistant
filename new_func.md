# 新功能实施汇总

> 实施时间：2026-05-13
> 项目：劳动法 AI 法律助手（本科毕业设计）

---

## 一、方案一：用户认证与多用户系统

### 1.1 功能概述

实现用户注册、登录、登出功能，支持 JWT Token 认证，实现多用户数据隔离。

### 1.2 后端实现

#### 新增文件：`backend/auth.py`

认证核心模块，提供以下功能：

| 函数/装饰器 | 功能 |
|------------|------|
| `hash_password(password, salt)` | 使用 HMAC-SHA256 对密码进行加密 |
| `verify_password(password, stored_hash)` | 验证密码是否正确 |
| `generate_token(user_id, username)` | 生成 JWT Token（有效期7天） |
| `decode_token(token)` | 解码并验证 JWT Token |
| `login_required` | 装饰器，保护需要登录的接口 |

#### 修改文件：`backend/app.py`

**数据库变更**：
```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**新增 API 接口**：

| 接口 | 方法 | 功能 | 认证 |
|------|------|------|------|
| `/api/user/register` | POST | 用户注册 | 否 |
| `/api/user/login` | POST | 用户登录 | 否 |
| `/api/user/info` | GET | 获取当前用户信息 | 是 |
| `/api/user/logout` | POST | 用户登出 | 否 |

**请求/响应示例**：

```json
// 注册请求
POST /api/user/register
{
  "username": "testuser",
  "password": "123456"
}

// 注册响应
{
  "status": "ok",
  "user_id": 1,
  "username": "testuser",
  "token": "eyJhbGciOiJIUzI1NiIs..."
}
```

### 1.3 Web 前端实现

#### 修改文件：`frontend/index.html`

- 新增登录/注册页面（`#auth-page`）
  - 登录/注册 Tab 切换
  - 登录表单：用户名 + 密码
  - 注册表单：用户名 + 密码 + 确认密码
- 主应用区域（`#main-app`）默认隐藏，登录后显示
- 顶栏新增用户名显示和退出按钮

#### 修改文件：`frontend/style.css`

新增样式（约 170 行）：

| 样式类 | 说明 |
|--------|------|
| `#auth-page` | 登录页容器（渐变背景、居中布局） |
| `.auth-container` | 认证卡片（圆角、阴影、动画） |
| `.auth-tabs` | 登录/注册 Tab 切换栏 |
| `.auth-form` | 表单容器 |
| `.form-group` | 表单组（标签 + 输入框） |
| `.auth-submit-btn` | 提交按钮（渐变背景、悬停效果） |
| `.auth-error` | 错误提示（红色边框、默认隐藏） |
| `.header-content` | 顶栏布局（左右分布） |
| `.user-display` | 用户名显示 |
| `.logout-btn` | 退出按钮 |

#### 修改文件：`frontend/app.js`

新增认证逻辑（约 220 行）：

| 函数 | 功能 |
|------|------|
| `initAuth()` | 初始化认证系统，绑定事件 |
| `handleLogin()` | 处理登录请求 |
| `handleRegister()` | 处理注册请求（含表单验证） |
| `handleLogout()` | 处理登出 |
| `verifyToken()` | 验证 Token 有效性 |
| `showAuthPage()` | 显示登录页 |
| `showMainApp()` | 显示主应用 |
| `authHeaders()` | 生成携带 Token 的请求头 |

**Token 存储**：
- `localStorage` 存储 `law_auth_token` 和 `law_username`
- 页面刷新时自动验证 Token

### 1.4 小程序端实现

#### 新增文件：`miniprogram/pages/login/login.wxml`

登录/注册页面模板，包含：
- 品牌标识（⚖ 图标 + 标题 + 描述）
- 登录/注册 Tab 切换
- 登录表单（用户名 + 密码）
- 注册表单（用户名 + 密码 + 确认密码）
- 错误提示区域

#### 新增文件：`miniprogram/pages/login/login.js`

页面逻辑，包含：

| 函数 | 功能 |
|------|------|
| `switchMode(e)` | 切换登录/注册模式 |
| `onUsernameInput(e)` | 用户名输入 |
| `onPasswordInput(e)` | 密码输入 |
| `onPassword2Input(e)` | 确认密码输入 |
| `doLogin()` | 登录请求，成功后存储 token 并跳转 |
| `doRegister()` | 注册请求，成功后存储 token 并跳转 |

#### 新增文件：`miniprogram/pages/login/login.wxss`

登录页样式（约 100 行），渐变背景、卡片容器、表单样式。

#### 修改文件：`miniprogram/app.js`

**新增全局变量**：

| 变量 | 说明 |
|------|------|
| `authToken` | 用户认证 Token |
| `currentUser` | 当前用户信息 |

**新增函数**：

| 函数 | 功能 |
|------|------|
| `checkAuth()` | 检查登录状态，未登录则跳转到登录页 |

**修改 `onLaunch`**：
- 从 `localStorage` 读取 token 和用户名
- 恢复到 `globalData`

#### 修改文件：`miniprogram/app.json`

- `pages` 数组首位新增 `"pages/login/login"`（作为默认首页）

#### 修改文件：`miniprogram/utils/api.js`

**修改 `request` 函数**：
- 自动从 `localStorage` 读取 token 并添加到 `Authorization` 请求头
- 401 响应时自动清除 token 并跳转到登录页

#### 修改文件：`miniprogram/pages/chat/chat.js`

**修改 `onLoad`**：
- 添加 `app.checkAuth()` 验证，未登录则跳转登录页

#### 修改文件：`miniprogram/pages/profile/profile.wxml`

- 用户名显示从 `{{username}}` 动态获取
- 新增"退出登录"菜单项

#### 修改文件：`miniprogram/pages/profile/profile.js`

**新增变量**：`username`

**新增函数**：

| 函数 | 功能 |
|------|------|
| `doLogout()` | 清除 token 和用户信息，跳转登录页 |

**修改 `loadProfile`**：
- 从 `localStorage` 读取用户名并显示

### 1.5 论文对应章节

| 论文章节 | 内容 |
|---------|------|
| 第4章 4.4 用户管理模块 | 用户认证设计、JWT Token机制 |
| 第5章 5.4 用户认证实现 | 注册/登录API实现、前端页面 |
| 安全性设计 | 密码加密、多用户数据隔离 |

---

## 二、方案二：用户反馈机制

### 2.1 功能概述

在每条 AI 回答下方添加"有帮助/无帮助"反馈按钮，用户点击后记录到数据库，支持统计满意度。

### 2.2 后端实现

#### 修改文件：`backend/app.py`

**新增数据库表**：
```sql
CREATE TABLE IF NOT EXISTS feedbacks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL,
    feedback_type TEXT NOT NULL CHECK(feedback_type IN ('helpful', 'unhelpful')),
    comment TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (message_id) REFERENCES messages(id)
);
```

**新增 API 接口**：

| 接口 | 方法 | 功能 |
|------|------|------|
| `/api/feedback` | POST | 提交反馈（有帮助/无帮助） |
| `/api/feedback/stats` | GET | 获取反馈统计信息 |

**请求示例**：
```json
POST /api/feedback
{
  "message_id": 123,
  "feedback_type": "helpful",
  "comment": ""
}
```

**响应示例**：
```json
GET /api/feedback/stats
{
  "total": 50,
  "helpful": 42,
  "unhelpful": 8,
  "satisfaction_rate": 84.0
}
```

**修改 `/api/chat` 接口**：
- 返回 `message_id` 字段，供前端提交反馈时关联

### 2.3 Web 前端实现

#### 修改文件：`frontend/app.js`

**新增函数**：

| 函数 | 功能 |
|------|------|
| `submitFeedback(btn, feedbackType)` | 提交反馈到后端，更新按钮状态 |

**修改 `sendMessage()` 函数**：
- 在回答的操作按钮区域添加反馈按钮组
- 将 `message_id` 存储到消息元素的 `data-message-id` 属性

**反馈按钮组 HTML**：
```html
<div class="feedback-group">
    <span class="feedback-label">这个回答有帮助吗？</span>
    <button class="feedback-btn helpful" onclick="submitFeedback(this, 'helpful')">👍 有帮助</button>
    <button class="feedback-btn unhelpful" onclick="submitFeedback(this, 'unhelpful')">👎 无帮助</button>
</div>
```

#### 修改文件：`frontend/style.css`

新增样式（约 35 行）：

| 样式类 | 说明 |
|--------|------|
| `.feedback-group` | 反馈按钮组容器 |
| `.feedback-label` | 提示文字 |
| `.feedback-btn` | 反馈按钮（默认/悬停/禁用状态） |

### 2.4 小程序端实现

#### 修改文件：`miniprogram/pages/chat/chat.wxml`

在 AI 回答的消息气泡中，操作按钮下方新增反馈按钮组：

```xml
<view class="feedback-group">
  <text class="feedback-label">这个回答有帮助吗？</text>
  <view class="feedback-btn {{item.feedback === 'helpful' ? 'feedback-active-helpful' : ''}}"
        data-idx="{{index}}" data-type="helpful"
        bindtap="submitFeedback">👍 有帮助</view>
  <view class="feedback-btn {{item.feedback === 'unhelpful' ? 'feedback-active-unhelpful' : ''}}"
        data-idx="{{index}}" data-type="unhelpful"
        bindtap="submitFeedback">👎 无帮助</view>
</view>
```

#### 修改文件：`miniprogram/pages/chat/chat.js`

**修改 `sendMessage` 回调**：
- 从 API 响应中提取 `message_id`
- 消息对象新增 `messageId` 和 `feedback` 字段

**新增函数**：

| 函数 | 功能 |
|------|------|
| `submitFeedback(e)` | 处理反馈点击，更新消息状态，调用 API 提交 |

#### 修改文件：`miniprogram/pages/chat/chat.wxss`

新增样式（约 45 行）：

| 样式类 | 说明 |
|--------|------|
| `.feedback-group` | 反馈按钮组容器 |
| `.feedback-label` | 提示文字 |
| `.feedback-btn` | 反馈按钮（默认态） |
| `.feedback-active-helpful` | 有帮助高亮态（绿色） |
| `.feedback-active-unhelpful` | 无帮助高亮态（黄色） |

#### 修改文件：`miniprogram/utils/api.js`

**新增函数**：

| 函数 | 功能 |
|------|------|
| `submitFeedback(messageId, feedbackType, comment)` | 提交反馈到后端 |

### 2.5 交互流程

1. 用户提问 → AI 返回回答
2. 回答下方显示"这个回答有帮助吗？" + 👍/👎 按钮
3. 用户点击 👍 → 按钮变绿色高亮，👎 变灰
4. 用户点击 👎 → 按钮变黄色高亮，👍 变灰
5. 点击后按钮禁用，不可重复提交
6. 反馈数据异步发送到后端

### 2.6 论文对应章节

| 论文章节 | 内容 |
|---------|------|
| 第4章 4.3 用户交互设计 | 反馈机制设计、用户满意度收集 |
| 第5章 5.6 反馈功能实现 | 前后端反馈交互实现 |
| 第6章 6.4 用户满意度分析 | 反馈数据统计、满意度趋势 |

---

## 三、方案三：引入 Milvus 向量数据库

> 状态：待实施（需安装 Docker）
> 当前方案：使用 `scripts/vector_store.py` 中的纯 Python 实现（TF-IDF + 余弦相似度 + pickle 持久化）
> 目标方案：使用 Milvus 向量数据库替代 pickle 方案

### 3.1 为什么需要 Milvus

| 对比项 | 当前方案（pickle） | Milvus 方案 |
|--------|-------------------|-------------|
| 向量模型 | TF-IDF（词频统计） | Sentence-Transformers（语义 Embedding） |
| 向量维度 | 4096 维稀疏向量 | 768 维稠密向量 |
| 检索方式 | 全量遍历计算余弦相似度 | HNSW 近似最近邻索引 |
| 扩展性 | 数据量增大后性能线性下降 | 百万级数据毫秒级检索 |
| 论文匹配度 | 与论文描述不一致 | 完全匹配论文第3章技术选型 |
| 部署复杂度 | 零依赖，开箱即用 | 需要 Docker 环境 |

**当前 pickle 方案的优势**：无需任何外部依赖，`requirements.txt` 只需 `scikit-learn` 和 `numpy`，适合本地快速开发和演示。

**Milvus 方案的优势**：语义检索更准确、支持大规模数据、符合论文设计、论文写作素材更丰富。

### 3.2 环境部署（Docker）

#### 3.2.1 安装 Docker Desktop

1. 下载 Docker Desktop for Windows：https://www.docker.com/products/docker-desktop/
2. 安装后重启电脑
3. 启动 Docker Desktop，等待图标变为绿色运行状态

#### 3.2.2 启动 Milvus 单机版

```bash
# 下载 Milvus 启动脚本
curl -O https://raw.githubusercontent.com/milvus-io/milvus/master/deployments/docker/standalone/docker-compose.yml

# 启动 Milvus
docker-compose up -d

# 验证启动成功
docker ps
# 应该看到 milvus-standalone 和 minio 两个容器在运行
```

#### 3.2.3 验证 Milvus 服务

| 服务 | 地址 | 用途 |
|------|------|------|
| Milvus gRPC | `localhost:19530` | Python SDK 连接 |
| Milvus Attu 管理界面 | `http://localhost:9091` | Web 管理界面 |

### 3.3 依赖变更

#### 修改文件：`backend/requirements.txt`

```txt
flask>=2.3
flask-cors>=4.0
scikit-learn>=1.3
numpy>=1.24
requests>=2.28
pymilvus>=2.3.0
sentence-transformers>=2.2.0
```

#### 修改文件：`backend/config.py`

新增 Milvus 配置项：

```python
# Milvus 向量数据库配置
MILVUS_HOST = os.environ.get('MILVUS_HOST', 'localhost')
MILVUS_PORT = os.environ.get('MILVUS_PORT', '19530')
MILVUS_COLLECTION = os.environ.get('MILVUS_COLLECTION', 'labor_law_knowledge')

# Embedding 模型配置
EMBEDDING_MODEL = os.environ.get('EMBEDDING_MODEL', 'shibing624/text2vec-base-chinese')
EMBEDDING_DIM = 768  # text2vec-base-chinese 输出维度
```

### 3.4 新建文件：`scripts/build_milvus_index.py`

此脚本负责将结构化数据导入 Milvus，生成向量索引。

```python
"""
构建 Milvus 向量索引
读取 data/laws_structured.json 和 data/cases_structured.json
使用 sentence-transformers 生成语义向量，导入 Milvus
"""
import os
import sys
import json

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)
sys.path.insert(0, os.path.join(BASE_DIR, 'backend'))

from pymilvus import (
    connections, Collection, CollectionSchema, FieldSchema,
    DataType, utility
)
from sentence_transformers import SentenceTransformer
import config

COLLECTION_NAME = "labor_law_knowledge"
BATCH_SIZE = 500

# 步骤1：连接 Milvus
print("[1/7] 连接 Milvus...")
connections.connect("default", host=config.MILVUS_HOST, port=config.MILVUS_PORT)

# 步骤2：定义 Schema
print("[2/7] 定义 Collection Schema...")
if utility.has_collection(COLLECTION_NAME):
    utility.drop_collection(COLLECTION_NAME)

fields = [
    FieldSchema(name="id", dtype=DataType.VARCHAR, max_length=200, is_primary=True),
    FieldSchema(name="source_type", dtype=DataType.VARCHAR, max_length=20),
    FieldSchema(name="law_name", dtype=DataType.VARCHAR, max_length=100),
    FieldSchema(name="article_num", dtype=DataType.VARCHAR, max_length=50),
    FieldSchema(name="chapter", dtype=DataType.VARCHAR, max_length=100),
    FieldSchema(name="title", dtype=DataType.VARCHAR, max_length=200),
    FieldSchema(name="case_id", dtype=DataType.VARCHAR, max_length=200),
    FieldSchema(name="focus", dtype=DataType.VARCHAR, max_length=300),
    FieldSchema(name="reasoning", dtype=DataType.VARCHAR, max_length=1000),
    FieldSchema(name="result", dtype=DataType.VARCHAR, max_length=300),
    FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=2000),
    FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=config.EMBEDDING_DIM),
]

schema = CollectionSchema(fields, description="劳动法知识库 - Milvus向量存储")
collection = Collection(COLLECTION_NAME, schema)

# 步骤3：加载 Embedding 模型
print("[3/7] 加载 Embedding 模型...")
model = SentenceTransformer(config.EMBEDDING_MODEL)

# 步骤4：加载数据
print("[4/7] 加载结构化数据...")
all_records = []

laws_path = os.path.join(config.DATA_DIR, 'laws_structured.json')
if os.path.exists(laws_path):
    with open(laws_path, 'r', encoding='utf-8') as f:
        laws = json.load(f)
    for law in laws:
        all_records.append({
            "id": law["id"], "source_type": "law",
            "law_name": law.get("law_name", ""), "article_num": law.get("article_num", ""),
            "chapter": law.get("chapter", ""), "text": law.get("content", ""),
        })

cases_path = os.path.join(config.DATA_DIR, 'cases_structured.json')
if os.path.exists(cases_path):
    with open(cases_path, 'r', encoding='utf-8') as f:
        cases = json.load(f)
    for case in cases:
        search_text = ""
        title = case.get("title", "")
        focus = case.get("focus", "")
        reasoning = case.get("reasoning", "")
        result = case.get("result", "")
        if title: search_text += title + " "
        if focus: search_text += "争议焦点：" + focus + " "
        if reasoning: search_text += reasoning + " "
        if result: search_text += "裁判结果：" + result

        all_records.append({
            "id": case["id"], "source_type": "case",
            "title": title, "case_id": case.get("case_id", ""),
            "focus": focus, "reasoning": reasoning, "result": result,
            "text": search_text.strip(),
        })

# 步骤5：生成向量并插入
print("[5/7] 生成向量并插入 Milvus...")
for batch_start in range(0, len(all_records), BATCH_SIZE):
    batch_end = min(batch_start + BATCH_SIZE, len(all_records))
    batch = all_records[batch_start:batch_end]
    texts = [r["text"] for r in batch]
    embeddings = model.encode(texts, normalize_embeddings=True)

    entities = {
        "id": [r["id"] for r in batch],
        "source_type": [r["source_type"] for r in batch],
        "law_name": [r.get("law_name", "") for r in batch],
        "article_num": [r.get("article_num", "") for r in batch],
        "chapter": [r.get("chapter", "") for r in batch],
        "title": [r.get("title", "") for r in batch],
        "case_id": [r.get("case_id", "") for r in batch],
        "focus": [r.get("focus", "") for r in batch],
        "reasoning": [r.get("reasoning", "") for r in batch],
        "result": [r.get("result", "") for r in batch],
        "text": texts,
        "embedding": embeddings.tolist(),
    }
    collection.insert(entities)

# 步骤6：创建 HNSW 索引
print("[6/7] 创建 HNSW 向量索引...")
index_params = {
    "index_type": "HNSW",
    "metric_type": "COSINE",
    "params": {"M": 16, "efConstruction": 200}
}
collection.create_index("embedding", index_params)

# 步骤7：加载 Collection
print("[7/7] 加载 Collection 到内存...")
collection.load()
print(f"Collection 已加载，共 {collection.num_entities} 条记录")
connections.disconnect("default")
```

### 3.5 新建文件：`backend/milvus_store.py`

Milvus 向量存储模块，替代当前的 `scripts/vector_store.py`。

```python
"""
Milvus 向量存储模块
使用 Milvus 进行语义向量检索，替代 pickle 方案
接口与 scripts/vector_store.py 保持一致，便于切换
"""
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BACKEND_DIR)

from pymilvus import connections, Collection
from sentence_transformers import SentenceTransformer
import config


class MilvusVectorStore:
    """Milvus 向量存储，接口设计兼容 scripts/vector_store.py 的 VectorStore"""

    def __init__(self, collection_name=None):
        self.collection_name = collection_name or config.MILVUS_COLLECTION
        connections.connect("default", host=config.MILVUS_HOST, port=config.MILVUS_PORT)

        if not utility.has_collection(self.collection_name):
            raise FileNotFoundError(f"Milvus Collection 不存在: {self.collection_name}")

        self.collection = Collection(self.collection_name)
        self.collection.load()
        self.model = SentenceTransformer(config.EMBEDDING_MODEL)

    def _encode(self, text):
        return self.model.encode([text], normalize_embeddings=True)[0].tolist()

    def search(self, query_text, top_k=10, filter_expr=None):
        query_vec = self._encode(query_text)
        expr = None
        if filter_expr:
            parts = [f'{k} == "{v}"' for k, v in filter_expr.items()]
            expr = " and ".join(parts)

        results = self.collection.search(
            data=[query_vec], anns_field="embedding",
            param={"metric_type": "COSINE", "params": {"ef": 64}},
            limit=top_k, expr=expr,
            output_fields=["source_type", "law_name", "article_num", "chapter",
                          "title", "case_id", "focus", "reasoning", "result", "text"],
        )

        output = []
        for hit in results[0]:
            entity = hit.entity
            metadata = {
                "source_type": entity.source_type, "law_name": entity.law_name or "",
                "article_num": entity.article_num or "", "chapter": entity.chapter or "",
                "title": entity.title or "", "case_id": entity.case_id or "",
                "focus": entity.focus or "", "reasoning": entity.reasoning or "",
                "result": entity.result or "",
            }
            output.append({"id": hit.id, "score": float(hit.score), "metadata": metadata, "text": entity.text})
        return output

    def keyword_search(self, keyword, top_k=10, fields=None):
        if fields is None:
            expr = f'text like "%{keyword}%"'
        else:
            expr = " or ".join([f'{f} like "%{keyword}%"' for f in fields])
        try:
            results = self.collection.query(expr=expr, limit=top_k,
                output_fields=["source_type", "law_name", "article_num", "chapter",
                              "title", "case_id", "focus", "reasoning", "result", "text"])
        except Exception:
            return []
        return [{"id": item.get("id", ""), "score": 1.0,
                 "metadata": {k: v for k, v in item.items() if k != "id"},
                 "text": item.get("text", "")} for item in results]

    def get_stats(self):
        try:
            self.collection.flush()
            total = self.collection.num_entities
        except Exception:
            total = 0
        return {"name": self.collection_name, "total": total, "dimension": config.EMBEDDING_DIM, "by_type": {}, "backend": "milvus"}

    def close(self):
        connections.disconnect("default")

VectorStore = MilvusVectorStore
```

### 3.6 修改文件：`backend/rag_pipeline.py`

修改导入语句和初始化逻辑：

```python
# 通过配置切换：
if os.environ.get('USE_MILVUS', '0') == '1':
    from milvus_store import VectorStore
else:
    from vector_store import VectorStore
```

### 3.7 修改文件：`backend/app.py`

修改初始化逻辑，支持 Milvus 和 pickle 双模式：

```python
try:
    if os.environ.get('USE_MILVUS', '0') == '1':
        rag = RAGPipeline()  # Milvus 模式不需要 path 参数
        print(f"[Server] RAG 流水线就绪 (Milvus)，知识库: {rag.store.get_stats()}")
    else:
        rag = RAGPipeline(config.VECTOR_STORE_PATH)
        print(f"[Server] RAG 流水线就绪 (pickle)，知识库: {rag.store.get_stats()}")
except Exception as e:
    print(f"[Server] RAG 初始化失败: {e}")
    rag = None
```

### 3.8 使用方式

#### 方式一：Milvus 模式（推荐用于论文和演示）

```bash
# 1. 启动 Milvus
docker-compose up -d

# 2. 构建向量索引（首次或数据更新后）
cd scripts
python build_milvus_index.py

# 3. 启动后端（设置环境变量）
cd ../backend
set USE_MILVUS=1
python app.py
```

#### 方式二：Pickle 模式（当前默认，无需 Docker）

```bash
cd backend
python app.py
```

### 3.9 实施步骤

1. **安装 Docker Desktop**（约 30 分钟）
2. **启动 Milvus**（约 2 分钟）
3. **安装 Python 依赖**：`pip install pymilvus sentence-transformers`
4. **下载 Embedding 模型**：首次运行时自动下载（约 400MB）
5. **构建向量索引**：运行 `build_milvus_index.py`（约 1-3 分钟）
6. **切换模式**：设置 `USE_MILVUS=1` 环境变量
7. **测试验证**：对比 pickle 和 Milvus 的检索效果

### 3.10 论文对应章节

| 论文章节 | 内容 |
|---------|------|
| 第3章 3.3 Milvus向量数据库 | Milvus 架构、HNSW 索引原理 |
| 第4章 4.1 数据存储设计 | Collection Schema 设计、向量维度选择 |
| 第5章 5.2 向量检索实现 | 索引构建流程、检索参数调优 |
| 第6章 6.2 检索性能对比 | pickle vs Milvus 的检索准确率和响应时间对比 |

---

## 四、方案四：法律知识库管理后台

### 4.1 功能概述

新增"知识库管理"Tab，提供法条和案例的查看、搜索、删除、导入功能，以及知识库统计信息展示。

### 4.2 后端实现

#### 修改文件：`backend/app.py`

**新增数据库表**：
```sql
CREATE TABLE IF NOT EXISTS laws (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    law_name TEXT NOT NULL,
    article_num TEXT NOT NULL,
    chapter TEXT DEFAULT '',
    content TEXT NOT NULL,
    theme TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    case_id TEXT DEFAULT '',
    focus TEXT DEFAULT '',
    reasoning TEXT DEFAULT '',
    result TEXT DEFAULT '',
    theme TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**新增 API 接口**：

| 接口 | 方法 | 功能 |
|------|------|------|
| `/api/knowledge/stats` | GET | 获取知识库统计信息 |
| `/api/knowledge/laws` | GET | 获取法条列表（分页、搜索） |
| `/api/knowledge/cases` | GET | 获取案例列表（分页、搜索） |
| `/api/knowledge/import` | POST | 导入新知识（JSON 数据） |
| `/api/knowledge/<type>/<id>` | DELETE | 删除知识条目 |

**请求/响应示例**：

```json
// 获取统计
GET /api/knowledge/stats
{
  "law_count": 197,
  "case_count": 65,
  "total": 262
}

// 搜索法条
GET /api/knowledge/laws?search=工资&page=1&per_page=20
{
  "laws": [...],
  "total": 15,
  "page": 1,
  "per_page": 20
}

// 导入数据
POST /api/knowledge/import
{
  "type": "law",
  "items": [
    {
      "law_name": "中华人民共和国劳动法",
      "article_num": "第一条",
      "chapter": "总则",
      "content": "为了保护劳动者的合法权益...",
      "theme": "立法目的"
    }
  ]
}
```

**修复**：`sqlite3.Row` 对象不支持 `.get()` 方法，已将所有 `.get('column', '')` 改为 `row['column'] if row['column'] else ''`。

#### 新增文件：`scripts/seed_knowledge.py`

数据初始化脚本，将 `data/laws_structured.json` 和 `data/cases_structured.json` 导入 SQLite 的 `laws` 和 `cases` 表。

```bash
cd scripts
python seed_knowledge.py
```

### 4.3 Web 前端实现

#### 修改文件：`frontend/index.html`

- Tab 导航新增"知识库管理"按钮
- 新增 `#knowledge-panel` 面板，包含：
  - 统计卡片区域（法条数、案例数、总计）
  - 搜索框（placeholder 含搜索示例：拖欠工资、试用期、加班费）+ 导入按钮
  - 法条/案例 Tab 切换
  - 知识列表区域

#### 修改文件：`frontend/app.js`

**新增函数**：

| 函数 | 功能 |
|------|------|
| `loadKnowledgeStats()` | 加载知识库统计信息 |
| `loadKnowledgeList()` | 加载知识列表（支持搜索） |
| `deleteKnowledge(type, id)` | 删除知识条目 |
| `initKnowledgePanel()` | 初始化知识库管理面板 |

**新增变量**：

| 变量 | 说明 |
|------|------|
| `currentKnowledgeTab` | 当前 Tab（'laws' 或 'cases'） |
| `knowledgeSearchTimer` | 搜索防抖定时器 |

#### 修改文件：`frontend/style.css`

新增样式（约 185 行）：

| 样式类 | 说明 |
|--------|------|
| `#knowledge-panel` | 知识库面板容器 |
| `.knowledge-header` | 头部区域（统计 + 搜索） |
| `.knowledge-stats` | 统计卡片容器 |
| `.stat-card` | 单个统计卡片 |
| `.stat-number` | 统计数字 |
| `.knowledge-tabs` | 法条/案例 Tab 栏 |
| `.knowledge-tab` | 单个 Tab 按钮 |
| `.knowledge-item` | 知识条目卡片 |
| `.ki-header` | 条目头部（标签 + 标题 + 删除） |
| `.ki-badge` | 法条/案例标签 |
| `.ki-delete-btn` | 删除按钮 |
| `.ki-content` | 内容预览 |

### 4.4 小程序端实现

#### 新增文件：`miniprogram/pages/knowledge/knowledge.wxml`

知识库管理页面模板，包含：
- 统计卡片区域（法条数、案例数、总计）
- 搜索框（placeholder 含搜索示例）
- 法条/案例 Tab 切换
- 知识列表（含删除按钮）

#### 新增文件：`miniprogram/pages/knowledge/knowledge.js`

页面逻辑，包含：

| 函数 | 功能 |
|------|------|
| `loadStats()` | 加载知识库统计信息 |
| `loadList()` | 加载知识列表（支持搜索） |
| `switchTab(e)` | 切换法条/案例 Tab |
| `onSearchInput(e)` | 搜索输入（实时） |
| `onSearch()` | 触发搜索 |
| `deleteItem(e)` | 删除知识条目 |

#### 新增文件：`miniprogram/pages/knowledge/knowledge.wxss`

小程序端知识库管理样式（约 150 行），保持与小程序整体设计风格一致。

#### 新增文件：`miniprogram/pages/knowledge/knowledge.json`

页面配置文件。

#### 修改文件：`miniprogram/app.json`

- `pages` 数组新增 `"pages/knowledge/knowledge"`
- `tabBar.list` 新增"知识库"Tab（使用现有图标）

#### 修改文件：`miniprogram/utils/api.js`

**新增函数**：

| 函数 | 功能 |
|------|------|
| `getKnowledgeStats()` | 获取知识库统计 |
| 导出 `request` 方法 | 供 knowledge.js 直接调用任意 API |

### 4.5 页面布局

```
┌─────────────────────────────────────────────┐
│  知识库统计                                  │
│  ┌──────┐ ┌──────┐ ┌──────┐                │
│  │法条  │ │案例  │ │总计  │                │
│  │ 197  │ │ 65   │ │ 262  │                │
│  └──────┘ └──────┘ └──────┘                │
│  [搜索框____________________] [导入数据]    │
├─────────────────────────────────────────────┤
│  法条列表  │  案例列表                       │
├─────────────────────────────────────────────┤
│  ┌─────────────────────────────────────┐    │
│  │ [法条] 《劳动法》第一条        [删除]│    │
│  │ 总则                                │    │
│  │ 为了保护劳动者的合法权益，调整...    │    │
│  ├─────────────────────────────────────┤    │
│  │ [法条] 《劳动法》第二条        [删除]│    │
│  │ 总则                                │    │
│  │ 在中华人民共和国境内的企业...       │    │
│  └─────────────────────────────────────┘    │
└─────────────────────────────────────────────┘
```

### 4.6 交互流程

1. 点击"知识库管理"Tab → 加载统计数据和法条列表
2. 在搜索框输入关键词 → 300ms 防抖后搜索
3. 点击"案例列表"Tab → 切换显示案例
4. 点击"删除"按钮 → 弹出确认框 → 确认后删除
5. 点击"导入数据"按钮 → 提示 API 导入方式

### 4.7 论文对应章节

| 论文章节 | 内容 |
|---------|------|
| 第4章 4.5 知识管理模块 | 知识库管理设计、数据导入导出 |
| 第5章 5.7 知识库管理实现 | 前后端管理界面实现、搜索功能 |
| 系统可维护性 | 知识更新机制、数据管理 |

---

## 五、方案五：多轮对话上下文优化

### 5.1 功能概述

实现多轮对话中的指代消解功能，将简短的追问补全为完整查询，提升 RAG 检索准确率。

### 5.2 后端实现

#### 修改文件：`backend/rag_pipeline.py`

**新增方法**：`resolve_context(user_query, history)`

```python
def resolve_context(self, user_query, history):
    """
    多轮对话上下文补全：将含指代词的简短问题补全为完整查询
    例如：用户先问"拖欠工资怎么办"，再问"能赔多少" → 补全为"拖欠工资能赔多少"
    """
```

**工作流程**：

1. **判断是否需要补全**：
   - 当前查询长度 ≤ 8 个字符
   - 包含指代词（那、这个、这样、它、他、她、这、此）

2. **LLM 指代消解**（有 LLM 时）：
   - 构建上下文补全提示词
   - 传入最近 4 条对话历史
   - LLM 输出补全后的完整查询

3. **规则补全**（无 LLM 或 LLM 失败时）：
   - 直接拼接：`{最近查询}中，{当前查询}`

**修改方法**：`query(user_query, mode, history)`

在查询开头调用上下文补全：
```python
if history and len(history) > 0:
    user_query = self.resolve_context(user_query, history)
```

#### 修改文件：`backend/app.py`

- 历史记录从 `LIMIT 6` 增加到 `LIMIT 10`（支持 5 轮问答）
- 注释更新为"最多保留5轮问答"

### 5.3 Web 前端实现

#### 修改文件：`frontend/app.js`

在 `sendMessage()` 函数中：

```javascript
// 判断是否为多轮对话
const existingMessages = document.querySelectorAll('.message.user');
const isMultiTurn = existingMessages.length > 1;

// 根据是否多轮对话显示不同提示
const loadingMsg = isMultiTurn
    ? '💡 追问模式：正在结合上下文检索相关法律依据...'
    : '正在检索相关法律依据，请稍候...';
```

#### 修改文件：`frontend/style.css`

```css
.message.loading:has-text("追问模式") {
    background: #eff6ff;
    color: var(--primary);
    font-style: normal;
}
```

### 5.4 小程序端实现

#### 修改文件：`miniprogram/pages/chat/chat.wxml`

- 加载消息文本改为动态绑定 `{{item.loadingText}}`

#### 修改文件：`miniprogram/pages/chat/chat.js`

**修改 `sendMessage` 函数**：
- 判断是否为多轮对话（已有用户消息）
- 多轮对话时显示「💡 追问模式：正在结合上下文检索相关法律依据...」
- 单轮对话时显示「正在为您查询法律依据...」

### 5.5 论文对应章节

| 论文章节 | 内容 |
|---------|------|
| 第4章 4.2 RAG流程设计 | 上下文补全机制 |
| 第5章 5.3 对话管理实现 | 指代消解、多轮对话支持 |
| 第6章 6.3 多轮对话测试 | 上下文补全效果评估 |

---

## 六、代码量汇总

### 6.1 Web 端代码量

| 方案 | 文件 | 操作 | 新增行数 | 说明 |
|------|------|------|---------|------|
| 方案一 | `backend/auth.py` | 新增 | ~130 | 认证模块 |
| 方案一 | `backend/app.py` | 修改 | ~100 | 用户API + 数据库 |
| 方案一 | `frontend/index.html` | 修改 | ~60 | 登录页 + 主应用 |
| 方案一 | `frontend/style.css` | 修改 | ~170 | 登录页样式 |
| 方案一 | `frontend/app.js` | 修改 | ~220 | 认证逻辑 + 追问提示 |
| 方案二 | `backend/app.py` | 修改 | ~50 | 反馈API + 数据库表 |
| 方案二 | `frontend/app.js` | 修改 | ~40 | 反馈提交逻辑 |
| 方案二 | `frontend/style.css` | 修改 | ~35 | 反馈按钮样式 |
| 方案四 | `backend/app.py` | 修改 | ~160 | 知识库管理API + 数据库表 |
| 方案四 | `scripts/seed_knowledge.py` | 新增 | ~60 | 数据初始化脚本 |
| 方案四 | `frontend/index.html` | 修改 | ~35 | 知识库管理面板 |
| 方案四 | `frontend/app.js` | 修改 | ~150 | 知识库管理逻辑 |
| 方案四 | `frontend/style.css` | 修改 | ~185 | 知识库管理样式 |
| 方案五 | `backend/rag_pipeline.py` | 修改 | ~70 | 上下文补全 |
| **Web端合计** | - | - | **~1465行** | - |

### 6.2 小程序端代码量

| 模块 | 文件 | 操作 | 新增行数 | 说明 |
|------|------|------|---------|------|
| 方案一 | `miniprogram/pages/login/login.wxml` | 新增 | ~55 | 登录/注册模板 |
| 方案一 | `miniprogram/pages/login/login.js` | 新增 | ~80 | 登录/注册逻辑 |
| 方案一 | `miniprogram/pages/login/login.wxss` | 新增 | ~100 | 登录页样式 |
| 方案一 | `miniprogram/app.js` | 修改 | ~15 | Token管理 + checkAuth |
| 方案一 | `miniprogram/app.json` | 修改 | ~2 | 新增登录页路由 |
| 方案一 | `miniprogram/utils/api.js` | 修改 | ~15 | Token自动携带 + 401处理 |
| 方案一 | `miniprogram/pages/profile/profile.wxml` | 修改 | ~5 | 用户名 + 退出登录 |
| 方案一 | `miniprogram/pages/profile/profile.js` | 修改 | ~20 | 用户名显示 + 退出逻辑 |
| 方案二 | `miniprogram/pages/chat/chat.wxml` | 修改 | ~10 | 反馈按钮组 |
| 方案二 | `miniprogram/pages/chat/chat.js` | 修改 | ~25 | 反馈逻辑 |
| 方案二 | `miniprogram/pages/chat/chat.wxss` | 修改 | ~45 | 反馈样式 |
| 方案二 | `miniprogram/utils/api.js` | 修改 | ~10 | submitFeedback API |
| 方案四 | `miniprogram/pages/knowledge/knowledge.wxml` | 新增 | ~60 | 知识库管理模板 |
| 方案四 | `miniprogram/pages/knowledge/knowledge.js` | 新增 | ~70 | 知识库管理逻辑 |
| 方案四 | `miniprogram/pages/knowledge/knowledge.wxss` | 新增 | ~150 | 知识库管理样式 |
| 方案四 | `miniprogram/pages/knowledge/knowledge.json` | 新增 | ~5 | 页面配置 |
| 方案四 | `miniprogram/app.json` | 修改 | ~10 | 新增页面和Tab |
| 方案五 | `miniprogram/pages/chat/chat.wxml` | 修改 | ~2 | 动态加载文本 |
| 方案五 | `miniprogram/pages/chat/chat.js` | 修改 | ~8 | 追问模式提示 |
| **小程序端合计** | - | - | **~682行** | - |

### 6.3 总计

| 端 | 代码量 |
|---|--------|
| Web 端 | ~1465行 |
| 小程序端 | ~682行 |
| **合计** | **~2147行** |

---

## 七、测试建议

### 7.1 用户认证测试

1. **注册**：访问首页 → 切换到注册Tab → 输入用户名密码 → 点击注册
2. **登录**：切换到登录Tab → 输入用户名密码 → 点击登录
3. **验证**：登录后顶栏显示用户名 → 正常使用问答功能
4. **登出**：点击退出按钮 → 返回登录页
5. **Token持久化**：刷新页面 → 自动登录（Token未过期）
6. **小程序端**：启动小程序 → 未登录时跳转登录页 → 登录成功后进入聊天页

### 7.2 用户反馈测试

1. 提问 → AI 返回回答
2. 回答下方显示"这个回答有帮助吗？" + 👍/👎 按钮
3. 点击 👍 → 按钮变绿色高亮，👎 变灰
4. 点击 👎 → 按钮变黄色高亮，👍 变灰
5. 点击后按钮禁用，不可重复提交
6. 后端查询 `/api/feedback/stats` 验证统计数据

### 7.3 知识库管理测试

1. **数据初始化**：运行 `python scripts/seed_knowledge.py` 导入数据
2. **查看统计**：打开知识库管理页 → 查看法条197条、案例65份
3. **搜索功能**：输入"拖欠工资" → 300ms 后显示搜索结果
4. **Tab 切换**：点击"案例列表" → 切换显示案例
5. **删除功能**：点击"删除" → 弹出确认框 → 确认后删除
6. **小程序端**：打开"知识库"Tab → 验证搜索和删除功能

### 7.4 多轮对话测试

1. **第一轮**：输入"拖欠工资怎么办" → 观察正常加载提示
2. **第二轮**：输入"能赔多少" → 观察加载提示变为"💡 追问模式"
3. **后端日志**：查看 `[Context] 上下文补全` 日志输出
4. **长对话**：连续追问 5 次 → 验证历史记录完整性
5. **小程序端**：验证追问模式提示显示

### 7.5 Milvus 向量数据库测试（待实施）

1. 启动 Docker 和 Milvus
2. 运行 `python scripts/build_milvus_index.py` 构建索引
3. 设置 `USE_MILVUS=1` 启动后端
4. 对比 pickle 和 Milvus 的检索准确率和响应时间

---

## 八、论文对应章节总览

| 方案 | 论文章节 | 内容 |
|------|---------|------|
| 方案一 | 第4章 4.4 用户管理模块 | 用户认证设计、JWT Token机制 |
| 方案一 | 第5章 5.4 用户认证实现 | 注册/登录API实现、前端页面 |
| 方案一 | 安全性设计 | 密码加密、多用户数据隔离 |
| 方案二 | 第4章 4.3 用户交互设计 | 反馈机制设计、用户满意度收集 |
| 方案二 | 第5章 5.6 反馈功能实现 | 前后端反馈交互实现 |
| 方案二 | 第6章 6.4 用户满意度分析 | 反馈数据统计、满意度趋势 |
| 方案三 | 第3章 3.3 Milvus向量数据库 | Milvus 架构、HNSW 索引原理 |
| 方案三 | 第4章 4.1 数据存储设计 | Collection Schema 设计、向量维度选择 |
| 方案三 | 第5章 5.2 向量检索实现 | 索引构建流程、检索参数调优 |
| 方案三 | 第6章 6.2 检索性能对比 | pickle vs Milvus 的检索准确率和响应时间对比 |
| 方案四 | 第4章 4.5 知识管理模块 | 知识库管理设计、数据导入导出 |
| 方案四 | 第5章 5.7 知识库管理实现 | 前后端管理界面实现、搜索功能 |
| 方案五 | 第4章 4.2 RAG流程设计 | 上下文补全机制 |
| 方案五 | 第5章 5.3 对话管理实现 | 指代消解、多轮对话支持 |
| 方案五 | 第6章 6.3 多轮对话测试 | 上下文补全效果评估 |
| 小程序端 | 第5章 5.8 小程序端实现 | 小程序端完整功能实现 |
| 小程序端 | 第5章 5.9 多端一致性 | Web端与小程序端功能对齐 |
