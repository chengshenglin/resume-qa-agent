import json

from fastapi import FastAPI, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from starlette.responses import StreamingResponse

from agents.registry import AGENT_NAMES
from core.config import settings
from core.llm_factory import resolve_model_for_agent
from graph.workflow import run_workflow, run_workflow_stream
from memory.global_kb import rollback_by_session_id
from memory.promotion import run_daily_promotion
from parser.extractor import parse_resume
from services import mark_promotion_executed, record_resume_upload, should_run_fallback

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


@app.get("/config/model-routing")
async def model_routing():
    return {
        "enable_reasoner": settings.enable_reasoner,
        "openai_api_base": settings.openai_api_base,
        "routing": {agent: resolve_model_for_agent(agent) for agent in AGENT_NAMES},
    }


@app.post("/upload")
async def upload_resume(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    contents = await file.read()
    parsed_data = parse_resume(contents, file.filename)
    trigger_threshold = max(1, int(settings.promotion_trigger_resume_count))
    counter_state = record_resume_upload(trigger_threshold=trigger_threshold)

    auto_promotion = {"triggered": False, "reason": "threshold_not_reached"}
    should_trigger = bool(counter_state.get("should_trigger"))
    if not should_trigger and should_run_fallback(settings.promotion_fallback_hours):
        should_trigger = True
        auto_promotion["reason"] = "fallback_due"
    elif should_trigger:
        auto_promotion["reason"] = "threshold_reached"

    if should_trigger:
        def _promotion_job():
            run_daily_promotion()
            mark_promotion_executed(consumed_count=trigger_threshold)

        background_tasks.add_task(_promotion_job)
        auto_promotion["triggered"] = True

    return {
        "status": "ok",
        "data": parsed_data,
        "auto_promotion": {
            **auto_promotion,
            "counter": counter_state,
        },
    }


class WorkflowRequest(BaseModel):
    session_id: str = "demo-session"
    current_phase: str = "PROJECT"
    resume_data: dict = Field(default_factory=dict)
    messages: list[str] = Field(default_factory=list)
    phase_progress: dict = Field(default_factory=dict)
    is_finished: bool = False
    session_start_time: float = 0.0


class PromotionRunRequest(BaseModel):
    consensus_min_sessions: int = 3
    similarity_threshold: float = 0.85
    sandbox_ttl_hours: int = 24


class RollbackRequest(BaseModel):
    session_id: str

@app.post("/workflow/run")
async def workflow_run(payload: WorkflowRequest):
    result = run_workflow(
        {
            "session_id": payload.session_id,
            "current_phase": payload.current_phase,
            "resume_data": payload.resume_data,
            "messages": payload.messages,
            "phase_progress": payload.phase_progress,
            "is_finished": payload.is_finished,
            "session_start_time": payload.session_start_time,
        }
    )
    return {"status": "ok", "result": result}

@app.post("/workflow/stream")
async def workflow_stream(payload: WorkflowRequest):
    def event_generator():
        for event in run_workflow_stream(
            {
                "session_id": payload.session_id,
                "current_phase": payload.current_phase,
                "resume_data": payload.resume_data,
                "messages": payload.messages,
                "phase_progress": payload.phase_progress,
                "is_finished": payload.is_finished,
                "session_start_time": payload.session_start_time,
            }
        ):
            event_type = event.get("type", "message")
            yield f"event: {event_type}\n"
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/admin/promotion/run")
async def admin_run_promotion(payload: PromotionRunRequest):
    report = run_daily_promotion(
        consensus_min_sessions=payload.consensus_min_sessions,
        similarity_threshold=payload.similarity_threshold,
        sandbox_ttl_hours=payload.sandbox_ttl_hours,
    )
    return {"status": "ok", "report": report}


@app.post("/admin/kb/rollback")
async def admin_rollback_kb(payload: RollbackRequest):
    deleted = rollback_by_session_id(payload.session_id)
    return {"status": "ok", "deleted_count": deleted}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
