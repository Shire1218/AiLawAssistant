/**
 * 劳动法 AI 法律助手 - 前端交互脚本
 * 功能：用户认证、智能问答、历史记录、收藏管理、一键复制
 */
const API_BASE = '/api';
let sessionId = localStorage.getItem('law_session_id') || ('sess_' + Date.now());
let authToken = localStorage.getItem('law_auth_token') || '';
let currentUser = null;

// ==================== 初始化 ====================
document.addEventListener('DOMContentLoaded', () => {
    initAuth();
});

// ==================== 用户认证 ====================
function initAuth() {
    const authPage = document.getElementById('auth-page');
    const mainApp = document.getElementById('main-app');

    if (!authPage || !mainApp) return;

    // 登录/注册 Tab 切换
    document.querySelectorAll('.auth-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const target = tab.dataset.auth;
            document.querySelectorAll('.auth-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.auth-form').forEach(f => f.classList.remove('active'));
            tab.classList.add('active');
            document.getElementById(target + '-form').classList.add('active');
            clearAuthErrors();
        });
    });

    // 登录按钮
    const loginBtn = document.getElementById('login-btn');
    if (loginBtn) {
        loginBtn.addEventListener('click', handleLogin);
    }

    // 注册按钮
    const registerBtn = document.getElementById('register-btn');
    if (registerBtn) {
        registerBtn.addEventListener('click', handleRegister);
    }

    // 回车登录
    const loginPassword = document.getElementById('login-password');
    if (loginPassword) {
        loginPassword.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') handleLogin();
        });
    }

    // 回车注册
    const registerPassword2 = document.getElementById('register-password2');
    if (registerPassword2) {
        registerPassword2.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') handleRegister();
        });
    }

    // 退出登录按钮
    const logoutBtn = document.getElementById('logout-btn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', handleLogout);
    }

    // 检查是否已登录
    if (authToken) {
        verifyToken();
    } else {
        showAuthPage();
    }
}

function handleLogin() {
    const username = document.getElementById('login-username').value.trim();
    const password = document.getElementById('login-password').value;
    const errorEl = document.getElementById('login-error');

    if (!username || !password) {
        showAuthError(errorEl, '请输入用户名和密码');
        return;
    }

    fetch(`${API_BASE}/user/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
    })
    .then(r => r.json())
    .then(data => {
        if (data.error) {
            showAuthError(errorEl, data.error);
            return;
        }
        authToken = data.token;
        currentUser = { user_id: data.user_id, username: data.username };
        localStorage.setItem('law_auth_token', authToken);
        localStorage.setItem('law_username', data.username);
        showMainApp();
    })
    .catch(err => {
        showAuthError(errorEl, '网络错误，请稍后重试');
    });
}

function handleRegister() {
    const username = document.getElementById('register-username').value.trim();
    const password = document.getElementById('register-password').value;
    const password2 = document.getElementById('register-password2').value;
    const errorEl = document.getElementById('register-error');

    if (!username || !password) {
        showAuthError(errorEl, '请填写用户名和密码');
        return;
    }

    if (username.length < 2 || username.length > 32) {
        showAuthError(errorEl, '用户名长度为2-32个字符');
        return;
    }

    if (password.length < 6 || password.length > 64) {
        showAuthError(errorEl, '密码长度为6-64个字符');
        return;
    }

    if (password !== password2) {
        showAuthError(errorEl, '两次输入的密码不一致');
        return;
    }

    fetch(`${API_BASE}/user/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
    })
    .then(r => r.json())
    .then(data => {
        if (data.error) {
            showAuthError(errorEl, data.error);
            return;
        }
        authToken = data.token;
        currentUser = { user_id: data.user_id, username: data.username };
        localStorage.setItem('law_auth_token', authToken);
        localStorage.setItem('law_username', data.username);
        showMainApp();
    })
    .catch(err => {
        showAuthError(errorEl, '网络错误，请稍后重试');
    });
}

function handleLogout() {
    fetch(`${API_BASE}/user/logout`, { method: 'POST' }).catch(() => {});
    authToken = '';
    currentUser = null;
    localStorage.removeItem('law_auth_token');
    localStorage.removeItem('law_username');
    showAuthPage();
}

function verifyToken() {
    fetch(`${API_BASE}/user/info`, {
        headers: { 'Authorization': `Bearer ${authToken}` },
    })
    .then(r => {
        if (!r.ok) throw new Error('token invalid');
        return r.json();
    })
    .then(data => {
        currentUser = { user_id: data.user_id, username: data.username };
        showMainApp();
    })
    .catch(() => {
        authToken = '';
        currentUser = null;
        localStorage.removeItem('law_auth_token');
        localStorage.removeItem('law_username');
        showAuthPage();
    });
}

function showAuthPage() {
    document.getElementById('auth-page').style.display = 'flex';
    document.getElementById('main-app').style.display = 'none';
}

function showMainApp() {
    document.getElementById('auth-page').style.display = 'none';
    document.getElementById('main-app').style.display = 'flex';

    const userDisplay = document.getElementById('user-display');
    if (userDisplay && currentUser) {
        userDisplay.textContent = `👤 ${currentUser.username}`;
    }

    initTabs();
    initChat();
    checkApiHealth();
}

function showAuthError(el, msg) {
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
}

function clearAuthErrors() {
    document.querySelectorAll('.auth-error').forEach(el => {
        el.textContent = '';
        el.classList.remove('show');
    });
}

// ==================== API 请求辅助（携带 token） ====================
function authHeaders() {
    const headers = {};
    if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
    }
    return headers;
}

// ==================== 健康检查 ====================
function checkApiHealth() {
    fetch(`${API_BASE}/health`)
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') {
                const kb = data.knowledge_base || {};
                const statusEl = document.getElementById('model-status');
                if (data.llm && data.llm.enabled) {
                    statusEl.textContent = `DeepSeek AI · RAG增强检索 · ${kb.total || 262}条知识`;
                    statusEl.style.color = '#a5f3fc';
                } else {
                    statusEl.textContent = `RAG检索模式 · ${kb.total || 262}条知识`;
                }
            }
        })
        .catch(() => {
            setTimeout(checkApiHealth, 3000);
        });
}

// ==================== Tab 切换 ====================
function initTabs() {
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => {
            const targetTab = tab.dataset.tab;

            document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));

            tab.classList.add('active');
            document.getElementById(targetTab + '-panel').classList.add('active');

            if (targetTab === 'history') loadHistory();
            if (targetTab === 'favorites') loadFavorites();
            if (targetTab === 'knowledge') initKnowledgePanel();
        });
    });
}

// ==================== 智能问答 ====================
function initChat() {
    const sendBtn = document.getElementById('send-btn');
    const input = document.getElementById('user-input');

    sendBtn.addEventListener('click', sendMessage);
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    document.querySelectorAll('.quick-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            input.value = btn.dataset.q;
            sendMessage();
        });
    });
}

async function sendMessage() {
    const input = document.getElementById('user-input');
    const sendBtn = document.getElementById('send-btn');
    const query = input.value.trim();

    if (!query) return;

    const welcome = document.querySelector('.welcome');
    if (welcome) welcome.remove();

    appendMessage('user', query);
    input.value = '';
    input.style.height = 'auto';
    sendBtn.disabled = true;

    // 判断是否为多轮对话（当前会话已有消息）
    const existingMessages = document.querySelectorAll('.message.user');
    const isMultiTurn = existingMessages.length > 1;

    // 根据是否多轮对话显示不同提示
    const loadingMsg = isMultiTurn
        ? '💡 追问模式：正在结合上下文检索相关法律依据...'
        : '正在检索相关法律依据，请稍候...';
    const loadingEl = appendMessage('loading', loadingMsg);

    try {
        const resp = await fetch(`${API_BASE}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', ...authHeaders() },
            body: JSON.stringify({
                query: query,
                session_id: sessionId,
            }),
        });

        if (!resp.ok) {
            const errData = await resp.json().catch(() => ({}));
            throw new Error(errData.error || `服务器错误 (${resp.status})`);
        }

        const data = await resp.json();
        loadingEl.remove();

        let html = buildAnswerHTML(data.answer);

        if (data.sources && data.sources.length > 0) {
            html += '<div class="sources-box"><div class="src-title">参考法律依据：</div>';
            data.sources.forEach(s => {
                const badgeClass = s.type === 'law' ? 'law' : 'case';
                const badgeText = s.type === 'law' ? '法条' : '案例';
                html += `<div class="src-item">
                    <span class="src-badge ${badgeClass}">${badgeText}</span>
                    ${s.source} ${s.article}
                </div>`;
            });
            html += '</div>';
        }

        if (data.disclaimer) {
            html += `<div class="disclaimer">${data.disclaimer}</div>`;
        }

        html += `<div class="msg-actions">
            <button onclick="copyAnswer(this)" title="一键复制回答">复制</button>
            <button onclick="favoriteAnswer(this)" title="收藏此回答">收藏</button>
            <div class="feedback-group">
                <span class="feedback-label">这个回答有帮助吗？</span>
                <button class="feedback-btn helpful" onclick="submitFeedback(this, 'helpful')" title="有帮助">👍 有帮助</button>
                <button class="feedback-btn unhelpful" onclick="submitFeedback(this, 'unhelpful')" title="无帮助">👎 无帮助</button>
            </div>
        </div>`;

        const msgDiv = appendMessage('assistant', html, true);
        if (data.message_id) {
            msgDiv.dataset.messageId = data.message_id;
        }
    } catch (err) {
        loadingEl.remove();
        appendMessage('assistant',
            `<span style="color:var(--danger)">抱歉，服务暂时不可用：${err.message}</span>`,
            true
        );
    } finally {
        sendBtn.disabled = false;
        input.focus();
    }
}

function appendMessage(role, content, isHtml = false) {
    const container = document.getElementById('chat-messages');
    const div = document.createElement('div');
    div.className = `message ${role}`;
    if (isHtml) {
        div.innerHTML = content;
    } else {
        div.textContent = content;
    }
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
    return div;
}

function buildAnswerHTML(answer) {
    let decoded = answer
        .replace(/&#10;/g, '\n')
        .replace(/&#13;/g, '')
        .replace(/&#(\d+);/g, function (match, dec) {
            return String.fromCharCode(parseInt(dec, 10));
        })
        .replace(/&amp;/g, '&')
        .replace(/&lt;/g, '<')
        .replace(/&gt;/g, '>')
        .replace(/&quot;/g, '"');

    let mainAnswer = decoded;
    let disclaimerPart = '';
    const sepIdx = decoded.indexOf('\n---\n');
    if (sepIdx > -1) {
        mainAnswer = decoded.substring(0, sepIdx);
        disclaimerPart = decoded.substring(sepIdx);
    }

    let html = mainAnswer
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/\n\n+/g, '</p><p>')
        .replace(/\n/g, '<br>');

    html = '<p>' + html + '</p>';

    if (disclaimerPart) {
        html += disclaimerPart
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/\n/g, '<br>');
    }

    html = '<div class="answer-text">' + html + '</div>';
    html = html.replace(/<p><\/p>/g, '');
    return html;
}

// ==================== 复制功能 ====================
function copyAnswer(btn) {
    const msgDiv = btn.closest('.message');
    const answerDiv = msgDiv.querySelector('.answer-text');
    if (!answerDiv) return;

    const text = answerDiv.innerText;

    if (navigator.clipboard) {
        navigator.clipboard.writeText(text).then(() => {
            showToast(btn, '已复制');
        }).catch(() => {
            fallbackCopy(text);
            showToast(btn, '已复制');
        });
    } else {
        fallbackCopy(text);
        showToast(btn, '已复制');
    }
}

function fallbackCopy(text) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.cssText = 'position:fixed;left:-9999px';
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    document.body.removeChild(ta);
}

function showToast(btn, msg) {
    const orig = btn.textContent;
    btn.textContent = msg;
    btn.style.color = 'var(--success)';
    setTimeout(() => {
        btn.textContent = orig;
        btn.style.color = '';
    }, 1500);
}

// ==================== 收藏功能 ====================
function favoriteAnswer(btn) {
    const msgDiv = btn.closest('.message');
    const answerDiv = msgDiv.querySelector('.answer-text');
    const sourcesBox = msgDiv.querySelector('.sources-box');

    if (!answerDiv) return;

    const tag = prompt('请输入收藏标签（如：工资、合同解除、工伤保险）', '默认');
    if (tag === null) return;

    const answer = answerDiv.innerText;
    const sources = sourcesBox ? sourcesBox.innerText : '';

    const favData = {
        query: getLastQuery(),
        answer: answer,
        tag: tag || '默认',
        time: new Date().toLocaleString('zh-CN'),
    };

    let favs = JSON.parse(localStorage.getItem('law_favorites') || '[]');
    favs.unshift(favData);
    localStorage.setItem('law_favorites', JSON.stringify(favs));

    showToast(btn, '已收藏');
}

function getLastQuery() {
    const msgs = document.querySelectorAll('.message.user');
    if (msgs.length > 0) {
        return msgs[msgs.length - 1].textContent;
    }
    return '';
}

// ==================== 历史记录 ====================
async function loadHistory() {
    const list = document.getElementById('history-list');
    list.innerHTML = '<div class="empty-state">加载中...</div>';

    try {
        const resp = await fetch(`${API_BASE}/sessions`, {
            headers: authHeaders(),
        });
        if (!resp.ok) throw new Error('Failed');
        const data = await resp.json();

        if (!data.sessions || data.sessions.length === 0) {
            list.innerHTML = '<div class="empty-state">暂无咨询记录</div>';
            return;
        }

        list.innerHTML = data.sessions.map(s => `
            <div class="history-item" onclick="loadSession('${s.session_id}')">
                <div class="hi-query">${escapeHtml(s.last_query || '(无内容)')}</div>
                <div class="hi-time">${s.message_count} 条消息 · ${s.created_at}</div>
            </div>
        `).join('');
    } catch {
        const localHistory = JSON.parse(localStorage.getItem('law_history') || '[]');
        if (localHistory.length === 0) {
            list.innerHTML = '<div class="empty-state">暂无咨询记录</div>';
            return;
        }
        list.innerHTML = localHistory.map((h, i) => `
            <div class="history-item">
                <div class="hi-query">${escapeHtml(h.query || '')}</div>
                <div class="hi-time">${h.time || ''}</div>
            </div>
        `).join('');
    }
}

async function loadSession(sid) {
    sessionId = sid;
    localStorage.setItem('law_session_id', sid);

    document.querySelector('[data-tab="chat"]').click();
    const msgContainer = document.getElementById('chat-messages');
    const welcome = msgContainer.querySelector('.welcome');
    if (welcome) welcome.remove();

    try {
        const resp = await fetch(`${API_BASE}/history/${sid}`, {
            headers: authHeaders(),
        });
        if (!resp.ok) throw new Error('Failed');
        const data = await resp.json();

        msgContainer.innerHTML = '';
        for (const msg of data.messages || []) {
            if (msg.role === 'user') {
                appendMessage('user', msg.content);
            } else {
                let html = buildAnswerHTML(msg.content);
                if (msg.sources && msg.sources.length > 0) {
                    html += '<div class="sources-box"><div class="src-title">参考依据：</div>';
                    msg.sources.forEach(s => {
                        html += `<div class="src-item">${s.source} ${s.article}</div>`;
                    });
                    html += '</div>';
                }
                html += '<div class="msg-actions"><button onclick="copyAnswer(this)">复制</button></div>';
                appendMessage('assistant', html, true);
            }
        }
    } catch {
        msgContainer.innerHTML = '<div class="empty-state">无法加载该会话</div>';
    }
}

// ==================== 收藏列表 ====================
function loadFavorites() {
    const list = document.getElementById('favorites-list');
    const tagFilter = document.getElementById('tag-filter');
    const filterTag = tagFilter.value.trim();

    const favs = JSON.parse(localStorage.getItem('law_favorites') || '[]');
    const filtered = filterTag ? favs.filter(f => f.tag === filterTag) : favs;

    if (filtered.length === 0) {
        list.innerHTML = '<div class="empty-state">暂无收藏记录</div>';
        return;
    }

    list.innerHTML = filtered.map((f, i) => `
        <div class="fav-item">
            <div class="fav-tag">${escapeHtml(f.tag || '默认')}</div>
            <div style="font-weight:500;margin:4px 0">${escapeHtml(f.query || '')}</div>
            <div class="hi-answer">${escapeHtml((f.answer || '').substring(0, 150))}</div>
            <div class="hi-time" style="margin-top:4px">${f.time || ''}</div>
            <div class="msg-actions" style="margin-top:6px">
                <button onclick="copyFavorite(${i})">复制</button>
                <button onclick="removeFavorite(${i})" style="color:var(--danger);border-color:var(--danger)">删除</button>
            </div>
        </div>
    `).join('');

    tagFilter.removeEventListener('input', loadFavorites);
    tagFilter.addEventListener('input', loadFavorites);
}

function copyFavorite(index) {
    const filterTag = document.getElementById('tag-filter').value.trim();
    const favs = JSON.parse(localStorage.getItem('law_favorites') || '[]');
    const filtered = filterTag ? favs.filter(f => f.tag === filterTag) : favs;
    const fav = filtered[index];
    if (fav && navigator.clipboard) {
        navigator.clipboard.writeText(fav.answer).catch(() => fallbackCopy(fav.answer));
    }
}

function removeFavorite(index) {
    const filterTag = document.getElementById('tag-filter').value.trim();
    let favs = JSON.parse(localStorage.getItem('law_favorites') || '[]');

    if (filterTag) {
        const target = favs.filter(f => f.tag === filterTag)[index];
        favs = favs.filter(f => f !== target);
    } else {
        favs.splice(index, 1);
    }

    localStorage.setItem('law_favorites', JSON.stringify(favs));
    loadFavorites();
}

// ==================== 反馈功能 ====================
function submitFeedback(btn, feedbackType) {
    const msgDiv = btn.closest('.message');
    const messageId = msgDiv ? msgDiv.dataset.messageId : null;
    if (!messageId) return;

    const feedbackBtns = msgDiv.querySelectorAll('.feedback-btn');
    feedbackBtns.forEach(b => {
        b.disabled = true;
        b.style.opacity = '0.4';
    });

    if (feedbackType === 'helpful') {
        btn.style.opacity = '1';
        btn.style.background = 'var(--success)';
        btn.style.color = '#fff';
        btn.style.borderColor = 'var(--success)';
    } else {
        btn.style.opacity = '1';
        btn.style.background = 'var(--warning)';
        btn.style.color = '#fff';
        btn.style.borderColor = 'var(--warning)';
    }

    fetch(`${API_BASE}/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({
            message_id: parseInt(messageId),
            feedback_type: feedbackType,
        }),
    }).catch(() => {});
}

// ==================== 知识库管理 ====================
let currentKnowledgeTab = 'laws';
let knowledgeSearchTimer = null;

function loadKnowledgeStats() {
    fetch(`${API_BASE}/knowledge/stats`, { headers: authHeaders() })
        .then(r => r.json())
        .then(data => {
            document.getElementById('stat-law-count').textContent = data.law_count || 0;
            document.getElementById('stat-case-count').textContent = data.case_count || 0;
            document.getElementById('stat-total-count').textContent = data.total || 0;
        })
        .catch(() => {
            document.getElementById('stat-law-count').textContent = '-';
            document.getElementById('stat-case-count').textContent = '-';
            document.getElementById('stat-total-count').textContent = '-';
        });
}

function loadKnowledgeList() {
    const list = document.getElementById('knowledge-list');
    const searchInput = document.getElementById('knowledge-search');
    const search = searchInput ? searchInput.value.trim() : '';
    const endpoint = currentKnowledgeTab === 'laws' ? '/knowledge/laws' : '/knowledge/cases';

    list.innerHTML = '<div class="empty-state">加载中...</div>';

    fetch(`${API_BASE}${endpoint}?search=${encodeURIComponent(search)}&per_page=50`, { headers: authHeaders() })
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
                            <button class="ki-delete-btn" onclick="deleteKnowledge('law', ${item.id})" title="删除">删除</button>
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
                            <button class="ki-delete-btn" onclick="deleteKnowledge('case', ${item.id})" title="删除">删除</button>
                        </div>
                        <div class="ki-case-id">${escapeHtml(item.case_id || '')}</div>
                        ${item.focus ? `<div class="ki-focus">争议焦点：${escapeHtml(item.focus).substring(0, 100)}</div>` : ''}
                        <div class="ki-content">${escapeHtml(item.reasoning || '').substring(0, 200)}${(item.reasoning || '').length > 200 ? '...' : ''}</div>
                    </div>
                `).join('');
            }
        })
        .catch(() => {
            list.innerHTML = '<div class="empty-state">加载失败</div>';
        });
}

function deleteKnowledge(type, id) {
    if (!confirm('确定要删除这条知识吗？')) return;
    fetch(`${API_BASE}/api/knowledge/${type}/${id}`, {
        method: 'DELETE',
        headers: authHeaders(),
    })
    .then(r => r.json())
    .then(() => {
        loadKnowledgeList();
        loadKnowledgeStats();
    })
    .catch(() => alert('删除失败'));
}

function initKnowledgePanel() {
    loadKnowledgeStats();
    loadKnowledgeList();

    document.querySelectorAll('.knowledge-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.knowledge-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            currentKnowledgeTab = tab.dataset.ktab;
            loadKnowledgeList();
        });
    });

    const searchInput = document.getElementById('knowledge-search');
    if (searchInput) {
        searchInput.addEventListener('input', () => {
            clearTimeout(knowledgeSearchTimer);
            knowledgeSearchTimer = setTimeout(loadKnowledgeList, 300);
        });
    }

    const importBtn = document.getElementById('knowledge-import-btn');
    if (importBtn) {
        importBtn.addEventListener('click', () => {
            alert('导入功能：请将 JSON 数据通过后端 API 导入。\n\n示例：\nPOST /api/knowledge/import\n{\n  "type": "law",\n  "items": [...]\n}');
        });
    }
}

// ==================== 工具函数 ====================
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
