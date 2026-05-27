// ============ API 请求封装 ============
// 后端地址已替换为花生壳公网HTTPS地址
// 地址优先级: app.globalData.apiBase > 本地缓存(api_base) > 公网默认值
// 如需切换后端: 修改 miniprogram/app.js 的 apiBase 即可
function getApiBase() {
  try {
    var app = getApp();
    if (app && app.globalData && app.globalData.apiBase) return app.globalData.apiBase;
  } catch (e) {}
  var cached = wx.getStorageSync('api_base');
  if (cached) return cached;
  // 【已修改】局域网IP → 花生壳公网HTTPS地址
  return "http://localhost:5000/api";
}

/**
 * 统一网络请求封装
 *   自动拼接 apiBase + path → 完整URL
 *   统一错误处理：网络故障 / 服务端错误 / 超时
 */
function request(method, path, data) {
  data = data || {};
  return new Promise(function (resolve, reject) {
    var url = getApiBase() + path;
    console.log("[API] " + method + " " + url, data);

    var headers = { "Content-Type": "application/json" };
    try {
      var token = wx.getStorageSync('law_auth_token');
      if (token) headers['Authorization'] = 'Bearer ' + token;
    } catch (e) {}

    wx.request({
      url: url,
      method: method,
      data: data,
      header: headers,
      timeout: 100000,
      success: function (res) {
        console.log("[API] " + method + " " + path + " -> " + res.statusCode);
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data);
        } else if (res.statusCode === 401) {
          try {
            wx.removeStorageSync('law_auth_token');
            wx.removeStorageSync('law_username');
            wx.reLaunch({ url: '/pages/login/login' });
          } catch (e) {}
          reject({ statusCode: 401, message: '登录已过期，请重新登录' });
        } else {
          console.error("[API] Error:", res.data);
          var errMsg = '请求失败(' + res.statusCode + ')';
          if (res.data && res.data.error) errMsg = res.data.error;
          else if (res.data && res.data.message) errMsg = res.data.message;
          reject({ statusCode: res.statusCode, message: errMsg, data: res.data });
        }
      },
      fail: function (err) {
        console.error("[API] 网络错误:", err);
        var friendlyMsg = '网络连接失败，请检查您的网络';
        if (err.errMsg) {
          if (err.errMsg.indexOf('timeout') > -1) {
            friendlyMsg = '请求超时，请稍后重试';
          } else if (err.errMsg.indexOf('fail') > -1) {
            friendlyMsg = '网络连接失败，请检查您的网络';
          }
        }
        reject({ message: friendlyMsg, original: err });
      }
    });
  });
}

function sendChat(query, sessionId, mode) {
  if (!sessionId) {
    try { sessionId = getApp().getSessionId(); } catch(e) {}
    if (!sessionId) sessionId = wx.getStorageSync("law_session_id") || ("sess_" + Date.now());
  }
  var data = { query: query, session_id: sessionId };
  if (mode) data.mode = mode;
  return request("POST", "/chat", data);
}

function getHistory(sessionId) {
  return request("GET", "/history/" + sessionId);
}

function getSessions() {
  return request("GET", "/sessions");
}

function healthCheck() {
  return request("GET", "/health");
}

function submitFeedback(messageId, feedbackType, comment) {
  return request("POST", "/feedback", {
    message_id: messageId,
    feedback_type: feedbackType,
    comment: comment || ''
  });
}

function getKnowledgeStats() {
  return request("GET", "/knowledge/stats");
}

module.exports = { sendChat: sendChat, getHistory: getHistory, getSessions: getSessions, healthCheck: healthCheck, submitFeedback: submitFeedback, getKnowledgeStats: getKnowledgeStats, request: request };
