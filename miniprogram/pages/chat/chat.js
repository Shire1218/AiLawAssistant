var api = require('../../utils/api.js');

Page({
  data: {
    messages: [],
    inputValue: '',
    sending: false,
    viewingSession: false,
    activeSessionId: '',
    connStatus: 'checking',  // checking | ok | fail
    connMsg: '',
    inputExpanded: false,
    chatMode: 'consult',  // consult | expert

    // 全屏编辑弹窗
    showEditor: false,     // 弹窗是否显示
    editorText: '',        // 弹窗内编辑的文本（取消后保留，下次打开自动恢复）
    editorFocus: false,    // 控制弹窗内 textarea 聚焦
  },

  onLoad: function () {
    var app = getApp();
    if (!app.checkAuth()) return;
    this.setData({ activeSessionId: app.getSessionId() });
  },

  checkConnection: function () {
    var that = this;
    var app = getApp();
    that.setData({ connStatus: 'checking' });
    app.checkConnection(function (ok, errMsg) {
      if (ok) {
        var kb = app.globalData.knowledgeBase || {};
        that.setData({
          connStatus: 'ok',
          connMsg: '后端已连接 · ' + (kb.total || '?') + '条法律知识库',
        });
      } else {
        that.setData({
          connStatus: 'fail',
          connMsg: '未连接后端 (' + (errMsg || '网络错误') + ')',
        });
      }
    });
  },

  onShow: function () {
    var app = getApp();
    this.checkConnection();
    if (app.globalData.__loadSession) {
      var sid = app.globalData.__loadSession;
      app.globalData.__loadSession = null;
      this.loadSessionHistory(sid);
    }
  },

  // 切换回答模式
  toggleMode: function () {
    var newMode = this.data.chatMode === 'consult' ? 'expert' : 'consult';
    this.setData({ chatMode: newMode });
    wx.showToast({
      title: newMode === 'expert' ? '已切换为专业模式' : '已切换为咨询模式',
      icon: 'none', duration: 1200
    });
  },

  // 开始新对话（退出历史查看模式）
  newSession: function () {
    var app = getApp();
    if (this.data.messages.length === 0 && !this.data.viewingSession) return;
    wx.showToast({ title: '已新建对话', icon: 'success', duration: 1000 });
    var newSid = 'sess_' + Date.now();
    wx.setStorageSync('law_session_id', newSid);
    app.globalData.sessionId = newSid;
    this.setData({
      messages: [],
      viewingSession: false,
      activeSessionId: newSid,
      inputValue: '',
    });
  },

  loadSessionHistory: function (sid) {
    var that = this;
    var app = getApp();
    // 保存当前活跃会话ID，不影响当前会话
    var currentSid = app.getSessionId();

    wx.showLoading({ title: '加载历史...' });

    api.getHistory(sid).then(function (data) {
      wx.hideLoading();
      var msgs = (data.messages || []).map(function (msg, i) {
        return {
          mid: 'mh_' + sid.slice(-6) + '_' + i,
          role: msg.role,
          content: msg.content,
          paragraphs: msg.role === 'assistant' ? that.parseParagraphs(msg.content) : [],
          sources: msg.sources || [],
          disclaimer: '',
        };
      });

      that.setData({
        messages: msgs,
        viewingSession: true,
        activeSessionId: sid,
      });

      // 恢复原来的活跃会话ID
      app.globalData.sessionId = currentSid;
      wx.setStorageSync('law_session_id', currentSid);
    }).catch(function () {
      wx.hideLoading();
      wx.showToast({ title: '加载失败', icon: 'none' });
    });
  },

  quickAsk: function (e) {
    this.setData({ inputValue: e.currentTarget.dataset.q });
    this.sendMessage();
  },

  // ==================== 底部输入栏 & 全屏编辑弹窗 ====================

  /**
   * 点击底部输入栏 → 打开全屏编辑弹窗
   * - 若 editorText 有残留（上次取消保留的），沿用 editorText
   * - 否则从 inputValue 同步（如快捷问题预填的内容）
   * - 弹窗打开 300ms 后自动聚焦 textarea 弹出键盘
   */
  openEditor: function () {
    var text = this.data.editorText;
    if (!text) {
      text = this.data.inputValue || '';
    }
    this.setData({ showEditor: true, editorText: text, editorFocus: false },
      // setData 回调：延时聚焦保证 textarea 已渲染
      function () {
        var that = this;
        setTimeout(function () {
          that.setData({ editorFocus: true });
        }, 350);
      }
    );
  },

  /**
   * 点击取消 / 点击遮罩 → 关闭弹窗，保留 editorText 以便下次恢复
   */
  cancelEditor: function () {
    this.setData({ showEditor: false, editorFocus: false });
    // editorText 不清空，下次 openEditor 自动恢复
  },

  /**
   * 阻止点击弹窗面板时冒泡到遮罩层
   */
  stopEditorBubble: function () {},

  /**
   * 弹窗内 textarea 输入事件
   */
  onEditorInput: function (e) {
    this.setData({ editorText: e.detail.value });
  },

  /**
   * 点击弹窗右上角"发送"按钮 →
   *   将 editorText 提交到 inputValue，关闭弹窗，清空 editorText，发送消息
   */
  sendFromEditor: function () {
    var text = (this.data.editorText || '').trim();
    if (!text) return; // 空内容不发送

    this.setData({
      inputValue: text,
      editorText: '',      // 清空，下次打开从 inputValue 重新同步
      showEditor: false,
      editorFocus: false,
    }, function () {
      // 数据更新完后再发送
      this.sendMessage();
    });
  },

  /**
   * 底部栏右侧发送按钮 — 直接发送当前 inputValue
   * （适用于快捷问题等已预填 inputValue 的场景）
   */
  sendMainBar: function () {
    var query = (this.data.inputValue || '').trim();
    if (!query) return;
    this.sendMessage();
  },

  // ==================== 原发送逻辑 ====================

  onInput: function (e) {
    this.setData({ inputValue: e.detail.value });
  },

  sendMessage: function () {
    var that = this;
    var query = that.data.inputValue.trim();
    if (!query || that.data.sending) return;

    // 如果正在查看历史，先切回新会话
    if (that.data.viewingSession) {
      that.newSession();
    }

    var midCounter = Date.now();
    var messages = that.data.messages.slice();
    messages.push({ mid: 'mu_' + (++midCounter), role: 'user', content: query });

    var isMultiTurn = that.data.messages.filter(function(m) { return m.role === 'user'; }).length > 0;
    var loadingText = isMultiTurn ? '💡 追问模式：正在结合上下文检索相关法律依据...' : '正在为您查询法律依据...';
    messages.push({ mid: 'ml_' + (++midCounter), role: 'loading', content: '', loadingText: loadingText });
    that.setData({ messages: messages, inputValue: '', sending: true });

    var activeSid = that.data.activeSessionId;
    var mode = that.data.chatMode;

    api.sendChat(query, activeSid, mode).then(function (result) {
      console.log('[Chat] 收到回答, 优化后查询:', result.optimized_query);
      var paragraphs = that.parseParagraphs(result.answer);
      var sources = result.sources || [];
      var disclaimer = result.disclaimer || '';
      var messageId = result.message_id || '';
      messages.pop();
      messages.push({
        mid: 'ma_' + (++midCounter), role: 'assistant', content: result.answer,
        paragraphs: paragraphs, sources: sources, disclaimer: disclaimer,
        messageId: messageId, feedback: '',
      });
      that.setData({ messages: messages, sending: false });
    }).catch(function (err) {
      console.error('[Chat] API失败:', err);
      var app = getApp();

      // 根据错误类型给出不同的提示
      var errMsg = '网络连接失败';
      if (err && err.message) {
        errMsg = err.message;
      } else if (err && err.errMsg) {
        errMsg = err.errMsg;
      }

      // 常见错误快速定位提示
      var detailInfo = app.globalData.apiBase || '未配置';
      var tips = '';
      if (errMsg.indexOf('url not in domain list') > -1 || errMsg.indexOf('not in') > -1) {
        tips = '\n请确保域名已加入微信后台的request合法域名白名单';
      } else if (errMsg.indexOf('timeout') > -1 || errMsg.indexOf('超时') > -1) {
        tips = '\n请确认后端服务是否正常运行';
      } else if (errMsg.indexOf('fail') > -1) {
        tips = '\n请检查网络连接和防火墙设置';
      }

      wx.showToast({
        title: detailInfo + tips,
        icon: 'none', duration: 5000
      });
      messages.pop();
      messages.push({
        mid: 'me_' + Date.now(), role: 'assistant',
        content: '抱歉，服务暂不可用。请确认后端已启动。',
        paragraphs: [], sources: [], disclaimer: '',
      });
      that.setData({ messages: messages, sending: false });
    });
  },

  parseParagraphs: function (text) {
    if (!text) return [];
    // 解码 LLM 可能输出的 HTML 实体（如 &#10; → 换行）
    text = text
      .replace(/&#10;/g, '\n')
      .replace(/&#13;/g, '')
      .replace(/&#(\d+);/g, function (match, dec) {
        return String.fromCharCode(parseInt(dec, 10));
      })
      .replace(/&amp;/g, '&')
      .replace(/&lt;/g, '<')
      .replace(/&gt;/g, '>')
      .replace(/&quot;/g, '"');
    // 【修复2】按行分割，每行扁平化为 text/bold/newline 类型条目
    //   WXML模板检查 p.type === 'text'/'bold'/'newline'
    //   之前的 type:'line'+segments 嵌套结构与WXML不匹配，导致文字无法渲染
    var result = [];
    var lines = text.split('\n');
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i];
      if (!line.trim()) {
        // 空行 → newline 类型（WXML 渲染为换行）
        result.push({ type: 'newline' });
        continue;
      }
      // 解析行内 **加粗** 标记，每个片段输出为独立条目
      var boldPattern = /\*\*(.+?)\*\*/g;
      var lastIdx = 0;
      var match;
      while ((match = boldPattern.exec(line)) !== null) {
        if (match.index > lastIdx) {
          result.push({ type: 'text', text: line.slice(lastIdx, match.index) });
        }
        result.push({ type: 'bold', text: match[1] });
        lastIdx = boldPattern.lastIndex;
      }
      if (lastIdx < line.length) {
        result.push({ type: 'text', text: line.slice(lastIdx) });
      }
    }
    return result;
  },

  // 扩大输入
  openExpandInput: function () {
    this.setData({ inputExpanded: true });
  },
  closeExpandInput: function () {
    this.setData({ inputExpanded: false });
  },
  onExpandInput: function (e) {
    this.setData({ inputValue: e.detail.value });
  },
  sendFromExpand: function () {
    this.setData({ inputExpanded: false });
    this.sendMessage();
  },

  copyAnswer: function (e) {
    var idx = parseInt(e.currentTarget.dataset.idx);
    if (isNaN(idx)) return;
    var msg = this.data.messages[idx];
    if (!msg || !msg.content) return;
    wx.setClipboardData({
      data: (msg.content || '').split('---')[0].trim(),
      success: function () { wx.showToast({ title: '已复制', icon: 'success' }); }
    });
  },

  favoriteAnswer: function (e) {
    var that = this;
    wx.showToast({ title: '收藏中...', icon: 'loading', duration: 500 });
    var idx = parseInt(e.currentTarget.dataset.idx);
    if (isNaN(idx)) { wx.showToast({ title: '操作失败', icon: 'none' }); return; }
    var msg = that.data.messages[idx];
    console.log('[Fav] idx=' + idx + ' role=' + (msg ? msg.role : 'null'));
    if (!msg || msg.role !== 'assistant') { wx.showToast({ title: '无法收藏', icon: 'none' }); return; }
    var favs = wx.getStorageSync('law_favorites') || [];
    var lastQuery = '';
    for (var i = idx - 1; i >= 0; i--) {
      if (that.data.messages[i] && that.data.messages[i].role === 'user') {
        lastQuery = that.data.messages[i].content; break;
      }
    }
    var tag = '默认';
    var text = msg.content || '';
    if (text.indexOf('工资') > -1 || text.indexOf('薪酬') > -1) tag = '工资报酬';
    else if (text.indexOf('解除') > -1 || text.indexOf('开除') > -1) tag = '合同解除';
    else if (text.indexOf('工伤') > -1) tag = '工伤保险';
    else if (text.indexOf('加班') > -1) tag = '加班工资';
    else if (text.indexOf('试用期') > -1) tag = '试用期';
    else if (text.indexOf('经济补偿') > -1 || text.indexOf('赔偿') > -1) tag = '经济补偿';
    favs.unshift({ query: lastQuery, answer: msg.content, tag: tag, time: new Date().toLocaleString('zh-CN') });
    wx.setStorageSync('law_favorites', favs);
    console.log('[Fav] saved, total=' + favs.length);
    wx.showToast({ title: '已收藏', icon: 'success' });
  },

  submitFeedback: function (e) {
    var that = this;
    var idx = parseInt(e.currentTarget.dataset.idx);
    var feedbackType = e.currentTarget.dataset.type;
    if (isNaN(idx)) return;

    var messages = that.data.messages.slice();
    var msg = messages[idx];
    if (!msg || msg.feedback) return;

    msg.feedback = feedbackType;
    that.setData({ messages: messages });

    var api = require('../../utils/api.js');
    if (msg.messageId) {
      api.submitFeedback(msg.messageId, feedbackType).catch(function () {});
    }
  },
});
