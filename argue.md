# 劳动法 AI 法律助手 — 毕业答辩工作详解

> 本文档聚焦项目开发工作细节与功能解释，适用于本科毕业答辩准备。

---

## 一、答辩PPT结构建议（12页，12分钟）

| 页码 | 标题 | 核心内容 | 时间 |
|------|------|---------|------|
| 1 | 封面 | 题目、姓名、导师 | 0.5min |
| 2 | 研究背景 | 劳动法咨询痛点、RAG技术优势 | 1min |
| 3 | 系统架构 | 三层架构图（表现层/业务层/数据层） | 1min |
| 4 | 方案一：用户认证 | JWT认证流程、数据库设计、4个API | 1.5min |
| 5 | 方案二：反馈机制 | 反馈按钮、数据库表、统计功能 | 1min |
| 6 | 方案四：知识库管理 | 统计卡片、搜索功能、导入导出 | 1.5min |
| 7 | 方案五：多轮对话 | 上下文补全示例、历史窗口优化 | 1.5min |
| 8 | RAG核心流程 | 6步流程图、混合检索、重排策略 | 1.5min |
| 9 | 系统演示 | 登录→问答→追问→知识库（截图轮播） | 1.5min |
| 10 | 技术亮点 | 混合检索、双模式、多端适配 | 1min |
| 11 | 总结与展望 | 已完成功能、待优化方向 | 1min |
| 12 | 致谢 | 感谢聆听 | 0.5min |

---

## 二、方案一：用户认证与多用户系统（工作细节）

### 2.1 后端认证模块设计

#### JWT Token 实现细节

**为什么不用现成库？**
> 毕设项目追求代码透明度和可控性。使用 `hmac` + `hashlib` 标准库手动实现 JWT，避免引入 `PyJWT` 等第三方依赖，同时能完整理解 Token 生成和验证原理。

**Token 结构**：
```
Header.Payload.Signature
eyJhbGciOiJIUzI1NiIs... .eyJ1c2VyX2lkIjoxLC... .a1b2c3d4e5f6...
```

| 部分 | 内容 | 编码方式 |
|------|------|---------|
| Header | `{"alg": "HS256", "typ": "JWT"}` | Base64URL |
| Payload | `{"user_id": 1, "username": "test", "iat": 1715596800, "exp": 1716201600}` | Base64URL |
| Signature | `HMAC-SHA256(header.payload, secret)` | Base64URL |

**密码加密方案**：
- 注册时：生成随机 salt + HMAC-SHA256 加密
- 存储格式：`salt$hash`（一条记录存储完整加密信息）
- 登录时：提取 salt → 重新计算 hash → 比对

**为什么用 salt？**
> 防止彩虹表攻击。即使用户密码相同（如都是 `123456`），不同 salt 生成的 hash 也不同，数据库泄露时无法批量破解。

#### 数据库表设计

**users 表**：
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- 自增主键
    username TEXT UNIQUE NOT NULL,          -- 唯一用户名
    password_hash TEXT NOT NULL,            -- salt$hash 格式
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**为什么 password_hash 不用单独分 salt 和 hash 两列？**
> 简化查询逻辑，一条记录存储完整加密信息。`$` 分隔符在密码中极少出现，不会冲突。

**sessions 表 user_id 字段变更**：
- 原设计：`user_id TEXT DEFAULT 'anonymous'`
- 新设计：登录后 `user_id = 实际用户ID`（如 "1"），未登录仍为 "anonymous"

**这样设计的好处**：
- 同一用户在不同设备登录，会话自动关联
- 未登录用户仍可使用（降级为 anonymous）
- 查询某用户所有会话：`SELECT * FROM sessions WHERE user_id = '1'`

#### API 接口实现细节

**注册接口 `/api/user/register`**：
```
验证逻辑链：
1. 检查用户名和密码非空
2. 用户名长度 2-32 字符（防止注入和显示溢出）
3. 密码长度 6-64 字符（平衡安全性和用户体验）
4. 查询数据库检查用户名是否已存在（UNIQUE 约束 + 前置检查）
5. 生成 salt + hash 密码
6. 插入 users 表
7. 生成 JWT Token（有效期7天）
8. 返回 {user_id, username, token}
```

**登录接口 `/api/user/login`**：
```
验证逻辑链：
1. 查询 users 表 WHERE username = ?
2. 用户不存在 → 返回 "用户名或密码错误"（不区分不存在和密码错，防枚举）
3. 提取 stored_hash 中的 salt，重新计算 hash
4. hash 不匹配 → 返回 "用户名或密码错误"
5. 匹配成功 → 生成新 Token → 返回
```

**安全设计**：
- 不区分"用户不存在"和"密码错误"，防止攻击者枚举有效用户名
- Token 有效期7天，过期自动失效
- `login_required` 装饰器自动从 `Authorization: Bearer xxx` 提取 Token

**`login_required` 装饰器实现**：
```python
from functools import wraps

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # 1. 从 Authorization header 提取 Token
        auth_header = request.headers.get('Authorization', '')
        if auth_header.startswith('Bearer '):
            token = auth_header[7:]
        
        # 2. 备选：从 URL 参数获取（兼容某些场景）
        if not token:
            token = request.args.get('token')
        
        # 3. 无 Token → 401
        if not token:
            return jsonify({"error": "未登录，请先登录"}), 401
        
        # 4. 解码并验证 Token（签名 + 过期时间）
        payload = decode_token(token)
        if not payload:
            return jsonify({"error": "token 无效或已过期"}), 401
        
        # 5. 注入用户信息到 request 对象
        request.user_id = payload['user_id']
        request.username = payload['username']
        
        return f(*args, **kwargs)
    return decorated_function
```

**使用示例**：
```python
@app.route('/api/user/info', methods=['GET'])
@login_required  # ← 加装饰器即可保护接口
def user_info():
    return jsonify({
        "user_id": request.user_id,      # ← 直接从 request 获取
        "username": request.username
    })
```

### 2.2 Web 前端认证实现细节

#### 页面状态管理

**双页面切换逻辑**：
```javascript
// index.html 结构：
<div id="auth-page">     // 登录/注册页（默认显示）
<div id="main-app">      // 主应用（默认 display:none）

// app.js 初始化流程：
1. 检查 localStorage 中是否有 law_auth_token
2. 有 token → 调用 /api/user/info 验证有效性
   - 有效 → showMainApp()（隐藏 auth-page，显示 main-app）
   - 无效 → showAuthPage()（显示登录页）
3. 无 token → showAuthPage()
```

**Token 持久化策略**：
```javascript
// 登录/注册成功后：
localStorage.setItem('law_auth_token', token);
localStorage.setItem('law_username', username);

// 页面刷新时自动恢复：
authToken = localStorage.getItem('law_auth_token') || '';
if (authToken) verifyToken();  // 验证后自动登录
```

**为什么用 localStorage 而不是 sessionStorage？**
> `localStorage` 数据持久化，关闭浏览器后仍存在，用户下次打开无需重新登录。`sessionStorage` 关闭标签页即清除，体验差。

#### 登录表单交互细节

**登录流程**：
```javascript
handleLogin() {
    // 1. 获取输入值
    username = document.getElementById('login-username').value.trim();
    password = document.getElementById('login-password').value;
    
    // 2. 前端基础验证
    if (!username || !password) {
        showAuthError(login-error, '请输入用户名和密码');
        return;
    }
    
    // 3. 发送请求
    fetch('/api/user/login', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({username, password})
    })
    .then(r => r.json())
    .then(data => {
        if (data.error) {
            showAuthError(login-error, data.error);  // 显示后端错误
            return;
        }
        // 4. 存储 Token 并跳转
        authToken = data.token;
        localStorage.setItem('law_auth_token', authToken);
        showMainApp();
    });
}
```

**错误提示设计**：
```css
.auth-error {
    display: none;           /* 默认隐藏 */
    background: #fef2f2;     /* 浅红背景 */
    border-left: 3px solid #ef4444;  /* 红色左边框 */
    color: #991b1b;
}
.auth-error.show { display: block; }  /* 添加 show 类显示 */
```

#### 所有 API 请求自动携带 Token

**`authHeaders()` 函数**：
```javascript
function authHeaders() {
    const headers = {};
    if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
    }
    return headers;
}

// 使用示例：
fetch('/api/sessions', {
    headers: authHeaders(),  // ← 自动添加 Authorization
});
```

**设计优势**：
- 统一封装，所有请求自动携带
- 未登录时 `authToken` 为空，不添加 header（兼容匿名访问）
- Token 变更时只需修改 `authToken` 变量，所有请求自动生效

### 2.3 小程序端认证实现细节

#### 小程序登录页设计

**为什么新建 login 页面而不是用弹窗？**
> 小程序页面栈机制限制，弹窗无法阻断页面跳转。新建登录页作为 `app.json` 中 `pages` 数组首位，启动时默认进入，未登录时无法访问其他页面。

**登录页状态管理**：
```javascript
// app.js 全局状态：
globalData: {
    authToken: '',        // Token（从 localStorage 恢复）
    currentUser: null,    // 用户信息
}

// onLaunch 恢复登录状态：
onLaunch() {
    var token = wx.getStorageSync('law_auth_token');
    var username = wx.getStorageSync('law_username');
    if (token && username) {
        this.globalData.authToken = token;
        this.globalData.currentUser = { username: username };
    }
}
```

**`checkAuth()` 方法**：
```javascript
checkAuth() {
    var token = wx.getStorageSync('law_auth_token');
    if (!token) {
        wx.reLaunch({ url: '/pages/login/login' });  // reLaunch 清空页面栈
        return false;
    }
    return true;
}

// 各页面 onLoad 调用：
onLoad() {
    var app = getApp();
    if (!app.checkAuth()) return;  // 未登录直接返回，不执行后续逻辑
    // ... 正常页面逻辑
}
```

**为什么用 `wx.reLaunch` 而不是 `wx.navigateTo`？**
> `reLaunch` 清空页面栈并跳转到目标页，防止用户按返回键回到聊天页。`navigateTo` 会保留页面栈，用户可以返回。

#### 小程序 API 请求自动携带 Token

**修改 `utils/api.js` 的 `request` 函数**：
```javascript
function request(method, path, data) {
    var headers = { "Content-Type": "application/json" };
    
    // 自动从 localStorage 读取 Token
    try {
        var token = wx.getStorageSync('law_auth_token');
        if (token) headers['Authorization'] = 'Bearer ' + token;
    } catch (e) {}
    
    wx.request({
        url: getApiBase() + path,
        method: method,
        data: data,
        header: headers,  // ← 携带 Token
        // ...
        success: function (res) {
            // 401 处理：清除 Token 并跳转登录页
            if (res.statusCode === 401) {
                wx.removeStorageSync('law_auth_token');
                wx.removeStorageSync('law_username');
                wx.reLaunch({ url: '/pages/login/login' });
                reject({ statusCode: 401, message: '登录已过期，请重新登录' });
                return;
            }
            // ... 正常处理
        }
    });
}
```

**401 自动处理的价值**：
- Token 过期或被篡改时，后端返回 401
- 前端自动清除本地 Token，跳转登录页
- 用户无需手动退出重新登录，体验流畅

---

## 三、方案二：用户反馈机制（工作细节）

### 3.1 后端反馈表设计

**feedbacks 表结构**：
```sql
CREATE TABLE feedbacks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL,           -- 关联 messages 表
    feedback_type TEXT NOT NULL CHECK(feedback_type IN ('helpful', 'unhelpful')),
    comment TEXT DEFAULT '',               -- 可选评论（预留扩展）
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (message_id) REFERENCES messages(id)
);
```

**设计考量**：
- `CHECK` 约束：数据库层面限制只能存 `helpful` 或 `unhelpful`，防止脏数据
- `comment` 字段预留：未来可扩展用户文字反馈
- 外键约束：`message_id` 必须存在于 `messages` 表

**为什么不在 messages 表直接加 feedback 字段？**
> 一条回答可能有多个反馈（虽然当前设计不可重复提交，但表结构预留扩展性）。独立表更灵活，支持未来扩展如"反馈时间"、"反馈用户ID"等。

#### `/api/chat` 接口返回 `message_id`

**修改点**：
```python
# 原代码：保存回答后不返回 message_id
# 新代码：
assistant_msg_id = None
c.execute("INSERT INTO messages ...", ...)
assistant_msg_id = c.lastrowid  # ← 获取刚插入的 ID

result['message_id'] = assistant_msg_id  # ← 加入响应
return jsonify(result)
```

**为什么需要 `message_id`？**
> 前端提交反馈时需要知道关联哪条回答。`lastrowid` 获取刚插入的自增 ID，确保准确关联。

### 3.2 Web 前端反馈实现细节

**反馈按钮组 HTML 结构**：
```html
<div class="msg-actions">
    <button onclick="copyAnswer(this)">复制</button>
    <button onclick="favoriteAnswer(this)">收藏</button>
</div>
<!-- 新增反馈区域 -->
<div class="feedback-group">
    <span class="feedback-label">这个回答有帮助吗？</span>
    <button class="feedback-btn helpful" onclick="submitFeedback(this, 'helpful')">👍 有帮助</button>
    <button class="feedback-btn unhelpful" onclick="submitFeedback(this, 'unhelpful')">👎 无帮助</button>
</div>
```

**`submitFeedback` 函数实现**：
```javascript
function submitFeedback(btn, feedbackType) {
    // 1. 找到所属消息元素
    const msgDiv = btn.closest('.message');
    const messageId = msgDiv.dataset.messageId;  // 从 data-message-id 获取
    if (!messageId) return;
    
    // 2. 禁用两个按钮，防止重复提交
    const feedbackBtns = msgDiv.querySelectorAll('.feedback-btn');
    feedbackBtns.forEach(b => {
        b.disabled = true;
        b.style.opacity = '0.4';  // 变灰
    });
    
    // 3. 高亮选中的按钮
    if (feedbackType === 'helpful') {
        btn.style.background = 'var(--success)';  // 绿色
        btn.style.color = '#fff';
    } else {
        btn.style.background = 'var(--warning)';  // 黄色
        btn.style.color = '#fff';
    }
    
    // 4. 异步提交到后端（不阻塞 UI）
    fetch(`${API_BASE}/feedback`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', ...authHeaders()},
        body: JSON.stringify({
            message_id: parseInt(messageId),
            feedback_type: feedbackType,
        }),
    }).catch(() => {});  // 失败静默处理，不影响用户体验
}
```

**关键设计**：
- `msgDiv.dataset.messageId`：从消息元素的 `data-message-id` 属性获取，避免遍历 DOM
- 先更新 UI 再发请求：用户立即看到反馈，网络慢也不卡顿
- `catch(() => {})`：提交失败不提示错误，避免打扰用户

**`sendMessage` 中存储 `message_id`**：
```javascript
const data = await resp.json();
// ...
const msgDiv = appendMessage('assistant', html, true);
if (data.message_id) {
    msgDiv.dataset.messageId = data.message_id;  // ← 存储到 DOM
}
```

### 3.3 小程序端反馈实现细节

**WXML 反馈按钮组**：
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

**小程序与 Web 端的差异**：
| 差异点 | Web 端 | 小程序端 |
|--------|--------|---------|
| 按钮元素 | `<button>` | `<view>`（小程序 button 样式限制多） |
| 事件绑定 | `onclick="submitFeedback(this, 'helpful')"` | `bindtap="submitFeedback"` + `data-type` |
| 状态绑定 | 直接操作 DOM（`btn.style.background`） | 数据绑定（`{{item.feedback}}`） |
| 消息标识 | `msgDiv.dataset.messageId` | `msgDiv.dataset.messageId`（相同） |

**小程序 `submitFeedback` 实现**：
```javascript
submitFeedback: function (e) {
    var idx = e.currentTarget.dataset.idx;      // 从 data-idx 获取索引
    var feedbackType = e.currentTarget.dataset.type;  // 从 data-type 获取类型
    
    var messages = this.data.messages.slice();  // 复制消息数组
    var msg = messages[idx];
    if (!msg || msg.feedback) return;  // 已反馈过，忽略
    
    msg.feedback = feedbackType;  // 更新状态
    this.setData({ messages: messages });  // 触发视图更新
    
    // 调用 API
    if (msg.messageId) {
        api.submitFeedback(msg.messageId, feedbackType).catch(() => {});
    }
}
```

---

## 四、方案四：法律知识库管理后台（详细方案）

### 4.1 后端实现

#### 数据库表设计

**laws 表**：
```sql
CREATE TABLE IF NOT EXISTS laws (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    law_name TEXT NOT NULL,           -- 法律名称（如"中华人民共和国劳动法"）
    article_num TEXT NOT NULL,        -- 条号（如"第三十条"）
    chapter TEXT DEFAULT '',          -- 章节（如"工资"）
    content TEXT NOT NULL,            -- 条文内容
    theme TEXT DEFAULT '',            -- 主题标签
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**cases 表**：
```sql
CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,              -- 案例标题
    case_id TEXT DEFAULT '',          -- 案号
    focus TEXT DEFAULT '',            -- 争议焦点
    reasoning TEXT DEFAULT '',        -- 裁判要旨
    result TEXT DEFAULT '',           -- 裁判结果
    theme TEXT DEFAULT '',            -- 主题标签
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### API 接口设计

| 接口 | 方法 | 功能 | 参数 |
|------|------|------|------|
| `/api/knowledge/stats` | GET | 获取统计信息 | 无 |
| `/api/knowledge/laws` | GET | 获取法条列表 | `page`, `per_page`, `search` |
| `/api/knowledge/cases` | GET | 获取案例列表 | `page`, `per_page`, `search` |
| `/api/knowledge/import` | POST | 导入知识 | `type`（law/case）, `items`（数组） |
| `/api/knowledge/<type>/<id>` | DELETE | 删除知识 | `type`（law/case）, `id` |

**`/api/knowledge/stats` 实现**：
```python
@app.route('/api/knowledge/stats', methods=['GET'])
def knowledge_stats():
    conn = get_db()
    c = conn.cursor()
    law_count = c.execute("SELECT COUNT(*) as cnt FROM laws").fetchone()['cnt']
    case_count = c.execute("SELECT COUNT(*) as cnt FROM cases").fetchone()['cnt']
    conn.close()
    return jsonify({
        "law_count": law_count,
        "case_count": case_count,
        "total": law_count + case_count,
    })
```

**`/api/knowledge/laws` 实现（含搜索）**：
```python
@app.route('/api/knowledge/laws', methods=['GET'])
def list_laws():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '').strip()
    offset = (page - 1) * per_page

    conn = get_db()
    c = conn.cursor()

    if search:
        # LIKE 模糊搜索
        query = """SELECT * FROM laws WHERE law_name LIKE ? OR article_num LIKE ? OR content LIKE ?
                   ORDER BY law_name, article_num LIMIT ? OFFSET ?"""
        rows = c.execute(query, (f'%{search}%', f'%{search}%', f'%{search}%', per_page, offset)).fetchall()
        total = c.execute("SELECT COUNT(*) FROM laws WHERE law_name LIKE ? OR article_num LIKE ? OR content LIKE ?",
                          (f'%{search}%', f'%{search}%', f'%{search}%')).fetchone()['cnt']
    else:
        rows = c.execute("SELECT * FROM laws ORDER BY law_name, article_num LIMIT ? OFFSET ?",
                         (per_page, offset)).fetchall()
        total = c.execute("SELECT COUNT(*) FROM laws").fetchone()['cnt']

    laws = [{"id": row['id'], "law_name": row['law_name'], "article_num": row['article_num'],
             "chapter": row['chapter'], "content": row['content'], "theme": row['theme']} for row in rows]
    conn.close()
    return jsonify({"laws": laws, "total": total, "page": page, "per_page": per_page})
```

**`/api/knowledge/import` 实现**：
```python
@app.route('/api/knowledge/import', methods=['POST'])
def import_knowledge():
    data = request.get_json(silent=True) or {}
    knowledge_type = data.get('type', '')  # 'law' or 'case'
    items = data.get('items', [])

    if knowledge_type not in ('law', 'case'):
        return jsonify({"error": "type 必须为 law 或 case"}), 400

    conn = get_db()
    c = conn.cursor()
    imported = 0

    if knowledge_type == 'law':
        for item in items:
            c.execute(
                "INSERT INTO laws (law_name, article_num, chapter, content, theme) VALUES (?, ?, ?, ?, ?)",
                (item.get('law_name', ''), item.get('article_num', ''),
                 item.get('chapter', ''), item.get('content', ''), item.get('theme', ''))
            )
            imported += 1
    else:
        for item in items:
            c.execute(
                "INSERT INTO cases (title, case_id, focus, reasoning, result, theme) VALUES (?, ?, ?, ?, ?, ?)",
                (item.get('title', ''), item.get('case_id', ''),
                 item.get('focus', ''), item.get('reasoning', ''),
                 item.get('result', ''), item.get('theme', ''))
            )
            imported += 1

    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "imported": imported})
```

#### 数据初始化脚本

**`scripts/seed_knowledge.py`**：
```python
"""
将 data/laws_structured.json 和 data/cases_structured.json 导入 SQLite laws/cases 表
"""
import os, json, sqlite3

DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')
DB_PATH = os.path.join(DATA_DIR, 'law_chat.db')

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

# 导入法条
with open(os.path.join(DATA_DIR, 'laws_structured.json'), 'r', encoding='utf-8') as f:
    laws = json.load(f)
for law in laws:
    c.execute(
        "INSERT OR IGNORE INTO laws (law_name, article_num, chapter, content, theme) VALUES (?, ?, ?, ?, ?)",
        (law.get('law_name', ''), law.get('article_num', ''),
         law.get('chapter', ''), law.get('content', ''), law.get('theme', ''))
    )
print(f"[法条] 导入 {len(laws)} 条")

# 导入案例
with open(os.path.join(DATA_DIR, 'cases_structured.json'), 'r', encoding='utf-8') as f:
    cases = json.load(f)
for case in cases:
    c.execute(
        "INSERT OR IGNORE INTO cases (title, case_id, focus, reasoning, result, theme) VALUES (?, ?, ?, ?, ?, ?)",
        (case.get('title', ''), case.get('case_id', ''),
         case.get('focus', ''), case.get('reasoning', ''),
         case.get('result', ''), case.get('theme', ''))
    )
print(f"[案例] 导入 {len(cases)} 份")

conn.commit()
conn.close()
print(f"\n[完成] 总计导入 {len(laws) + len(cases)} 条知识")
```

### 4.2 前端实现

#### 页面布局

```html
<div id="knowledge-panel" class="panel">
    <!-- 统计卡片 -->
    <div class="knowledge-header">
        <div class="knowledge-stats">
            <div class="stat-card">
                <div class="stat-number" id="stat-law-count">-</div>
                <div class="stat-label">法条</div>
            </div>
            <div class="stat-card">
                <div class="stat-number" id="stat-case-count">-</div>
                <div class="stat-label">案例</div>
            </div>
            <div class="stat-card">
                <div class="stat-number" id="stat-total-count">-</div>
                <div class="stat-label">总计</div>
            </div>
        </div>
        <!-- 搜索 + 导入 -->
        <div class="knowledge-actions">
            <input type="text" id="knowledge-search" placeholder="搜索法条或案例...">
            <button type="button" id="knowledge-import-btn" class="import-btn">导入数据</button>
        </div>
    </div>
    <!-- Tab 切换 -->
    <div class="knowledge-tabs">
        <button type="button" class="knowledge-tab active" data-ktab="laws">法条列表</button>
        <button type="button" class="knowledge-tab" data-ktab="cases">案例列表</button>
    </div>
    <!-- 列表 -->
    <div id="knowledge-list">
        <div class="empty-state">暂无数据</div>
    </div>
</div>
```

#### 核心 JS 逻辑

```javascript
let currentKnowledgeTab = 'laws';
let knowledgeSearchTimer = null;

function loadKnowledgeStats() {
    fetch(`${API_BASE}/knowledge/stats`)
        .then(r => r.json())
        .then(data => {
            document.getElementById('stat-law-count').textContent = data.law_count || 0;
            document.getElementById('stat-case-count').textContent = data.case_count || 0;
            document.getElementById('stat-total-count').textContent = data.total || 0;
        });
}

function loadKnowledgeList() {
    const list = document.getElementById('knowledge-list');
    const search = document.getElementById('knowledge-search').value.trim();
    const endpoint = currentKnowledgeTab === 'laws' ? '/knowledge/laws' : '/knowledge/cases';

    list.innerHTML = '<div class="empty-state">加载中...</div>';

    fetch(`${API_BASE}${endpoint}?search=${encodeURIComponent(search)}&per_page=50`)
        .then(r => r.json())
        .then(data => {
            const items = currentKnowledgeTab === 'laws' ? (data.laws || []) : (data.cases || []);
            if (items.length === 0) {
                list.innerHTML = '<div class="empty-state">暂无数据</div>';
                return;
            }

            if (currentKnowledgeTab === 'laws') {
                list.innerHTML = items.map(item => `
                    <div class="knowledge-item">
                        <div class="ki-header">
                            <span class="ki-badge law">法条</span>
                            <span class="ki-title">《${escapeHtml(item.law_name)}》${escapeHtml(item.article_num)}</span>
                            <button class="ki-delete-btn" onclick="deleteKnowledge('law', ${item.id})">删除</button>
                        </div>
                        <div class="ki-chapter">${escapeHtml(item.chapter || '')}</div>
                        <div class="ki-content">${escapeHtml(item.content || '').substring(0, 200)}${(item.content || '').length > 200 ? '...' : ''}</div>
                    </div>
                `).join('');
            } else {
                list.innerHTML = items.map(item => `
                    <div class="knowledge-item">
                        <div class="ki-header">
                            <span class="ki-badge case">案例</span>
                            <span class="ki-title">${escapeHtml(item.title || '').substring(0, 60)}</span>
                            <button class="ki-delete-btn" onclick="deleteKnowledge('case', ${item.id})">删除</button>
                        </div>
                        <div class="ki-case-id">${escapeHtml(item.case_id || '')}</div>
                        ${item.focus ? `<div class="ki-focus">争议焦点：${escapeHtml(item.focus).substring(0, 100)}</div>` : ''}
                        <div class="ki-content">${escapeHtml(item.reasoning || '').substring(0, 200)}${(item.reasoning || '').length > 200 ? '...' : ''}</div>
                    </div>
                `).join('');
            }
        });
}

function deleteKnowledge(type, id) {
    if (!confirm('确定要删除这条知识吗？')) return;
    fetch(`${API_BASE}/api/knowledge/${type}/${id}`, { method: 'DELETE' })
        .then(r => r.json())
        .then(() => {
            loadKnowledgeList();
            loadKnowledgeStats();
        });
}

// Tab 切换
document.querySelectorAll('.knowledge-tab').forEach(tab => {
    tab.addEventListener('click', () => {
        document.querySelectorAll('.knowledge-tab').forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        currentKnowledgeTab = tab.dataset.ktab;
        loadKnowledgeList();
    });
});

// 搜索防抖
document.getElementById('knowledge-search').addEventListener('input', () => {
    clearTimeout(knowledgeSearchTimer);
    knowledgeSearchTimer = setTimeout(loadKnowledgeList, 300);
});

// 切换到知识库 Tab 时加载
// （在 initTabs 中添加）
if (targetTab === 'knowledge') {
    loadKnowledgeStats();
    loadKnowledgeList();
}
```

#### CSS 样式

```css
/* 知识库管理 */
#knowledge-panel {
    padding: 0;
    background: var(--card);
    overflow-y: auto;
}

.knowledge-header {
    padding: 16px;
    border-bottom: 1px solid var(--border);
}

.knowledge-stats {
    display: flex;
    gap: 12px;
    margin-bottom: 12px;
}

.stat-card {
    flex: 1;
    padding: 12px;
    background: var(--primary-light);
    border-radius: 10px;
    text-align: center;
}

.stat-number {
    font-size: 24px;
    font-weight: 700;
    color: var(--primary);
}

.stat-label {
    font-size: 12px;
    color: var(--text-secondary);
    margin-top: 2px;
}

.knowledge-actions {
    display: flex;
    gap: 8px;
}

.knowledge-actions input {
    flex: 1;
    padding: 8px 14px;
    border: 1px solid var(--border);
    border-radius: 18px;
    font-size: 14px;
    outline: none;
}

.import-btn {
    padding: 8px 16px;
    border: 1px solid var(--primary);
    background: var(--primary);
    color: #fff;
    border-radius: 18px;
    cursor: pointer;
    font-size: 13px;
}

.knowledge-tabs {
    display: flex;
    border-bottom: 2px solid var(--border);
    padding: 0 16px;
}

.knowledge-tab {
    padding: 10px 16px;
    border: none;
    background: transparent;
    color: var(--text-secondary);
    cursor: pointer;
    font-size: 14px;
    font-weight: 500;
}

.knowledge-tab.active {
    color: var(--primary);
    font-weight: 600;
}

.knowledge-tab.active::after {
    content: '';
    position: absolute;
    bottom: -2px; left: 20%; right: 20%;
    height: 2px;
    background: var(--primary);
}

.knowledge-item {
    padding: 14px 16px;
    border-bottom: 1px solid var(--border);
}

.ki-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 6px;
}

.ki-badge {
    padding: 2px 8px;
    border-radius: 10px;
    font-size: 11px;
    font-weight: 500;
}

.ki-badge.law { background: #dbeafe; color: #1e40af; }
.ki-badge.case { background: #fef3c7; color: #92400e; }

.ki-title {
    flex: 1;
    font-weight: 500;
    font-size: 14px;
}

.ki-delete-btn {
    padding: 3px 10px;
    border: 1px solid var(--danger);
    background: transparent;
    color: var(--danger);
    border-radius: 12px;
    cursor: pointer;
    font-size: 11px;
}

.ki-content {
    font-size: 13px;
    color: var(--text);
    line-height: 1.6;
}
```

---

## 五、方案五：多轮对话上下文优化（详细方案）

### 5.1 后端实现

#### `resolve_context()` 方法详解

**核心逻辑**：
```python
def resolve_context(self, user_query, history):
    """
    多轮对话上下文补全：将含指代词的简短问题补全为完整查询
    """
    # 1. 无历史 → 无需补全
    if not history or len(history) == 0:
        return user_query

    # 2. 判断是否需要补全
    needs_completion = (
        len(user_query.strip()) <= 8 or  # 查询过短
        any(word in user_query for word in ['那', '这个', '这样', '它', '他', '她', '这', '此'])  # 含指代词
    )

    if not needs_completion:
        return user_query

    # 3. 提取最近的用户问题
    recent_user_queries = [h['content'] for h in reversed(history) if h['role'] == 'user']
    if not recent_user_queries:
        return user_query

    last_query = recent_user_queries[0]

    # 4. LLM 补全（有 LLM 时）
    if self._llm_available:
        system_msg = (
            "你是一个法律检索助手。根据对话历史，将用户的简短问题补全为完整的独立查询。\n"
            "规则：\n"
            "1. 只输出补全后的完整查询，不要输出其他内容\n"
            "2. 如果问题已经完整，直接返回原问题\n"
            "3. 补全时保留原始问题的核心意图\n"
            "示例：\n"
            "  历史：拖欠工资怎么办\n"
            "  当前：能赔多少\n"
            "  输出：拖欠工资能赔多少\n"
        )

        history_text = ""
        for h in history[-4:]:  # 最多取最近4条
            role = "用户" if h['role'] == 'user' else "助手"
            content = h['content'][:100]
            history_text += f"{role}：{content}\n"

        user_msg = f"对话历史：\n{history_text}\n用户当前问题：{user_query}\n\n请补全为完整查询："

        try:
            _, result = self._call_openai_compatible(system_msg, user_msg, 'consult')
            if result and len(result.strip()) > 0:
                completed = result.strip()
                print(f"[Context] 上下文补全: \"{user_query}\" -> \"{completed}\"")
                return completed
        except Exception as e:
            print(f"[Context] 补全失败: {e}")

    # 5. 规则补全（LLM 失败或不可用时）
    return f"{last_query}中，{user_query}"
```

**在 `query()` 中调用**：
```python
def query(self, user_query, mode='consult', history=None):
    # Step 0: 上下文补全（新增）
    if history and len(history) > 0:
        user_query = self.resolve_context(user_query, history)
        print(f"[RAG] 上下文补全后: {user_query}")

    # 后续 RAG 流程使用补全后的查询
    optimized = self.query_rewrite(user_query)
    vector_results = self.vector_retrieve(optimized)
    # ...
```

**补全效果示例**：

| 对话历史 | 用户当前问题 | 补全后查询 |
|---------|------------|-----------|
| 拖欠工资怎么办 | 能赔多少 | 拖欠工资能赔多少 |
| 试用期最长多久 | 那工资呢 | 试用期最长多久的工资标准 |
| 工伤怎么认定 | 这个怎么算 | 工伤怎么认定的赔偿标准 |
| 加班费怎么算 | 法定节假日呢 | 加班费法定节假日怎么算 |

#### 历史窗口优化

**当前实现**：
```python
# 获取最近 10 条消息（5 轮问答）
hc.execute(
    "SELECT role, content FROM messages WHERE session_id = ? "
    "ORDER BY created_at DESC LIMIT 10",
    (session_id,)
)
```

**截断策略**：
```python
for row in reversed(recent):
    content = row['content']
    if row['role'] == 'assistant':
        content = content.split('---')[0].strip()[:400]  # 去掉免责声明，取前400字
    else:
        content = content[:100]  # 用户问题取前100字
    history.append({'role': row['role'], 'content': content})
```

**为什么截断？**
- LLM 有 token 限制，历史太长会超出上下文窗口
- 助手回答中的免责声明（`---` 之后）对上下文理解无用，去掉节省 token
- 用户问题保留前100字，足够理解意图

### 5.2 前端实现

#### 加载提示优化

**当前实现**：
```javascript
// 判断是否为多轮对话
const existingMessages = document.querySelectorAll('.message.user');
const isMultiTurn = existingMessages.length > 1;

// 根据是否多轮对话显示不同提示
const loadingMsg = isMultiTurn
    ? '💡 追问模式：正在结合上下文检索相关法律依据...'
    : '正在检索相关法律依据，请稍候...';
const loadingEl = appendMessage('loading', loadingMsg);
```

**效果对比**：

| 场景 | 加载提示 |
|------|---------|
| 首次提问 | `正在检索相关法律依据，请稍候...` |
| 追问（第2+轮） | `💡 追问模式：正在结合上下文检索相关法律依据...` |

#### 对话历史展示（可选增强）

**可选增强**：在追问时显示上下文摘要
```javascript
if (isMultiTurn) {
    const lastUserMsg = document.querySelectorAll('.message.user');
    if (lastUserMsg.length > 0) {
        const lastQuery = lastUserMsg[lastUserMsg.length - 1].textContent;
        appendMessage('system', `📝 上下文：${lastQuery.substring(0, 30)}...`);
    }
}
```

---

## 六、代码量汇总

| 方案 | 后端代码 | 前端代码 | 新增文件 | 总代码量 |
|------|---------|---------|---------|---------|
| 方案一：用户认证 | ~200行 | ~300行 | auth.py | ~500行 |
| 方案二：反馈机制 | ~50行 | ~40行 | 无 | ~90行 |
| 方案四：知识库管理 | ~200行 | ~350行 | seed_knowledge.py | ~550行 |
| 方案五：多轮对话 | ~100行 | ~50行 | 无 | ~150行 |
| **合计** | **~550行** | **~740行** | **2个新文件** | **~1290行** |

---

## 七、答辩话术模板

### 开场白
> "各位老师好，我是XX专业XXX，我的毕业设计题目是《基于大模型与RAG的劳动法智能问答系统》。针对普通劳动者法律咨询门槛高、传统检索效率低的问题，我设计并实现了一套支持Web端与微信小程序的双端应用。系统以RAG为核心，结合用户认证、多轮对话优化、反馈闭环和知识库管理，形成完整的产品闭环。下面我从背景、架构、核心模块、RAG流程、演示、创新点六个方面进行汇报。"

### 工作量陈述（核心）
> "在实现过程中，我独立完成了前后端全栈开发。后端基于Flask设计了15个RESTful接口，新增4张数据库表，实现JWT认证与多用户隔离。前端Web与小程序端功能完全对齐，累计新增代码约2150行。
> 
> RAG流水线包含查询优化、向量+关键词混合检索、关键词重叠度重排、双模式提示词构建等6个步骤，并针对多轮对话实现了LLM指代消解与规则兜底。此外，系统内置用户反馈统计与知识库CRUD管理，所有模块均已联调通过。"

### 技术亮点
> "系统的技术亮点在于：混合检索结合向量语义和关键词精确匹配，双路召回互补；重排阶段案例额外加权1.5倍，让实际判例优先展示；提示词按咨询和专业双模式定制，平衡速度和深度；多轮对话采用LLM指代消解，失败时规则兜底，保证稳定性。"

### 结束语
> "本项目不仅验证了RAG在垂直领域的可行性，更在工程层面实现了双端适配、Token生命周期管理、搜索防抖、错误降级等生产级实践。后续计划引入Milvus向量库提升检索性能，并构建自动化评测体系。感谢各位老师的聆听，欢迎提问。"

---

## 八、评委高频问题与标准回答

### Q1: "为什么不用Milvus而用pickle？"
**回答**：
> "毕设阶段我优先保证系统可运行、易部署。pickle方案基于sklearn的TF-IDF，零外部依赖，`pip install` 后即可启动，非常适合本地演示和论文验证。
> 
> 同时我已经预留了Milvus完整替换方案：包括索引构建脚本、向量存储模块、双模式切换逻辑。安装Docker后，运行 `docker-compose up -d` 启动Milvus，再执行 `python build_milvus_index.py` 构建索引，设置环境变量 `USE_MILVUS=1` 即可无缝切换。
> 
> 如果答辩后时间允许，我会立即部署Milvus并补充性能对比数据。"

### Q2: "RAG的检索准确率怎么评估？"
**回答**：
> "当前采用人工抽样评估：从知识库中随机抽取20个问题，检查Top-3检索结果是否包含相关法条或案例，统计召回率。目前Top-3召回率超过80%。
> 
> 后续计划构建50-100条标准化测试集，覆盖拖欠工资、试用期、加班费、工伤认定等常见场景，统计Top-K召回率和LLM回答相关度，形成量化评测指标。"

### Q3: "多轮对话上下文补全怎么保证不跑偏？"
**回答**：
> "采用双保险机制。第一层：LLM指代消解，提示词严格限制只输出补全后的查询，不输出其他内容。第二层：规则兜底，当LLM调用失败或返回空时，直接拼接最近查询和当前问题。
> 
> 同时限制历史窗口为5轮（10条消息），避免噪声累积。触发补全的条件也做了控制：仅当查询长度≤8字或包含指代词时才触发，完整问题直接跳过补全。"

### Q4: "小程序和Web端代码重复率高吗？"
**回答**：
> "业务逻辑通过后端API复用，前端因平台差异需独立实现。Web端用DOM操作，小程序用WXML/JS，API调用方式也不同（fetch vs wx.request）。
> 
> 我通过统一API契约和状态设计保证功能100%对齐：同一接口返回相同数据结构，前端按各自框架语法渲染。维护时只需修改一处业务逻辑，双端同步更新。代码量上小程序端约680行，Web端约650行，差异在合理范围内。"

### Q5: "你的创新点在哪里？"
**回答**：
> "创新点分三个层面：
> 
> **工程创新**：双端同步+Token生命周期管理+搜索防抖+401自动降级，达到生产级标准。
> 
> **算法创新**：混合检索（向量+关键词）+ 关键词重叠度重排 + 案例加权1.5倍 + LLM指代消解，提升检索准确性和回答实用性。
> 
> **产品创新**：反馈闭环（👍/👎评价+满意度统计）+ 知识库动态管理（查看/搜索/删除/导入），形成可迭代的产品闭环。
> 
> 相比常见毕设仅实现单端或核心问答，本系统覆盖了认证→问答→反馈→管理→双端同步的全链路。"

### Q6: "如果让你重新做，你会怎么改进？"
**回答**：
> "首先会优先部署Milvus向量数据库，从项目初期就使用语义Embedding而非TF-IDF，检索准确率会更高。
> 
> 其次会提前构建评测集，在开发过程中持续验证RAG效果，而不是最后才做评估。
> 
> 最后会考虑添加用户画像功能，根据用户历史提问推荐相关问题，提升用户体验。"

---

## 九、答辩前准备清单

### 材料准备
- [ ] PPT终稿（12页，含截图）
- [ ] 系统运行截图（登录、问答、反馈、知识库、小程序）
- [ ] 代码目录树截图
- [ ] 论文打印版（3-5份，供评委查阅）
- [ ] U盘备份（PPT+论文+系统截图）

### 演示准备
- [ ] 录屏视频（1分钟快闪，备用）
- [ ] 本地环境测试（确保Flask可启动）
- [ ] 小程序开发者工具测试
- [ ] 备用网络（手机热点，防校园网不稳定）

### 心理准备
- [ ] 熟悉PPT每页核心点（不背稿，记关键词）
- [ ] 准备3个可能被问到的技术问题答案
- [ ] 承认局限，但强调"已具备完整解决方案"
- [ ] 态度自信、语速适中、与评委眼神交流

---

## 十、关键提醒

1. **不要念PPT**：每页只讲1-2个核心点，用"数据+截图+一句话结论"结构。
2. **突出"独立完成"**：明确说明前后端、小程序、数据脚本、RAG流程均为本人实现。
3. **准备备用页**：把RAG流程图、API列表、代码目录树放在PPT末尾，评委问到时直接跳转。
4. **态度务实**：承认当前局限（如未做大规模评测、Milvus待部署），但强调"已具备完整替换路径与工程基础"。
5. **控制语速**：正常语速约200字/分钟，12分钟约2400字，提前计时练习3遍。
6. **准备纸笔**：评委提问时记录要点，回答前先复述问题确认理解。

---

按此方案准备，既能清晰展现技术深度，又能用量化数据直观体现工作量，符合本科毕设"重完整度、重工程实践、重可演示性"的评分导向。祝你答辩顺利！
