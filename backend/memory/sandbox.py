import json
import os
from typing import Dict, Any, List

LOCAL_SANDBOX_FILE = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "local_sandbox.jsonl",
)

def append_to_sandbox(experience: Dict[str, Any]) -> None:
    """Append extracted experience to local sandbox."""
    with open(LOCAL_SANDBOX_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(experience, ensure_ascii=False) + "\n")

def read_sandbox() -> List[Dict[str, Any]]:
    """Read all experiences from local sandbox."""
    if not os.path.exists(LOCAL_SANDBOX_FILE):
        return []
    experiences = []
    with open(LOCAL_SANDBOX_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                experiences.append(json.loads(line))
    return experiences

def clear_sandbox() -> None:
    """Clear the local sandbox (usually after promotion)."""
    if os.path.exists(LOCAL_SANDBOX_FILE):
        os.remove(LOCAL_SANDBOX_FILE)


def write_sandbox(experiences: List[Dict[str, Any]]) -> None:
    """Rewrite sandbox with the provided experiences list."""
    if not experiences:
        clear_sandbox()
        return
    with open(LOCAL_SANDBOX_FILE, "w", encoding="utf-8") as f:
        for item in experiences:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
