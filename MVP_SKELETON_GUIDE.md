# 简历智能问答系统 - 最小可运行骨架指南

## 1. 目标定义（什么叫“最小可运行骨架”）

最小可运行骨架（MVP Skeleton）的目标不是“效果最好”，而是先保证：

1. 架构闭环能跑通（请求可以从入口走完整个 LangGraph）。
2. 关键节点可替换（每个 Agent 有明确输入输出，可逐步增强）。
3. 基础可测试（核心路由、降级逻辑、接口可被自动化验证）。

一句话：**先通路，再提质**。

## 2. 当前骨架必须包含的内容（你现在应该有）

### 2.1 配置与模型路由层

- `.env` + 配置读取模块（API Key、模型名、开关）。
- 按 Agent 分配模型的路由策略（chat/reasoner）。
- LLM 工厂（后续统一接 Prompt/重试/超时）。

验收标准：

- 能通过一个接口返回“每个 Agent 会用哪个模型”。

### 2.2 LangGraph 工作流层

- 节点：`gatekeeper/question/critic/reflection/evaluator`
- 边：`START -> gatekeeper -> ... -> END`
- 条件路由：至少包含
  - Gatekeeper 安全分流（放行/阻断）
  - Critic 通过分流（通过到 evaluator，不通过到 reflection）
- 循环防护：`revision_count` 上限，避免死循环。

验收标准：

- 任意输入至少能在有限步内结束。

### 2.3 Agent 节点层（最小职责）

每个 Agent 先做到“职责存在、输出稳定”，不强求最优 AI 质量：

- Gatekeeper：给出 `is_safe` 与阻断原因。
- Question：产出 `draft_answer` 或 `current_question`。
- Critic：产出 `is_approved` 与 `feedback`。
- Reflection：根据 `feedback` 修正草案并增加 `revision_count`。
- Evaluator：输出 `final_output`，并处理超限兜底。

验收标准：

- 每个节点输出字段稳定，不随输入随机缺失。

### 2.4 API 与可观测层

- `GET /health`：服务存活检查。
- `GET /config/model-routing`：配置与模型路由检查。
- `POST /workflow/run`：触发一次完整工作流。

验收标准：

- 三个接口都可稳定返回，结构固定。

### 2.5 测试层（最小集）

至少覆盖：

- 模型路由正确性。
- 工作流关键分支（安全/阻断、通过/反思）。
- 循环上限保护。
- API 基础集成。
- Gatekeeper 双层防护与降级策略。

验收标准：

- 自动化测试可重复通过（本地同一命令多次执行结果一致）。

## 3. 明确“不属于骨架阶段”的内容

以下内容属于下一阶段，不应阻塞骨架推进：

- 高质量 Prompt 设计与结构化评分体系。
- SSE 流式输出到前端。
- Redis 短期记忆与向量库长期记忆。
- 评估报告聚合与持久化。
- 编程题沙箱执行链路。

原因：这些都是“提质项”，不是“打通项”。

## 4. 下一步怎么做（按最短路径）

### Step 1：完成双缓冲记忆（优先级最高）

目标：

- `memory/short_term.py`：会话级状态（优先内存实现，接口预留 Redis）。
- `memory/long_term.py`：经验规则读写（优先本地 mock，接口预留向量库）。
- 在 `workflow.py` 中把记忆读写插到关键节点前后。

完成标准：

- 运行两轮请求时能看到第二轮读取到第一轮摘要/经验。

### Step 2：补流式接口（SSE）

目标：

- 新增 `POST /workflow/stream`。
- 每个节点执行后 push 当前状态（agent、step、decision）。

完成标准：

- 前端可逐步看到 Gatekeeper -> Question -> Critic... 的进度事件。

### Step 3：前端接入最小联调

目标：

- `App.tsx` 调用 `/workflow/run`（先非流式）。
- 展示输入、输出、节点决策摘要。

完成标准：

- 手工输入问题后页面能展示后端返回结果和安全判定。

### Step 4：再进入 Prompt 提质（非骨架阶段）

目标：

- 对 Question/Critic/Reflection/Evaluator 逐个引入系统提示词和结构化输出协议。

完成标准：

- 指标（通过率、稳定性、错误率）可观测，且优于骨架版本。

## 5. 你现在可以用的执行清单

1. 保持当前骨架不大改，只增量加记忆模块。
2. 每新增一个能力，先补 1~2 个针对性测试。
3. 始终先保证“可运行 + 可回归”，再追求“质量最优”。

