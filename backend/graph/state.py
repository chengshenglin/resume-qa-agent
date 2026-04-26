from typing import TypedDict, List, Dict, Any, Optional
from langchain_core.messages import BaseMessage

class PhaseProgress(TypedDict):
    asked: int
    quota: int

class GraphState(TypedDict):
    # ===== 第一层：会话实时层 =====
    session_id: str             # 答题会话 ID
    resume_data: Dict[str, Any] # 解析后的简历结构化数据
    current_phase: str          # 当前环节 (PROJECT/ADVANTAGE/CODING)
    phase_progress: Dict[str, PhaseProgress] # 各环节进度
    session_start_time: float   # 会话开始时间戳
    is_finished: bool           # 整个面试是否结束
    messages: List[BaseMessage] # 对话历史
    current_question: str       # 当前正在处理的问题/考点
    draft_answer: str           # Agent 内部打草稿的答案
    feedback: List[str]         # Critic 给出的修改意见
    revision_count: int         # 当前反思重写的次数
    is_approved: bool           # Evaluator 判定的验收状态
    final_output: str           # 最终输出给用户的文本
    evaluation: Dict[str, Any]  # 评分与评估报告
    
    # ===== 第二层：记忆交互层 =====
    retrieved_experiences: List[Dict[str, Any]]  # 从 Global KB 检索到的相关历史经验
    local_sandbox_buffer: List[Dict[str, Any]]   # 本次会话待沉淀的候选经验列表
    extracted_experience: Optional[Dict[str, Any]] # 本轮对话提取出的结构化知识
    
    # ===== 第三层：安全与审查层 =====
    is_safe: bool               # Gatekeeper 判定的基础安全状态
    injection_score: float      # 注入风险评分 0-1
    poisoning_flags: List[str]  # 数据投毒标记列表
    session_tainted: bool       # 会话污染标记，污染后禁止沉淀
    provenance_tags: Dict[str, Any] # 记忆溯源标签
