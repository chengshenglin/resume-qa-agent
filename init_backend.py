import os

backend_dirs = [
    "backend",
    "backend/core",
    "backend/graph",
    "backend/agents",
    "backend/memory",
    "backend/services",
    "backend/models",
]

for d in backend_dirs:
    os.makedirs(d, exist_ok=True)
    init_file = os.path.join(d, "__init__.py")
    if not os.path.exists(init_file):
        with open(init_file, "w") as f:
            f.write("")

# app.py
app_code = """from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Smart Resume QA System", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health_check():
    return {"status": "ok", "message": "Backend is running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
"""
with open("backend/app.py", "w", encoding="utf-8") as f:
    f.write(app_code)

# graph/state.py
state_code = """from typing import TypedDict, List, Dict, Any
from langchain_core.messages import BaseMessage

class GraphState(TypedDict):
    session_id: str             # 答题会话 ID
    resume_data: Dict[str, Any] # 解析后的简历结构化数据
    current_phase: str          # 当前环节 (PROJECT/ADVANTAGE/CODING)
    messages: List[BaseMessage] # 对话历史
    current_question: str       # 当前正在处理的问题/考点
    draft_answer: str           # Agent 内部打草稿的答案
    feedback: List[str]         # Critic 给出的修改意见
    revision_count: int         # 当前反思重写的次数
    is_safe: bool               # Gatekeeper 判定的安全状态
    is_approved: bool           # Evaluator 判定的验收状态
"""
with open("backend/graph/state.py", "w", encoding="utf-8") as f:
    f.write(state_code)

# requirements.txt
reqs = """fastapi==0.111.0
uvicorn==0.29.0
langchain==0.2.14
langchain-core==0.2.34
langgraph==0.2.3
langchain-openai==0.1.22
pydantic==2.7.1
sqlalchemy==2.0.30
redis==5.0.4
chromadb==0.5.0
python-dotenv==1.0.1
"""
with open("backend/requirements.txt", "w", encoding="utf-8") as f:
    f.write(reqs)

# .env.example
env_code = """OPENAI_API_KEY=your_api_key
OPENAI_API_BASE=your_api_base
DATABASE_URL=sqlite:///./resume_qa.db
REDIS_URL=redis://localhost:6379/0
"""
with open("backend/.env.example", "w", encoding="utf-8") as f:
    f.write(env_code)

print("Backend initialized.")
