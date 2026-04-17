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
