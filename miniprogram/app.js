/**
 * 劳动法AI助手 — 全局应用入口
 * 后端地址: https://1rnxm08689783.vicp.fun (花生壳内网穿透)
 * 如需切换后端，只需修改本文件的 apiBase 即可
 */
App({
  globalData: {
    apiBase: 'http://localhost:5000/api',
    sessionId: '',
    knowledgeBase: null,
    llmEnabled: false,
    authToken: '',
    currentUser: null,
  },

  onLaunch: function () {
    try {
      var sessionId = wx.getStorageSync('law_session_id');
      if (!sessionId) {
        sessionId = 'sess_' + Date.now();
        wx.setStorageSync('law_session_id', sessionId);
      }
      this.globalData.sessionId = sessionId;

      var token = wx.getStorageSync('law_auth_token');
      var username = wx.getStorageSync('law_username');
      if (token && username) {
        this.globalData.authToken = token;
        this.globalData.currentUser = { username: username };
      }

      var sys = wx.getSystemInfoSync();
      console.log('[App] 启动, sessionId:', sessionId);
      console.log('[App] API:', this.globalData.apiBase);
      console.log('[App] 微信版本:', sys.version, '| 基础库:', sys.SDKVersion,
                   '| 平台:', sys.platform, '| 型号:', sys.model);
    } catch (e) {
      console.error('[App] 启动异常:', e);
    }
  },

  getSessionId: function () {
    return this.globalData.sessionId;
  },

  checkAuth: function () {
    var token = wx.getStorageSync('law_auth_token');
    if (!token) {
      wx.reLaunch({ url: '/pages/login/login' });
      return false;
    }
    return true;
  },
});
