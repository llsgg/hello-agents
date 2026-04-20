# 简历 & 面试备战（AI-Town）

面向 **LLM 应用 / Agent 工程师 / Game AI 研发** 岗位的精简版。

> 一句话定位：**端到端的多模块 LLM Agent 系统**——3 个有人设、有记忆、有好感度、有外部知识库的 NPC，跑在 Godot 客户端 + FastAPI 后端 + 独立 RAG 服务的三段架构上。
>
> 这不是"调了 OpenAI 写一个 chat demo"，而是"把 prompt、记忆、关系、外部知识这四件事编织成一个对话主线，并讲清每个决策"。

---

## Part 1 · 简历怎么写

### 1.1 项目标题（任选一个）

- **AI-Town：Godot + LLM Agent 的可玩多 NPC 对话系统**
- **基于 hello-agents 框架的 NPC 角色化对话系统（含好感度 + 记忆 + RAG）**
- **泰拉瑞亚主题 AI-Town：Godot 前端 + FastAPI Agent + Wiki RAG 三段架构**

### 1.2 简洁版 bullets（4 行，推荐）

> 每行只突出一个亮点，避免一行塞两件事。

```
AI-Town 多 NPC 对话系统 | Python · FastAPI · Godot 4 · LLM · RAG    [GitHub]
- 设计三段式架构（Godot 4 客户端 / FastAPI Agent 后端 / 独立 RAG 服务），HTTP 解耦使 RAG 故障/重启不影响对话主线，故障时静默降级到无 wiki 上下文。
- 每条玩家消息走 7 步管线：取好感度 → 检索记忆 → 调 RAG → 拼 prompt 调 LLM → 追加引用 → LLM 评分更新好感度 → 写记忆，全程容错且任一子系统失败不打断对话。
- 设计自动好感度系统：用独立 LLM Analyzer 对每轮对话评 0~100 分，三层 JSON 解析兜底（直接 / 子串 / 正则），失败时保持现状不乱涨乱跌；当前等级反向写回 prompt 影响下一次回答语气。
- 接入自研 terraria-rag wiki 检索服务，单次 ~30ms hybrid 查询；后端拼【Terraria 知识】片段进 prompt 并自动追加来源 URL，同时通过 prompt 约束 LLM 不编合成配方/数值，杜绝幻觉。
```

### 1.3 极简版（2 行，给一页简历用）

```
AI-Town 多 NPC 对话系统 | Python · FastAPI · Godot 4 · LLM · RAG
三段架构（Godot / FastAPI Agent / RAG 服务）下的角色化 NPC 对话；7 步 chat 管线整合
prompt 工程、长短期记忆、自动好感度评分（独立 LLM Analyzer + 三层 JSON 兜底）、wiki RAG
检索与 URL 引用追加；任一子系统失败均静默降级，不打断对话主线。
```

### 1.4 写简历时的几条原则

1. **写"7 步管线"和"三段架构"**——比"多智能体系统"具体 10 倍，面试官能追问、你能接住。
2. **量化要诚实**：3 个 NPC、~30 ms RAG 查询、+200 ms 好感度评分、5 条记忆 limit 都是真实数字。别瞎写"提升 90%"。
3. **强调"容错降级"**：这是 LLM 应用最常被问到的工程题——LLM 挂了怎么办、RAG 挂了怎么办、prompt 失败怎么办。本项目每一步都有降级路径，能直接讲。
4. **不要绑死某家 LLM**：项目用 `LLM_BASE_URL`/`LLM_MODEL_ID` 走 OpenAI 兼容协议，简历里写"LLM 后端可换 OpenAI/DeepSeek/通义/本地 Ollama"——展示工程灵活性。
5. **Game AI 角度也能挂**：如果投游戏行业，强调"NPC 各有人设、长短期记忆、关系演化"——比纯 LLM 应用更稀缺。

### 1.5 STAR 详细版（如果有人让你"讲讲这个项目"）

| 段 | 30 秒讲稿 |
|---|---|
| **S**ituation | 想做一个让玩家在 2D 小镇里和 NPC 聊天的 demo。难点不是"接 LLM"，而是怎么让 NPC 有**角色一致性**、**会记事**、**关系会演化**、并且**不胡说八道**。 |
| **T**ask | 设计端到端架构 + 后端管线：3 个 Terraria 主题 NPC（向导/商人/护士）、长短期记忆、自动好感度系统、外部知识库（自研 terraria-rag）。 |
| **A**ction | 三段架构：Godot 客户端 + FastAPI 后端 + 独立 RAG 服务，HTTP 解耦。后端 7 步管线：(1) 取好感度 (2) 检索记忆 (3) 调 RAG (4) 拼增强 prompt 调 LLM (5) 追加 wiki 引用 (6) 用独立 Analyzer LLM 评 0~100 好感度 (7) 写双向对话进记忆。每一步都设容错降级（RAG 失败用空、好感度评分失败保持现状、LLM 失败兜底回复）。 |
| **R**esult | 单进程 1GB RAM 跑 3 NPC，单轮对话 ~1.5s（含 2 次 LLM + 1 次 RAG），故障可独立恢复。每个模块都写了策略文档（`docs/` 5 篇），讲清"为什么这么选"。 |

---

## Part 2 · 高频面试题（15 题，按 LLM 应用 / Agent 岗位热度排序）

> 顺序 = 重要性。前 8 题"必答"，后 7 题"加分项"。每题给"考官在考什么" + "怎么答（提纲）"。

---

### Q1. 你的 NPC 是怎么有"角色感"的？为什么不用 fine-tune？

**考点**：你是否懂 prompt 工程 vs 微调的边界。

**怎么答**：

- 用 **role dict + system prompt 模板**：每个 NPC 7 个字段（personality / expertise / style / hobbies 等），拼成结构化 system prompt。
- 加 **5 条行为准则**：第一人称、字数控制、不说"我是 AI"、可表达情绪等。
- 加 **few-shot 示例**：1 条示范"调 RAG 后自然回答"的样子。
- **为什么不 fine-tune**：(1) 3 个角色样本远远不够 fine-tune；(2) 角色定义需要快速迭代，fine-tune 一轮要重训重发；(3) prompt 工程已经能解决 90% 角色一致性，剩下 10% fine-tune 也未必能根治。

---

### Q2. 短期记忆和长期记忆是怎么设计的？为什么用两种？

**考点**：是否理解 working / episodic / semantic memory 的边界。

**怎么答**：

- **working memory**（容量 10 条 / 2000 token）：刚刚说过的话，类比人脑短期记忆。
- **episodic memory**（容量 100 条）：长期事件式回忆，按相似度检索。
- 单一记忆库会有问题：要么太小装不下长期，要么太大让短期上下文不连贯。
- 我们写入时**双写**（player message + npc response），重要性 0.5/0.6，让 NPC 回复优先级稍高（避免遗忘后只剩玩家说过却忘了自己怎么回的）。
- 检索时 `min_importance=0.3`、`limit=5` —— 5 条进 prompt 是平衡上下文长度和召回的经验值。

---

### Q3. 好感度是怎么自动算的？为什么不用规则？

**考点**：LLM 用作 evaluator 的能力。

**怎么答**：

- 用**独立 LLM Analyzer**（不复用 NPC agent）：单独的 system prompt 要求严格 JSON 输出（`should_change`/`change_amount`/`reason`/`sentiment`）。
- prompt 里给 5 个 few-shot 覆盖 positive/negative/neutral。
- **三层 JSON 解析兜底**：直接 `json.loads` → 找 `{...}` 子串 → 正则提关键字段 → 失败默认"不改变"。
- **为什么不用规则**：规则识别不了讽刺、隐喻、复合情绪。LLM 一次调用 ~200ms 可接受。
- **为什么不用 sentiment 模型**：要再加一个依赖 + 中文 sentiment 选型麻烦。LLM 一站式更省心。

---

### Q4. 为什么 RAG 用 HTTP 调用而不是进程内 import？

**考点**：架构解耦、独立部署、关注点分离。

**怎么答**：

- terraria-rag 启动要加载 BGE-M3（~2.3GB / ~10s）。如果进程内 import，AI-Town 后端每次重启都要等 10 秒——开发期改 prompt 调试代价巨大。
- terraria-rag 的索引重建（`04_index.py --rebuild`）跟 AI-Town 完全无关，HTTP 隔离让它能独立操作。
- HTTP 边界让两个项目**独立 git、独立打包、独立扩缩容**。
- 多一跳网络的代价：本机 <1 ms，远小于一次 RAG 检索本身（~30 ms）和 LLM 生成（~500 ms）。
- 未来要合并很容易：`client.post("/query", ...)` 换成 `from terraria_rag import retrieve` 即可。

---

### Q5. RAG 失败时怎么办？

**考点**：服务降级和容错思维。

**怎么答**：

- `rag_client.query` 用 `try/except Exception` 吞所有异常，**永远返回 `[]`**。
- chat 主流程拿到 `[]` 后：不拼【Terraria 知识】段，回复也不追加「参考:」尾巴，但**正常生成回复**。
- 用户感知：玩家的对话不会中断，只是 NPC 当前一轮答得"不那么权威"。
- 后端日志会打印 `⚠️ RAG 检索失败`，方便排查。生产环境可以加 Prometheus counter 统计失败率。
- 这种"锦上添花"的服务，**绝对不能让它的失败传染主流程**。

---

### Q6. RAG 上下文是怎么塞进 prompt 的？为什么是这个顺序？

**考点**：prompt 编排的工程细节。

**怎么答**：

- 拼接顺序：`好感度 → RAG 知识 → 之前的对话记忆 → 当前消息`。
- **为什么好感度在最上**：让 LLM 看到时立即设定语气基调。
- **为什么 RAG 在记忆之前**：RAG 是"客观知识"，记忆是"主观回忆"，知识应该有更高优先级。
- **为什么当前消息在最末**：LLM 注意力对末尾最强（recency bias），保证它紧扣当前问题。
- 每条 hit 用 `[1] 《标题》 - 章节` 标记 + 截断到 400 字符，让 LLM 知道"这是 N 条独立证据"。
- 不让 LLM 自由引用 url——后端追加，避免幻觉。

---

### Q7. 怎么避免 LLM 用 RAG 上下文却又乱编？

**考点**：是否真的解决过 RAG hallucination。

**怎么答**：

- system prompt 加**两条硬约束**：
  - "**优先依据下文【Terraria 知识】中的内容作答；若与你的常识冲突，以知识为准**"
  - "**若【Terraria 知识】中没有相关信息，坦诚说"这个我也不太清楚"，绝不要编造合成配方/数值/Boss 顺序**"
- 加第三条隐藏约束：**不要泄漏知识来源细节**（"不要说'根据知识库'、'根据上下文'"），让回答自然不穿帮。
- 给一个 few-shot 示例：示范"调 RAG 后自然回答"的样子。
- 这套约束之后，**主观测试**幻觉率明显下降——但不能完全消除（LLM 永远会有少数幻觉，没有银弹）。

---

### Q8. 为什么把好感度评分和回复生成分开？

**考点**：单一职责 + LLM 任务隔离。

**怎么答**：

- 一个 prompt 同时让 LLM "**演角色**" + "**评分情感**" 是两件**互相干扰**的事。
- 演角色要求"自然口语化"，评分要求"严格 JSON"——硬塞一起常见 LLM 就跳出角色或 JSON 解析失败。
- **拆成两个 agent** 后：NPC agent 只管演，Analyzer agent 只管评，各自 prompt 简洁。
- 代价：每轮对话多一次 LLM 调用，延迟翻倍。如果对延迟敏感可以：(a) 改成 N 轮一次评 (b) Analyzer 用更小更便宜的模型 (c) 退化到关键词规则。

---

### Q9. NPC 自言自语是怎么做的？为什么用"批量生成"？

**考点**：成本/延迟/工程实现的平衡。

**怎么答**：

- 每 30s 后台任务调一次 LLM，**一次输出 N 个 NPC 的当前状态**（严格 JSON）。
- 朴素方案：N 个 NPC 各调一次 = N 次请求。批量方案：1 次请求生成 N 个对话，省 N-1 次。
- 解析三层兜底（同好感度评分），失败回退 `preset_dialogues`（按时段/NPC 写死的备选）——保证 NPC 头顶气泡**永远不为空**。
- 用 `asyncio.create_task` 后台跑，不阻塞主请求。

---

### Q10. 你怎么测试这套系统？

**考点**：LLM 应用的测试方法论。

**怎么答**：

- **单元层**：`rag_client` 在 RAG 服务挂了的情况下返回 `[]`、好感度 clamp 到 [0,100]、JSON 三层兜底覆盖到。
- **接口层**：FastAPI `/chat` 给特定 npc_name + message，断言返回结构 + success=True。
- **集成层**：模拟整条 7 步管线，断言"RAG 服务挂时 chat 仍然返回回复"、"LLM 抛异常时返回兜底文案"。
- **主观评测**（最重要也最难）：跑 ~50 句典型玩家话术（问候 / 问 wiki / 闲聊 / 攻击性言论 / 长对话），看：(a) 角色一致性 (b) RAG 命中相关性 (c) 好感度变化是否符合直觉。这部分目前还是**人工评测**。
- 想做自动评测：用更强的 LLM（如 GPT-4）当 judge 评分回复"是否符合角色"——这是 LLM-as-judge 模式。

---

### Q11. 三个 NPC 的记忆是分开还是共享？为什么？

**考点**：状态隔离的设计选择。

**怎么答**：

- **每个 NPC 一个 `MemoryManager`**，`user_id=npc_name`，独立目录 `memory_data/{npc_name}/`。
- 这样 NPC 之间不串台——向导记得自己听过的，商人不知道。
- 这是符合直觉的设计："每个 NPC 各自有自己的回忆"。
- 代价：A NPC 听过的事 B NPC 不知道。要做"小镇事件总线"（所有 NPC 都听到玩家说"我打败了哥布林"），需要引入**共享 episodic memory**——这是 generative agents 的方向，当前 demo 没做。

---

### Q12. 系统延迟是多少？瓶颈在哪？

**考点**：性能分析能力。

**怎么答**：

- 单轮对话 ~1.5 s 左右，瓶颈是**两次 LLM 调用**：
  - 第一次（生成回复）：~700 ms（取决于模型）
  - 第二次（好感度评分）：~300 ms
- 其他步骤都是毫秒级：
  - RAG 检索：~30 ms（warmed up）
  - 记忆检索：~5 ms
  - prompt 拼接：< 1 ms
- 优化方向：(a) 流式 SSE 让玩家先看到回复（评分异步进行）(b) 评分 N 轮一次 (c) 评分用更快的小模型。

---

### Q13. 如果 LLM 没 KEY 程序还能跑吗？

**考点**：演示友好性 + 降级设计。

**怎么答**：

- LLM 初始化失败 → `self.llm = None` → 进入"模拟模式"，所有 NPC 返回固定 `"你好!我是xxx (模拟模式,请配置API_KEY)"`。
- Godot 客户端可以正常显示对话框、UI 不报错。
- 这让"看一眼前后端能不能跑通"的成本极低——新人 clone 仓库直接跑。
- 同样的降级思想用在好感度（无 LLM 时不评分）和批量自言自语（用 preset_dialogues）。

---

### Q14. 为什么用 Godot 4 不用 Unity？

**考点**：技术选型理由。

**怎么答**：

- Godot 4 **开源、轻量、跨平台、自带 GDScript**，对小项目极友好。
- Unity 体积大、需要账号、对 indie / demo 项目过重。
- Godot 的 `HTTPRequest` 节点用起来比 Unity 的 `UnityWebRequest` 简洁。
- 真正的核心在后端 LLM Agent，前端用什么引擎都行——Godot 选型是因为开发效率，不是技术深度。

---

### Q15. 怎么把这套架构推到生产？

**考点**：部署和扩展的工程视角。

**怎么答**：

- **多 worker**：FastAPI 加 gunicorn，但要解决 (1) `affinity_scores` 内存共享（移到 Redis）(2) `MemoryManager` 文件锁（移到数据库或共享存储）。
- **水平扩展 RAG**：terraria-rag 当前是 embedded Qdrant 单进程，要切到 Qdrant server 模式，多个 RAG 实例共享 collection。
- **加监控**：每步管线打 Prometheus counter（RAG 命中率、好感度变化分布、LLM 失败率），Grafana 看板。
- **加限流**：前置 nginx 限玩家 QPS，避免单玩家刷爆 LLM 配额。
- **加 streaming SSE**：当前一次性 JSON，玩家要等 1.5s。SSE 后玩家能看打字机效果，体感快很多。
- **加多玩家会话**：当前 `player_id="player"` 写死，要做 session/login 层。

---

## Part 3 · 加分项 / 反向问公司

### 项目里这些点可以拿来"反问"面试官

- "你们的 LLM 应用怎么处理 hallucination？我项目里走 prompt 硬约束 + 后端追加引用，你们呢？"
- "你们的 LLM 服务怎么做 fallback？我项目里 RAG/记忆/好感度 三层都设了静默降级。"
- "你们做 prompt 优化是手动调还是有评测体系？我目前主观评测，想了解工业界怎么做 LLM-as-judge。"
- "你们的 Agent 系统是单 prompt 多步 reasoning（ReAct），还是拆成多个 agent？我项目里 NPC agent + Analyzer agent 是后者。"

---

下一步：

- 想知道每个细节的工程依据 → [`architecture.md`](./architecture.md) §6 trade-off 速查
- 想看 7 步管线代码细节 → [`agents.md`](./agents.md) §4
