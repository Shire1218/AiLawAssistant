var api = require('../../utils/api.js');

Page({
  data: {
    currentTab: 'laws',
    items: [],
    stats: { law_count: 0, case_count: 0, total: 0 },
    searchText: '',
  },

  onShow: function () {
    this.loadStats();
    this.loadList();
  },

  loadStats: function () {
    var that = this;
    api.getKnowledgeStats().then(function (data) {
      that.setData({ stats: data || {} });
    }).catch(function () {});
  },

  loadList: function () {
    var that = this;
    var tab = that.data.currentTab;
    var search = that.data.searchText || '';
    var endpoint = tab === 'laws' ? '/knowledge/laws' : '/knowledge/cases';

    wx.showLoading({ title: '加载中...' });

    api.request('GET', endpoint + '?search=' + encodeURIComponent(search) + '&per_page=50')
      .then(function (data) {
        wx.hideLoading();
        var items = tab === 'laws' ? (data.laws || []) : (data.cases || []);
        that.setData({ items: items });
      })
      .catch(function () {
        wx.hideLoading();
        that.setData({ items: [] });
      });
  },

  switchTab: function (e) {
    var tab = e.currentTarget.dataset.tab;
    this.setData({ currentTab: tab }, function () {
      this.loadList();
    });
  },

  onSearchInput: function (e) {
    this.setData({ searchText: e.detail.value });
  },

  onSearch: function () {
    this.loadList();
  },

  deleteItem: function (e) {
    var that = this;
    var id = e.currentTarget.dataset.id;
    var type = e.currentTarget.dataset.type;

    wx.showModal({
      title: '确认删除',
      content: '确定要删除这条知识吗？',
      success: function (res) {
        if (res.confirm) {
          wx.showLoading({ title: '删除中...' });
          api.request('DELETE', '/knowledge/' + type + '/' + id)
            .then(function () {
              wx.hideLoading();
              wx.showToast({ title: '已删除', icon: 'success' });
              that.loadStats();
              that.loadList();
            })
            .catch(function () {
              wx.hideLoading();
              wx.showToast({ title: '删除失败', icon: 'none' });
            });
        }
      }
    });
  },
});
