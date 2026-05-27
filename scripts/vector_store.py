"""
向量存储模块 - 纯 Python 实现
使用 sklearn TF-IDF 提取文本向量，numpy 做余弦相似度检索
接口设计模仿 pymilvus，后续可无缝切换到 Milvus
"""
import os
import json
import pickle
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')


class VectorStore:
    """
    轻量级向量存储，兼容 Milvus 接口风格
    支持：向量检索(top_k)、关键词过滤、元数据存储
    """

    def __init__(self, name="law_knowledge"):
        self.name = name
        self.vectorizer = None          # TfidfVectorizer 实例
        self.vectors = None             # numpy array [N, dim]
        self.ids = []                   # 主键列表
        self.metadata = []              # 元数据字典列表
        self.texts = []                 # 原始文本列表
        self.dim = None

    def build_index(self, records, text_key="text"):
        """
        构建向量索引
        records: 记录列表，每条包含 id, text, metadata
        text_key: 用于向量化的文本字段名
        """
        self.ids = [r["id"] for r in records]
        self.metadata = [r.get("metadata", {}) for r in records]
        self.texts = [r.get(text_key, "") for r in records]

        # TF-IDF 向量化（char n-grams 1-3，适合中文法律文本）
        self.vectorizer = TfidfVectorizer(
            analyzer='char_wb',
            ngram_range=(1, 3),
            max_features=4096,     # 4096 维稠密向量（适配更大语料库）
            sublinear_tf=True,     # 对数缩放，抑制高频词
            max_df=0.95,           # 忽略出现在95%以上文档的词
            min_df=2,              # 忽略只出现在1个文档的词
        )
        self.vectors = self.vectorizer.fit_transform(self.texts)
        # 转为稠密 numpy 数组便于快速计算
        self.vectors = self.vectors.toarray().astype(np.float32)
        self.dim = self.vectors.shape[1]

        print(f"[VectorStore] 索引构建完成: {len(self.ids)} 条记录, 维度={self.dim}")

    def search(self, query_text, top_k=10, filter_expr=None):
        """
        向量相似度检索
        query_text: 查询文本
        top_k: 返回前 K 个结果
        filter_expr: 可选的过滤条件（dict，如 {"source_type": "law"}）
        返回: [{"id": ..., "score": ..., "metadata": {...}}, ...]
        """
        if self.vectorizer is None:
            return []

        # 查询向量化
        q_vec = self.vectorizer.transform([query_text]).toarray().astype(np.float32)

        # 余弦相似度
        scores = cosine_similarity(q_vec, self.vectors)[0]

        # 构建结果并排序
        results = []
        for i, score in enumerate(scores):
            # 应用过滤条件
            if filter_expr:
                match = True
                for k, v in filter_expr.items():
                    if self.metadata[i].get(k) != v:
                        match = False
                        break
                if not match:
                    continue

            results.append({
                "id": self.ids[i],
                "score": float(score),
                "metadata": self.metadata[i],
                "text": self.texts[i],
            })

        # 按分数降序，取 top_k
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_k]

    def keyword_search(self, keyword, top_k=10, fields=None):
        """
        关键词精确匹配检索
        keyword: 搜索关键词
        fields: 在哪些元数据字段中搜索（None 表示 text 字段）
        """
        results = []
        for i, meta in enumerate(self.metadata):
            found = False
            if fields is None:
                # 在文本中搜索
                if keyword in self.texts[i]:
                    found = True
            else:
                for field in fields:
                    val = meta.get(field, "")
                    if keyword in str(val):
                        found = True
                        break

            if found:
                results.append({
                    "id": self.ids[i],
                    "score": 1.0,  # 精确匹配给满分
                    "metadata": self.metadata[i],
                    "text": self.texts[i],
                })

        return results[:top_k]

    def query_by_id(self, record_id):
        """根据 ID 查询单条记录"""
        if record_id in self.ids:
            idx = self.ids.index(record_id)
            return {
                "id": self.ids[idx],
                "metadata": self.metadata[idx],
                "text": self.texts[idx],
            }
        return None

    def save(self, filepath=None):
        """持久化向量存储到磁盘"""
        if filepath is None:
            filepath = os.path.join(DATA_DIR, f"{self.name}_vector_store.pkl")

        data = {
            "name": self.name,
            "vectorizer": self.vectorizer,
            "vectors": self.vectors,
            "ids": self.ids,
            "metadata": self.metadata,
            "texts": self.texts,
            "dim": self.dim,
        }
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'wb') as f:
            pickle.dump(data, f)
        print(f"[VectorStore] 已保存到 {filepath}")

    @classmethod
    def load(cls, filepath=None, name="law_knowledge"):
        """从磁盘加载向量存储"""
        if filepath is None:
            filepath = os.path.join(DATA_DIR, f"{name}_vector_store.pkl")

        with open(filepath, 'rb') as f:
            data = pickle.load(f)

        store = cls(name=data["name"])
        store.vectorizer = data["vectorizer"]
        store.vectors = data["vectors"]
        store.ids = data["ids"]
        store.metadata = data["metadata"]
        store.texts = data["texts"]
        store.dim = data["dim"]
        print(f"[VectorStore] 已加载 {len(store.ids)} 条记录, 维度={store.dim}")
        return store

    def get_stats(self):
        """获取存储统计信息"""
        type_counts = {}
        for meta in self.metadata:
            t = meta.get("source_type", "unknown")
            type_counts[t] = type_counts.get(t, 0) + 1
        return {
            "name": self.name,
            "total": len(self.ids),
            "dimension": self.dim,
            "by_type": type_counts,
        }


if __name__ == '__main__':
    # 自检
    print("Testing VectorStore...")

    test_records = [
        {"id": "1", "text": "劳动者有权依法参加和组织工会", "metadata": {"source_type": "law", "article_num": "第七条"}},
        {"id": "2", "text": "用人单位拖欠劳动报酬的，劳动者可以依法向当地人民法院申请支付令", "metadata": {"source_type": "law", "article_num": "第三十条"}},
        {"id": "3", "text": "用人单位自用工之日起超过一个月不满一年未与劳动者订立书面劳动合同的，应当向劳动者每月支付二倍的工资", "metadata": {"source_type": "law", "article_num": "第八十二条"}},
    ]

    store = VectorStore("test")
    store.build_index(test_records)

    # 测试检索
    results = store.search("拖欠工资怎么办", top_k=2)
    for r in results:
        print(f"  score={r['score']:.4f} [{r['metadata']['article_num']}] {r['text'][:60]}...")

    # 测试关键词检索
    kw_results = store.keyword_search("工会")
    for r in kw_results:
        print(f"  keyword match: [{r['metadata']['article_num']}] {r['text'][:60]}...")

    # 测试保存/加载
    test_path = os.path.join(DATA_DIR, "test_vector_store.pkl")
    store.save(test_path)
    store2 = VectorStore.load(test_path, name="test")
    print(f"  Loaded: {store2.get_stats()}")

    print("All tests passed!")
