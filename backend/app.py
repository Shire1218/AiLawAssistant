"""
Flask 后端服务
提供 RESTful API：问答、历史记录、收藏管理
论文对应：4.3 节 后端服务实现
"""
import os
import sys
import json
import uuid
import time
import sqlite3
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

# 添加 backend 目录到路径
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BACKEND_DIR)

from rag_pipeline import RAGPipeline
import config
from auth import hash_password, verify_password, generate_token, decode_token, login_required

app = Flask(__name__)
CORS(app)

# ============ 初始化 ============

# 初始化 RAG 流水线
try:
    rag = RAGPipeline(config.VECTOR_STORE_PATH)
    print(f"[Server] RAG 流水线就绪，知识库: {rag.store.get_stats()}")
except Exception as e:
    print(f"[Server] RAG 初始化失败: {e}")
    rag = None


# 初始化 SQLite 数据库
def init_db():
    conn = sqlite3.connect(config.DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS sessions (
        session_id TEXT PRIMARY KEY,
        user_id TEXT DEFAULT 'anonymous',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        sources TEXT DEFAULT '[]',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (session_id) REFERENCES sessions(session_id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS favorites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id INTEGER NOT NULL,
        user_tag TEXT DEFAULT '默认',
        note TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (message_id) REFERENCES messages(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS feedbacks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id INTEGER NOT NULL,
        feedback_type TEXT NOT NULL CHECK(feedback_type IN ('helpful', 'unhelpful')),
        comment TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (message_id) REFERENCES messages(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS laws (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        law_name TEXT NOT NULL,
        article_num TEXT NOT NULL,
        chapter TEXT DEFAULT '',
        content TEXT NOT NULL,
        theme TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS cases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        case_id TEXT DEFAULT '',
        focus TEXT DEFAULT '',
        reasoning TEXT DEFAULT '',
        result TEXT DEFAULT '',
        theme TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    conn.commit()
    conn.close()
    print(f"[Server] 数据库就绪: {config.DB_PATH}")


init_db()


# ============ 辅助函数 ============

def get_db():
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ============ API 路由 ============

@app.route('/api/user/register', methods=['POST'])
def user_register():
    """用户注册"""
    data = request.get_json(silent=True) or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        return jsonify({"error": "用户名和密码不能为空"}), 400

    if len(username) < 2 or len(username) > 32:
        return jsonify({"error": "用户名长度为2-32个字符"}), 400

    if len(password) < 6 or len(password) > 64:
        return jsonify({"error": "密码长度为6-64个字符"}), 400

    try:
        conn = get_db()
        c = conn.cursor()

        existing = c.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if existing:
            conn.close()
            return jsonify({"error": "用户名已存在"}), 409

        password_hash = hash_password(password)
        c.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, password_hash)
        )
        conn.commit()
        user_id = c.lastrowid
        conn.close()

        token = generate_token(user_id, username)
        return jsonify({
            "status": "ok",
            "user_id": user_id,
            "username": username,
            "token": token
        }), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/user/login', methods=['POST'])
def user_login():
    """用户登录"""
    data = request.get_json(silent=True) or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        return jsonify({"error": "用户名和密码不能为空"}), 400

    try:
        conn = get_db()
        c = conn.cursor()
        user = c.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()

        if not user or not verify_password(password, user['password_hash']):
            return jsonify({"error": "用户名或密码错误"}), 401

        token = generate_token(user['id'], user['username'])
        return jsonify({
            "status": "ok",
            "user_id": user['id'],
            "username": user['username'],
            "token": token
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/user/info', methods=['GET'])
@login_required
def user_info():
    """获取当前用户信息"""
    return jsonify({
        "user_id": request.user_id,
        "username": request.username
    })


@app.route('/api/user/logout', methods=['POST'])
def user_logout():
    """用户登出（前端删除token即可）"""
    return jsonify({"status": "ok", "message": "已登出"})


@app.route('/api/health', methods=['GET'])
def health():
    """健康检查"""
    if rag is None:
        return jsonify({"status": "error", "message": "RAG pipeline not initialized"}), 503
    return jsonify({
        "status": "ok",
        "knowledge_base": rag.store.get_stats(),
        "llm": {
            "enabled": rag._llm_available,
            "provider": config.LLM_PROVIDER,
            "consult_model": config.LLM_CONSULT_MODEL if rag._llm_available else None,
            "expert_model": config.LLM_EXPERT_MODEL if rag._llm_available else None,
        }
    })


@app.route('/api/chat', methods=['POST'])
def chat():
    """
    智能问答接口
    请求: {"query": "拖欠工资怎么办", "session_id": "xxx"}
    响应: {"answer": "...", "sources": [...], "disclaimer": "...", "session_id": "xxx"}
    """
    if rag is None:
        return jsonify({"error": "服务未就绪，请稍后重试"}), 503

    data = request.get_json(silent=True) or {}
    user_query = data.get('query', '').strip()
    session_id = data.get('session_id', str(uuid.uuid4()))
    mode = data.get('mode', 'consult')  # 支持 consult/expert 两种模式

    if not user_query:
        return jsonify({"error": "问题不能为空"}), 400

    if len(user_query) > 500:
        return jsonify({"error": "问题过长，请精简描述"}), 400

    # 获取最近对话历史（用于上下文连贯，最多保留5轮问答）
    history = []
    try:
        hconn = get_db()
        hc = hconn.cursor()
        hc.execute(
            "SELECT role, content FROM messages WHERE session_id = ? "
            "ORDER BY created_at DESC LIMIT 10",
            (session_id,)
        )
        recent = hc.fetchall()
        hconn.close()
        for row in reversed(recent):
            content = row['content']
            if row['role'] == 'assistant':
                content = content.split('---')[0].strip()[:400]
            else:
                content = content[:100]
            history.append({'role': row['role'], 'content': content})
    except Exception as e:
        print(f"[History] {e}")

    start_time = time.time()

    try:
        # 执行 RAG 查询（传入模式和对话历史）
        result = rag.query(user_query, mode, history)
    except Exception as e:
        return jsonify({"error": f"查询失败: {str(e)}"}), 500

    elapsed = time.time() - start_time
    result['session_id'] = session_id
    result['elapsed_seconds'] = round(elapsed, 2)

    # 保存对话记录
    assistant_msg_id = None
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute(
            "INSERT OR IGNORE INTO sessions (session_id, user_id) VALUES (?, ?)",
            (session_id, 'anonymous')
        )
        # 保存用户问题
        c.execute(
            "INSERT INTO messages (session_id, role, content, sources) VALUES (?, ?, ?, ?)",
            (session_id, 'user', user_query, '[]')
        )
        # 保存系统回答
        c.execute(
            "INSERT INTO messages (session_id, role, content, sources) VALUES (?, ?, ?, ?)",
            (session_id, 'assistant', result.get('answer', ''),
             json.dumps(result.get('sources', []), ensure_ascii=False))
        )
        assistant_msg_id = c.lastrowid
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB Error] {e}")

    result['message_id'] = assistant_msg_id
    return jsonify(result)


@app.route('/api/history/<session_id>', methods=['GET'])
def get_history(session_id):
    """获取会话历史"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    offset = (page - 1) * per_page

    try:
        conn = get_db()
        c = conn.cursor()
        c.execute(
            """SELECT id, role, content, sources, created_at
               FROM messages
               WHERE session_id = ?
               ORDER BY created_at DESC
               LIMIT ? OFFSET ?""",
            (session_id, per_page, offset)
        )
        rows = c.fetchall()
        conn.close()

        messages = []
        for row in rows:
            msg = {
                "id": row['id'],
                "role": row['role'],
                "content": row['content'],
                "sources": json.loads(row['sources']) if row['sources'] else [],
                "time": row['created_at'],
            }
            messages.append(msg)

        return jsonify({
            "session_id": session_id,
            "messages": list(reversed(messages)),  # 按时间正序返回
            "total": len(messages),
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/sessions', methods=['GET'])
def list_sessions():
    """列出所有会话"""
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute(
            """SELECT s.session_id, s.created_at,
                      (SELECT content FROM messages WHERE session_id=s.session_id AND role='user'
                       ORDER BY created_at DESC LIMIT 1) as last_query,
                      (SELECT content FROM messages WHERE session_id=s.session_id AND role='assistant'
                       ORDER BY created_at DESC LIMIT 1) as last_answer,
                      (SELECT COUNT(*) FROM messages WHERE session_id=s.session_id) as msg_count
               FROM sessions s
               ORDER BY s.created_at DESC
               LIMIT 50"""
        )
        rows = c.fetchall()
        conn.close()

        sessions = []
        for row in rows:
            answer_text = row['last_answer'] or ''
            # 提取第一句话作为结论预览（最多60字）
            answer_preview = ''
            if answer_text:
                # 去掉免责声明部分
                answer_text = answer_text.split('---')[0].strip()
                # 取第一行作为预览
                lines = answer_text.split('\n')
                for line in lines:
                    clean = line.strip()
                    if clean and len(clean) > 3:
                        answer_preview = clean[:60]
                        break
            sessions.append({
                "session_id": row['session_id'],
                "created_at": row['created_at'],
                "last_query": row['last_query'][:50] if row['last_query'] else '',
                "last_answer": answer_preview,
                "message_count": row['msg_count'],
            })

        return jsonify({"sessions": sessions})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/favorite', methods=['POST'])
def add_favorite():
    """收藏一条消息"""
    data = request.get_json(silent=True) or {}
    message_id = data.get('message_id')
    user_tag = data.get('tag', '默认')
    note = data.get('note', '')

    if not message_id:
        return jsonify({"error": "message_id is required"}), 400

    try:
        conn = get_db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO favorites (message_id, user_tag, note) VALUES (?, ?, ?)",
            (message_id, user_tag, note)
        )
        conn.commit()
        fav_id = c.lastrowid
        conn.close()
        return jsonify({"status": "ok", "favorite_id": fav_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/favorites', methods=['GET'])
def list_favorites():
    """获取收藏列表"""
    tag = request.args.get('tag', '')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    offset = (page - 1) * per_page

    try:
        conn = get_db()
        c = conn.cursor()

        if tag:
            c.execute(
                """SELECT f.id as fav_id, f.user_tag, f.note, f.created_at,
                          m.id as msg_id, m.role, m.content, m.sources, m.session_id
                   FROM favorites f
                   JOIN messages m ON f.message_id = m.id
                   WHERE f.user_tag = ?
                   ORDER BY f.created_at DESC
                   LIMIT ? OFFSET ?""",
                (tag, per_page, offset)
            )
        else:
            c.execute(
                """SELECT f.id as fav_id, f.user_tag, f.note, f.created_at,
                          m.id as msg_id, m.role, m.content, m.sources, m.session_id
                   FROM favorites f
                   JOIN messages m ON f.message_id = m.id
                   ORDER BY f.created_at DESC
                   LIMIT ? OFFSET ?""",
                (per_page, offset)
            )

        rows = c.fetchall()
        conn.close()

        favorites = []
        for row in rows:
            favorites.append({
                "favorite_id": row['fav_id'],
                "tag": row['user_tag'],
                "note": row['note'],
                "message_id": row['msg_id'],
                "role": row['role'],
                "content": row['content'],
                "sources": json.loads(row['sources']) if row['sources'] else [],
                "session_id": row['session_id'],
                "favorited_at": row['created_at'],
            })

        return jsonify({"favorites": favorites, "total": len(favorites)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/favorite/<int:fav_id>', methods=['DELETE'])
def remove_favorite(fav_id):
    """取消收藏"""
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute("DELETE FROM favorites WHERE id = ?", (fav_id,))
        conn.commit()
        conn.close()
        return jsonify({"status": "deleted"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============ 反馈管理 API ============

@app.route('/api/feedback', methods=['POST'])
def add_feedback():
    """提交回答反馈（有帮助/无帮助）"""
    data = request.get_json(silent=True) or {}
    message_id = data.get('message_id')
    feedback_type = data.get('feedback_type', '')  # 'helpful' or 'unhelpful'
    comment = data.get('comment', '')

    if not message_id:
        return jsonify({"error": "message_id 不能为空"}), 400

    if feedback_type not in ('helpful', 'unhelpful'):
        return jsonify({"error": "feedback_type 必须为 helpful 或 unhelpful"}), 400

    try:
        conn = get_db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO feedbacks (message_id, feedback_type, comment) VALUES (?, ?, ?)",
            (message_id, feedback_type, comment)
        )
        conn.commit()
        feedback_id = c.lastrowid
        conn.close()
        return jsonify({"status": "ok", "feedback_id": feedback_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/feedback/stats', methods=['GET'])
def feedback_stats():
    """获取反馈统计信息"""
    try:
        conn = get_db()
        c = conn.cursor()
        total = c.execute("SELECT COUNT(*) as cnt FROM feedbacks").fetchone()['cnt']
        helpful = c.execute(
            "SELECT COUNT(*) as cnt FROM feedbacks WHERE feedback_type = 'helpful'"
        ).fetchone()['cnt']
        unhelpful = c.execute(
            "SELECT COUNT(*) as cnt FROM feedbacks WHERE feedback_type = 'unhelpful'"
        ).fetchone()['cnt']
        conn.close()

        satisfaction_rate = round(helpful / total * 100, 1) if total > 0 else 0

        return jsonify({
            "total": total,
            "helpful": helpful,
            "unhelpful": unhelpful,
            "satisfaction_rate": satisfaction_rate,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============ 知识库管理 API ============

@app.route('/api/knowledge/laws', methods=['GET'])
def list_laws():
    """获取法条列表"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '').strip()
    offset = (page - 1) * per_page

    try:
        conn = get_db()
        c = conn.cursor()

        if search:
            query = """SELECT * FROM laws WHERE law_name LIKE ? OR article_num LIKE ? OR content LIKE ?
                       ORDER BY law_name, article_num LIMIT ? OFFSET ?"""
            rows = c.execute(query, (f'%{search}%', f'%{search}%', f'%{search}%', per_page, offset)).fetchall()
            total = c.execute("SELECT COUNT(*) as cnt FROM laws WHERE law_name LIKE ? OR article_num LIKE ? OR content LIKE ?",
                              (f'%{search}%', f'%{search}%', f'%{search}%')).fetchone()['cnt']
        else:
            rows = c.execute("""SELECT * FROM laws ORDER BY law_name, article_num
                               LIMIT ? OFFSET ?""", (per_page, offset)).fetchall()
            total = c.execute("SELECT COUNT(*) as cnt FROM laws").fetchone()['cnt']

        laws = []
        for row in rows:
            laws.append({
                "id": row['id'],
                "law_name": row['law_name'],
                "article_num": row['article_num'],
                "chapter": row['chapter'] if row['chapter'] else '',
                "content": row['content'],
                "theme": row['theme'] if row['theme'] else '',
            })

        conn.close()
        return jsonify({"laws": laws, "total": total, "page": page, "per_page": per_page})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/knowledge/cases', methods=['GET'])
def list_cases():
    """获取案例列表"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '').strip()
    offset = (page - 1) * per_page

    try:
        conn = get_db()
        c = conn.cursor()

        if search:
            query = """SELECT * FROM cases WHERE title LIKE ? OR case_id LIKE ? OR focus LIKE ?
                       ORDER BY created_at DESC LIMIT ? OFFSET ?"""
            rows = c.execute(query, (f'%{search}%', f'%{search}%', f'%{search}%', per_page, offset)).fetchall()
            total = c.execute("SELECT COUNT(*) as cnt FROM cases WHERE title LIKE ? OR case_id LIKE ? OR focus LIKE ?",
                              (f'%{search}%', f'%{search}%', f'%{search}%')).fetchone()['cnt']
        else:
            rows = c.execute("""SELECT * FROM cases ORDER BY created_at DESC
                               LIMIT ? OFFSET ?""", (per_page, offset)).fetchall()
            total = c.execute("SELECT COUNT(*) as cnt FROM cases").fetchone()['cnt']

        cases = []
        for row in rows:
            cases.append({
                "id": row['id'],
                "title": row['title'],
                "case_id": row['case_id'] if row['case_id'] else '',
                "focus": row['focus'] if row['focus'] else '',
                "reasoning": row['reasoning'] if row['reasoning'] else '',
                "result": row['result'] if row['result'] else '',
                "theme": row['theme'] if row['theme'] else '',
            })

        conn.close()
        return jsonify({"cases": cases, "total": total, "page": page, "per_page": per_page})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/knowledge/stats', methods=['GET'])
def knowledge_stats():
    """获取知识库统计信息"""
    try:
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
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/knowledge/import', methods=['POST'])
def import_knowledge():
    """导入新知识（上传JSON数据）"""
    data = request.get_json(silent=True) or {}
    knowledge_type = data.get('type', '')  # 'law' or 'case'
    items = data.get('items', [])

    if knowledge_type not in ('law', 'case'):
        return jsonify({"error": "type 必须为 law 或 case"}), 400

    if not items or not isinstance(items, list):
        return jsonify({"error": "items 不能为空且必须为数组"}), 400

    try:
        conn = get_db()
        c = conn.cursor()
        imported = 0

        if knowledge_type == 'law':
            for item in items:
                c.execute(
                    """INSERT OR IGNORE INTO laws (law_name, article_num, chapter, content, theme)
                       VALUES (?, ?, ?, ?, ?)""",
                    (item.get('law_name', ''), item.get('article_num', ''),
                     item.get('chapter', ''), item.get('content', ''),
                     item.get('theme', ''))
                )
                imported += 1
        else:
            for item in items:
                c.execute(
                    """INSERT OR IGNORE INTO cases (title, case_id, focus, reasoning, result, theme)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (item.get('title', ''), item.get('case_id', ''),
                     item.get('focus', ''), item.get('reasoning', ''),
                     item.get('result', ''), item.get('theme', ''))
                )
                imported += 1

        conn.commit()
        conn.close()
        return jsonify({"status": "ok", "imported": imported})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/knowledge/<knowledge_type>/<int:record_id>', methods=['DELETE'])
def delete_knowledge(knowledge_type, record_id):
    """删除知识条目"""
    if knowledge_type not in ('law', 'case'):
        return jsonify({"error": "type 必须为 law 或 case"}), 400

    table = 'laws' if knowledge_type == 'law' else 'cases'
    try:
        conn = get_db()
        c = conn.cursor()
        c.execute(f"DELETE FROM {table} WHERE id = ?", (record_id,))
        conn.commit()
        deleted = c.rowcount > 0
        conn.close()
        return jsonify({"status": "deleted" if deleted else "not_found"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============ 静态文件服务 ============
FRONTEND_DIR = os.path.join(BACKEND_DIR, '..', 'frontend')


@app.route('/')
def serve_index():
    """托管前端首页"""
    return send_from_directory(FRONTEND_DIR, 'index.html')


@app.route('/<path:filename>')
def serve_static(filename):
    """托管前端静态资源（CSS, JS）"""
    # 优先从 frontend 目录查找
    filepath = os.path.join(FRONTEND_DIR, filename)
    if os.path.isfile(filepath):
        return send_from_directory(FRONTEND_DIR, filename)
    # 否则返回 404
    return jsonify({"error": "文件不存在"}), 404


@app.errorhandler(404)
def not_found(e):
    # HTML 页面请求返回友好页面，API 请求返回 JSON
    if request.path.startswith('/api'):
        return jsonify({"error": "接口不存在"}), 404
    return jsonify({"error": "页面不存在"}), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({"error": "服务器内部错误"}), 500


# ============ 启动 ============
if __name__ == '__main__':
    print(f"\n{'='*60}")
    print(f"  劳动法 AI 法律助手 - 后端服务")
    print(f"  前端页面: http://localhost:{config.FLASK_PORT}/")
    print(f"  API 接口: http://localhost:{config.FLASK_PORT}/api/chat")
    print(f"")
    print(f"  请用浏览器访问 http://localhost:{config.FLASK_PORT}/")
    print(f"  (不要直接双击 index.html，通过 Flask 访问可避免跨域问题)")
    print(f"{'='*60}\n")
    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=config.FLASK_DEBUG,
    )
