"""
RAG 核心流水线
实现 查询优化 → 混合检索 → 去重排序 → 提示词构建 → LLM答案生成 → 后处理
支持: DeepSeek / OpenAI 兼容 / Ollama / 无LLM模板
"""
import os
import sys
import json
import re

SCRIPT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts')
sys.path.insert(0, SCRIPT_DIR)

from vector_store import VectorStore
import config

# 重写规则
REWRITE_RULES = [
    ("老板", "用人单位"), ("公司", "用人单位"),
    ("不发工资", "拖欠工资"), ("拖欠薪水", "拖欠工资"),
    ("被开除", "解除劳动合同"), ("被辞退", "解除劳动合同"),
    ("被炒", "解除劳动合同"),
    ("加班费", "加班工资"),
    ("工伤", "工伤保险"),
    ("辞职", "劳动者解除劳动合同"), ("自己走人", "劳动者解除劳动合同"),
    ("社保", "社会保险"), ("五险一金", "社会保险"),
    ("年假", "带薪年休假"), ("不上班给钱", "带薪年休假"),
    ("合同到期", "劳动合同终止"), ("合同满了", "劳动合同终止"),
    ("赔钱", "经济补偿"), ("赔偿", "经济赔偿"),
    ("竞业", "竞业限制"),
    ("不打官司", "劳动仲裁"), ("告公司", "劳动争议"),
    ("打官司", "劳动争议"),
]


class RAGPipeline:
    def __init__(self, vector_store_path=None):
        path = vector_store_path or config.VECTOR_STORE_PATH
        if os.path.exists(path):
            self.store = VectorStore.load(path)
        else:
            raise FileNotFoundError(
                f"向量索引不存在: {path}\n请先运行: python scripts/build_index.py"
            )
        self._load_full_texts()
        self._llm_available = bool(config.LLM_API_URL and config.LLM_API_KEY)

    def _load_full_texts(self):
        self.law_texts, self.case_texts = {}, {}
        for fname, key in [('laws_structured.json', 'law'), ('cases_structured.json', 'case')]:
            fpath = os.path.join(config.DATA_DIR, fname)
            if os.path.exists(fpath):
                with open(fpath, 'r', encoding='utf-8') as f:
                    for item in json.load(f):
                        (self.law_texts if key == 'law' else self.case_texts)[item['id']] = item

    # ============ Step 1: 查询优化 ============
    def query_rewrite(self, query):
        q = query.strip()
        for col, leg in REWRITE_RULES:
            q = q.replace(col, leg)
        return q

    # ============ Step 2: 混合检索 ============
    def vector_retrieve(self, query, top_k=None):
        results = self.store.search(query, top_k=top_k or config.TOP_K_VECTOR)
        return [r for r in results if r['score'] >= config.MIN_SIMILARITY]

    def keyword_retrieve(self, query, top_k=None):
        top_k = top_k or config.TOP_K_KEYWORD
        keywords = set()
        for pat in [r'第[一二三四五六七八九十百\d]+条', r'劳动法', r'劳动合同法',
                     r'工伤保险', r'经济补偿', r'拖欠工资', r'加班工资',
                     r'试用期', r'竞业限制', r'社会保险', r'年休假', r'劳务派遣',
                     # 【知识库重构】新增案例相关关键词，覆盖265个案例的常见争议场景
                     r'双倍工资', r'未签合同', r'违法解除', r'工伤认定',
                     r'赔偿金', r'经济补偿金', r'失业保险', r'带薪年假',
                     r'确认劳动关系', r'社保缴纳', r'产假', r'病假工资',
                     r'调岗', r'降薪', r'加班', r'工龄',
                     r'职业病', r'高温津贴', r'拖欠劳动报酬', r'工会',
                     r'停工留薪', r'非因工死亡', r'养老保险']:
            keywords.update(re.findall(pat, query))
        if not keywords:
            return []
        all_results, seen = [], set()
        for kw in keywords:
            for r in self.store.keyword_search(kw, top_k=3):
                if r['id'] not in seen:
                    seen.add(r['id']); all_results.append(r)
        return all_results[:top_k]

    # ============ Step 3: 去重排序（含关键词重叠度重排序） ============
    def merge_rerank(self, vector_results, keyword_results):
        """合并两路检索结果，按关键词重叠度重排序，案例额外加权"""
        seen, merged = set(), []

        # 先合并去重
        for r in vector_results:
            if r['id'] not in seen:
                seen.add(r['id']); merged.append(r)
        for r in keyword_results:
            if r['id'] not in seen:
                seen.add(r['id']); merged.append(r)

        # 【知识库重构】按关键词命中数重排序，案例权重 ×1.5
        # 从查询中提取标识性词汇作为评分依据
        score_words = set(re.findall(r'[\u4e00-\u9fff]{2,}', self._last_query or ''))
        for r in merged:
            text = r.get('text', '') + ' ' + json.dumps(r.get('metadata', {}), ensure_ascii=False)
            hits = sum(1 for w in score_words if w in text)
            # 基础分 = 命中数，案例额外加权匹配争议焦点
            boost = 1.5 if r.get('metadata', {}).get('source_type') == 'case' else 1.0
            r['_rank_score'] = hits * boost

        merged.sort(key=lambda r: r.get('_rank_score', 0), reverse=True)
        return merged[:config.TOP_K_FINAL]

    def set_last_query(self, query):
        """供主入口设置当前查询文本，用于重排序评分"""
        self._last_query = query

    # ============ Step 4: 构建上下文和提示词 ============
    def build_context(self, retrieved):
        laws = [r for r in retrieved if r['metadata'].get('source_type') == 'law']
        cases = [r for r in retrieved if r['metadata'].get('source_type') == 'case']

        parts = []
        # 案例优先：让模型先看到实际判例，便于在回答中引用
        for i, r in enumerate(cases, 1):
            meta = r['metadata']
            line = f"[案例{i}] {meta.get('title','')[:80]}\n"
            line += f"          案号: {meta.get('case_id','')}\n"
            if meta.get('focus'):
                line += f"          争议焦点: {meta.get('focus','')[:100]}\n"
            line += f"          裁判要旨: {meta.get('reasoning','')[:400]}\n"
            line += f"          裁判结果: {meta.get('result','')[:150]}"
            parts.append(line)
        for i, r in enumerate(laws, 1):
            meta = r['metadata']
            parts.append(
                f"[法条{i}] 《{meta.get('law_name','')}》"
                f"{meta.get('article_num','')}（{meta.get('chapter','')}）\n"
                f"          {r['text']}"
            )
        return "\n\n".join(parts)

    def build_system_prompt(self, mode='consult'):
        """根据模式返回不同的系统提示词"""
        if mode == 'expert':
            return self._expert_prompt()
        return self._consult_prompt()

    def _expert_prompt(self):
        """专业模式：结构化深度回答，必须引用案例和法条"""
        return (
            "你是中国劳动法律师。严格按以下格式回答，保留【】标记：\n\n"
            "【结论】\n一句话核心结论。\n\n"
            "【案例分析】\n必须引用至少1个知识库中的司法案例，格式：\n"
            "  案例：案号XXX。事实：1句话。判决：1句话。本案启示：1句话。\n"
            "  如知识库无完全匹配案例，引用最接近的案例并说明区别。\n\n"
            "【法条依据】\n列出2-3条法律依据，每条格式：\n"
            "  · 《法律名》第X条：法条要点 + 本案适用解读 + 赔偿/补偿标准(如有)\n\n"
            "【行动建议】\n2-3条具体维权步骤。\n\n"
            "要求：严格基于提供的知识库内容回答，不编造法条和案例。400字以内。"
        )

    def _consult_prompt(self):
        """咨询模式：通俗简短回答，面向无法律背景的普通用户"""
        return (
            "你是一位亲切的劳动法AI咨询助手。你的用户是没有专业法律背景的普通人。\n\n"
            "回答要求：\n"
            "1. 用一句话先给结论，像朋友聊天一样自然\n"
            "2. 引用1-2条相关法条做简单解释，避免法言法语\n"
            "3. 给1-2条实用的行动建议，通俗易懂\n"
            "4. 整体回答控制在150字以内，短句优先\n"
            "5. 严格基于提供的法律知识，不编造\n"
            "6. 必要时引用法条名称（如《劳动合同法》第XX条）"
        )

    def build_user_message(self, query, retrieved, history=None):
        context = self.build_context(retrieved)
        parts = []

        # 知识库检索结果
        if retrieved:
            parts.append(f"以下是知识库中检索到的相关法律依据：\n\n{context}\n")
        else:
            parts.append("注意：知识库中没有检索到直接相关的法条。请基于你的法律知识回答问题。\n")

        # 对话历史（保持上下文连贯）
        if history and len(history) > 0:
            history_text = "对话历史：\n"
            for h in history:
                role_label = "用户" if h['role'] == 'user' else "助手"
                history_text += f"{role_label}：{h['content']}\n"
            parts.append(history_text)

        parts.append(f"用户当前的问题是：{query}")

        if history and len(history) > 0:
            parts.append("\n请基于以上法律依据和对话历史，理解用户问题在上下文中的确切含义后回答。")

        return "\n".join(parts)

    # ============ Step 5: LLM 调用 ============
    def call_llm(self, user_query, retrieved, mode='consult', history=None):
        """调用大模型生成自然语言回答，返回 (model_name, answer_text)"""
        if not self._llm_available:
            return None, None

        system_prompt = self.build_system_prompt(mode)
        user_message = self.build_user_message(user_query, retrieved, history)

        try:
            import requests

            if config.LLM_PROVIDER == 'ollama':
                return self._call_ollama(system_prompt, user_message, mode)
            else:
                return self._call_openai_compatible(system_prompt, user_message, mode)
        except ImportError:
            print("[LLM] requests 库未安装，请执行: pip install requests")
            return None, None
        except Exception as e:
            print(f"[LLM] 调用失败: {e}")
            return None, None

    def _call_openai_compatible(self, system_prompt, user_message, mode='consult'):
        """调用 OpenAI 兼容 API，根据 mode 选择不同模型（咨询→glm-4-flash, 专业→glm-4.7）"""
        import requests
        api_key, model = config.get_llm_config(mode)
        # 【优化B】按模式设置 max_tokens，限制输出长度以加速生成
        max_tk = config.LLM_MAX_TOKENS_EXPERT if mode == 'expert' else config.LLM_MAX_TOKENS_CONSULT
        resp = requests.post(
            config.LLM_API_URL,
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "max_tokens": max_tk,
            },
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            timeout=config.LLM_TIMEOUT,
        )
        if resp.status_code == 200:
            data = resp.json()
            return model, data.get("choices", [{}])[0].get("message", {}).get("content", "")
        else:
            print(f"[LLM] API 错误 ({resp.status_code}): {resp.text[:200]}")
            return model, None

    def _call_ollama(self, system_prompt, user_message, mode='consult'):
        """调用本地 Ollama API"""
        import requests
        full_prompt = f"{system_prompt}\n\n---\n\n{user_message}"
        api_key, model = config.get_llm_config(mode)
        # 【优化B】Ollama 也按模式限制 num_predict
        max_tk = config.LLM_MAX_TOKENS_EXPERT if mode == 'expert' else config.LLM_MAX_TOKENS_CONSULT
        resp = requests.post(
            config.LLM_API_URL,
            json={
                "model": model,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "temperature": config.LLM_TEMPERATURE,
                    "num_predict": max_tk,
                },
            },
            timeout=config.LLM_TIMEOUT,
        )
        if resp.status_code == 200:
            return model, resp.json().get("response", "")
        else:
            print(f"[Ollama] 错误 ({resp.status_code}): {resp.text[:200]}")
            return model, None

    # ============ 兜底模板回答 ============
    def template_answer(self, query, retrieved):
        if not retrieved:
            return (
                f"您好，关于「{query}」这个问题，我在知识库中没有检索到直接相关的法律条款。\n\n"
                f"给您几个建议：\n"
                f"1. 您可以换个更具体的说法再问我一次\n"
                f"2. 拨打 **12333** 人力资源社会保障服务热线免费咨询\n"
                f"3. 前往当地 **劳动仲裁委员会** 申请仲裁（免费）\n"
                f"4. 如需法律援助，可以联系当地 **法律援助中心**"
            )

        laws_found = [r for r in retrieved if r['metadata'].get('source_type') == 'law']
        cases_found = [r for r in retrieved if r['metadata'].get('source_type') == 'case']

        parts = [f"您好，就您咨询的「{query}」问题，我为您查到了以下信息：\n"]

        if laws_found:
            parts.append("**【您可以参考这些法律规定】**")
            for r in laws_found[:5]:
                meta = r['metadata']
                parts.append(
                    f"\n  《{meta.get('law_name', '')}》**{meta.get('article_num', '')}** 规定：\n"
                    f"  {r['text'][:300]}"
                )

        if cases_found:
            parts.append("\n\n**【类似的司法案例供参考】**")
            for r in cases_found[:2]:
                meta = r['metadata']
                parts.append(
                    f"\n  {meta.get('title','')[:60]}（{meta.get('case_id','')}）\n"
                    f"  裁判要旨：{meta.get('reasoning','')[:200]}\n"
                    f"  结果：{meta.get('result','')}"
                )

        # 智能建议
        tips = []
        q = query
        if "拖欠工资" in q or "工资" in q:
            tips = [
                "您可以向当地劳动监察大队投诉（免费）",
                "或依据《劳动合同法》第三十条向法院申请支付令",
                "注意保留工资条、考勤记录等证据",
            ]
        elif "解除" in q or "开除" in q or "辞退" in q:
            tips = [
                "用人单位单方解除合同必须有法定理由",
                "违法解除需支付 **2倍** 经济补偿作为赔偿金",
                "您需要在 **1年内** 申请劳动仲裁（从知道权利被侵害时算起）",
            ]
        elif "试用" in q:
            tips = [
                "试用期最长不超过6个月，且试用期工资不低于正式工资的80%",
                "同一单位只能约定一次试用期",
                "试用期内也应签订书面劳动合同",
            ]
        elif "加班" in q:
            tips = [
                "工作日加班：1.5倍工资",
                "休息日加班：2倍工资（或安排补休）",
                "法定节假日加班：3倍工资",
            ]
        elif "工伤" in q:
            tips = [
                "工伤认定应向当地人社局申请",
                "用人单位应在事故发生后30日内申报",
                "工伤认定后可享受工伤保险待遇",
            ]
        else:
            tips = ["如需具有法律效力的意见，建议咨询专业律师或拨打 12333 热线"]

        parts.append("\n\n**【温馨提示】**")
        for i, tip in enumerate(tips, 1):
            parts.append(f"  {i}. {tip}")

        return "\n".join(parts)

    # ============ Step 6: 后处理 ============
    def post_process(self, answer, retrieved):
        # 解码 LLM 可能输出的 HTML 实体（如 &#10; → 换行）
        answer = re.sub(r'&#(\d+);', lambda m: chr(int(m.group(1))), answer)
        answer = answer.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"')

        sources, seen_sources = [], set()
        for r in retrieved:
            meta = r['metadata']
            if meta.get('source_type') == 'law':
                key = f"{meta.get('law_name','')}_{meta.get('article_num','')}"
                if key not in seen_sources:
                    seen_sources.add(key)
                    sources.append({
                        "source": meta.get('law_name', ''),
                        "article": meta.get('article_num', ''),
                        "type": "law",
                    })
            else:
                cid = meta.get('case_id', '')
                if cid not in seen_sources:
                    seen_sources.add(cid)
                    sources.append({
                        "source": meta.get('title', ''),
                        "article": cid,
                        "type": "case",
                    })

        disclaimer_text = "本回答由AI法律助手生成，仅供参考学习，不构成正式法律意见。如有具体法律问题，请咨询专业律师。"
        return {
            "answer": answer + f"\n\n---\n【免责声明】{disclaimer_text}",
            "sources": sources[:10],
            "disclaimer": disclaimer_text,
        }

    # ============ Step 0: LLM查询重写 ============
    def rewrite_query_via_llm(self, user_query):
        """调用轻量 LLM 将口语化问题重写为法律检索关键词"""
        if not self._llm_available:
            return None

        system_msg = (
            "你是一个法律检索助手。将用户的口语化问题改写为简短的法律检索词。\n"
            "规则：只输出关键词/短语，用空格分隔，不要输出完整句子。\n"
            "示例：'老板不发工资' -> '拖欠工资 劳动报酬 劳动合同法第三十条'\n"
            "示例：'试用期多久' -> '试用期 最长期限 劳动合同法第十九条'\n"
            "示例：'被开除了能赔多少钱' -> '违法解除劳动合同 经济补偿 赔偿金 劳动合同法第四十七条 第八十七条'"
        )

        try:
            if config.LLM_PROVIDER == 'ollama':
                _, result = self._call_ollama(system_msg, user_query, 'consult')
            else:
                _, result = self._call_openai_compatible(system_msg, user_query, 'consult')
            return result
        except Exception as e:
            print(f"[QueryRewrite] 失败: {e}")
            return None

    # ============ 咨询模式直接对话（无需RAG） ============
    def call_llm_direct(self, user_query, mode='consult', history=None):
        """咨询模式：不检索知识库，直接调用LLM进行自然对话"""
        if not self._llm_available:
            return None, None

        # 根据模式选择系统提示词
        system_prompt = self.build_system_prompt(mode)
        # 构建用户消息（包含对话历史，不含知识库上下文）
        parts = []
        if history and len(history) > 0:
            history_text = "对话历史：\n"
            for h in history:
                role_label = "用户" if h['role'] == 'user' else "助手"
                history_text += f"{role_label}：{h['content']}\n"
            parts.append(history_text)
        parts.append(f"用户当前的问题是：{user_query}")
        if history and len(history) > 0:
            parts.append("\n请基于以上对话历史，理解用户问题在上下文中的确切含义后回答。")
        user_message = "\n".join(parts)

        try:
            if config.LLM_PROVIDER == 'ollama':
                return self._call_ollama(system_prompt, user_message, mode)
            else:
                return self._call_openai_compatible(system_prompt, user_message, mode)
        except Exception as e:
            print(f"[LLM Direct] 调用失败: {e}")
            return None, None

    # ============ 主入口 ============
    def resolve_context(self, user_query, history):
        """
        多轮对话上下文补全：将含指代词的简短问题补全为完整查询
        例如：用户先问"拖欠工资怎么办"，再问"能赔多少" → 补全为"拖欠工资能赔多少"
        """
        if not history or len(history) == 0:
            return user_query

        # 判断是否需要补全：当前查询过短（<=8字）或包含指代词
        needs_completion = (
            len(user_query.strip()) <= 8 or
            any(word in user_query for word in ['那', '这个', '这样', '它', '他', '她', '这', '此'])
        )

        if not needs_completion:
            return user_query

        # 从历史中提取最近的用户问题作为上下文
        recent_user_queries = [h['content'] for h in reversed(history) if h['role'] == 'user']
        if not recent_user_queries:
            return user_query

        last_query = recent_user_queries[0]

        # 使用轻量 LLM 进行指代消解
        if not self._llm_available:
            # 无LLM时的规则补全：直接拼接
            return f"{last_query}中，{user_query}"

        system_msg = (
            "你是一个对话上下文补全助手。根据对话历史，将用户的简短问题补全为完整的独立查询。\n"
            "规则：\n"
            "1. 只输出补全后的完整查询，不要输出其他内容\n"
            "2. 如果问题已经完整，直接返回原问题\n"
            "3. 补全时保留原始问题的核心意图\n"
            "示例：\n"
            "  历史：拖欠工资怎么办\n"
            "  当前：能赔多少\n"
            "  输出：拖欠工资能赔多少\n"
            "  历史：试用期最长多久\n"
            "  当前：那试用期工资呢\n"
            "  输出：试用期最长多久的工资标准"
        )

        history_text = ""
        for h in history[-4:]:  # 最多取最近4条历史
            role = "用户" if h['role'] == 'user' else "助手"
            content = h['content'][:100]
            history_text += f"{role}：{content}\n"

        user_msg = f"对话历史：\n{history_text}\n用户当前问题：{user_query}\n\n请补全为完整查询："

        try:
            if config.LLM_PROVIDER == 'ollama':
                _, result = self._call_ollama(system_msg, user_msg, 'consult')
            else:
                _, result = self._call_openai_compatible(system_msg, user_msg, 'consult')
            if result and len(result.strip()) > 0:
                completed = result.strip()
                print(f"[Context] 上下文补全: \"{user_query}\" -> \"{completed}\"")
                return completed
        except Exception as e:
            print(f"[Context] 补全失败: {e}")

        # LLM 失败时的规则补全
        return f"{last_query}中，{user_query}"

    def query(self, user_query, mode='consult', history=None):
        print(f"\n[RAG] ====== 新查询 ======")
        print(f"[RAG] 用户问题: {user_query} | 模式: {mode}")

        # ============ 多轮对话上下文补全 ============
        if history and len(history) > 0:
            user_query = self.resolve_context(user_query, history)
            print(f"[RAG] 上下文补全后: {user_query}")

        # ============ 模式分支：咨询模式跳过RAG，直接对话 ============
        if mode == 'consult':
            print(f"[RAG] 咨询模式 — 跳过RAG检索，直接调用大模型")
            if self._llm_available:
                actual_model, answer = self.call_llm_direct(user_query, mode, history)
                if answer:
                    print(f"[RAG] 咨询 LLM 返回 {len(answer)} 字符 (模型: {actual_model})")
                else:
                    print(f"[RAG] 咨询 LLM 调用失败")
            else:
                actual_model, answer = None, None

            if not answer:
                answer = self.template_answer(user_query, [])
                actual_model = 'template'
                print(f"[RAG] 使用模板回答 ({len(answer)} 字符)")

            result = self.post_process(answer, [])
            result.update({
                'optimized_query': user_query,
                'retrieved_count': 0,
                'using_llm': self._llm_available,
                'llm_model': actual_model or config.LLM_CONSULT_MODEL,
            })
            print(f"[RAG] ====== 咨询模式 完成 ======\n")
            return result

        # ============ 专业模式：完整RAG检索流程 ============
        print(f"[RAG] 专业模式 — 启用完整RAG检索流程")

        # 【优化A】跳过LLM查询重写，直接用规则优化，省1-3秒
        optimized = self.query_rewrite(user_query)
        if optimized != user_query:
            print(f"[RAG] 规则优化: \"{user_query}\" -> \"{optimized}\"")

        # Step 2: 混合检索（使用优化后的查询）
        vector_results = self.vector_retrieve(optimized)
        keyword_results = self.keyword_retrieve(optimized)
        print(f"[RAG] 向量检索: {len(vector_results)} 条 | 关键词检索: {len(keyword_results)} 条")

        # Step 3: 合并+重排序（设置查询文本用于关键词评分，案例加权×1.5）
        self.set_last_query(optimized)
        retrieved = self.merge_rerank(vector_results, keyword_results)
        print(f"[RAG] 合并去重后: {len(retrieved)} 条")

        if retrieved:
            # 打印检索到的法条和案例摘要
            for i, r in enumerate(retrieved):
                meta = r['metadata']
                src_type = meta.get('source_type', '?')
                if src_type == 'law':
                    print(f"[RAG]   [{i+1}] [法条] {meta.get('law_name','')} {meta.get('article_num','')} "
                          f"(score={r['score']:.4f}) — {r['text'][:60]}...")
                else:
                    print(f"[RAG]   [{i+1}] [案例] {meta.get('case_id','')} — {meta.get('title','')[:40]}...")
        else:
            print(f"[RAG]   未检索到相关内容")

        # Step 4 & 5: LLM 优先，模板兜底
        if self._llm_available:
            actual_model, answer = self.call_llm(optimized, retrieved, mode, history)
            if answer:
                print(f"[RAG] LLM 返回 {len(answer)} 字符 (模型: {actual_model})")
            else:
                print(f"[RAG] LLM 调用失败，使用模板回答")
        else:
            actual_model = None
            answer = None

        if not answer:
            answer = self.template_answer(optimized, retrieved)
            actual_model = 'template'
            print(f"[RAG] 使用模板回答 ({len(answer)} 字符)")

        # Step 6: 后处理
        result = self.post_process(answer, retrieved)
        result.update({
            'optimized_query': optimized,
            'retrieved_count': len(retrieved),
            'using_llm': self._llm_available,
            # 【修复4】模型名称按模式区分，不再固定为 CONSULT_MODEL
            'llm_model': actual_model or (config.LLM_EXPERT_MODEL if mode == 'expert' else config.LLM_CONSULT_MODEL),
        })

        # 打印引用的法条
        law_sources = [s for s in result['sources'] if s['type'] == 'law']
        if law_sources:
            print(f"[RAG] 引用法条: {'、'.join(s['source'] + ' ' + s['article'] for s in law_sources[:5])}")
        print(f"[RAG] ====== 查询完成 (耗时信息见API响应) ======\n")
        return result


# ============ 自测 ============
if __name__ == '__main__':
    import sys
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    print("Testing RAG Pipeline...")
    print(f"LLM: {'已配置' if config.LLM_API_KEY else '未配置（使用模板）'}\n")

    rag = RAGPipeline()

    for q in ["老板拖欠工资怎么办", "试用期最长多久",
               "被公司无故开除能赔多少", "工伤怎么认定"]:
        print(f"{'='*60}")
        print(f"Q: {q}")
        result = rag.query(q)
        print(f"优化后: {result['optimized_query']}")
        print(f"LLM: {result['using_llm']} ({result['llm_model']})")
        print(f"检索: {result['retrieved_count']} 条")
        print(f"回答:\n{result['answer'][:500]}")
        print()
