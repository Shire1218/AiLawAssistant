var api = require("../../utils/api.js");

Page({
  data: {
    sessionIdSlice: '',
    username: '',
    stats: { queries: 0, favorites: 0, sessions: 0 },
    kbInfo: { total: '--', laws: '--', cases: '--' },
    llmModel: '--',
  },

  onShow: function () { this.loadProfile(); },

  loadProfile: function () {
    var that = this;
    var app = getApp();
    var sid = app.getSessionId();
    that.setData({ sessionIdSlice: sid.slice(-12) });

    var username = wx.getStorageSync('law_username') || '';
    that.setData({ username: username });

    var favs = wx.getStorageSync('law_favorites') || [];
    that.setData({ 'stats.favorites': favs.length });

    api.healthCheck().then(function (data) {
      if (data.status === 'ok') {
        var kb = data.knowledge_base || {};
        var llm = data.llm || {};
        that.setData({
          kbInfo: {
            total: kb.total || '--',
            laws: kb.by_type ? kb.by_type.law : '--',
            cases: kb.by_type ? kb.by_type.case : '--',
          },
          llmModel: llm.enabled ? llm.model : '未配置',
        });
      }
    }).catch(function () {});

    api.getSessions().then(function (data) {
      var sessions = data.sessions || [];
      var totalQueries = 0;
      sessions.forEach(function (s) { totalQueries += (s.message_count || 0); });
      that.setData({ 'stats.queries': totalQueries, 'stats.sessions': sessions.length });
    }).catch(function () {});
  },

  clearAll: function () {
    var that = this;
    wx.showModal({
      title: '确认清除', content: '将清除所有本地收藏数据，确定继续吗？',
      success: function (res) {
        if (res.confirm) {
          wx.removeStorageSync('law_favorites');
          wx.removeStorageSync('law_session_id');
          that.setData({ 'stats.favorites': 0, 'stats.queries': 0, 'stats.sessions': 0 });
          wx.showToast({ title: '已清除', icon: 'success' });
        }
      }
    });
  },

  doLogout: function () {
    var that = this;
    wx.showModal({
      title: '确认退出', content: '确定要退出登录吗？',
      success: function (res) {
        if (res.confirm) {
          wx.removeStorageSync('law_auth_token');
          wx.removeStorageSync('law_username');
          var app = getApp();
          app.globalData.authToken = '';
          app.globalData.currentUser = null;
          wx.reLaunch({ url: '/pages/login/login' });
        }
      }
    });
  },
});
