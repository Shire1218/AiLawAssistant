"""
将结构化 JSON 数据导入 SQLite 知识库表
供知识库管理后台使用
"""
import os
import sys
import json
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
DB_PATH = os.path.join(DATA_DIR, 'law_chat.db')


def seed():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # 导入法条
    laws_path = os.path.join(DATA_DIR, 'laws_structured.json')
    if os.path.exists(laws_path):
        with open(laws_path, 'r', encoding='utf-8') as f:
            laws = json.load(f)
        count = 0
        for law in laws:
            c.execute(
                """INSERT OR IGNORE INTO laws (law_name, article_num, chapter, content, theme)
                   VALUES (?, ?, ?, ?, ?)""",
                (law.get('law_name', ''), law.get('article_num', ''),
                 law.get('chapter', ''), law.get('content', ''),
                 law.get('theme', ''))
            )
            count += 1
        print(f"[法条] 导入 {count} 条")

    # 导入案例
    cases_path = os.path.join(DATA_DIR, 'cases_structured.json')
    if os.path.exists(cases_path):
        with open(cases_path, 'r', encoding='utf-8') as f:
            cases = json.load(f)
        count = 0
        for case in cases:
            c.execute(
                """INSERT OR IGNORE INTO cases (title, case_id, focus, reasoning, result, theme)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (case.get('title', ''), case.get('case_id', ''),
                 case.get('focus', ''), case.get('reasoning', ''),
                 case.get('result', ''), case.get('theme', ''))
            )
            count += 1
        print(f"[案例] 导入 {count} 份")

    conn.commit()

    # 验证
    law_count = c.execute("SELECT COUNT(*) FROM laws").fetchone()[0]
    case_count = c.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    print(f"\n[验证] 法条: {law_count} 条, 案例: {case_count} 份, 总计: {law_count + case_count} 条")

    conn.close()
    print(f"\n[完成] 数据已导入: {DB_PATH}")


if __name__ == '__main__':
    print("开始导入知识库数据到 SQLite...\n")
    seed()
