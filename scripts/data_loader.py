"""
统一数据加载模块
加载 laws_structured.json 和 cases_structured.json 两类数据
提供标准化接口供 build_index.py 和 rag_pipeline.py 使用
"""
import json
import os


DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')


def load_laws():
    """加载法条结构化数据"""
    path = os.path.join(DATA_DIR, 'laws_structured.json')
    if not os.path.exists(path):
        raise FileNotFoundError(f"法条数据文件不存在: {path}，请先运行 scripts/parse_laws.py")
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    print(f"[DataLoader] 加载法条: {len(data)} 条")
    return data


def load_cases():
    """加载案例结构化数据"""
    path = os.path.join(DATA_DIR, 'cases_structured.json')
    if not os.path.exists(path):
        raise FileNotFoundError(f"案例数据文件不存在: {path}，请先运行 scripts/parse_cases.py")
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    print(f"[DataLoader] 加载案例: {len(data)} 份")
    return data


def load_all():
    """加载全部知识库数据"""
    laws = load_laws()
    cases = load_cases()
    total = len(laws) + len(cases)
    print(f"[DataLoader] 知识库总计: {total} 条 (法条 {len(laws)} + 案例 {len(cases)})")
    return laws, cases


def get_text_for_embedding(record):
    """获取用于向量化的文本字段

    法条: 用 content 字段
    案例: 用 summary 字段（摘要，含案号+要旨+结果）
    """
    if record.get("source_type") == "law":
        return record.get("content", "")
    elif record.get("source_type") == "case":
        return record.get("summary", "")
    return ""


def get_display_fields(record):
    """获取前端展示用的核心字段"""
    if record.get("source_type") == "law":
        return {
            "source": record.get("law_name", ""),
            "article": record.get("article_num", ""),
            "content": record.get("content", ""),
            "chapter": record.get("chapter", ""),
        }
    elif record.get("source_type") == "case":
        return {
            "source": record.get("title", ""),
            "article": record.get("case_id", ""),
            "content": record.get("summary", ""),
            "chapter": record.get("case_type", ""),
        }
    return {}


def get_stats():
    """获取知识库统计信息"""
    laws, cases = load_all()
    return {
        "total": len(laws) + len(cases),
        "laws": len(laws),
        "cases": len(cases),
        "chapter_count": len(set(l["chapter"] for l in laws)),
        "theme_count": len(set(t for c in cases for t in c.get("themes", []))),
    }


if __name__ == '__main__':
    # 自检
    stats = get_stats()
    print(f"\n知识库统计: {stats}")

    # 抽样验证
    laws, cases = load_all()
    print("\n--- 法条样本 ---")
    for law in laws[:2]:
        print(f"  [{law['law_name']}] {law['article_num']}")
        print(f"  章节: {law['chapter']}")
        print(f"  内容: {law['content'][:100]}...")
        print()

    print("--- 案例样本 ---")
    for case in cases[:2]:
        print(f"  [{case['case_type']}] {case['case_id']}")
        print(f"  法院: {case['court']}")
        print(f"  主题: {case['themes']}")
        print(f"  摘要: {case['summary'][:150]}...")
        print()

    print(f"\n数据完整性: OK")
