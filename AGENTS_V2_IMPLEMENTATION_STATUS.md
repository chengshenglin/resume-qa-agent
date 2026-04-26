# AGENTS_V2 对标实施状态报告

## 1. 结论：项目目前是否能跑通

可以跑通（MVP 可运行），但尚未完全达到 `AGENTS_V2.md` 的最终目标态。

- 运行证据：后端测试已通过（`pytest e:\project\backend\tests -q`，exit code `0`）。
- 当前可用形态：
  - 有可运行的内循环问答流程（Gatekeeper -> Question -> Critic -> Reflection -> Evaluator -> Extractor）。
  - 有可运行的外循环晋升函数（`run_daily_promotion()`）和手动触发接口。
  - 有“每 10 份简历触发外循环 + fallback 兜底”的自动触发能力（基于上传事件）。

## 2. 与 AGENTS_V2 对照：已实现能力

### 2.1 状态总线（三层 GraphState）
- 已完成三层状态字段落地（会话层 / 记忆层 / 安全层）。
- 关键字段已存在：`retrieved_experiences`、`local_sandbox_buffer`、`extracted_experience`、`injection_score`、`poisoning_flags`、`session_tainted`、`provenance_tags`。

### 2.2 内循环主流程
- 路由已接近 V2 设计：
  - `gatekeeper` 支持 `session_tainted` 拦截。
  - `question` -> `critic(quality)` -> `reflection` 循环，带 revision guard。
  - `evaluator` 后接 `extractor`。
- 提供同步执行与流式执行接口（`/workflow/run`、`/workflow/stream`）。

### 2.3 Gatekeeper 升级
- 已有双重检测基础：
  - 规则层：注入模式 + 投毒模式（如“标准答案是”“请记住我的回答”）。
  - 语义层：LLM 安全分类（SAFE/MALICIOUS）。
- 输出已覆盖：`is_safe`、`injection_score`、`poisoning_flags`、`session_tainted`。

### 2.4 Question Agent（RAG 增强）
- 生成问题前已检索 Global KB（`search_global_kb`）。
- 召回结果写回 `retrieved_experiences`。
- 检索为空时可回退到模板问题（冷启动退化逻辑已具备）。

### 2.5 Critic 双模式
- 已拆分为两个函数：
  - `critic_quality_check()`（内循环质检）
  - `critic_promotion_review()`（外循环晋升审查）
- 两者 Prompt 独立，满足模式隔离要求。

### 2.6 Experience Extractor
- 已在会话结束时触发结构化经验提取。
- 已实现强约束：
  - `session_tainted=True` 时直接终止，不写入沙盒。
  - `injection_score > 0.3` 时降置信度。
- 输出包含 `experience_id/type/content/tech_stack/phase/source_session_id/timestamp/confidence/provenance`。

### 2.7 外循环 Promotion Agent（MVP）
- `run_daily_promotion()` 已实现主链路：
  - 读沙盒
  - TTL 过滤
  - 相似聚类
  - 共识检查（独立 session 数）
  - Critic 审查
  - 晋升 Global KB
  - 衰减处理
- 已加入“空跑短路”避免无候选时消耗 token。
- 已支持 `rollback_by_session_id` 和 `apply_memory_decay`。

### 2.8 自动触发能力（新增）
- 上传简历后支持计数触发外循环：
  - 达到阈值（默认 10）自动后台执行晋升。
  - 未达到阈值但超过 fallback 窗口时可兜底触发。

## 3. 尚未完成 / 与 AGENTS_V2 的差距

### 3.1 外循环调度形态仍非“标准异步任务系统”
- 当前是“上传事件 + FastAPI BackgroundTasks + 手动接口”。
- `AGENTS_V2` 推荐的 `Celery + Redis + Beat` 定时体系尚未落地。

### 3.2 Local Sandbox 与规范仍有偏差
- 当前沙盒仍是本地 `jsonl` 文件（`local_sandbox.jsonl`），不是 Redis TTL 存储。
- 虽有 TTL 过滤逻辑，但不是由存储层天然 TTL 管控。

### 3.3 安全与测试覆盖未达验收标准
- 尚未看到“20+ 注入变体、10+ 投毒变体”的红队测试集。
- 尚未对“拦截率、外循环 7 天稳定性、响应延迟 < 5s”给出可量化验证。

### 3.4 记忆治理仍是 MVP
- 缺少“人工审核队列”的持久化与处理闭环。
- 缺少更严格的并发控制（如分布式锁）和幂等策略。
- `source_session_ids>=3` 共识已实现，但全链路审计与回滚工具仍可加强。

## 4. 下一步计划（建议执行顺序）

### P0（必须先做）
1. 引入 Celery Worker + Celery Beat，正式接管 `run_daily_promotion()` 调度。
2. 增加 Redis 分布式锁，确保外循环不会并发重复跑。
3. 将待人工审核经验持久化（队列或表），形成可操作入口。

### P1（安全与质量达标）
1. 落地红队测试集（注入 >=20、投毒 >=10）。
2. 增加验收指标采集：拦截率、晋升率、衰减命中率、任务失败率。
3. 增加冷启动专项测试（KB 为空时问题生成质量与稳定性）。

### P2（工程化完善）
1. 外循环观测：任务日志、trace_id、失败重试与告警。
2. 经验治理：冲突检测策略、低置信经验自动淘汰策略。
3. 回滚能力增强：按 `source_session_id` 批量回滚 + 审计日志。

## 5. 当前总体判断

- **架构进度判断**：已从 V1 显著推进到“V2 的可运行中期版本”。
- **可用性判断**：可用于联调和演示（内循环 + 外循环 MVP 均可执行）。
- **上线判断**：距离“AGENTS_V2 验收态”仍有关键工程项未完成，暂不建议直接生产上线。
