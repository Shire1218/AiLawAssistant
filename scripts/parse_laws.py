"""
法律条文解析脚本
读取 labor_law_txt/ 中的法律全文，按"条"切分为结构化 JSON
处理《劳动法》和《劳动合同法》两个文件
"""
import re
import json
import os

# 中文数字转换
CN_NUM_MAP = {
    '一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
    '六': 6, '七': 7, '八': 8, '九': 9, '十': 10,
}

def cn_to_int(cn_str):
    """将中文数字字符串转为整数（支持一到九十九）"""
    if not cn_str:
        return None
    # 处理十开头的（十、十一、十二...）
    if cn_str.startswith('十'):
        rest = cn_str[1:]
        if not rest:
            return 10
        return 10 + CN_NUM_MAP.get(rest, 0)
    # 处理几十几（二十三、三十五...）
    if '十' in cn_str:
        parts = cn_str.split('十')
        tens = CN_NUM_MAP.get(parts[0], 1) * 10
        ones = CN_NUM_MAP.get(parts[1], 0) if len(parts) > 1 else 0
        return tens + ones
    # 单个数字
    return CN_NUM_MAP.get(cn_str, None)


def parse_law_file(filepath):
    """将一部法律文件解析为逐条的 JSON 记录列表"""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()

    lines = text.strip().split('\n')

    # --- 提取法律名称 ---
    law_name = lines[0].strip()

    # --- 按"第X条"切分正文 ---
    # 先找到正文起始位置（跳过目录）
    # 识别"第一章"作为正文开始标记
    body_start = 0
    for i, line in enumerate(lines):
        if re.match(r'^第[一二三四五六七八九十]+章\s', line):
            body_start = i
            break

    body_lines = lines[body_start:]
    body_text = '\n'.join(body_lines)

    # --- 构建章节映射 ---
    chapter_map = {}  # 条目索引 -> 章节名
    current_chapter = "总则"
    for i, line in enumerate(body_lines):
        chap_match = re.match(r'^第([一二三四五六七八九十]+)章\s*(.+)', line)
        if chap_match:
            chapter_num = cn_to_int(chap_match.group(1))
            chapter_name = chap_match.group(2).strip()
            if not chapter_name:
                chapter_name = f"第{chapter_num}章"
            current_chapter = chapter_name

            # 标记此行下方的条文属于此章节
            for j in range(i, len(body_lines)):
                if re.match(r'^第[一二三四五六七八九十]+条\s', body_lines[j]):
                    chapter_map[j] = current_chapter

    # --- 按"第X条"切分 ---
    # 使用正则匹配每条的开始位置
    article_pattern = r'^第([一二三四五六七八九十]+)条\s(.+)'
    articles = []
    current_article_lines = []
    current_article_num = None

    for i, line in enumerate(body_lines):
        match = re.match(article_pattern, line)
        if match:
            # 保存上一条
            if current_article_num is not None:
                content = '\n'.join(current_article_lines).strip()
                chapter = chapter_map.get(i, "总则")
                # 从最近的章节头推断
                for j in range(i, -1, -1):
                    if j in chapter_map:
                        chapter = chapter_map[j]
                        break
                articles.append({
                    "article_num": current_article_num,
                    "content": content,
                    "chapter": chapter,
                })

            # 开始新的一条
            current_article_num = f"第{match.group(1)}条"
            current_article_lines = [match.group(2).strip()]
        elif current_article_num is not None:
            # 续行：属于当前条目的后续内容
            stripped = line.strip()
            if stripped:
                # 跳过章节标题行
                if not re.match(r'^第[一二三四五六七八九十]+章', stripped):
                    current_article_lines.append(stripped)

    # 保存最后一条
    if current_article_num is not None and current_article_lines:
        content = '\n'.join(current_article_lines).strip()
        articles.append({
            "article_num": current_article_num,
            "content": content,
            "chapter": current_chapter,
        })

    # --- 构建输出记录 ---
    records = []
    for art in articles:
        record = {
            "id": f"law_{law_name}_{art['article_num'].replace('第','').replace('条','')}",
            "source_type": "law",
            "law_name": law_name,
            "article_num": art["article_num"],
            "content": art["content"],
            "chapter": art["chapter"],
            "theme": "",  # 预留标签字段
        }
        records.append(record)

    return law_name, records


def main():
    law_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'labor_law_txt')
    output_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'laws_structured.json')

    if not os.path.exists(law_dir):
        print(f"[错误] 未找到法条目录: {law_dir}")
        return

    all_articles = []
    for fname in sorted(os.listdir(law_dir)):
        if not fname.endswith('.txt'):
            continue
        filepath = os.path.join(law_dir, fname)
        law_name, articles = parse_law_file(filepath)
        all_articles.extend(articles)
        print(f"[{fname}] 切割出 {len(articles)} 条  ({law_name})")

    # 保存 JSON
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(all_articles, f, ensure_ascii=False, indent=2)

    print(f"\n总计: {len(all_articles)} 条法条已保存到 {output_path}")

    # 打印前3条作为预览
    print("\n--- 前3条预览 ---")
    for art in all_articles[:3]:
        print(f"  [{art['chapter']}] {art['law_name']} {art['article_num']}: {art['content'][:60]}...")


if __name__ == '__main__':
    main()
