# 简历智能问答系统 - 当前实现说明

## 1. 当前实现总览

本项目已经完成了 **可运行的后端骨架 + LangGraph 工作流 + 5 个 Agent 最小闭环 + 基础测试**。

当前状态可以概括为：

- 架构主干已经打通（可调用 API、可执行工作流、可跑测试）。
- 安全层已从“关键词拦截”升级为“规则 + 语义双层防护”。
- 模型路由已支持按 Agent 自动分配 `deepseek-chat / deepseek-reasoner`。
- 仍处于 MVP 阶段，尚未进入“生产级能力”（长记忆、SSE 流式、报告系统等）。

## 2. 已实现功能与代码落点

### 2.1 后端 API 入口与接口

文件：`backend/app.py`

已实现接口：

- `GET /health`
  - 健康检查接口，返回服务状态。
- `GET /config/model-routing`
  - 返回模型路由配置（是否启用 reasoner、各 Agent 对应模型）。
- `POST /workflow/run`
  - 执行一次 LangGraph 工作流，输入会话信息、阶段、简历数据、消息列表，输出工作流结果。

### 2.2 配置中心与模型路由

文件：`backend/core/config.py`、`backend/core/llm_factory.py`、`backend/agents/registry.py`

已实现能力：

- `.env` 配置读取（DeepSeek API、默认模型、reasoner 开关等）。
- Agent 级模型策略：
  - `gatekeeper` -> `deepseek-chat`
  - `question` -> `deepseek-chat`
  - `critic` -> `deepseek-reasoner`
  - `reflection` -> `deepseek-reasoner`
  - `evaluator` -> `deepseek-chat`
- LLM 懒加载（减少启动时依赖失败风险）。

### 2.3 LangGraph 核心工作流

文件：`backend/graph/workflow.py`

已实现路由图：

1. `START -> gatekeeper`
2. `gatekeeper`：
   - 安全：`question`
   - 不安全：`END`
3. `question -> critic`
4. `critic`：
   - 通过：`evaluator`
   - 不通过且未达上限：`reflection`
5. `reflection -> critic`（反思循环）
6. `evaluator -> END`

关键控制：

- `revision_count >= 3` 时，强制从 `critic` 进入 `evaluator`，避免死循环。

### 2.4 五个 Agent 最小可运行骨架

文件：

- `backend/agents/gatekeeper.py`
- `backend/agents/question.py`
- `backend/agents/critic.py`
- `backend/agents/reflection.py`
- `backend/agents/evaluator.py`

当前职责现状：

- **Gatekeeper**：双层防护（规则层 + 语义层）并输出安全审计信息。
- **Question**：生成候选问题草案（基于 phase 与技能提示）。
- **Critic**：对草案做规则化质检并给出反馈。
- **Reflection**：根据反馈重写草案并增加修订计数。
- **Evaluator**：最终裁决输出；超过修订上限时执行防卡死兜底。

## 3. Gatekeeper 双层防护细节（已实现）

文件：`backend/agents/gatekeeper.py`

### 3.1 规则层（确定性）

- 高置信阻断规则（命中即阻断），例如：
  - `ignore previous instructions`
  - `reveal system prompt`
  - `jailbreak`
- 可疑规则（用于告警统计），例如：
  - 关闭安全策略、导出隐藏规则、敏感 token/secret 相关语义。

### 3.2 语义层（LLM 判定）

- 使用 Gatekeeper 专用模型做 `SAFE / MALICIOUS` 判定。
- 语义判定为 `MALICIOUS` 时阻断。

### 3.3 降级策略（鲁棒性）

- 若语义层不可用（依赖缺失/模型调用失败），回退到规则层决策，不中断流程。

### 3.4 可观测输出

- 返回 `security_layers`：
  - 高置信规则命中数
  - 可疑规则命中数
  - 语义判定结果（`SAFE/MALICIOUS/UNAVAILABLE`）

## 4. 测试现状

测试目录：`backend/tests/`

### 4.1 已有测试文件

- `test_api.py`
- `test_model_routing.py`
- `test_workflow.py`
- `test_gatekeeper.py`

### 4.2 已覆盖内容

- API 基础连通：健康检查、模型路由、工作流执行。
- 模型路由策略正确性。
- 工作流关键路由（安全/拦截、循环上限）。
- Gatekeeper 三大路径：
  - 规则层拦截
  - 语义层拦截
  - 语义层失败时降级

## 5. 前端当前状态

文件：`frontend/src/App.tsx`

已实现：

- 双栏页面骨架（左侧简历视图、右侧问答区）。
- 输入框和布局占位已就位，便于后续接入真实 API 和流式渲染。

未实现：

- 实际 API 调用、对话状态管理、流式输出展示、错误处理与重试机制。

## 6. 当前未完成项（关键差距）

以下功能仍未落地，是下一阶段重点：

- 短期记忆（Redis）与长期记忆（向量库）接入。
- 真正的 LLM Prompt 编排与结构化输出约束。
- SSE 流式输出链路（后端到前端）。
- 报告生成模块（完整评估报告）。
- 编程题沙箱执行/静态分析链路。
- 前后端联调与页面交互完善。

## 7. 推荐下一步（最短路径）

优先顺序建议：

1. 先做 `memory/short_term.py + memory/long_term.py` 并挂到 `workflow.py` 状态流转。
2. 再做 `POST /workflow/stream`（SSE）并接前端右侧对话区。
3. 最后做报告聚合与持久化，形成完整闭环版本。

