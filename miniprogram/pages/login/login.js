var api = require('../../utils/api.js');

Page({
  data: {
    authMode: 'login',
    username: '',
    password: '',
    password2: '',
    errorMsg: '',
    logging: false,
    registering: false,
  },

  switchMode: function (e) {
    var mode = e.currentTarget.dataset.mode;
    this.setData({
      authMode: mode,
      errorMsg: '',
      username: '',
      password: '',
      password2: '',
    });
  },

  onUsernameInput: function (e) {
    this.setData({ username: e.detail.value });
  },

  onPasswordInput: function (e) {
    this.setData({ password: e.detail.value });
  },

  onPassword2Input: function (e) {
    this.setData({ password2: e.detail.value });
  },

  doLogin: function () {
    var that = this;
    var username = that.data.username.trim();
    var password = that.data.password;

    if (!username || !password) {
      that.setData({ errorMsg: '请输入用户名和密码' });
      return;
    }

    that.setData({ logging: true, errorMsg: '' });

    api.request('POST', '/user/login', { username: username, password: password })
      .then(function (data) {
        that.setData({ logging: false });
        wx.setStorageSync('law_auth_token', data.token);
        wx.setStorageSync('law_username', data.username);
        var app = getApp();
        app.globalData.authToken = data.token;
        app.globalData.currentUser = { user_id: data.user_id, username: data.username };
        wx.switchTab({ url: '/pages/chat/chat' });
      })
      .catch(function (err) {
        that.setData({ logging: false });
        var msg = '登录失败';
        if (err && err.message) msg = err.message;
        that.setData({ errorMsg: msg });
      });
  },

  doRegister: function () {
    var that = this;
    var username = that.data.username.trim();
    var password = that.data.password;
    var password2 = that.data.password2;

    if (!username || !password) {
      that.setData({ errorMsg: '请填写用户名和密码' });
      return;
    }

    if (username.length < 2 || username.length > 32) {
      that.setData({ errorMsg: '用户名长度为2-32个字符' });
      return;
    }

    if (password.length < 6 || password.length > 64) {
      that.setData({ errorMsg: '密码长度为6-64个字符' });
      return;
    }

    if (password !== password2) {
      that.setData({ errorMsg: '两次输入的密码不一致' });
      return;
    }

    that.setData({ registering: true, errorMsg: '' });

    api.request('POST', '/user/register', { username: username, password: password })
      .then(function (data) {
        that.setData({ registering: false });
        wx.setStorageSync('law_auth_token', data.token);
        wx.setStorageSync('law_username', data.username);
        var app = getApp();
        app.globalData.authToken = data.token;
        app.globalData.currentUser = { user_id: data.user_id, username: data.username };
        wx.switchTab({ url: '/pages/chat/chat' });
      })
      .catch(function (err) {
        that.setData({ registering: false });
        var msg = '注册失败';
        if (err && err.message) msg = err.message;
        that.setData({ errorMsg: msg });
      });
  },
});
