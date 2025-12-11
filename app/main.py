# app/main.py (partial) — replace run_graph with this async version

from fastapi import FastAPI, HTTPException
from .schemas import GraphCreateRequest, RunRequest
from .storage import SqliteStore
from .engine import GraphEngine
import time

app = FastAPI(title="Universal Mini LangGraph")

store = SqliteStore("langraph.db")
engine = GraphEngine(store)

@app.post("/graph/create")
def create_graph(req: GraphCreateRequest):
    graph_id = store.save_graph(req.dict())
    return {"graph_id": graph_id}

# <-- REPLACE the synchronous run_graph with this async version -->
@app.post("/graph/run")
async def run_graph(req: RunRequest):
    graph = store.get_graph(req.graph_id)
    if not graph:
        raise HTTPException(status_code=404, detail="Graph not found")
    run_id = engine.start_run(req.graph_id, req.initial_state or {})
    return {"run_id": run_id}

@app.get("/graph/state/{run_id}")
def get_run_state(run_id: str):
    run = store.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="run not found")
    return {
        "run_id": run.run_id,
        "status": run.status,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "state": run.state,
        "logs": run.logs,
    }
