# AI-Town 开发文档

可玩的 2D 小镇 demo：玩家在 Godot 客户端里和 3 个有人设、有记忆、有好感度的 NPC 聊天，对话由后端 LLM 生成，知识来自自研的 [terraria-rag](../../terraria-rag)。

> 这份文档面向**想读代码、想改代码、想拿项目去面试**的人，不是用户手册（"怎么玩"看仓库根 `README.md` / `SETUP_GUIDE.md`）。

---

## 阅读顺序（按需选）

```
新人入门 ──▶  architecture  ──┬──▶  agents       (核心管线)
                              ├──▶  memory       (记忆机制)
                              ├──▶  affinity     (好感度)
                              └──▶  rag_integration  (与 terraria-rag 对接)

准备面试 ──▶  interview
```

---

## 文档清单

| 文档 | 一句话 | 何时读 |
|---|---|---|
| [`architecture.md`](./architecture.md) | 三段架构总览、7 步管线、模块清单、关键 trade-off | **每个人都要先读这一份** |
| [`agents.md`](./agents.md) | NPC 角色定义、system prompt、`NPCAgentManager` 的 7 步 chat 主流程 | 想理解一次对话怎么发生 |
| [`memory.md`](./memory.md) | working / episodic 记忆，存储、检索、遗忘 | 想改记忆容量 / 改写入策略 |
| [`affinity.md`](./affinity.md) | LLM Analyzer 评分、等级表、与 prompt 的反向联动 | 想改好感度规则 / 加持久化 |
| [`rag_integration.md`](./rag_integration.md) | HTTP 调 terraria-rag、降级、超时、上下文拼接、引用追加 | 想换 RAG 服务 / 改 RAG 调用策略 |
| [`interview.md`](./interview.md) | 简历写法、STAR、15 题高频面试题 | 准备校招/社招用 |

---

## 仓库结构（开发者视角）

```
Helloagents-AI-Town/
├── docs/                       ⭐ 你正在看的目录
│   ├── README.md
│   ├── architecture.md
│   ├── agents.md
│   ├── memory.md
│   ├── affinity.md
│   ├── rag_integration.md
│   └── interview.md
├── backend/                    FastAPI + LLM Agent
│   ├── main.py                 路由 + lifespan
│   ├── agents.py               ⭐ NPCAgentManager（核心 7 步管线）
│   ├── relationship_manager.py 好感度
│   ├── rag_client.py           调 terraria-rag
│   ├── state_manager.py        + batch_generator.py — 后台批量自言自语
│   ├── logger.py / models.py / config.py
│   └── memory_data/{NPC}/      ⭐ 运行时落盘（git 忽略）
└── helloagents-ai-town/        Godot 4 客户端
    ├── scripts/
    │   ├── main.gd / config.gd / api_client.gd
    │   ├── player.gd / npc.gd / dialogue_ui.gd
    │   └── README.md           Godot 端独立文档
    ├── scenes/                 .tscn
    └── assets/
        ├── characters/         3 张 Terraria NPC 立绘
        └── interiors/          1 张 Terraria 草地背景
```

---

## 端口清单

| 服务 | 端口 | 来源 |
|---|---|---|
| terraria-rag | `8001` | [terraria-rag](../../terraria-rag) 项目（独立仓库 / 进程） |
| AI-Town backend | `8000` | 本仓库 `backend/main.py` |
| Godot client | — | 桌面 GUI |

---

## 快速启动（开发期）

```bash
# 终端 A: 先启动 RAG 服务（启动慢 ~10s 加载 BGE-M3）
cd terraria-rag
python scripts/05_serve.py

# 终端 B: 启动 AI-Town 后端
cd Helloagents-AI-Town/backend
python main.py

# 终端 C: 打开 Godot 工程，运行 main 场景
godot4 ./helloagents-ai-town/project.godot
```

如果 terraria-rag 不起，AI-Town 后端**仍然能起**——RAG 调用会快速失败、对话照常返回（只是没有 wiki 知识和引用）。

---

## 已经存在的旧文档

仓库里还有这几份独立 markdown，**内容和本 docs 有重叠**，本 docs 之后是权威源；它们保留作历史参考：

- `SETUP_GUIDE.md` — 用户安装/启动指南
- `MEMORY_SYSTEM_GUIDE.md` — 记忆系统的早期说明
- `DIALOGUE_LOG_GUIDE.md` — 对话日志格式
- `AFFINITY_SYSTEM_GUIDE.md` — 好感度系统的早期说明

写新代码 / 准备面试以本 `docs/` 为准。
