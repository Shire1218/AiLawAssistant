"""
构建知识库向量索引
1. 加载已处理的结构化数据（法条 + 案例）
2. 为每条记录生成向量表示
3. 存储到向量库中，供 RAG 检索使用
"""
import os
import sys

# 添加 scripts 目录到路径
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from data_loader import load_all, get_text_for_embedding
from vector_store import VectorStore


def build_knowledge_index():
    """构建法律知识库向量索引"""
    print("=" * 60)
    print("  法律知识库向量索引构建")
    print("=" * 60)

    # 1. 加载结构化数据
    print("\n[1/4] 加载结构化数据...")
    laws, cases = load_all()
    print(f"  法条: {len(laws)} 条")
    print(f"  案例: {len(cases)} 份")

    # 2. 构建统一的记录格式
    print("\n[2/4] 构建记录格式...")
    records = []

    for law in laws:
        text = law.get("content", "")
        if not text.strip():
            continue
        records.append({
            "id": law["id"],
            "text": text,
            "metadata": {
                "source_type": law.get("source_type", "law"),
                "law_name": law.get("law_name", ""),
                "article_num": law.get("article_num", ""),
                "chapter": law.get("chapter", ""),
                "theme": law.get("theme", ""),
            }
        })

    for case in cases:
        summary = case.get("summary", "")
        if not summary.strip():
            continue
        # 【知识库重构】案例索引文本 = 标题 + 焦点 + 主题 + 摘要 + 裁判理由
        #   原来的 text=summary 太短，TF-IDF匹配不到完整语义标签
        #   现在拼接多字段，让检索同时命中案由、焦点、关键词
        title = case.get("title", "")
        focus = case.get("focus", "")
        themes_str = " ".join(case.get("themes", []))
        reasoning = (case.get("reasoning", "") or "")[:300]
        enriched_text = f"{title}。{focus}。{themes_str}。{summary}。{reasoning}"
        records.append({
            "id": case["id"],
            "text": enriched_text,
            "metadata": {
                "source_type": case.get("source_type", "case"),
                "case_type": case.get("case_type", ""),
                "case_id": case.get("case_id", ""),
                "court": case.get("court", ""),
                "title": case.get("title", ""),
                "themes": ",".join(case.get("themes", [])),
                "reasoning": case.get("reasoning", "")[:400],
                "result": case.get("result", "")[:200],
                "focus": case.get("focus", "")[:100],
            }
        })

    print(f"  有效记录: {len(records)} 条 (法条 {len([r for r in records if r['metadata']['source_type']=='law'])} + 案例 {len([r for r in records if r['metadata']['source_type']=='case'])})")

    # 3. 构建向量索引
    print("\n[3/4] 构建 TF-IDF 向量索引...")
    print("  配置: char ngrams (1,3), 2048维, sublinear TF")
    store = VectorStore("law_knowledge")
    store.build_index(records)

    # 4. 保存索引
    print("\n[4/4] 保存向量索引到磁盘...")
    store.save()
    print(f"  保存路径: {os.path.join(os.path.dirname(SCRIPT_DIR), 'data', 'law_knowledge_vector_store.pkl')}")

    # 输出统计
    stats = store.get_stats()
    print(f"\n{'=' * 60}")
    print(f"  索引构建完成!")
    print(f"  总向量数: {stats['total']}")
    print(f"  向量维度: {stats['dimension']}")
    print(f"  分布: {stats['by_type']}")

    # 简单验证
    print(f"\n{'=' * 60}")
    print(f"  检索验证 (查询: '拖欠工资怎么办')")
    results = store.search("拖欠工资怎么办", top_k=5)
    for i, r in enumerate(results, 1):
        meta = r['metadata']
        src = meta.get('law_name') or meta.get('title', '')
        art = meta.get('article_num') or meta.get('case_id', '')
        print(f"  Top-{i} (score={r['score']:.4f}): [{meta['source_type']}] {src} {art}")
        print(f"         {r['text'][:100]}...")

    print(f"\n{'=' * 60}")
    print(f"  检索验证 (查询: '试用期最长多久')")
    results = store.search("试用期最长多久", top_k=5)
    for i, r in enumerate(results, 1):
        meta = r['metadata']
        src = meta.get('law_name') or meta.get('title', '')
        art = meta.get('article_num') or meta.get('case_id', '')
        print(f"  Top-{i} (score={r['score']:.4f}): [{meta['source_type']}] {src} {art}")
        print(f"         {r['text'][:100]}...")

    return store


if __name__ == '__main__':
    build_knowledge_index()
