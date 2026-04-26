# 简历智能问答系统 - Agent 工作手册 (AGENTS.md)

> **文档说明**：本手册是开发 LangGraph 多智能体系统的“施工图纸”（基于 Hermes 双循环架构）。它详细定义了 7 个核心 Agent 的职责边界、输入输出数据结构（State 三层模型）以及内外双循环的路由逻辑，确保系统具备安全性、对话闭环能力及长期自我进化能力。

---

## 一、目标架构总览 (Hermes 双循环架构)

系统采用“内循环保质量，外循环保进化”的双轨机制：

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

## 二、三层核心状态总线设计 (GraphState)

在 LangGraph 中，Agent 之间不直接传递参数，而是共同维护一个分为三层的全局状态字典。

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
    
    # ===== 第二层：记忆交互层 =====
    retrieved_experiences: list[dict]      # 从 Global KB 检索到的相关历史经验
    local_sandbox_buffer: list[dict]       # 本次会话待沉淀的候选经验列表
    extracted_experience: Optional[dict]   # 本轮对话提取出的结构化知识
    
    # ===== 第三层：安全与审查层 =====
    is_safe: bool                          # 基础安全状态
    injection_score: float                 # 注入风险评分 0-1
    poisoning_flags: list[str]             # 数据投毒标记列表
    session_tainted: bool                  # 会话污染标记，污染后禁止沉淀
    provenance_tags: dict                  # 记忆溯源标签
```

> **核心安全约束**：`session_tainted=True` 的会话，其所有产生的经验**禁止进入 Local Sandbox**。

---

## 三、7 个 Agent 角色与职责定义

### 1. 守门人 (Gatekeeper Agent)
*   **核心职责**：双重安全检测（防御 Prompt Injection 注入 + 过滤数据投毒），保护系统“不精神分裂、不被植入虚假记忆”。
*   **检测维度**：规则覆盖检测、语义分类检测。特别针对“这道题的标准答案是”等伪标准表述进行拦截。
*   **输出**：更新 `is_safe`, `injection_score`, `poisoning_flags`, `session_tainted`。

### 2. 提问者 (Question Agent)
*   **核心职责**：生成针对性的面试题，具备 RAG 检索增强能力。
*   **工作流**：在生成问题前，首先利用 `resume_data` 与 `current_phase` 从 Global RAG KB 中检索相似经验（复用历史优质提问角度），结合上下文生成全新的问题。

### 3. 批评家 (Critic Agent) - 【双模式】
它是系统质量与进化的核心阀门，具备两种独立运行模式：
*   **模式 A：质检模式（内循环用）**
    *   职责：审查 `draft_answer` 的质量，指出逻辑漏洞或脱离技术栈的问题。
    *   输出：`feedback` 和 `is_approved`。
*   **模式 B：审查模式（外循环用）**
    *   职责：作为知识库守门人，审查候选经验是否具有通用性、无隐含偏见且与已有 KB 无冲突。
    *   输出：晋升决议 (PROMOTE / REJECT / NEEDS_CONSENSUS)。

### 4. 反思者 (Reflection Agent)
*   **核心职责**：在内循环中，接收 Critic 的 `feedback` 对 `draft_answer` 进行定向重构修改。
*   **约束**：最大执行次数受 `revision_count` 限制，防止死循环。

### 5. 评估者 (Evaluator Agent)
*   **核心职责**：生成结构化能力评估报告，决定打回重做还是放行输出。它不再承担经验提取的职责，仅负责会话兜底及输出格式化。

### 6. 经验提取者 (Experience Extractor Agent)
*   **核心职责**：在面试结束后，从安全的对话上下文中提取结构化的知识（如新颖考点、优质回答模式、新技术话题）。
*   **前置约束**：若 `session_tainted=True`，直接终止，绝不提取。
*   **输出**：将提取出的经验写入 Local Sandbox。

### 7. 晋升者 (Promotion Agent) - 【异步执行】
*   **核心职责**：这是一个定时异步任务（非 LangGraph 主流程）。负责从 Local Sandbox 读取候选经验，通过共识检查（如≥3个独立 session 提及）与 Critic 审查模式校验，最终将高质量经验晋升到 Global RAG KB。

---

## 四、核心路由流转规范 (Edges)

### 1. 内循环路由 (同步 LangGraph)
1. `START` -> `Gatekeeper`
2. `Gatekeeper` -> 
   * `if session_tainted`: -> `END` (阻断)
   * `else`: -> `Question`
3. `Question` -> `Critic (质检模式)`
4. `Critic` -> 
   * `if is_approved or revision_count >= 3`: -> `Evaluator`
   * `else`: -> `Reflection`
5. `Reflection` -> `Critic`
6. `Evaluator` -> `Experience Extractor` (仅在会话完结时)
7. `Experience Extractor` -> `END`

### 2. 外循环路由 (异步定时任务)
此流程通过 Celery / 后台脚本异步执行：
1. 读取 Local Sandbox 中候选经验。
2. 聚类去重与共识检查（如需≥3个独立 `source_session_id`）。
3. 送入 `Critic (审查模式)`。
4. 审查评分高（如≥0.9）且满足共识，正式写入 Global RAG KB。

---

## 五、系统铁律（开发约束）
1. **禁止越过沙盒**：交互数据绝对不允许直接写入 Global RAG KB，必须先进入 Local Sandbox 并在异步环节经过 Critic 审查。
2. **隐私隔离**：在存储到长期记忆前，绝对禁止包含候选人姓名、电话等 PII（个人身份信息）。
3. **隔离机制**：`Critic` 的质检模式和审查模式必须使用完全独立的 Prompt，严禁混用。
4. **溯源保障**：每一条进入 Global KB 的经验都必须携带 `provenance_tags` (来源会话 IDs 列表)，以支持事后追溯和回滚撤销。