from typing import Any, Dict, List
from pydantic import BaseModel
from enum import Enum
import uuid
import time

class RunStatus(str, Enum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class RunRecord(BaseModel):
    run_id: str
    graph_id: str
    started_at: float
    finished_at: float = 0.0
    status: RunStatus = RunStatus.RUNNING
    state: Dict[str, Any] = {}
    logs: List[Dict[str, Any]] = []

def new_id(prefix: str = "") -> str:
    return prefix + str(uuid.uuid4())[:8]
