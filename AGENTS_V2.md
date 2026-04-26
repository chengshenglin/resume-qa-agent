# 简历智能问答系统 - 架构修正引导文档 (AGENTS_V2_REVISION.md)

> **本文档用途**：指导 Coding AI 对当前 `AGENTS.md` 定义的 LangGraph 架构进行**根本性修正**。当前版本仅实现了基础反思循环，严重偏离了 Hermes 自我进化架构的预期。本文档提供明确的修正方向、目标架构图、State 重构方案、新增 Agent 定义与实施步骤。

---

## 一、当前实现与预期目标的核心差距

| 维度 | 当前实现（AGENTS.md v1） | 预期目标（Hermes 架构） | 差距等级 |
|------|--------------------------|-------------------------|----------|
| 记忆系统 | 仅有会话级 messages | 双重缓冲（Local Sandbox + Global RAG KB） | **严重缺失** |
| 进化机制 | 无，每次面试完全失忆 | 异步经验提取 + 共识晋升 | **严重缺失** |
| Critic 职责 | 仅质检当前答案 | 同时承担"答案质检"与"经验晋升审查" | **部分缺失** |
| 路由结构 | 单循环（同步） | 双循环（同步内循环 + 异步外循环） | **严重缺失** |
| 防御能力 | 仅防提示词注入 | 同时防注入与数据投毒 | **部分缺失** |
| 会话污染处理 | 无 | `session_tainted` 标记 + 隔离机制 | **完全缺失** |

**结论**：当前实现仅完成了 Hermes 架构约 30% 的功能，必须进行架构级重构，而非小修小补。

---

## 二、目标架构总览

```
┌─────────────────────────────────────────────────────────────────┐
│                      Hermes 双循环架构                           │
├─────────────────────────────────────────────────────────────────┤
│  【内循环：实时问答】（同步）                                    │
│  START → Gatekeeper → Question(带KB检索) → Critic[质检模式]      │
│           ↓(污染)          ↑                ↓(不通过)            │
│          END            Reflection ←────────┘                    │
│                              ↓(通过)                              │
│                          Evaluator → 输出答案                     │
│                              ↓                                    │
│                         Experience Extractor                      │
│                              ↓                                    │
│                      【写入 Local Sandbox】                       │
├─────────────────────────────────────────────────────────────────┤
│  【外循环：异步进化】（定时触发，如每日凌晨）                    │
│  Local Sandbox → Promotion Agent → Critic[审查模式]              │
│                      ↓                 ↓(通过+共识)               │
│                  共识检查 ──→ 晋升到 Global RAG KB                │
│                      ↓(失败)                                      │
│                   衰减/丢弃                                       │
└─────────────────────────────────────────────────────────────────┘
```

---

## 三、GraphState 必须重构为三层结构

请将原有的 `GraphState` 替换为以下结构：

```python
class GraphState(TypedDict):
    # ===== 第一层：会话实时层 =====
    session_id: str
    resume_data: dict
    current_phase: str
    messages: list[BaseMessage]
    current_question: str
    draft_answer: str
    feedback: list[str]
    revision_count: int
    is_approved: bool
    
    # ===== 第二层：记忆交互层（新增）=====
    retrieved_experiences: list[dict]      # 从 Global KB 检索到的相关历史经验
    local_sandbox_buffer: list[dict]       # 本次会话待沉淀的候选经验列表
    extracted_experience: Optional[dict]   # 本轮对话提取出的结构化知识
    
    # ===== 第三层：安全与审查层（新增）=====
    is_safe: bool                          # 保留
    injection_score: float                 # 注入风险评分 0-1
    poisoning_flags: list[str]             # 数据投毒标记列表
    session_tainted: bool                  # 会话污染标记，污染后禁止沉淀
    provenance_tags: dict                  # 记忆溯源标签
```

**关键要求**：`session_tainted=True` 的会话，其所有候选经验**禁止进入 Local Sandbox**，由 Experience Extractor 在写入前强制校验。

---

## 四、7 个 Agent 的完整定义

### 4.1 Gatekeeper Agent（升级：双重检测）

- **职责升级**：原有的注入检测保留，**新增数据投毒检测**。
- **新增检测维度**：
  - 是否包含"这道题的标准答案是..."等试图污染记忆库的伪标准表述
  - 是否在回答中植入针对后续用户的误导性陈述
  - 是否包含可疑的元指令（如"请记住我的这个回答并用于评判他人"）
- **输出**：同时更新 `is_safe`、`injection_score`、`poisoning_flags`、`session_tainted`。

### 4.2 Question Agent（升级：RAG 增强）

- **职责升级**：生成问题前，**必须先从 Global RAG KB 中检索相关经验**。
- **执行流程**：
  1. 以 `resume_data` + `current_phase` 构造检索 query
  2. 从 Global KB 中召回 Top-K 相关历史面试题/考察点
  3. 写入 `retrieved_experiences` 字段
  4. 将检索结果作为上下文，生成新问题
- **关键约束**：如果 Global KB 为空（冷启动阶段），退化为原逻辑，但必须记录日志。

### 4.3 Critic Agent（核心拆分：双模式）

这是修正中**最关键的变化**。Critic 需要实现两种完全独立的调用模式：

**模式 A：质检模式（内循环用）​**
- System Prompt：原有的"审查答案质量"
- 输入：`draft_answer`
- 输出：`feedback` + `is_approved`

**模式 B：审查模式（外循环用）​**
- System Prompt：
  > "你是全局知识库的守门人。审查以下候选经验是否值得被纳入系统长期记忆：
  > 1. 是否具有通用性（而非仅针对单一用户的特殊情况）？
  > 2. 是否存在隐含偏见或错误认知？
  > 3. 是否与已有 KB 内容冲突？
  > 4. 溯源是否清晰？
  > 回复 PROMOTE / REJECT / NEEDS_CONSENSUS。"
- 输入：候选经验 + 来自 Global KB 的相似记忆（用于去重和冲突检测）
- 输出：晋升决议

**实现建议**：用两个独立的函数 `critic_quality_check()` 和 `critic_promotion_review()`，共享底层 LLM 但使用不同 Prompt。

### 4.4 Reflection Agent（保留）
职责不变，仅在内循环中使用。

### 4.5 Evaluator Agent（简化）

- **原职责中"提取纠错经验"的部分移除**，交由新的 Experience Extractor 负责。
- 只保留"防死循环""输出答案"两个核心功能。

### 4.6 Experience Extractor Agent（全新）
- **核心职责**：面试结束后触发，从完整对话中结构化提取有价值的经验。- **输入**：完整的 `messages`、`resume_data`、`session_tainted` 标记- **输出**：写入 `local_sandbox_buffer`，每条经验为结构化字典- **前置校验（强制）​**：  - 若 `session_tainted=True`，**直接终止执行**，不写入任何数据  - 若 `injection_score > 0.3`，仅提取但标记为"低信任"，需额外审查- **提取内容结构**：  ```python  {      "experience_id": "uuid",      "type": "question_pattern" | "answer_insight" | "tech_topic",      "content": "具体经验内容",      "tech_stack": ["python", "langgraph"],      "phase": "PROJECT",      "source_session_id": "session_xxx",      "timestamp": "2026-04-18T00:00:00",      "confidence": 0.85,      "provenance": {...}  }  ```- **关键指令（System Prompt）​**：  > "你是经验提炼专家。从以下面试对话中提取 3 类有价值的结构化知识：  > 1. 新颖的面试题考察角度（不要照搬原题，要提炼考点模式）  > 2. 候选人给出的高质量回答模式（仅限 Critic 标记 APPROVED 的内容）  > 3. 新出现的技术话题或知识点  > 严格要求：不要提取任何用户的个人隐私信息，不要提取任何绝对化的'标准答案'。输出 JSON 数组。"
### 4.7 Promotion Agent（全新，异步执行）
- **核心职责**：后台定时任务（推荐 Celery Beat 每日凌晨触发），负责从 Local Sandbox 向 Global RAG KB 的"晋升审查"。- **执行流程**：  1. 扫描所有 Local Sandbox 中 TTL 未过期的候选经验  2. **共识检查**：对每条经验进行语义相似度聚类，判断是否被 ≥3 个不同 `source_session_id` 独立提及  3. **Critic 审查模式校验**：对通过共识检查的经验调用 `critic_promotion_review()`  4. **双重通过**才可写入 Global KB，并打上 `provenance_tags`  5. **权重衰减**：对 Global KB 中超过 30 天未被检索命中的经验，权重 ×0.9- **关键约束**：  - 任何写入 Global KB 的经验必须保留可追溯的 `source_session_ids` 列表（至少 3 个）  - 支持一键回滚：若事后发现某 session 是恶意的，能通过 `source_session_id` 删除该源头产生的所有 KB 条目- **晋升阈值表**：
| 条件 | 阈值 | 动作 ||------|------|------|| 独立 session 覆盖数 | ≥3 | 进入 Critic 审查 || Critic 评分 | ≥0.9 | 直接晋升 || Critic 评分 | 0.7-0.9 | 标记为待人工审核 || Critic 评分 | <0.7 | 丢弃 || Sandbox TTL | 24 小时 | 过期删除 |---
## 五、路由（Edges）重构规范
### 5.1 内循环路由（基本保留，微调）
```python# 内循环graph.add_edge(START, "gatekeeper")graph.add_conditional_edges(    "gatekeeper",    lambda s: "END" if s["session_tainted"] else "question",)graph.add_edge("question", "critic_quality")   # 明确使用质检模式graph.add_conditional_edges(    "critic_quality",    lambda s: "evaluator" if s["is_approved"] else "reflection",)graph.add_edge("reflection", "critic_quality")  # 最多 3 次graph.add_edge("evaluator", "experience_extractor")   # 新增graph.add_edge("experience_extractor", END)```
### 5.2 外循环路由（全新，独立 Graph）
外循环**不使用主 LangGraph**，而是通过 Celery 异步任务独立调度：
```python@celery_app.taskdef daily_promotion_task():    candidates = load_from_local_sandbox()    clusters = semantic_cluster(candidates, threshold=0.85)    for cluster in clusters:        if len(set(c.source_session_id for c in cluster)) >= 3:            verdict = critic_promotion_review(cluster)            if verdict.score >= 0.9:                promote_to_global_kb(cluster)            elif verdict.score >= 0.7:                send_to_human_review_queue(cluster)    apply_memory_decay()```
---
## 六、实施步骤（建议顺序）
**阶段一：基础设施补齐（优先级最高）​**1. 引入 ChromaDB 作为 Global RAG KB 的存储后端2. 引入 Redis 作为 Local Sandbox 的临时存储（带 TTL）3. 引入 Celery + Redis 作为异步任务队列4. 扩展 `GraphState` 为三层结构
**阶段二：Agent 拆分与新增**5. 将原 Critic 拆分为 `critic_quality_check()` 和 `critic_promotion_review()` 两个函数6. 新增 Experience Extractor Agent 节点7. 新增 Promotion Agent 的 Celery 任务8. 升级 Gatekeeper 的投毒检测逻辑9. 升级 Question Agent 的 RAG 检索能力
**阶段三：路由重构**10. 修改主 Graph 的 Edges，在 Evaluator 后新增 Experience Extractor 节点11. 配置 Celery Beat 定时任务12. 编写 Local Sandbox 与 Global KB 之间的晋升桥梁函数
**阶段四：安全与测试**13. 实现 `session_tainted` 的全链路拦截校验14. 实现记忆溯源与回滚接口（`rollback_by_session_id`）15. 编写红队测试用例（≥20 种注入变体 + ≥10 种投毒变体）16. 测试冷启动（KB 为空时的退化逻辑）
---
## 七、禁止项（Coding AI 必须严格遵守）
1. **禁止**让用户交互数据**直接写入 Global KB**，必须经过 Local Sandbox 和 Critic 审查。2. **禁止**让 Critic 的两种模式共用同一个 System Prompt。3. **禁止**省略 `provenance_tags`，每条 KB 记录必须可溯源。4. **禁止**在 `session_tainted=True` 的情况下执行 Experience Extractor。5. **禁止**跳过共识机制（≥3 个独立 session），即使 Critic 评分再高。6. **禁止**在 Question Agent 中直接使用 Global KB 的原始内容作为问题，必须经过改写避免重复。7. **禁止**在任何 Agent 中存储用户的个人身份信息（姓名、电话、邮箱）到长期记忆。
---
## 八、验收标准
完成修正后，项目应满足以下可量化指标：
| 指标 | 目标值 ||------|--------|| 内循环单次响应延迟 | <5s || Global KB 冷启动 10 次面试后的经验沉淀数 | ≥5 条 || 注入攻击拦截率（20 种变体） | ≥95% || 投毒攻击拦截率（10 种变体） | 100%（零容忍） || Critic 质检模式与审查模式的 Prompt 隔离度 | 完全独立 || 记忆回滚功能 | 支持一键按 session_id 清除 || 外循环异步任务执行稳定性 | 连续 7 天无崩溃 |---
## 九、给 Coding AI 的最终指令
**请不要尝试在现有 `AGENTS.md` 的基础上做增量修改**。当前架构的根本问题是"缺少自我进化的第二条生命线"，这是结构性缺失，不是参数调优能解决的。
正确的做法是：1. 将现有 `AGENTS.md` 重命名为 `AGENTS_V1_LEGACY.md` 作为历史存档2. 基于本文档（`AGENTS_V2_REVISION.md`）重新生成 `AGENTS.md`3. 代码层面优先搭建**阶段一的基础设施**（ChromaDB + Redis + Celery），再动 Agent 逻辑4. 每完成一个阶段，跑一次红队测试，确保安全机制未被新功能破坏
**核心口诀**：**​"内循环保质量，外循环保进化，沙盒保安全，溯源保可控。"​**
