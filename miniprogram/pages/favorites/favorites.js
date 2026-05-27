/**
 * 收藏页 — 支持 Markdown 渲染，提升阅读体验
 */

/**
 * 格式化时间显示为 YYYY-MM-DD
 */
function formatDate(dateStr) {
  if (!dateStr) return '';
  try {
    // 微信返回格式: "2025/1/15 14:30:00" 或 "2025-01-15 14:30:00"
    var d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    var year = d.getFullYear();
    var month = ('0' + (d.getMonth() + 1)).slice(-2);
    var day = ('0' + d.getDate()).slice(-2);
    return year + '-' + month + '-' + day;
  } catch (e) {
    return dateStr;
  }
}

/**
 * 自动加粗：为常见法律关键字和金额模式包裹 ** **
 * 在 Markdown 解析之前执行，确保重要内容被高亮
 */
function autoBold(text) {
  if (!text) return text;
  var patterns = [
    /(\d+(?:\.\d+)?\s*元)/g,           // 金额：100元、3.5万元
    /(\d+(?:\.\d+)?\s*万)/g,            // 万为单位
    /(N\+?\d?)/g,                       // N+1, N, 2N
    /(经济补偿[金]?)/g,                  // 经济补偿
    /(赔偿[金]?)/g,                      // 赔偿金
    /(加班[费工资])/g,                   // 加班费
    /(双倍工资)/g,                       // 双倍工资
    /(年休假)/g,                         // 年休假
  ];
  for (var i = 0; i < patterns.length; i++) {
    text = text.replace(patterns[i], '**$1**');
  }
  return text;
}

/**
 * Markdown 解析器
 *   支持：# 标题、## 标题、**加粗**、- 无序列表、1. 有序列表、空行分隔段落
 *   返回 contentBlocks 数组，每项含 type 及其他渲染所需数据
 */
function parseMarkdown(text) {
  if (!text) return [];

  // 1. HTML 实体解码
  text = text
    .replace(/&#10;/g, '\n')
    .replace(/&#13;/g, '')
    .replace(/&#(\d+);/g, function (m, dec) { return String.fromCharCode(parseInt(dec, 10)); })
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"');

  // 2. 自动加粗法律关键字
  text = autoBold(text);

  // 3. 按行分割解析
  var lines = text.split('\n');
  var blocks = [];
  var currentParagraph = []; // 暂存连续的非特殊行

  /**
   * 将累积的普通行输出为一个段落 block
   */
  function flushParagraph() {
    if (currentParagraph.length === 0) return;
    var joined = currentParagraph.join('\n');
    var segments = parseBoldSegments(joined);
    blocks.push({ type: 'p', segments: segments });
    currentParagraph = [];
  }

  for (var i = 0; i < lines.length; i++) {
    var raw = lines[i];
    var trimmed = raw.trim();

    // 空行 → 结束当前段落 + 插入间距
    if (!trimmed) {
      flushParagraph();
      if (blocks.length > 0 && blocks[blocks.length - 1].type !== 'spacer') {
        blocks.push({ type: 'spacer' });
      }
      continue;
    }

    // 一级标题 —
    var h1Match = trimmed.match(/^#\s+(.+)/);
    if (h1Match) {
      flushParagraph();
      blocks.push({ type: 'h1', text: h1Match[1] });
      continue;
    }

    // 二级标题 —
    var h2Match = trimmed.match(/^##\s+(.+)/);
    if (h2Match) {
      flushParagraph();
      blocks.push({ type: 'h2', text: h2Match[1] });
      continue;
    }

    // 无序列表 —
    var ulMatch = trimmed.match(/^[*-]\s+(.+)/);
    if (ulMatch) {
      flushParagraph();
      var ulSegments = parseBoldSegments(ulMatch[1]);
      blocks.push({ type: 'uli', segments: ulSegments });
      continue;
    }

    // 有序列表 —
    var olMatch = trimmed.match(/^\d+[.、)]\s*(.+)/);
    if (olMatch) {
      flushParagraph();
      var olSegments = parseBoldSegments(olMatch[1]);
      blocks.push({ type: 'oli', segments: olSegments });
      continue;
    }

    // 分隔线 —
    if (trimmed === '---' || trimmed === '***' || trimmed === '___') {
      flushParagraph();
      blocks.push({ type: 'hr' });
      continue;
    }

    // 普通文本行 — 积累到当前段落
    currentParagraph.push(raw);
  }

  // 处理最后残留的段落
  flushParagraph();

  return blocks;
}

/**
 * 解析行内加粗 **text**，返回 [{ text, bold }] 数组
 */
function parseBoldSegments(line) {
  if (!line) return [{ text: '', bold: false }];
  var result = [];
  var boldPattern = /\*\*(.+?)\*\*/g;
  var lastIdx = 0;
  var match;
  while ((match = boldPattern.exec(line)) !== null) {
    if (match.index > lastIdx) {
      result.push({ text: line.slice(lastIdx, match.index), bold: false });
    }
    result.push({ text: match[1], bold: true });
    lastIdx = boldPattern.lastIndex;
  }
  if (lastIdx < line.length) {
    result.push({ text: line.slice(lastIdx), bold: false });
  }
  if (result.length === 0) {
    result.push({ text: line, bold: false });
  }
  return result;
}


Page({
  data: {
    allFavs: [],
    filteredFavs: [],
    allTags: [],
    currentTag: '',
    showDetail: false,
    detailFav: null,
    detailBlocks: [],  // 详情页解析后的 Markdown blocks
  },

  onShow: function () { this.loadFavorites(); },

  loadFavorites: function () {
    var favs = wx.getStorageSync('law_favorites') || [];
    var tagSet = {};
    for (var i = 0; i < favs.length; i++) { if (favs[i].tag) tagSet[favs[i].tag] = true; }
    var allTags = Object.keys(tagSet);

    var processed = favs.map(function (f, i) {
      var snippet = (f.answer || '').replace(/[\r\n]+/g, ' ').trim().slice(0, 100);
      return {
        query: f.query,
        answer: f.answer,
        tag: f.tag,
        time: f.time,
        displayDate: formatDate(f.time),   // 列表显示 YYYY-MM-DD
        origIdx: i,
        answerSnippet: snippet,
      };
    });

    this.setData({ allFavs: processed, allTags: allTags });
    this.applyFilter();
  },

  filterByTag: function (e) {
    var that = this;
    this.setData({ currentTag: e.currentTarget.dataset.tag }, function () { that.applyFilter(); });
  },

  applyFilter: function () {
    var tag = this.data.currentTag;
    var filtered = tag
      ? this.data.allFavs.filter(function (f) { return f.tag === tag; })
      : this.data.allFavs;
    this.setData({ filteredFavs: filtered });
  },

  /**
   * 点击收藏项 → 打开详情弹层，解析 Markdown 供排版渲染
   */
  viewDetail: function (e) {
    var idx = parseInt(e.currentTarget.dataset.idx);
    if (isNaN(idx)) return;
    var fav = this.data.filteredFavs[idx];
    if (!fav) return;

    // 解析 answer 为 Markdown blocks
    var blocks = parseMarkdown(fav.answer);
    this.setData({
      showDetail: true,
      detailFav: fav,
      detailBlocks: blocks.length > 0 ? blocks : [{ type: 'p', segments: [{ text: fav.answer || '(无回答)', bold: false }] }],
    });
  },

  closeDetail: function () {
    this.setData({ showDetail: false, detailFav: null, detailBlocks: [] });
  },

  noop: function () {},

  copyFromDetail: function () {
    var fav = this.data.detailFav;
    if (!fav || !fav.answer) return;
    wx.setClipboardData({
      data: (fav.answer || '').split('---')[0].trim(),
      success: function () { wx.showToast({ title: '已复制', icon: 'success' }); }
    });
  },

  removeFromDetail: function () {
    var that = this;
    var fav = that.data.detailFav;
    if (!fav) return;
    wx.showModal({
      title: '确认删除', content: '确定要删除这条收藏吗？',
      success: function (res) {
        if (res.confirm) {
          var favs = wx.getStorageSync('law_favorites') || [];
          favs.splice(fav.origIdx, 1);
          wx.setStorageSync('law_favorites', favs);
          that.setData({ showDetail: false, detailFav: null, detailBlocks: [] });
          that.loadFavorites();
        }
      }
    });
  },

  removeFav: function (e) {
    var that = this;
    var idx = e.currentTarget.dataset.idx;
    wx.showModal({
      title: '确认删除', content: '确定要删除这条收藏吗？',
      success: function (res) {
        if (res.confirm) {
          var favs = wx.getStorageSync('law_favorites') || [];
          favs.splice(idx, 1);
          wx.setStorageSync('law_favorites', favs);
          that.loadFavorites();
        }
      }
    });
  },
});
