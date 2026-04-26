# 简历智能问答系统 - 后续开发计划 (基于 Hermes 架构)

> **背景**：根据 `AGENTS_V2_REVISION.md` 修正引导文档，当前系统虽然跑通了基础的多 Agent 协作与状态流转，但在记忆系统、系统自进化、多维安全防御等方面距离预期的“Hermes 双循环架构”仍有差距。本计划旨在将系统平滑过渡至 Hermes 架构。

---

## 阶段三：Hermes 双循环架构演进 (Phase 3)

本阶段的核心目标是实现**双缓冲记忆系统**与**内外双循环进化机制**，使系统具备“越用越聪明”的自进化能力，同时强化数据防投毒安全边界。

### Step 1: 状态总线与记忆基座重构 (State & Memory Foundation)
1. **重构 `GraphState` (三层结构)**：
   - **实时会话层**：保留现有的 `current_phase`, `phase_progress`, `is_finished` 等字段。
   - **记忆交互层**：新增 `retrieved_experiences` (检索到的全局经验), `local_sandbox_buffer` (待沉淀经验), `extracted_experience` (结构化知识)。
   - **安全审查层**：新增 `injection_score` (注入风险评分), `poisoning_flags` (投毒标记), `session_tainted` (会话污染标记), `provenance_tags` (溯源标签)。
2. **搭建双缓冲记忆基座**：
   - **Local Sandbox (本地沙盒)**：用于存放单次会话提取的候选经验（可基于 Redis 或本地文件暂存）。
   - **Global RAG KB (全局知识库)**：系统级长期记忆库，支持向量检索（可基于 ChromaDB 等轻量级向量库实现）。

### Step 2: 核心 Agent 职责升级与重组 (Agent Upgrades)
1. **升级 Gatekeeper (安全守门人)**：
   - 引入“数据投毒”检测机制（识别试图污染记忆库的伪标准、误导性陈述）。
   - 输出 `session_tainted` 标记，一旦污染则彻底阻断该会话的经验沉淀。
2. **简化 Evaluator (评估者)**：
   - 剥离原有的“长记忆提取”职责，使其纯粹负责报告生成和会话兜底。
3. **新增 Experience Extractor (经验提取者)**：
   - 在会话结束 (`is_finished=True`) 时触发。
   - 检查 `session_tainted` 标记，若安全则从完整对话中结构化提取有价值的经验，写入 Local Sandbox。

### Step 3: RAG 赋能与 Critic 双模式改造 (RAG & Critic Dual-Mode)
1. **升级 Question Agent (RAG 赋能)**：
   - 每次生成问题前，根据 `resume_data` 和 `current_phase` 从 Global RAG KB 中检索相关历史经验。
   - 将检索结果注入 Prompt 作为上下文，避免重复犯错，实现“经验复用”。
2. **重构 Critic Agent (双模式拆分)**：
   - **模式 A (内循环-质检模式)**：保留现有逻辑，负责对 `draft_answer` 进行多维度审查，生成 `feedback`。
   - **模式 B (外循环-审查模式)**：新增逻辑，负责评估 Local Sandbox 中的候选经验是否具备通用性、无偏见，并与 Global KB 进行冲突检测，输出晋升决议（PROMOTE / REJECT / NEEDS_CONSENSUS）。

### Step 4: 异步外循环实现 (Asynchronous Outer Loop)
1. **外循环触发器 (Promotion Worker)**：
   - 实现一个独立的工作流或定时任务（如每日凌晨触发）。
2. **经验晋升机制 (Promotion Logic)**：
   - 读取 Local Sandbox 中积累的所有候选经验。
   - 调用 Critic (模式 B) 进行全局审查。
   - 审查通过后，将候选经验正式写入 Global RAG KB，完成系统的自我进化闭环。

---

## 执行优先级与建议

1. **第一步优先执行 Step 1 和 Step 2**：因为这涉及到对底层 State 的修改和现有工作流的补充，是整个 Hermes 架构的基石。
2. **第二步执行 Step 3**：让现有的内循环问答真正利用上大模型的 RAG 检索能力。
3. **最后执行 Step 4**：外循环相对独立，可以在内循环数据积累一定量后再进行联调和跑批测试。
