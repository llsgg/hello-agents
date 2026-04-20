# NPC 记忆系统

> 本篇默认你已读过 [`agents.md`](./agents.md) §4 第 2 步和第 7 步。这里展开"记忆是怎么存、怎么查、怎么忘"的。

---

## 1. 不自己写一套

我们没自己实现"记忆"，直接用 `hello-agents` 框架的 `MemoryManager`：

```python
from hello_agents.memory import MemoryManager, MemoryConfig, MemoryItem
```

为什么不自己造轮子：

- 这是 hello-agents 教学项目自带的能力，重新发明一遍偏离主题。
- `MemoryManager` 已经把 working / episodic / semantic / perceptual 四种记忆抽象好了。
- 我们只需要决定**用哪几种** + **配置参数** + **什么时候 add / retrieve**。

---

## 2. 我们启用了哪些类型

```python
MemoryManager(
    config=memory_config,
    user_id=npc_name,
    enable_working=True,    # ✅ 工作记忆（短期）
    enable_episodic=True,   # ✅ 情景记忆（长期）
    enable_semantic=False,  # ❌ 语义记忆（与玩家对话场景关系不大）
    enable_perceptual=False # ❌ 感知记忆（不接图像/音频）
)
```

| 类型 | 角色 | 类比 |
|---|---|---|
| **working** | 容量小、刚发生的几条对话；超容量自动转入 episodic | 你"短期记忆"里那 7 条信息 |
| **episodic** | 长期、按事件存储；可按相似度检索 | 你能回忆起来的具体往事 |
| semantic | 抽象知识 / 概念 | "鸟会飞"这种知识 |
| perceptual | 感知输入（图像、音频特征） | 你脑海中的图片回忆 |

游戏 NPC 的"记忆"本质就是"我和这个玩家以前聊过什么"——天然契合 working + episodic。

---

## 3. 配置参数

```python
MemoryConfig(
    storage_path=memory_dir,         # backend/memory_data/{npc_name}/
    working_memory_capacity=10,       # 最近 10 条
    working_memory_tokens=2000,       # 同时不超 2000 token
    episodic_memory_capacity=100,     # 长期最多 100 条
    enable_forgetting=True,           # 允许遗忘
    forgetting_threshold=0.3          # 重要性 < 0.3 → 遗忘候选
)
```

| 参数 | 取值依据 |
|---|---|
| `working_memory_capacity=10` | 玩家通常单次会话 5~15 轮，10 条够覆盖完整短期上下文 |
| `working_memory_tokens=2000` | 防止单次对话特别长把短期记忆撑爆 |
| `episodic_memory_capacity=100` | 单 NPC 100 条长期记忆 ≈ 50 轮历史对话；够个人化感受，又不至于让检索慢 |
| `forgetting_threshold=0.3` | 和 `add_memory(importance=0.5/0.6)` 配合——普通对话不会被遗忘，只有手动标低的才会 |

每个 NPC **独立目录**：`backend/memory_data/{npc_name}/`，互不干扰。

---

## 4. 写入：每轮对话两条

`_save_conversation_to_memory()` 把每轮对话存为**两条**：

```python
# 玩家消息 (importance=0.5)
memory_manager.add_memory(
    content=f"玩家说: {player_message}",
    memory_type="working",
    importance=0.5,
    metadata={
        "speaker": "player",
        "player_id": player_id,
        "session_id": player_id,
        "timestamp": ...,
        "affinity": ...,           # ⭐ 当时的好感度快照
        "affinity_change": ...,    # ⭐ 这轮好感度变化
        "sentiment": ...,          # ⭐ 情感倾向
        "context": {"interaction_type": "dialogue", "npc_name": npc_name},
    },
)
# NPC 回复 (importance=0.6)
memory_manager.add_memory(...)
```

**为什么把好感度信息也塞 metadata**：

- 调试时翻记忆能直接看到"那次对话好感度涨了多少"。
- 未来要做"NPC 翻旧账"时（"上次你那么对我，现在又来"），可以基于 metadata 过滤。

**为什么 NPC 回复 importance 高 0.1**：

- 遗忘阈值 0.3 之下时，玩家说的更可能被忘掉，NPC 回复更可能保留——这样不会出现"NPC 记得自己说过但不记得对方说过什么"的反向尴尬（虽然现在阈值 0.3 都不会触发遗忘）。
- 如果要 cost-down：把 `working_memory_capacity` 调到 5，重要性差 0.1 才会显出区别。

---

## 5. 检索：在 chat 第 2 步

```python
relevant_memories = memory_manager.retrieve_memories(
    query=message,
    memory_types=["working", "episodic"],
    limit=5,
    min_importance=0.3,
)
```

| 参数 | 含义 |
|---|---|
| `query=message` | 用玩家当前消息做检索条件，找语义相关的过往对话 |
| `memory_types=["working", "episodic"]` | 短期 + 长期都搜，不要 semantic / perceptual |
| `limit=5` | 最多 5 条进 prompt，避免上下文过长 |
| `min_importance=0.3` | 和 `forgetting_threshold` 一致，反正快被忘的就别检索了 |

返回结果在 `_build_memory_context()` 拼成：

```
【之前的对话记忆】
[10:23] 玩家说: 你好
[10:23] 我说: 你好,冒险者!
[10:24] 玩家说: 怎么获得飞行员风镜?
```

时间戳保留小时:分钟，让 LLM 能感知"刚刚说的"还是"很久前说的"。

---

## 6. 遗忘机制

`enable_forgetting=True` + `forgetting_threshold=0.3`：

- 容量超限时，重要性 < 0.3 的记忆**优先被淘汰**。
- 当前所有记忆 importance 是 0.5 / 0.6，**实际上不会被遗忘**——这是有意的。
- 如果要让 NPC 真的"忘事"，把某些类型的对话存为 `importance=0.2`（比如纯口水话）。

**未来想做的优化**：

- 让 LLM 在写入前评估 importance（"这是重要事件吗？"）→ 自动分级。
- 让"被频繁检索"的记忆 importance 提升（spaced repetition 思路）。

---

## 7. 持久化

`storage_path=memory_dir` 会把记忆**自动落盘**为 JSON：

```
backend/memory_data/
├── 向导/
│   ├── working_memory.json
│   └── episodic_memory.json
├── 商人/
└── 护士/
```

后端重启不丢，玩家下次进来 NPC 还记得他。

**清空某 NPC 记忆**（调试 / 测试）：

```bash
curl -X DELETE http://localhost:8000/npcs/向导/memories
# 或带 ?memory_type=working 只清工作记忆
```

或者直接删 `memory_data/向导/` 目录然后重启。

---

## 8. 调试：看记忆里都有啥

```bash
curl http://localhost:8000/npcs/向导/memories?limit=20
```

返回（精简）：

```json
{
  "npc_name": "向导",
  "memories": [
    {
      "id": "...",
      "content": "玩家说: 你好",
      "type": "working",
      "importance": 0.5,
      "timestamp": "2026-04-20T10:23:15",
      "metadata": {
        "speaker": "player",
        "affinity": 50.0,
        "affinity_change": 0,
        "sentiment": "neutral",
        ...
      }
    },
    ...
  ],
  "total": 20
}
```

---

## 9. 不采用的方案

| 方案 | 为什么没用 |
|---|---|
| 自己拿 list 存最近 N 条 | working memory 的能力 `MemoryManager` 已经做了，连同序列化、重要性、检索一并提供 |
| 用 SQLite | 我们 N=3 个 NPC × 100 条 = 300 条，json 完全够用，避免引入 SQL 抽象 |
| 让所有 NPC 共享一个 MemoryManager（用 user_id 区分） | 也行，但 `hello-agents.MemoryManager` 自己持久化时按 user_id 分文件，独立 manager 反而更清晰 |
| 把记忆塞进 LLM 的 system prompt 而不是 user message | 一些 LLM 对 system prompt 长度敏感；放 user message 更通用 |

---

## 10. 改这一层的注意事项

- **改 `working_memory_capacity` 后**：旧记忆不会失效，但下次检索会只看新容量。
- **不要把超长内容写入记忆**：单条 importance + 内容会全部进 episodic，超长 chunk 会撑大检索；如果要存"剧情大事记"，截断到 200 字以内。
- **不要把 RAG hits 也写记忆**：这是冗余，wiki 永远在那里查得到，写到记忆只会让检索越来越乱。
- **改 `min_importance` 不会清旧数据**，只是检索时跳过；想真正清理低重要性记忆，写一个 `purge_low_importance` 脚本。

---

下一步：

- [`affinity.md`](./affinity.md) — 那个塞进 metadata 的 affinity / sentiment 是怎么来的
- [`rag_integration.md`](./rag_integration.md) — RAG 检索结果是怎么并入 prompt 的
