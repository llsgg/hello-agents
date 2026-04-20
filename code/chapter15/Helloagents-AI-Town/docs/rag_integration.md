# 与 terraria-rag 集成

> 默认你看过 [`agents.md`](./agents.md) §4 第 3 / 5 步。这里专讲 AI-Town 后端如何调用 [terraria-rag](../../terraria-rag) 的 `/query`，把 wiki 知识塞进 NPC 上下文，并在回复末尾追加引用。

---

## 1. 核心权衡：HTTP 而非 in-proc

terraria-rag 是一个**完整的 RAG 服务**：BGE-M3（~2.3 GB）+ Qdrant + FastAPI。AI-Town 后端有两种集成方式：

| 方式 | 优 | 劣 |
|---|---|---|
| **A. HTTP 调用 ✅ 我们的选择** | 解耦、独立部署、独立重启、AI-Town 进程小 | 多一跳网络（local <1ms）、要管两个端口 |
| B. 进程内 import | 一次启动、零网络 | AI-Town 启动 +10s 加载模型、内存翻倍、和 RAG 共享生命周期 |

**B 看起来更省事**，但在 demo 阶段反而更糟：

- AI-Town 后端代码会改得很频繁（NPC、prompt、记忆调试），如果每次重启都加载 BGE-M3 要等 ~10 秒
- terraria-rag 那边的索引重建（`04_index.py --rebuild`）和 AI-Town 完全无关，没必要让 AI-Town 跟着重启
- HTTP 边界让两个项目可以独立 git 提交、独立打包

**未来想合并**也很简单：HTTP `client.post("/query", ...)` 换成 `from terraria_rag import retrieve`，调用形式不变。

---

## 2. 客户端实现：`rag_client.py`

```python
class RAGClient:
    def __init__(self, base_url, top_k=5, timeout=5.0, enabled=True):
        self.base_url = base_url.rstrip("/")
        self.top_k = top_k
        self.timeout = timeout
        self.enabled = enabled
        self._client = httpx.Client(timeout=timeout) if enabled else None

    def query(self, query: str, top_k: int | None = None) -> list[dict]:
        if not self.enabled or not self._client or not query.strip():
            return []
        try:
            r = self._client.post(
                f"{self.base_url}/query",
                json={"query": query, "top_k": top_k or self.top_k},
            )
            r.raise_for_status()
            return r.json().get("hits") or []
        except Exception as e:        # ⚠️ 故意吞所有异常
            print(f"⚠️  RAG 检索失败: {e}")
            return []
```

5 行代码，3 个设计决策：

### 2.1 失败永远返回空列表

`except Exception` 是**有意为之**。RAG 是"锦上添花"，不该让它的故障打断对话主线：

- 服务没起 → `ConnectionError` → 返回 `[]` → NPC 用 LLM 常识回答
- 超时 → `httpx.ReadTimeout` → 返回 `[]` → 同上
- 服务返回 500 → `raise_for_status` → 返回 `[]` → 同上
- 服务返回非法 JSON → `JSONDecodeError` → 返回 `[]` → 同上

代价：**RAG 挂了你不会立刻知道**，要看后端日志的 `⚠️ RAG 检索失败` 行。生产环境可以加一个 `httpx.AsyncClient` + Prometheus counter。

### 2.2 复用连接（`httpx.Client`）

每个对话都要查 RAG，单进程长期运行——**不要**每次新建 `httpx.Client`。`httpx.Client()` 维持长连接池，省了每次 TCP 握手 ~1ms。

### 2.3 全局单例 `get_rag_client()`

```python
_rag_client = None
def get_rag_client():
    global _rag_client
    if _rag_client is None:
        from config import settings
        _rag_client = RAGClient(...)
    return _rag_client
```

避免 `agents.py` 里每次都 new 一个。**注意 lazy import** `from config import settings`——延迟到第一次调用，避免循环 import。

---

## 3. 配置：`.env` 全可调

```env
RAG_ENABLED=true
RAG_BASE_URL=http://localhost:8001
RAG_TOP_K=5
RAG_TIMEOUT=5
RAG_MAX_CITATIONS=2
RAG_SNIPPET_MAX_CHARS=400
```

| 变量 | 含义 | 默认 | 调小变化 |
|---|---|---|---|
| `RAG_ENABLED` | 总开关 | `true` | `false` 后所有 NPC 退化到无 wiki 知识 |
| `RAG_BASE_URL` | terraria-rag 地址 | `http://localhost:8001` | 远程部署时改这里 |
| `RAG_TOP_K` | 单次检索返回多少 chunks | `5` | 调小省 token，但召回率下降 |
| `RAG_TIMEOUT` | HTTP 超时（秒） | `5` | 调小提高失败率（terraria-rag 本身查询 ~30 ms 但加上首次 BGE-M3 加载会慢） |
| `RAG_MAX_CITATIONS` | 回复末尾最多挂几条引用 | `2` | 0 = 不挂引用 |
| `RAG_SNIPPET_MAX_CHARS` | 每条 chunk 文本截断长度 | `400` | 调小防 prompt 撑爆 |

---

## 4. 上下文拼接：`_build_rag_context`

```python
def _build_rag_context(self, hits):
    if not hits:
        return ""

    max_chars = settings.RAG_SNIPPET_MAX_CHARS
    lines = ["【Terraria 知识】(来自 Wiki 检索,请优先据此作答)"]
    for i, h in enumerate(hits, 1):
        title   = (h.get("title") or "").strip()
        section = (h.get("section_path") or "").strip()
        text    = (h.get("text") or "").strip().replace("\n\n", "\n")
        if max_chars and len(text) > max_chars:
            text = text[:max_chars].rstrip() + "..."
        head = f"[{i}] 《{title}》"
        if section:
            head += f" - {section}"
        lines.append(head)
        lines.append(text)
    return "\n".join(lines)
```

输出长这样（玩家问"飞行员风镜"）：

```
【Terraria 知识】(来自 Wiki 检索,请优先据此作答)
[1] 《飞行员风镜》 - 飞行员风镜 > 获取
秃鹰在沙漠生物群系出现。哈比在浮空岛...
[2] 《浮空岛》 - 浮空岛 > 战利品
浮空岛宝箱有概率掉落天空磨石...
```

**为什么用「[1]」「《》」这些标记**：

- `[1]` 给 LLM 一个"这是第 N 条独立证据"的提示，鼓励它综合多条
- `《》` 是中文书名号，比 `"` 更显眼，让 LLM 不会把标题当成正文一起读
- `>` 表示章节路径，让 LLM 知道这段在 wiki 哪个层级

**不让 LLM 自由引用 url**：因为 hits 里的 url 直接由后端追加（见 §5），LLM 不需要看 url——少几个 token，也避免幻觉 url。

---

## 5. 末尾追加引用：`_append_citations`

```python
def _append_citations(self, response, hits):
    limit = max(0, settings.RAG_MAX_CITATIONS)
    if limit == 0:
        return response

    seen, cites = set(), []
    for h in hits:
        title, url = h.get("title", "").strip(), h.get("url", "").strip()
        if not url or (title, url) in seen: continue
        seen.add((title, url))
        cites.append(f"《{title}》 {url}")
        if len(cites) >= limit: break

    if not cites: return response
    return f"{response}\n\n参考: " + " | ".join(cites)
```

效果：

```
飞行员风镜是哈比人的稀有掉落,运气好的话在浮空岛附近就能拿到。

参考: 《飞行员风镜》 https://terraria.wiki.gg/zh/wiki/飞行员风镜 | 《浮空岛》 https://...
```

**为什么后端追加而不是 LLM 自己写**：

| | LLM 写 | 后端写 |
|---|---|---|
| 一致性 | 时有时无、格式不统一 | 100% 一致 |
| 准确 | 可能幻觉 url | 100% 准（直接来自 hits） |
| 可控 | 改要重新 prompt | 改一行代码、加 `RAG_MAX_CITATIONS` 调节 |

---

## 6. RAG 在 chat 流程的位置（再强调一次）

```
1. 取好感度
2. 检索记忆
3. 调 RAG ───────┐
                 │
4. 拼 prompt(好感度 + RAG + 记忆 + 当前消息) → LLM
                 │
5. _append_citations ←──── 用第 3 步的 hits 追加 url
                 │
6. 评分好感度
7. 写记忆
```

**RAG 不参与第 6/7 步**：

- 第 6 步评分只看玩家话和 NPC 回复的情感，wiki 知识无关。
- 第 7 步把对话写记忆——故意**不写 RAG hits**，这是冗余（wiki 永远在那查得到）。

---

## 7. 调用统计与开销

| 指标 | 估算 |
|---|---|
| 每次 chat 的 RAG 调用 | 1 次 |
| 单次 RAG 延迟（terraria-rag 已 warmed up） | ~30 ms（query encode + Qdrant search） |
| 单次 RAG 延迟（冷启动） | +10 s（首次加载 BGE-M3） |
| Prompt 多带的 token | top_k=5 × 400 chars × 1.5 ≈ 3000 token（中文） |

**冷启动**会让玩家第一句话等很久——所以建议 terraria-rag 先起，启动日志看到 `[boot] Ready` 再起 AI-Town。

---

## 8. 何时不调 RAG

当前**每条玩家消息都查**——简单暴力。但有些场景明显不必要：

- 玩家说"你好" / "再见" / "你叫什么名字"
- 商人不需要查"克苏鲁之眼"的攻略
- 系统消息 / 测试消息

未来想做的"RAG 路由"：

```python
# 选项 A: 关键词
TERRARIA_KEYWORDS = ["飞行员", "克苏鲁", "Boss", "合成", "矿石", ...]
if not any(kw in message for kw in TERRARIA_KEYWORDS):
    rag_hits = []  # 跳过 RAG

# 选项 B: 让 LLM 先判断
need_rag = self.llm.invoke([{"role": "user",
    "content": f"是否需要查泰拉瑞亚 wiki 才能答这句话: {message} 只回答 yes/no"}])
if "yes" not in need_rag.lower():
    rag_hits = []

# 选项 C: 按 NPC 类型
if npc_name in {"商人", "护士"}:  # 这俩不需要博物级知识
    rag_hits = []
```

每种都是 5 行代码，主流程不动。当前没做是因为**全开**最简单，token 开销在可接受区间。

---

## 9. 错误样例与日志

启动时（terraria-rag 已起）：

```
📚 RAG 客户端已就绪 -> http://localhost:8001 (top_k=5)
```

每次对话（命中）：

```
📚 RAG 命中 5 条 wiki 片段 (top1: 《飞行员风镜》)
```

每次对话（未命中）：

```
📚 RAG 未命中相关 wiki 片段
```

terraria-rag 没起：

```
⚠️  RAG 检索失败 (http://localhost:8001/query): ConnectError(...)
📚 RAG 未命中相关 wiki 片段
```

注意"失败"不会让 chat 退出——你会看到 NPC 仍然给了一个不带「参考:」尾巴的回答。

---

## 10. 不采用的方案

| 方案 | 为什么没用 |
|---|---|
| 异步检索（`asyncio` + `httpx.AsyncClient`） | chat 是同步函数，硬改成 async 要传染整条调用链；当前同步 +30 ms 可接受 |
| 把 RAG 检索结果写进记忆 | 冗余且会污染记忆检索（玩家还没说过的事不该出现在"之前的对话") |
| 用 RAG 的 `score` 阈值过滤低分 hits | terraria-rag 用的是 RRF 分数，**只在同次 response 内可比**，没法用绝对阈值。要过滤先看 §8 的"路由"方案 |
| 不调 RAG，直接给 LLM 接 wiki 全文 | 浪费 token、上下文撑爆、向量检索在召回上明显赢 |
| 让 RAG 服务也做 LLM 生成（即一个 `/answer` 端点） | terraria-rag 项目刻意只做检索（见它自己 docs/api.md §1）。把生成留在 AI-Town 这一层符合责任划分 |

---

## 11. 改这一层的注意事项

- **永远不要在 `RAGClient.query` 里抛异常**——即使你想加新的错误类型，也用 `print + return []` 兜底。
- **改 `_build_rag_context` 的格式**：注意 LLM 已经习惯了「[1] 《标题》 - 章节」这种结构（来自 prompt 里第 3 条规则提到的"知识"），改了格式建议同时调示例。
- **加新字段到 hits**（比如 reranker 分数）：在 `_build_rag_context` 里加进 head 行；同步 [`agents.md`](./agents.md) §4 第 3 步示例。
- **想换 RAG 服务**（比如不用 terraria-rag，用 DuckDuckGo / Tavily）：换 `query()` 实现，hits 字段保持 `{title, section_path, url, text, score}` 一致即可。

---

下一步：

- [`agents.md`](./agents.md) §4 第 4 步看 prompt 拼接顺序
- [terraria-rag 的 docs/api.md](../../terraria-rag/docs/api.md) 看被调端的设计
