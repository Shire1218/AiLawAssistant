var api = require("../../utils/api.js");

/**
 * 格式化日期为 YYYY-MM-DD HH:mm
 */
function formatTime(dateStr) {
  if (!dateStr) return '';
  try {
    var d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr; // 无法解析则返回原始值
    var year = d.getFullYear();
    var month = ('0' + (d.getMonth() + 1)).slice(-2);
    var day = ('0' + d.getDate()).slice(-2);
    var hour = ('0' + d.getHours()).slice(-2);
    var min = ('0' + d.getMinutes()).slice(-2);
    return year + '-' + month + '-' + day + ' ' + hour + ':' + min;
  } catch (e) {
    return dateStr;
  }
}

/**
 * 截取摘要（前N个字符，去除换行符）
 */
function getSummary(text, maxLen) {
  if (!text) return '';
  var clean = (text + '').replace(/[\r\n]+/g, ' ').trim();
  return clean.length > maxLen ? clean.slice(0, maxLen) + '...' : clean;
}

Page({
  data: { sessions: [] },

  onShow: function () {
    this.loadSessions();
  },

  loadSessions: function () {
    var that = this;
    api.getSessions().then(function (data) {
      // 处理每个session，添加格式化时间和摘要
      var processed = (data.sessions || []).map(function (s) {
        return {
          session_id: s.session_id,
          last_query: s.last_query || '',
          last_answer: s.last_answer || '',
          message_count: s.message_count || 0,
          created_at: s.created_at || '',
          // 格式化的显示时间
          displayTime: formatTime(s.updated_at || s.created_at),
          // 摘要：提问取前20字
          querySummary: getSummary(s.last_query, 20),
        };
      });
      that.setData({ sessions: processed });
    }).catch(function () {
      that.setData({ sessions: [] });
    });
  },

  /**
   * 点击历史记录项 → 跳转到智能问答页查看完整对话
   *
   * 【关键修复】必须在 wx.switchTab 之前设置 __loadSession，
   * 因为 switchTab 的 success 回调晚于目标页的 onShow 触发，
   * 若在回调中才设置会导致 chat.js 的 onShow 读不到该值。
   */
  loadSession: function (e) {
    var sid = e.currentTarget.dataset.sid;
    if (!sid) {
      wx.showToast({ title: '加载失败，缺少会话ID', icon: 'none' });
      return;
    }
    var app = getApp();

    // 1. 先设置会话相关全局变量
    app.globalData.sessionId = sid;
    wx.setStorageSync("law_session_id", sid);

    // 2. 【修复】在 switchTab 之前设置，确保 chat.js onShow 能读到
    app.globalData.__loadSession = sid;

    // 3. 切换到智能问答页
    wx.switchTab({
      url: "/pages/chat/chat",
      fail: function () {
        wx.showToast({ title: '页面切换失败', icon: 'none' });
      }
    });
  },
});
