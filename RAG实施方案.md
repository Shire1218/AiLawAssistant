# 基于RAG的劳动法法律咨询系统——落地方案

> 依据论文《基于大模型的法律咨询系统的实现》(徐浩然, 2026)，结合已准备的原始数据制定。

---

## 一、整体架构

```
用户浏览器(Web前端) ──HTTP──> Flask后端(端口5000) ──SDK──> Milvus向量库(端口19530)
                                   │
                                   ├── text2vec-base-chinese (Embedding模型)
                                   └── Qwen-7B-Chat / ChatGLM3-6B (对话模型, 可选)
```

三层结构（论文3.2.1节）：
- **表现层**：Web前端替代微信小程序，方便本地调试
- **业务层**：Flask RESTful API，负责RAG流程编排
- **数据层**：Milvus向量库（语义检索）+ SQLite（用户/历史/收藏）

---

## 二、原始数据处理方案

### 2.1 数据概况

| 数据类型 | 来源文件夹 | 数量 | 格式特点 |
|---------|-----------|------|---------|
| 法律条文 | `labor_law_txt/` | 3部法律, 约200+条 | 章节目录 + "第X条" 结构 |
| 司法案例 | `labor_cases_txt/` | 165个 | 最高法裁定书, 统一格式 |

### 2.2 法条结构化处理

**输入格式**（如 `中华人民共和国劳动法_20181229.txt`）：
```
第一章　总　　则
第一条　为了保护劳动者的合法权益...
第二条　在中华人民共和国境内的企业...
```

**处理目标**：按"条"为最小语义单元切分，保留层级路径。

**处理脚本** (`scripts/parse_laws.py`)：

```python
import re
import json
import os

def parse_law_file(filepath):
    """将一部法律文件切分为逐条的 JSON 记录"""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()

    # 提取法律名称（第一行）
    lines = text.strip().split('\n')
    law_name = lines[0].strip()

    # 提取章节目录（给每条打上章节标签）
    chapter_map = {}
    current_chapter = "总则"
    for line in lines:
        chap_match = re.match(r'^(第[一二三四五六七八九十百]+章)\s*(.+)', line)
        if chap_match:
            current_chapter = chap_match.group(2).strip() or chap_match.group(1)

    # 按"第X条"切分
    articles = []
    full_text = '\n'.join(lines)
    # 匹配"第X条"或"第XX条"
    pattern = r'(第[一二三四五六七八九十百\d]+条\s*.+?)(?=第[一二三四五六七八九十百\d]+条|$)'
    matches = list(re.finditer(pattern, full_text, re.DOTALL))

    for i, match in enumerate(matches):
        article_text = match.group(1).strip()
        # 提取条目编号
        num_match = re.match(r'(第[一二三四五六七八九十百\d]+条)', article_text)
        article_num = num_match.group(1) if num_match else f"第{i+1}条"
        content = article_text[len(article_num):].strip()

        # 推断所属章节（简化：根据条目位置）
        articles.append({
            "id": f"law_{law_name}_{article_num}",
            "law_name": law_name,
            "article_num": article_num,
            "content": content,
            "theme": "",  # 后期人工标注或用LLM自动标注
            "source_type": "law"
        })

    return articles

# 批量处理
if __name__ == '__main__':
    law_dir = 'labor_law_txt'
    all_articles = []
    for fname in os.listdir(law_dir):
        if fname.endswith('.txt'):
            filepath = os.path.join(law_dir, fname)
            articles = parse_law_file(filepath)
            all_articles.extend(articles)
            print(f"[{fname}] 切割出 {len(articles)} 条")

    with open('data/laws_structured.json', 'w', encoding='utf-8') as f:
        json.dump(all_articles, f, ensure_ascii=False, indent=2)
    print(f"\n总计: {len(all_articles)} 条法条已保存到 data/laws_structured.json")
```

**处理输出** (保存到 `data/laws_structured.json`)：

```json
[
  {
    "id": "law_中华人民共和国劳动法_第一条",
    "law_name": "中华人民共和国劳动法",
    "article_num": "第一条",
    "content": "为了保护劳动者的合法权益，调整劳动关系，建立和维护适应社会主义市场经济的劳动制度，促进经济发展和社会进步，根据宪法，制定本法。",
    "theme": "立法目的",
    "source_type": "law"
  },
  {
    "id": "law_中华人民共和国劳动法_第二十五条",
    "law_name": "中华人民共和国劳动法",
    "article_num": "第二十五条",
    "content": "劳动者有下列情形之一的，用人单位可以解除劳动合同：（一）在试用期间被证明不符合录用条件的；（二）严重违反劳动纪律或者用人单位规章制度的；（三）严重失职，营私舞弊，对用人单位利益造成重大损害的；（四）被依法追究刑事责任的。",
    "theme": "劳动合同解除",
    "source_type": "law"
  }
]
```

### 2.3 案例结构化处理

**输入格式**（裁判文书三部分）：
1. 文书头（法院、案号、当事人信息）
2. 事实与理由（原告诉求、被告答辩）
3. 本院认为 + 裁定结果

**处理脚本** (`scripts/parse_cases.py`)：

```python
import re
import json
import os

def parse_case_file(filepath):
    """将一份裁判文书切分为摘要和关键信息"""
    with open(filepath, 'r', encoding='utf-8') as f:
        text = f.read()

    fname = os.path.basename(filepath).replace('.txt', '')

    # 提取案号
    case_id_match = re.search(r'（(\d{4})）[\u4e00-\u9fa5]*[\u4e00-\u9fa5]*(\d+)号', text)
    case_id = case_id_match.group(0) if case_id_match else "未知案号"

    # 提取法院
    court_match = re.search(r'(.+?法院)', text[:200])
    court = court_match.group(1) if court_match else ""

    # 提取"本院认为"部分（核心裁判要旨）
    reasoning = ""
    reason_match = re.search(r'本院[经审查]?认为[,，](.+)', text)
    if reason_match:
        reasoning = reason_match.group(1)[:500]  # 取前500字符

    # 提取裁定结果
    result = ""
    result_match = re.search(r'裁定如下[：:]?\s*(.+?)(?=审判长|$)', text, re.DOTALL)
    if result_match:
        result = result_match.group(1).strip()[:200]

    # 构建摘要（用于向量检索的文本）
    summary = f"【案件标题】{fname}\n"
    summary += f"【案号】{case_id}\n"
    if court:
        summary += f"【审理法院】{court}\n"
    if reasoning:
        summary += f"【裁判要旨】{reasoning}\n"
    if result:
        summary += f"【裁判结果】{result}\n"

    # 提取关键词（劳动争议类型）
    keywords = []
    kw_map = {
        "工资": "工资报酬", "加班": "加班工资", "解除": "劳动合同解除",
        "补偿": "经济补偿", "破产": "破产债权", "社会保险": "社会保险",
        "工伤": "工伤保险", "劳动报酬": "劳动报酬", "竞业": "竞业限制",
        "管辖": "劳动争议管辖", "年休假": "带薪年休假"
    }
    for kw, theme in kw_map.items():
        if kw in text:
            keywords.append(theme)

    return {
        "id": f"case_{fname}",
        "title": fname,
        "case_id": case_id,
        "court": court,
        "summary": summary,
        "full_text": text,
        "theme": "、".join(set(keywords)),
        "source_type": "case"
    }

if __name__ == '__main__':
    case_dir = 'labor_cases_txt'
    all_cases = []
    for fname in os.listdir(case_dir):
        if fname.endswith('.txt'):
            filepath = os.path.join(case_dir, fname)
            case = parse_case_file(filepath)
            all_cases.append(case)

    with open('data/cases_structured.json', 'w', encoding='utf-8') as f:
        json.dump(all_cases, f, ensure_ascii=False, indent=2)
    print(f"共处理 {len(all_cases)} 份案例，已保存到 data/cases_structured.json")
```

### 2.4 数据清洗汇总

运行脚本后的输出：
```
data/
  ├── laws_structured.json      # ~200+ 条法条记录
  └── cases_structured.json     # 65 份案例记录（summary + full_text）
```

---

## 三、Milvus 向量库方案

### 3.1 安装 Milvus（单机版 Docker）

```bash
# 下载 Milvus docker-compose 文件
curl -O https://github.com/milvus-io/milvus/releases/download/v2.3.0/milvus-standalone-docker-compose.yml -O

# 启动
docker-compose -f milvus-standalone-docker-compose.yml up -d

# 验证：浏览器访问 http://localhost:9091  (Attu 管理界面)
# Milvus gRPC接口：localhost:19530
```

### 3.2 安装 Python 依赖

```bash
pip install pymilvus==2.3.0 sentence-transformers flask flask-cors
```

### 3.3 创建 Collection 并导入数据

**脚本** (`scripts/build_index.py`)：

```python
from pymilvus import Collection, CollectionSchema, FieldSchema, DataType, connections, utility
from sentence_transformers import SentenceTransformer
import json

# 1. 连接 Milvus
connections.connect("default", host="localhost", port="19530")

# 2. 定义 Schema（论文4.1.3节设计）
fields = [
    FieldSchema(name="id", dtype=DataType.VARCHAR, max_length=200, is_primary=True),
    FieldSchema(name="source_type", dtype=DataType.VARCHAR, max_length=20),  # "law" or "case"
    FieldSchema(name="law_name", dtype=DataType.VARCHAR, max_length=100),
    FieldSchema(name="article_num", dtype=DataType.VARCHAR, max_length=50),
    FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=2000),  # 检索用的文本片段
    FieldSchema(name="theme", dtype=DataType.VARCHAR, max_length=200),
    FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=768),  # text2vec 输出 768 维
]
schema = CollectionSchema(fields, description="法律知识库")
collection_name = "labor_law_knowledge"

# 删除旧 Collection（如存在）
if utility.has_collection(collection_name):
    utility.drop_collection(collection_name)

collection = Collection(collection_name, schema)

# 3. 加载 Embedding 模型（论文选型：shibing624/text2vec-base-chinese）
model = SentenceTransformer('shibing624/text2vec-base-chinese')

# 4. 加载处理好的数据
with open('data/laws_structured.json', 'r', encoding='utf-8') as f:
    laws = json.load(f)
with open('data/cases_structured.json', 'r', encoding='utf-8') as f:
    cases = json.load(f)

# 5. 准备入库数据
ids, source_types, law_names, article_nums, texts, themes, embeddings = [], [], [], [], [], [], []

# 法条入库
for law in laws:
    ids.append(law["id"])
    source_types.append("law")
    law_names.append(law.get("law_name", ""))
    article_nums.append(law.get("article_num", ""))
    texts.append(law["content"])
    themes.append(law.get("theme", ""))
    embeddings.append(model.encode(law["content"]).tolist())

# 案例入库（用 summary 向量化，full_text 作为原始文本另存）
for case in cases:
    ids.append(case["id"])
    source_types.append("case")
    law_names.append(case.get("title", ""))
    article_nums.append(case.get("case_id", ""))
    texts.append(case["summary"])
    themes.append(case.get("theme", ""))
    embeddings.append(model.encode(case["summary"]).tolist())

# 6. 分批插入（每批1000条）
batch_size = 1000
entities = [ids, source_types, law_names, article_nums, texts, themes, embeddings]
for i in range(0, len(ids), batch_size):
    batch = [e[i:i+batch_size] for e in entities]
    collection.insert(batch)
    print(f"已插入 {min(i+batch_size, len(ids))}/{len(ids)} 条")

# 7. 创建 HNSW 索引（论文4.1.3节指定）
index_params = {
    "index_type": "HNSW",
    "metric_type": "COSINE",  # 余弦相似度
    "params": {"M": 16, "efConstruction": 200}
}
collection.create_index("embedding", index_params)
print("索引创建完成")

# 8. 加载 Collection 到内存
collection.load()
print(f"Collection '{collection_name}' 已加载，共 {collection.num_entities} 条记录")
```

### 3.4 向量检索测试

```python
# 测试检索
query = "老板拖欠工资怎么办"
query_vec = model.encode(query).tolist()

search_params = {"metric_type": "COSINE", "params": {"ef": 64}}
results = collection.search(
    data=[query_vec],
    anns_field="embedding",
    param=search_params,
    limit=10,
    output_fields=["source_type", "law_name", "article_num", "text", "theme"]
)

for i, hit in enumerate(results[0]):
    print(f"Top-{i+1} (score={hit.score:.4f}): [{hit.entity.source_type}] {hit.entity.article_num} {hit.entity.text[:80]}...")
```

---

## 四、后端 Flask 服务

### 4.1 项目目录结构

```
law/
├── data/
│   ├── laws_structured.json
│   └── cases_structured.json
├── scripts/
│   ├── parse_laws.py
│   ├── parse_cases.py
│   └── build_index.py
├── backend/
│   ├── app.py              # Flask 主入口
│   ├── rag_pipeline.py     # RAG 核心流程
│   ├── config.py           # 配置文件
│   └── requirements.txt
├── frontend/               # Web 前端 (见第五章)
└── start.sh                # 一键启动脚本
```

### 4.2 核心代码

**`backend/config.py`**：
```python
MILVUS_HOST = "localhost"
MILVUS_PORT = "19530"
COLLECTION_NAME = "labor_law_knowledge"
EMBEDDING_MODEL = "shibing624/text2vec-base-chinese"
LLM_API_URL = None  # 本地模型地址，若不填则用规则模板生成回答
TOP_K_RETRIEVAL = 10  # 向量检索 Top-K
```

**`backend/rag_pipeline.py`**（核心 RAG 流程，对应论文4.2节）：
```python
from pymilvus import Collection, connections
from sentence_transformers import SentenceTransformer
import re

class RAGPipeline:
    def __init__(self, milvus_host, milvus_port, collection_name, embedding_model):
        connections.connect("default", host=milvus_host, port=milvus_port)
        self.collection = Collection(collection_name)
        self.collection.load()
        self.model = SentenceTransformer(embedding_model)

    def query_rewrite(self, user_query):
        """查询优化：口语化 → 法律关键词（论文4.2.1节）"""
        rewrite_rules = {
            "老板": "用人单位",
            "不发工资": "拖欠工资",
            "被开除": "解除劳动合同",
            "加班费": "加班工资",
            "工伤": "工伤保险",
            "辞职": "劳动者解除劳动合同",
            "试用期": "试用期",
            "社保": "社会保险",
            "年假": "带薪年休假",
        }
        optimized = user_query
        for colloquial, legal in rewrite_rules.items():
            optimized = optimized.replace(colloquial, legal)
        return optimized

    def vector_retrieve(self, query, top_k=10):
        """Milvus 向量检索（论文4.2.1节）"""
        query_vec = self.model.encode(query).tolist()
        search_params = {"metric_type": "COSINE", "params": {"ef": 64}}
        results = self.collection.search(
            data=[query_vec],
            anns_field="embedding",
            param=search_params,
            limit=top_k,
            output_fields=["source_type", "law_name", "article_num", "text", "theme"]
        )
        return results[0]  # Top-K hits

    def keyword_retrieve(self, query, limit=5):
        """关键词精确匹配召回（论文4.2.1节混合召回）"""
        # 提取关键词
        keywords = re.findall(r'第[一二三四五六七八九十百\d]+条|劳动法|劳动合同法|工伤保险|经济补偿|拖欠工资', query)
        if not keywords:
            return []
        # Milvus 标量过滤
        hits = []
        for kw in keywords:
            expr = f'text like "%{kw}%"'
            try:
                results = self.collection.query(expr=expr, output_fields=["source_type", "law_name", "article_num", "text"], limit=limit)
                hits.extend(results)
            except:
                pass
        return hits

    def rerank(self, vector_hits, keyword_hits):
        """简单去重排序（论文4.2.1节）"""
        seen = set()
        merged = []
        # 向量检索结果优先
        for hit in vector_hits:
            key = f"{hit.entity.law_name}_{hit.entity.article_num}"
            if key not in seen:
                seen.add(key)
                merged.append({"text": hit.entity.text, "source": hit.entity.article_num, "law": hit.entity.law_name, "type": hit.entity.source_type, "score": hit.score})
        # 关键词检索补充
        for hit in keyword_hits:
            key = f"{hit.get('law_name','')}_{hit.get('article_num','')}"
            if key not in seen:
                seen.add(key)
                merged.append({"text": hit.get('text',''), "source": hit.get('article_num',''), "law": hit.get('law_name',''), "type": hit.get('source_type','')})
        return merged[:12]

    def build_prompt(self, user_query, contexts):
        """构建提示词模板（对应论文4.2.2节）"""
        context_str = "\n---\n".join([
            f"[{c['type']}] {c['law']} {c['source']}: {c['text'][:300]}"
            for c in contexts
        ])

        prompt = f"""你是一位专业的劳动法法律顾问，请基于以下提供的法律依据，回答用户的咨询问题。

要求：
1. 回答必须基于提供的法律依据，不要引入外部知识；
2. 解释要通俗易懂，让非法律专业用户能够理解；
3. 逻辑清晰，分点说明；
4. 在回答末尾列出引用的法律条文编号。

法律依据：
{context_str}

用户问题：{user_query}

请提供详细回答："""
        return prompt

    def post_process(self, answer, contexts):
        """后处理：提取出处、添加免责声明（论文4.2.2节）"""
        sources = []
        seen = set()
        for c in contexts:
            source_key = f"{c['law']} {c['source']}"
            if source_key not in seen:
                seen.add(source_key)
                sources.append({"source": c['law'], "article": c['source']})

        disclaimer = "\n\n---\n【免责声明】本回答由AI法律助手自动生成，仅供参考学习，不构成正式法律意见。如有具体法律问题，请咨询专业律师。"

        return {
            "answer": answer + disclaimer,
            "sources": sources,
            "disclaimer": "本回答仅供参考，不构成正式法律意见..."
        }

    def query(self, user_query, use_llm_fn=None):
        """完整 RAG 流程入口"""
        # Step 1: 查询优化
        optimized = self.query_rewrite(user_query)

        # Step 2: 混合检索
        vector_hits = self.vector_retrieve(optimized)
        keyword_hits = self.keyword_retrieve(optimized)

        # Step 3: 去重排序
        contexts = self.rerank(vector_hits, keyword_hits)

        # Step 4: 构建 Prompt
        prompt = self.build_prompt(optimized, contexts)

        # Step 5: 调用 LLM 或使用模板回答
        if use_llm_fn:
            raw_answer = use_llm_fn(prompt)
        else:
            # 无LLM时的兜底：基于检索结果直接构造回答
            raw_answer = self._fallback_answer(optimized, contexts)

        # Step 6: 后处理
        result = self.post_process(raw_answer, contexts)
        return result

    def _fallback_answer(self, query, contexts):
        """无LLM时的规则回答（用于初始跑通流程）"""
        if not contexts:
            return f"关于「{query}」，暂未检索到相关法律依据，建议您咨询专业律师。"

        parts = [f"关于您咨询的「{query}」问题，检索到以下相关法律依据：\n"]
        for i, c in enumerate(contexts[:5], 1):
            parts.append(f"{i}. 根据「{c['law']}」{c['source']}：{c['text'][:200]}")
        parts.append(f"\n综上，建议您参考上述法条维护自身合法权益。如需具体操作指导，请咨询专业律师。")
        return "\n\n".join(parts)
```

**`backend/app.py`**（Flask 主入口）：
```python
from flask import Flask, request, jsonify
from flask_cors import CORS
from rag_pipeline import RAGPipeline
from config import MILVUS_HOST, MILVUS_PORT, COLLECTION_NAME, EMBEDDING_MODEL
import sqlite3
import uuid
import time

app = Flask(__name__)
CORS(app)

# 初始化 RAG 流水线
rag = RAGPipeline(MILVUS_HOST, MILVUS_PORT, COLLECTION_NAME, EMBEDDING_MODEL)

# 初始化 SQLite（存储会话历史）
def init_db():
    conn = sqlite3.connect('law_chat.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS sessions (
        session_id TEXT PRIMARY KEY,
        user_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT,
        role TEXT,
        content TEXT,
        sources TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS favorites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id INTEGER,
        tag TEXT,
        FOREIGN KEY (message_id) REFERENCES messages(id)
    )''')
    conn.commit()
    conn.close()

init_db()

# ============ 核心 API ============

@app.route('/api/chat', methods=['POST'])
def chat():
    """问答接口（对应论文4.3.2节）"""
    data = request.json
    user_query = data.get('query', '')
    session_id = data.get('session_id', str(uuid.uuid4()))
    history = data.get('history', [])

    if not user_query.strip():
        return jsonify({"error": "问题不能为空"}), 400

    start_time = time.time()

    # 执行 RAG 流程
    result = rag.query(user_query)

    elapsed = time.time() - start_time
    result['session_id'] = session_id
    result['elapsed'] = f"{elapsed:.2f}s"

    # 保存对话到 SQLite
    conn = sqlite3.connect('law_chat.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO sessions (session_id, user_id) VALUES (?, ?)",
              (session_id, 'default_user'))
    c.execute("INSERT INTO messages (session_id, role, content, sources) VALUES (?, ?, ?, ?)",
              (session_id, 'user', user_query, '[]'))
    c.execute("INSERT INTO messages (session_id, role, content, sources) VALUES (?, ?, ?, ?)",
              (session_id, 'assistant', result['answer'], json.dumps(result.get('sources', []))))
    conn.commit()
    conn.close()

    return jsonify(result)

@app.route('/api/history/<session_id>', methods=['GET'])
def get_history(session_id):
    """历史记录"""
    conn = sqlite3.connect('law_chat.db')
    c = conn.cursor()
    c.execute("SELECT role, content, sources, created_at FROM messages WHERE session_id=? ORDER BY created_at DESC LIMIT 50",
              (session_id,))
    rows = c.fetchall()
    conn.close()
    history = [{"role": r[0], "content": r[1], "sources": r[2], "time": r[3]} for r in rows]
    return jsonify({"session_id": session_id, "messages": history})

@app.route('/api/favorite', methods=['POST'])
def add_favorite():
    """收藏指定消息"""
    data = request.json
    message_id = data.get('message_id')
    tag = data.get('tag', '默认')
    conn = sqlite3.connect('law_chat.db')
    c = conn.cursor()
    c.execute("INSERT INTO favorites (message_id, tag) VALUES (?, ?)", (message_id, tag))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok", "message_id": message_id})

@app.route('/api/favorites', methods=['GET'])
def list_favorites():
    """查看收藏列表"""
    tag = request.args.get('tag', '')
    conn = sqlite3.connect('law_chat.db')
    c = conn.cursor()
    if tag:
        c.execute("""SELECT f.id, m.content, m.sources, f.tag
                     FROM favorites f JOIN messages m ON f.message_id=m.id
                     WHERE f.tag=? ORDER BY f.id DESC""", (tag,))
    else:
        c.execute("""SELECT f.id, m.content, m.sources, f.tag
                     FROM favorites f JOIN messages m ON f.message_id=m.id
                     ORDER BY f.id DESC""")
    rows = c.fetchall()
    conn.close()
    return jsonify([{"id": r[0], "content": r[1], "sources": r[2], "tag": r[3]} for r in rows])

@app.route('/api/health', methods=['GET'])
def health():
    """健康检查"""
    return jsonify({"status": "running", "milvus": f"{MILVUS_HOST}:{MILVUS_PORT}"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
```

**`backend/requirements.txt`**：
```
flask==2.3
flask-cors==4.0
pymilvus==2.3.0
sentence-transformers==2.2.2
```

---

## 五、前端方案

由于微信小程序开发门槛较高（需要注册、审核、HTTPS域名等），推荐先用 **纯 HTML/CSS/JS Web 前端** 跑通流程，后续可平移至小程序。

### 5.1 前端目录结构

```
frontend/
├── index.html        # 主页面（问答 + 历史 + 收藏，单页三Tab）
├── style.css         # 样式
└── app.js            # 交互逻辑
```

### 5.2 前端代码

**`frontend/index.html`**：
```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>劳动法AI助手</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <div id="app">
        <!-- Tab 导航 -->
        <div class="tabs">
            <button class="tab active" data-tab="chat">智能问答</button>
            <button class="tab" data-tab="history">历史记录</button>
            <button class="tab" data-tab="favorites">我的收藏</button>
        </div>

        <!-- 问答页 -->
        <div id="chat-panel" class="panel active">
            <div id="chat-messages" class="messages"></div>
            <div class="input-area">
                <input type="text" id="user-input" placeholder="请输入您的劳动法问题..." />
                <button id="send-btn">发送</button>
            </div>
        </div>

        <!-- 历史页 -->
        <div id="history-panel" class="panel">
            <div id="history-list"></div>
        </div>

        <!-- 收藏页 -->
        <div id="favorites-panel" class="panel">
            <div id="favorites-filter">
                <input type="text" placeholder="按标签筛选..." id="tag-filter">
            </div>
            <div id="favorites-list"></div>
        </div>
    </div>
    <script src="app.js"></script>
</body>
</html>
```

**`frontend/app.js`**（核心交互）：
```javascript
const API_BASE = 'http://localhost:5000/api';
let sessionId = 'sess_' + Date.now();

// 发送问题
async function sendMessage() {
    const input = document.getElementById('user-input');
    const query = input.value.trim();
    if (!query) return;

    // 显示用户消息
    appendMessage('user', query);
    input.value = '';

    // 显示加载状态
    const loadingDiv = appendMessage('assistant', '<em>正在为您检索相关法律依据...</em>', true);

    try {
        const resp = await fetch(`${API_BASE}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query, session_id: sessionId })
        });
        const data = await resp.json();

        // 移除加载状态，显示真实回答
        loadingDiv.remove();

        let answerHtml = `<div class="answer-text">${formatAnswer(data.answer)}</div>`;
        if (data.sources && data.sources.length > 0) {
            answerHtml += '<div class="sources"><strong>参考依据：</strong><ul>';
            data.sources.forEach(s => {
                answerHtml += `<li>${s.source} ${s.article}</li>`;
            });
            answerHtml += '</ul></div>';
        }
        answerHtml += `<div class="disclaimer">${data.disclaimer}</div>`;
        answerHtml += `<div class="actions">
            <button onclick="copyAnswer(this)">一键复制</button>
            <button onclick="favoriteAnswer(this, '${data.answer.replace(/'/g,"\\'")}', '${JSON.stringify(data.sources).replace(/'/g,"\\'")}')">收藏</button>
        </div>`;
        appendMessage('assistant', answerHtml);
    } catch (err) {
        loadingDiv.remove();
        appendMessage('assistant', '<span class="error">抱歉，服务暂时不可用：' + err.message + '</span>');
    }
}

function appendMessage(role, content, isHtml) {
    const container = document.getElementById('chat-messages');
    const div = document.createElement('div');
    div.className = `message ${role}`;
    if (isHtml || role === 'assistant') {
        div.innerHTML = content;
    } else {
        div.textContent = content;
    }
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
    return div;
}

function formatAnswer(text) {
    // 简单的换行转段落
    return text.replace(/\n/g, '<br>');
}

function copyAnswer(btn) {
    const answerDiv = btn.parentElement.parentElement.querySelector('.answer-text');
    const text = answerDiv ? answerDiv.innerText : '';
    navigator.clipboard.writeText(text).then(() => {
        const orig = btn.textContent;
        btn.textContent = '已复制';
        setTimeout(() => btn.textContent = orig, 1500);
    });
}

async function favoriteAnswer(btn, answer, sources) {
    const tag = prompt('请输入收藏标签（如：工资、合同解除）', '默认');
    if (!tag) return;
    // 简化实现：存储到 localStorage
    const fav = { answer, sources, tag, time: new Date().toLocaleString() };
    let favs = JSON.parse(localStorage.getItem('law_favorites') || '[]');
    favs.unshift(fav);
    localStorage.setItem('law_favorites', JSON.stringify(favs));
    alert('已收藏！');
}

// Tab 切换
document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById(tab.dataset.tab + '-panel').classList.add('active');

        if (tab.dataset.tab === 'history') loadHistory();
        if (tab.dataset.tab === 'favorites') loadFavorites();
    });
});

document.getElementById('send-btn').addEventListener('click', sendMessage);
document.getElementById('user-input').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendMessage();
});
```

**`frontend/style.css`**：
```css
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #f5f5f5; }
#app { max-width: 800px; margin: 0 auto; height: 100vh; display: flex; flex-direction: column; }

.tabs { display: flex; background: #1a73e8; }
.tab { flex: 1; padding: 12px; border: none; background: transparent; color: rgba(255,255,255,0.7); cursor: pointer; font-size: 15px; }
.tab.active { color: #fff; font-weight: bold; border-bottom: 3px solid #fff; }

.panel { display: none; flex: 1; overflow-y: auto; }
.panel.active { display: flex; flex-direction: column; }

.messages { flex: 1; overflow-y: auto; padding: 16px; }
.message { margin-bottom: 16px; padding: 12px 16px; border-radius: 8px; max-width: 85%; }
.message.user { background: #1a73e8; color: #fff; align-self: flex-end; margin-left: auto; }
.message.assistant { background: #fff; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }

.input-area { display: flex; padding: 12px; background: #fff; border-top: 1px solid #e0e0e0; }
#user-input { flex: 1; padding: 10px 16px; border: 1px solid #ddd; border-radius: 20px; font-size: 15px; outline: none; }
#send-btn { margin-left: 10px; padding: 10px 24px; background: #1a73e8; color: #fff; border: none; border-radius: 20px; cursor: pointer; }

.sources { margin-top: 10px; padding: 10px; background: #f0f7ff; border-radius: 6px; font-size: 13px; }
.sources ul { margin-left: 18px; margin-top: 4px; }
.disclaimer { margin-top: 12px; padding: 8px; background: #fff3e0; border-radius: 6px; font-size: 12px; color: #e65100; }
.actions { margin-top: 8px; display: flex; gap: 8px; }
.actions button { padding: 4px 12px; border: 1px solid #1a73e8; background: #fff; color: #1a73e8; border-radius: 14px; cursor: pointer; font-size: 12px; }
.error { color: #d32f2f; }

#history-panel, #favorites-panel { padding: 16px; background: #fff; }
```

---

## 六、一键启动流程

### 6.1 `start.sh`（Windows 用 `start.bat`）

**`start.bat`**：
```bat
@echo off
echo ========================================
echo   劳动法 RAG 法律咨询系统 - 一键启动
echo ========================================
echo.

REM 1. 检查 Milvus
echo [1/5] 检查 Milvus 服务...
docker ps | findstr milvus >nul
if errorlevel 1 (
    echo Milvus 未启动，正在启动...
    docker-compose -f milvus-standalone-docker-compose.yml up -d
    timeout /t 10 /nobreak
) else (
    echo Milvus 已运行
)

REM 2. 安装 Python 依赖
echo [2/5] 安装 Python 依赖...
pip install -r backend/requirements.txt -q

REM 3. 数据处理
echo [3/5] 处理原始数据...
python scripts/parse_laws.py
python scripts/parse_cases.py

REM 4. 建立向量索引
echo [4/5] 构建向量索引（首次运行需下载模型，约5分钟）...
python scripts/build_index.py

REM 5. 启动后端
echo [5/5] 启动 Flask 后端...
start "LawBackend" python backend/app.py

echo.
echo ========================================
echo   启动完成！
echo   访问前端: 双击 frontend/index.html
echo   API 地址: http://localhost:5000/api
echo ========================================
pause
```

### 6.2 启动步骤总结

| 步骤 | 命令 | 说明 |
|------|------|------|
| 启动 Milvus | `docker-compose -f milvus-standalone-docker-compose.yml up -d` | 确保 Docker 已安装 |
| 安装依赖 | `pip install -r backend/requirements.txt` | Python 3.10+ |
| 处理法条 | `python scripts/parse_laws.py` | 输出 `data/laws_structured.json` |
| 处理案例 | `python scripts/parse_cases.py` | 输出 `data/cases_structured.json` |
| 构建索引 | `python scripts/build_index.py` | 首次需下载 text2vec 模型 |
| 启动后端 | `python backend/app.py` | 监听 5000 端口 |
| 打开前端 | 浏览器打开 `frontend/index.html` | 调用后端 API |

---

## 七、关键配置说明

### 7.1 Embedding 模型选型
论文指定 **shibing624/text2vec-base-chinese**：
- 维数：768
- 针对中文优化，Sentence-BERT 架构
- 首次运行自动从 HuggingFace 下载（~400MB）
- 若下载失败，可替代模型：`BAAI/bge-small-zh-v1.5`（512维）

### 7.2 Milvus 索引参数
| 参数 | 值 | 说明 |
|------|-----|------|
| index_type | HNSW | 图索引，精度高 |
| metric_type | COSINE | 余弦相似度 |
| M | 16 | 图连接数（内存/精度权衡） |
| efConstruction | 200 | 构建时搜索深度 |
| ef (检索时) | 64 | 检索时搜索深度 |

### 7.3 本地 LLM 对接（可选）
论文使用 Qwen-7B-Chat-Int4 量化版。如需真实生成效果，可接入：

```python
# 方案A: 本地部署 Qwen (需要 GPU)
from transformers import AutoModelForCausalLM, AutoTokenizer
model = AutoModelForCausalLM.from_pretrained("Qwen/Qwen-7B-Chat-Int4", device_map="auto")
tokenizer = AutoTokenizer.from_pretrained("Qwen/Qwen-7B-Chat-Int4")

# 方案B: 调用云端 API (通义千问/DeepSeek等)
import requests
def call_llm_api(prompt):
    resp = requests.post("YOUR_LLM_API_URL", json={"prompt": prompt, "max_tokens": 1024})
    return resp.json()["response"]
```

**建议**：先用无LLM的兜底模式跑通数据流，确认检索结果正确后再接入LLM。

---

## 八、预期效果

| 问答示例 | 检索到的法条 | 回答效果 |
|---------|------------|---------|
| "老板拖欠工资怎么办" | 劳动合同法第30条、第85条 | 说明用人单位应按时足额支付工资，逾期不支付需加付赔偿金 |
| "试用期最长多久" | 劳动法第21条 | 试用期最长不超过六个月 |
| "被公司无故开除能赔多少" | 劳动合同法第47条、第87条 | 经济补偿按工作年限计算，违法解除支付二倍赔偿金 |

---

## 九、项目时间线建议

1. **第一天**：安装 Docker + Milvus，验证向量库可用
2. **第二天**：编写并运行 `parse_laws.py` / `parse_cases.py`，检查 JSON 输出
3. **第三天**：运行 `build_index.py`，在 Attu 界面确认数据入库
4. **第四天**：编写 Flask 后端 + RAG 流水线，用 Postman 测试 `/api/chat`
5. **第五天**：编写 Web 前端，联调前后端，测试 5 个典型问题
6. **第六天**：（可选）接入 LLM 模型，对比有无 LLM 的回答质量

---

## 十、常见问题

**Q: Milvus 启动失败？**
A: 确保 Docker 已安装并运行。Windows 下需启用 Hyper-V 或 WSL2 后端。

**Q: text2vec 模型下载慢？**
A: 设置镜像 `export HF_ENDPOINT=https://hf-mirror.com`，或提前手动下载至 `~/.cache/huggingface/`。

**Q: 检索结果不相关？**
A: 调整 `TOP_K_RETRIEVAL`（增大到15-20），检查 `query_rewrite()` 规则是否覆盖了用户高频问法。

**Q: 没有 GPU 能跑吗？**
A: 能。text2vec 在 CPU 上单次编码 < 100ms；Milvus 检索 < 50ms。无 LLM 时用兜底回答模式即可正常运行。
