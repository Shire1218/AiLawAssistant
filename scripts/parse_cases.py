"""
司法案例解析脚本
读取 labor_cases_txt/ 中的裁判文书，提取结构化信息
输出 summary（用于向量检索）和完整字段
"""
import re
import json
import os


# 劳动争议关键词 -> 主题标签映射
THEME_KEYWORDS = {
    "工资": "工资报酬",
    "加班": "加班工资",
    "加班工资": "加班工资",
    "加班费": "加班工资",
    "劳动报酬": "劳动报酬",
    "拖欠": "拖欠工资",
    "解除劳动合同": "劳动合同解除",
    "解除劳动关系": "劳动合同解除",
    "终止劳动合同": "劳动合同终止",
    "经济补偿": "经济补偿",
    "经济补偿金": "经济补偿",
    "赔偿金": "经济赔偿",
    "破产": "破产债权",
    "破产债权": "破产债权",
    "社会保险": "社会保险",
    "社保": "社会保险",
    "养老保险": "社会保险",
    "医疗保险": "社会保险",
    "工伤保险": "工伤保险",
    "工伤": "工伤保险",
    "工亡": "工伤保险",
    "职业病": "工伤保险",
    "竞业限制": "竞业限制",
    "竞业": "竞业限制",
    "商业秘密": "竞业限制",
    "管辖": "劳动争议管辖",
    "管辖权": "劳动争议管辖",
    "仲裁": "劳动仲裁",
    "劳动仲裁": "劳动仲裁",
    "带薪年休假": "带薪年休假",
    "年休假": "带薪年休假",
    "探亲假": "带薪年休假",
    "试用期": "试用期",
    "双倍工资": "双倍工资",
    "二倍工资": "双倍工资",
    "无固定期限": "无固定期限劳动合同",
    "劳动合同": "劳动合同",
    "劳动纪律": "劳动纪律",
    "规章制度": "劳动纪律",
    "劳务派遣": "劳务派遣",
    "待岗": "待岗生活费",
    "生活费": "待岗生活费",
    "劳动合同法": "劳动合同法",
    "劳动法": "劳动法",
    "确认劳动关系": "确认劳动关系",
    "劳动关系": "确认劳动关系",
    "退休": "退休待遇",
    "病假": "病假工资",
    "产假": "女职工保护",
    "女职工": "女职工保护",
    "调岗": "调岗调薪",
    "调薪": "调岗调薪",
    "培训费": "服务期",
    "服务期": "服务期",
    "违约金": "违约金",
    "停工留薪": "停工留薪期",
    "非全日制": "非全日制用工",
}


def extract_case_id(text):
    """提取案号，支持多种格式如（2018）最高法民申3548号 、（2021）粤06民终11311号"""
    # 先去掉空格再匹配
    cleaned = text[:600].replace(' ', '')
    patterns = [
        # 标准格式: (年份)XX法院XXX数字号
        r'[（(]\d{4}[）)]\s*.+?\d+号',
        # 带"第"字的: (年份)XXX第XX号
        r'[（(]\d{4}[）)]\s*.+?第\d+号',
    ]
    for p in patterns:
        m = re.search(p, cleaned)
        if m:
            cid = m.group(0).replace('\n', '').replace('\r', '').strip()
            # 限制长度避免匹配到太长内容
            if len(cid) <= 80:
                return cid
    return ""


def extract_court(text):
    """提取审理法院"""
    first_line = text.split('\n')[0].strip()
    if '法院' in first_line:
        return first_line
    m = re.search(r'(.+?法院)', text[:200])
    if m:
        return m.group(1)
    return ""


def extract_reasoning(text):
    """提取裁判要旨部分"""
    patterns = [
        r'本院经审查认为[,，]\s*(.+?)(?=综上[，,]|依照|裁定如下|判决如下)',
        r'本院再审认为[,，]\s*(.+?)(?=综上[，,]|依照|裁定如下|判决如下)',
        r'本院认为[,，]\s*(.+?)(?=综上[，,]|依照|裁定如下|判决如下)',
        r'本院认为[:：]?\s*(.+?)(?=综上[，,]|依照|裁定如下|判决如下)',
        # 兜底：匹配"原审法院认为"后的内容（部分二审案件引用原审观点）
        r'原审法院认为[,，：:]\s*(.+?)(?=本院|综上|依照|判决如下|裁定如下)',
    ]
    for p in patterns:
        m = re.search(p, text, re.DOTALL)
        if m:
            reasoning = m.group(1).strip()
            if len(reasoning) > 500:
                reasoning = reasoning[:500] + "..."
            if len(reasoning) > 10:  # 至少10个字符才有意义
                return reasoning
    return ""


def extract_result(text):
    """提取裁定/判决结果"""
    patterns = [
        r'裁定如下[：:]?\s*\n?(.+?)(?=\n审判长|\n审判员|\n审 判 长|\n$|$)',
        r'判决如下[：:]?\s*\n?(.+?)(?=\n审判长|\n审判员|\n审 判 长|\n$|$)',
    ]
    for p in patterns:
        m = re.search(p, text, re.DOTALL)
        if m:
            result = m.group(1).strip()
            result = re.sub(r'\n{2,}', '\n', result)  # 压缩空行
            if len(result) > 300:
                result = result[:300] + "..."
            return result
    return ""


def extract_focus(text):
    """提取争议焦点"""
    patterns = [
        r'本案[^。]*的?焦点问题是[：:]?\s*(.+?)(?=。\s*$|\n)',
        r'本案[^。]*审查的?焦点[^。]*是[：:]?\s*(.+?)(?=。\s*$|\n)',
    ]
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(1).strip()
    return ""


def extract_themes(text):
    """根据关键词提取主题标签"""
    themes = set()
    for kw, theme in THEME_KEYWORDS.items():
        if kw in text:
            themes.add(theme)
    if not themes:
        themes.add("劳动争议")
    return list(themes)


def build_summary(info):
    """构建用于向量检索的摘要文本"""
    parts = []
    if info.get("case_type"):
        parts.append(f"【文书类型】{info['case_type']}")
    if info.get("case_id"):
        parts.append(f"【案号】{info['case_id']}")
    if info.get("court"):
        parts.append(f"【审理法院】{info['court']}")
    if info.get("focus"):
        parts.append(f"【争议焦点】{info['focus']}")
    if info.get("reasoning"):
        parts.append(f"【裁判要旨】{info['reasoning']}")
    if info.get("result"):
        parts.append(f"【裁判结果】{info['result']}")
    if info.get("themes"):
        parts.append(f"【涉及主题】{'、'.join(info['themes'])}")
    return "\n".join(parts)


def parse_case_file(filepath):
    """解析单份裁判文书"""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()

    fname = os.path.basename(filepath).replace('.txt', '')

    # 判断文书类型（原文中有空格，如"民 事 裁 定 书"）
    head = text[:300].replace(' ', '').replace('\n', '')
    if '行政裁定书' in head:
        case_type = "行政裁定书"
    elif '行政判决书' in head:
        case_type = "行政判决书"
    elif '裁定书' in head:
        case_type = "民事裁定书"
    elif '判决书' in head:
        case_type = "民事判决书"
    else:
        case_type = "裁判文书"

    case_id = extract_case_id(text)
    court = extract_court(text)
    reasoning = extract_reasoning(text)
    result = extract_result(text)
    focus = extract_focus(text)
    themes = extract_themes(text)

    info = {
        "case_type": case_type,
        "case_id": case_id,
        "court": court,
        "focus": focus,
        "reasoning": reasoning,
        "result": result,
        "themes": themes,
    }

    summary = build_summary(info)

    return {
        "id": f"case_{fname}",
        "source_type": "case",
        "title": fname,
        "case_type": case_type,
        "case_id": case_id,
        "court": court,
        "focus": focus,
        "reasoning": reasoning,
        "result": result,
        "themes": themes,
        "summary": summary,
        "full_text": text,
    }


def main():
    case_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'labor_cases_txt')
    output_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'cases_structured.json')

    if not os.path.exists(case_dir):
        print(f"[错误] 未找到案例目录: {case_dir}")
        return

    all_cases = []
    stats = {"裁定书": 0, "判决书": 0, "其他": 0}
    theme_counts = {}

    for fname in sorted(os.listdir(case_dir)):
        if not fname.endswith('.txt'):
            continue
        filepath = os.path.join(case_dir, fname)
        case = parse_case_file(filepath)
        all_cases.append(case)

        # 统计
        ct = case.get("case_type", "其他")
        if "裁定" in ct:
            stats["裁定书"] += 1
        elif "判决" in ct:
            stats["判决书"] += 1
        else:
            stats["其他"] += 1

        for t in case.get("themes", []):
            theme_counts[t] = theme_counts.get(t, 0) + 1

        print(f"[{fname[:40]}...] 案号={case['case_id']}  主题={case['themes']}")

    # 保存 JSON
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(all_cases, f, ensure_ascii=False, indent=2)

    # 汇总
    print(f"\n{'='*60}")
    print(f"总计: {len(all_cases)} 份案例已保存到 {output_path}")
    print(f"  裁定书: {stats['裁定书']}  判决书: {stats['判决书']}  其他: {stats['其他']}")
    print(f"\n主题分布:")
    for theme, count in sorted(theme_counts.items(), key=lambda x: -x[1]):
        print(f"  {theme}: {count}")

    # 打印第一条预览
    if all_cases:
        c = all_cases[0]
        print(f"\n--- 第一条预览 ---")
        print(f"  标题: {c['title'][:60]}")
        print(f"  案号: {c['case_id']}")
        print(f"  焦点: {c['focus']}")
        print(f"  要旨: {c['reasoning'][:100]}...")
        print(f"  结果: {c['result'][:80]}...")
        print(f"  摘要: {c['summary'][:200]}...")


if __name__ == '__main__':
    main()
