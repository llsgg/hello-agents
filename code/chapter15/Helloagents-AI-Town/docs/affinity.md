# 好感度系统

> 默认你看过 [`agents.md`](./agents.md) §4 第 1 步和第 6 步。这里展开 `relationship_manager.py` 是怎么用 LLM 给一段对话打分、并把结果写回 prompt 的。

---

## 1. 设计目标

- 玩家每说一句话，NPC 回完之后**自动**评估这次互动是友好/中立/敌意，更新一个 0~100 的好感度数字
- 当前好感度等级反过来**塑造下一次回复的语气**——挚友会用昵称、陌生会冷淡
- 全自动，无需玩家或开发者手动打分
- 失败时**保持现状**，不会乱涨乱掉

---

## 2. 数据结构

```python
self.affinity_scores: Dict[str, Dict[str, float]] = {}
# {
#   "向导":  {"player": 65.0, "player2": 30.0},
#   "商人":  {"player": 50.0},
#   "护士":  {"player": 78.0},
# }
```

只在内存里。重启即重置为 50（中立）。要持久化看本文 §6。

`get_affinity()` 第一次访问时初始化为 **50**——半斤八两的"刚认识"。

---

## 3. 等级与风格修饰词

```python
def get_affinity_level(affinity):
    if affinity >= 80: return "挚友"
    if affinity >= 60: return "亲密"
    if affinity >= 40: return "友好"
    if affinity >= 20: return "熟悉"
    return "陌生"

def get_affinity_modifier(affinity):
    if affinity >= 80: return "非常热情友好,像老朋友一样亲切,愿意分享私人话题"
    if affinity >= 60: return "友好热情,愿意多聊,会主动关心对方"
    if affinity >= 40: return "礼貌友善,正常交流,保持专业"
    if affinity >= 20: return "礼貌但略显生疏,回答简洁"
    return "冷淡疏离,不太愿意多说,回答简短"
```

`modifier` 直接拼到下一次的 system prompt 里：

```
【当前关系】
你与玩家的关系: 挚友 (好感度: 85/100)
【对话风格】非常热情友好,像老朋友一样亲切,愿意分享私人话题
```

LLM 拿到这段会**自然调整**回答语气。

---

## 4. 自动评分：`analyze_and_update_affinity`

### 4.1 评分用的独立 Agent

```python
self.analyzer_agent = SimpleAgent(
    name="AffinityAnalyzer",
    llm=llm,
    system_prompt=self._create_analyzer_prompt()
)
```

**为什么不复用 NPC 的 agent**：

- 评分有专门的 system prompt（要求严格 JSON、不带角色感）
- 用 NPC agent 会干扰它的角色一致性
- 单独 agent 也方便未来切到更小/更便宜的模型（比如本地 Qwen 3B）

### 4.2 Analyzer 的 prompt 设计

要求 LLM 严格输出 JSON：

```json
{
  "should_change": true,
  "change_amount": 5,
  "reason": "友好问候",
  "sentiment": "positive"
}
```

**变化区间规则**（写在 prompt 里）：

| 输入 | change_amount |
|---|---|
| 赞美、感谢、请教 | +3 ~ +8 |
| 友好问候、正常交流 | +1 ~ +3 |
| 普通闲聊、中性话题 | 0 |
| 批评、质疑、不耐烦 | -3 ~ -8 |
| 侮辱、攻击、恶意 | -8 ~ -15 |

**给 5 个 few-shot 示例**：覆盖 positive / negative / neutral 三种 sentiment。这是让 LLM 输出稳定 JSON 的关键。

### 4.3 解析三层兜底

```python
def _parse_analysis(self, response):
    # 1. 直接 json.loads
    try: return json.loads(response)
    except JSONDecodeError: pass

    # 2. 找第一个 { 和最后一个 } 之间的子串
    start, end = response.find("{"), response.rfind("}") + 1
    if start != -1 and end > start:
        try: return json.loads(response[start:end])
        except JSONDecodeError: pass

    # 3. 正则提取关键字段
    should_change = re.search(r'"should_change"\s*:\s*(true|false)', ...)
    change_amount = re.search(r'"change_amount"\s*:\s*(-?\d+)', ...)
    if should_change and change_amount:
        return {...}

    # 全失败 → 默认值（不改变）
    return {"should_change": False, "change_amount": 0, ...}
```

LLM 输出 JSON 不稳是常态——这三层让 99% 的情况能解析成功，剩下 1% 静默退回"不改变"。

### 4.4 应用变化（带 0~100 边界）

```python
new_affinity = current + change_amount
new_affinity = max(0.0, min(100.0, new_affinity))   # clamp 到 [0, 100]
self.set_affinity(npc_name, new_affinity, player_id)
```

返回结果包含**新旧好感度 + 等级跃迁**：

```python
{
    "changed": True,
    "old_affinity": 55.0,
    "new_affinity": 60.0,
    "change_amount": 5,
    "reason": "友好问候",
    "sentiment": "positive",
    "old_level": "友好",
    "new_level": "亲密"   # ⭐ 跨等级时前端可以播音效/特效
}
```

`old_level != new_level` 时 `logger` 会额外打印"🎉 关系等级变化"——前端可以监听这个做"好感度提升"动画。

---

## 5. 与 chat 主流程的集成

```
chat 第 1 步: get_affinity        ──┐
                                    │  影响这次回复语气
chat 第 4 步: agent.run(prompt)   ←─┘
chat 第 6 步: analyze_and_update  ←── 基于这次对话评分
              ↓
              好感度更新到下一次取值时生效
```

**注意时序**：

- 第 1 步用的是**这次对话之前**的好感度
- 第 6 步评估完更新的好感度，**下一句话**才会感受到等级变化

这是合理的——一句话不可能在还没说完时就决定它对关系的影响。

---

## 6. 持久化（未来工作）

当前 `affinity_scores` 是 dict，进程退出即丢。要做持久化：

**最简方案（10 行）**：

```python
# 启动时
import json
try:
    with open("affinity.json") as f:
        self.affinity_scores = json.load(f)
except FileNotFoundError:
    self.affinity_scores = {}

# set_affinity 末尾
with open("affinity.json", "w") as f:
    json.dump(self.affinity_scores, f, ensure_ascii=False, indent=2)
```

**生产方案**：用 SQLite 加一张 `(npc_name, player_id, affinity, updated_at)` 表，加一个 `last_change_log` 表存历史变化。

为什么没做：当前是个演示项目，重启重置反而方便测试。

---

## 7. 调试 API

```bash
# 查某 NPC 对某玩家的好感度
curl 'http://localhost:8000/npcs/向导/affinity?player_id=player'

# 查所有 NPC 的好感度
curl 'http://localhost:8000/affinities?player_id=player'

# 手动设置（测试不同等级下的回答效果）
curl -X PUT 'http://localhost:8000/npcs/向导/affinity?affinity=85'
```

---

## 8. 不采用的方案

| 方案 | 为什么没用 |
|---|---|
| 用规则（关键词正则）评分 | 识别不了讽刺、隐喻、复合情绪。LLM 一次调用 ~200ms，可以接受 |
| 用 sentiment classifier 模型（如 distilbert） | 中文 sentiment 模型选型麻烦，再多一个依赖；用 LLM 一站式 |
| 让 NPC 自己评分（NPC agent 同时输出回复 + 评分） | 强求一个 prompt 同时做"演角色"和"打分"，两件事会互相干扰 |
| 评分时把 RAG/记忆也喂给 analyzer | 评分只关心**这一句对话**的情感倾向，引入更多上下文反而误判 |
| 评分异步执行，不等结果直接返回回复 | 简单但 race condition——下一句来了上一句还没评完。当前同步 → 简单可控 |

---

## 9. 改这一层的注意事项

- **改 `change_amount` 区间**（在 `_create_analyzer_prompt` 里）：注意上下界要和 prompt 里"-15 到 +10 之间的整数"保持一致，否则 clamp 会错。
- **加新等级**（如 80~89 一档）：同时改 `get_affinity_level` 和 `get_affinity_modifier`，两个函数 if 链要对齐。
- **想让降级比升级更慢/更快**：在 `analyze_and_update_affinity` 里加 `if change_amount < 0: change_amount *= 0.5`（更慢降级）。
- **不要在 chat 第 6 步里调 await**：当前是同步函数，硬上 await 会破坏整个 chat 流程的顺序。

---

下一步：

- [`memory.md`](./memory.md) — 好感度信息也写进了 metadata
- [`rag_integration.md`](./rag_integration.md) — 评分本身不依赖 RAG，互相解耦
