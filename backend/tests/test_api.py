from fastapi.testclient import TestClient

from app import app


client = TestClient(app)


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"


def test_model_routing_api():
    resp = client.get("/config/model-routing")
    assert resp.status_code == 200
    body = resp.json()
    assert "routing" in body
    assert body["routing"]["critic"] == "deepseek-reasoner"


def test_workflow_run_api():
    payload = {
        "session_id": "api-s1",
        "current_phase": "PROJECT",
        "resume_data": {"raw_text": "built service mesh", "skills": ["Go", "K8s"]},
        "messages": ["请出题"],
    }
    resp = client.post("/workflow/run", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "result" in body
    assert "is_safe" in body["result"]
    assert "evaluation" in body["result"]
    assert "overall_score" in body["result"]["evaluation"]


def test_workflow_stream_api_sse_events():
    payload = {
        "session_id": "api-stream-s1",
        "current_phase": "PROJECT",
        "resume_data": {"raw_text": "built service mesh", "skills": ["Go", "K8s"]},
        "messages": ["请出题"],
    }
    with client.stream("POST", "/workflow/stream", json=payload) as resp:
        assert resp.status_code == 200
        lines = list(resp.iter_lines())

    joined = "\n".join(line for line in lines if line)
    assert "event: node" in joined or "event: final" in joined
    assert "event: final" in joined


def test_admin_promotion_run_api():
    resp = client.post(
        "/admin/promotion/run",
        json={"consensus_min_sessions": 3, "similarity_threshold": 0.85, "sandbox_ttl_hours": 24},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "report" in body


def test_admin_kb_rollback_api():
    resp = client.post("/admin/kb/rollback", json={"session_id": "non-exist"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "deleted_count" in body


def test_upload_triggers_auto_promotion_when_threshold_reached(monkeypatch):
    marker = {"called": False}

    def fake_record_resume_upload(trigger_threshold):
        return {"storage": "local", "count": trigger_threshold, "threshold": trigger_threshold, "should_trigger": True}

    def fake_should_run_fallback(_fallback_hours):
        return False

    def fake_run_daily_promotion():
        marker["called"] = True
        return {"promoted_count": 0}

    def fake_mark_promotion_executed(consumed_count=0):
        return None

    monkeypatch.setattr("app.record_resume_upload", fake_record_resume_upload)
    monkeypatch.setattr("app.should_run_fallback", fake_should_run_fallback)
    monkeypatch.setattr("app.run_daily_promotion", fake_run_daily_promotion)
    monkeypatch.setattr("app.mark_promotion_executed", fake_mark_promotion_executed)

    files = {"file": ("resume.txt", b"python fastapi", "text/plain")}
    resp = client.post("/upload", files=files)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["auto_promotion"]["triggered"] is True
    assert body["auto_promotion"]["reason"] == "threshold_reached"
    assert marker["called"] is True
