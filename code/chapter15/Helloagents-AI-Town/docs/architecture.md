# 系统架构

读这一份就能拿到全局图。后面每一份模块文档都默认你已经看过这份。

---

## 1. 我们在做什么

一个**可玩的 2D 小镇**：玩家在 Godot 客户端里走动，靠近 NPC 按 `E` 触发对话；后端把玩家消息送进 LLM，结合**短期 + 长期记忆**、**好感度**、和**Terraria Wiki 的 RAG 检索**，生成一段贴合 NPC 角色的回复返回前端。

三件事同时发生：

1. **角色感**：每个 NPC 有自己的人设、专长、说话风格，prompt 里持续注入。
2. **关系演化**：每次对话由一个独立的 LLM 评分 0~100 范围内的好感度，并把当前关系等级写回 prompt，影响下次回答的语气。
3. **知识可信**：通用 LLM 不一定知道泰拉瑞亚里"飞行员风镜"是怎么获得的，所以每条玩家消息都先去 [terraria-rag](../../terraria-rag) 查一遍 wiki，把片段塞进上下文，并在回复末尾追加来源链接。

**故意没做**：

- 没做 NPC 之间的自主对话 / 计划系统（不是 Smallville 那种 generative agents）。
- 没做战斗 / 物品系统（这是聊天 demo，不是游戏）。
- 后端不直接调用 Terraria 游戏，wiki 是**单向只读**输入。

---

## 2. 设计原则（按重要性排序）

1. **三段进程，独立部署**：Godot（前端）/ FastAPI（后端，含 LLM + 记忆 + 好感度）/ terraria-rag（独立的 RAG 服务）。三者只通过 HTTP 通信，挂一个不影响另外两个能继续跑。
2. **RAG 永远不能让对话挂掉**：检索失败、超时、服务没起，都静默降级到"无 wiki 上下文"，玩家照常能聊天。
3. **每个 NPC 一份独立记忆**：用 NPC 名字当 `user_id` 隔离 working/episodic memory；不串台。
4. **配置走 `.env`**：换 LLM、换 RAG 地址、换 NPC 更新间隔都改环境变量，不改代码。
5. **降级 > 报错**：LLM 没 KEY → 进"模拟模式"返回固定回复；RAG 挂 → 不带 wiki 上下文；好感度分析失败 → 保持当前好感度不变。

---

## 3. 三段架构数据流（一图）

```
┌────────────────────────────────────────────────────────┐
│  Godot Client (helloagents-ai-town/)                   │
│  ├─ player.gd  : WASD 移动、E 键触发交互                  │
│  ├─ npc.gd     : 静态立绘 + flip_h 朝向 + 巡逻 AI         │
│  ├─ dialogue_ui.gd : 对话框 UI                           │
│  └─ api_client.gd  : HTTPRequest → 后端                   │
└──────────────────────────┬─────────────────────────────┘
                           │ POST /chat
                           │ GET  /npcs, /npcs/status, ...
                           ▼
┌────────────────────────────────────────────────────────┐
│  FastAPI Backend (backend/main.py, :8000)              │
│  ┌──────────────────────────────────────────────────┐  │
│  │ NPCAgentManager (agents.py)                      │  │
│  │ ├─ 1. RelationshipManager.get_affinity()         │  │
│  │ ├─ 2. MemoryManager.retrieve_memories()          │  │
│  │ ├─ 3. RAGClient.query()  ──────────────────┐     │  │
│  │ ├─ 4. SimpleAgent.run(enhanced_prompt)     │     │  │
│  │ ├─ 5. _append_citations()                  │     │  │
│  │ ├─ 6. RelationshipManager.analyze_and_update()   │  │
│  │ └─ 7. MemoryManager.add_memory(对话双方)         │  │
│  └──────────────────────────────────────────────────┘  │
│                                                │       │
│  ┌──────────────────────────────────────────┐ │       │
│  │ NPCStateManager (state_manager.py)       │ │       │
│  │ └─ 后台 30s 一次批量生成 NPC 自言自语       │ │       │
│  └──────────────────────────────────────────┘ │       │
└────────────────────────────────────────────────┼───────┘
                                                 │ POST /query
                                                 ▼
┌────────────────────────────────────────────────────────┐
│  terraria-rag (FastAPI, :8001)  ← 独立项目              │
│  └─ /query: BGE-M3 hybrid 检索 → wiki chunks            │
└────────────────────────────────────────────────────────┘
```

---

## 4. 模块职责清单（后端）

| 文件 | 职责 | 详细文档 |
|---|---|---|
| `agents.py` | NPC 角色定义、`NPCAgentManager`、chat 主流程（7 步管线） | [`agents.md`](./agents.md) |
| `relationship_manager.py` | 好感度系统：用 LLM 分析对话情感，更新 0~100 的分数和等级 | [`affinity.md`](./affinity.md) |
| `rag_client.py` | terraria-rag HTTP 客户端，含降级、超时、单例 | [`rag_integration.md`](./rag_integration.md) |
| `state_manager.py` + `batch_generator.py` | 后台定时批量生成 NPC 自言自语（用一次 LLM 调用产出 N 个 NPC 的当前状态） | [`agents.md`](./agents.md) §4 |
| `main.py` | FastAPI app、路由、生命周期、CORS | — |
| `models.py` | pydantic schemas | — |
| `config.py` | pydantic-settings，`.env` 加载 | — |
| `logger.py` | 对话日志（按日期切，控制台 + 文件双输出） | — |
| `memory`（依赖 `hello-agents` 框架） | 工作记忆 + 情景记忆 + 遗忘 | [`memory.md`](./memory.md) |

---

## 5. 一次完整对话经过的 7 步（chat pipeline）

> 这是后端最核心的代码路径，整段在 `agents.py` 的 `NPCAgentManager.chat()` 里。

```
玩家消息  msg = "怎么获得飞行员风镜?"
              │
              ▼
1. 取好感度  → "【当前关系】你与玩家的关系: 友好 (好感度 55/100)"
              │
              ▼
2. 检索记忆  → "【之前的对话记忆】[10:23] 玩家说: 你好"
              │
              ▼
3. 调 RAG    → "【Terraria 知识】[1] 《飞行员风镜》-获取  秃鹰..."
              │       (失败/超时则静默跳过)
              ▼
4. 拼 prompt → system_prompt + 上述三段 + "【当前对话】冒险者: ..."
   调 LLM    → "这个嘛,飞行员风镜是哈比人的稀有掉落..."
              │
              ▼
5. 追加引用  → "...浮空岛附近就能拿到。\n\n参考: 《飞行员风镜》 https://..."
              │
              ▼
6. LLM 评分  → analyzer_agent 输出 {change_amount: +5, sentiment: positive}
              → 好感度 55 → 60，等级 友好 → 友好（未升）
              │
              ▼
7. 写记忆    → working memory 追加 ("玩家说: ...", "我说: ...")
              │
              ▼
返回回复给前端
```

每一步**都允许失败而不打断主线**：

- 第 1/6 步失败 → 当前不改好感度
- 第 2/7 步失败 → 该轮无记忆上下文 / 不写入新记忆
- 第 3 步失败 → 无 wiki 上下文，回复也不带「参考:」尾巴
- 第 4 步失败 → 兜底返回 "抱歉,我现在有点忙..."

---

## 6. 关键 trade-off 速查

| Trade-off | 我们的选择 | 代价 |
|---|---|---|
| RAG 进程内 import vs HTTP 调用 | **HTTP 调用 terraria-rag :8001** | 多一跳网络（local <1ms），但解耦了模型加载、能独立重启、AI-Town 后端进程小 |
| 每条消息都查 RAG vs LLM 判断要不要查 | **每条都查** | 多花一次 ~30ms 检索，但实现简单、不会漏；闲聊"你好"也走但 hits 通常没相关性 |
| RAG 上下文塞进 prompt vs 调用 function call | **塞 prompt** | 直接、所有 LLM 都支持；坏处是占 token |
| 每个 NPC 独立记忆 vs 全局共享记忆 | **独立** | 更符合"NPC 各自有自己的回忆"直觉；不能让 A NPC 知道 B NPC 听过的事 |
| 好感度用 LLM 分析 vs 写规则 | **LLM** | 自然、能识别讽刺/隐喻；坏处是一次对话多调一次 LLM（~2x 延迟） |
| 模拟模式（无 KEY） vs 启动报错 | **降级** | 程序可以跑，能演示 UI；坏处是新人可能不知道为什么 NPC 老说同一句话 |
| 一次 LLM 生成 N 个 NPC 状态 vs N 次调用 | **一次（batch_generator）** | 后台对话更新 30s 一次，省 N-1 次 token |

---

## 7. 端口与进程

| 进程 | 默认端口 | 作用 | 何时启动 |
|---|---|---|---|
| terraria-rag | `8001` | wiki 检索 | **第一**（启动慢，~10s 加载 BGE-M3） |
| AI-Town backend | `8000` | LLM 对话、记忆、好感度 | **第二** |
| Godot 客户端 | — | 渲染、玩家输入 | **最后** |

如果 terraria-rag 不起，AI-Town 后端**仍然能起**——RAG 调用会快速失败、对话照常返回（只是没有 wiki 知识和引用）。

---

## 8. 数据落盘 layout

```
backend/
├── memory_data/
│   ├── 向导/                   # NPC 各自一个目录
│   │   ├── working_memory.json
│   │   └── episodic_memory.json
│   ├── 商人/
│   └── 护士/
└── logs/
    ├── dialogue_2026-04-20.log  # 按日期切
    ├── dialogue_2026-04-21.log
    └── ...
```

好感度状态是**只在内存里**（重启即丢）——这是个"演示型"游戏，不是要做存档。要持久化加 SQLite 5 行就行（见 `affinity.md` §5）。

---

## 9. 不在范围内（intentionally out of scope）

- **多人在线**：所有玩家共用一个 `player_id="player"`。要做多人加 session/login 层。
- **NPC 自主行为**：没有 plan/reflect 循环；NPC 只在**被动**收到玩家消息或**被动**等待批量更新时"开口"。
- **战斗 / 物品 / 任务**：纯聊天 demo。
- **流式回复 (SSE)**：当前是一次性 JSON。要打字机效果改 main.py 用 `StreamingResponse`。
- **Wiki 写入**：terraria-rag 是只读的，AI-Town 也不会去改。

---

## 10. 扩展点

| 想做的事 | 主要改动点 |
|---|---|
| 新增一个 NPC | `agents.py` 的 `NPC_ROLES` 加一项；Godot `main.tscn` 加节点；如果走静态立绘加 png + .import |
| 换 LLM | `.env` 改 `LLM_BASE_URL` / `LLM_MODEL_ID` / `LLM_API_KEY`，无需改代码 |
| 关闭 RAG | `.env` 改 `RAG_ENABLED=false`，重启后端 |
| 让 RAG 不那么"百科" | 改 `agents.py` 的 system prompt，弱化"优先依据知识"那一条 |
| 持久化好感度 | `relationship_manager.py` 的 `affinity_scores` dict 改 SQLite/JSON 文件，启动加载、变更时刷盘 |
| 加流式回复 | `main.py` 的 `/chat` 改 `StreamingResponse`；Godot 用 `HTTPRequest` 的 chunked 模式（要重写 `api_client.gd`）|
| 加 RAG 路由（不是每条都查） | `agents.py` chat 第 3 步前加关键词 / LLM 路由，命中关键词才调 RAG |
| 加 NPC 跨人记忆 | 引入"事件总线" / 共享 episodic memory，所有 NPC 都监听 |

---

下一步建议读：

- 想理解 NPC 怎么生成回复 → [`agents.md`](./agents.md)
- 想理解记忆机制 → [`memory.md`](./memory.md)
- 想理解好感度 → [`affinity.md`](./affinity.md)
- 想理解和 terraria-rag 如何对接 → [`rag_integration.md`](./rag_integration.md)
- 想准备简历 / 面试 → [`interview.md`](./interview.md)
