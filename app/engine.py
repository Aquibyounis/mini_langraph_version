import asyncio
import time
from typing import Dict, Any
from .storage import InMemoryStore
from .registry import get_tool
from .utils import safe_eval_condition
from .models import RunStatus

class GraphEngine:
    def __init__(self, store: InMemoryStore, max_iterations: int = 50):
        self.store = store
        self.max_iterations = max_iterations

    def start_run(self, graph_id: str, initial_state: Dict[str, Any]):
        run_id = self.store.create_run(graph_id, initial_state)
        asyncio.create_task(self._run_background(run_id))
        return run_id

    async def _run_background(self, run_id: str):
        run = self.store.get_run(run_id)
        graph = self.store.get_graph(run.graph_id)

        state = run.state
        current = graph.get("start_node")
        visited = {}

        try:
            while current:
                visited[current] = visited.get(current, 0) + 1
                if visited[current] > self.max_iterations:
                    run.logs.append({"node": current, "msg": "Loop limit reached"})
                    self.store.update_run(
                        run_id,
                        status=RunStatus.FAILED,
                        finished_at=time.time(),
                        state=state,
                        logs=run.logs,
                    )
                    return

                node_spec = graph["nodes"].get(current)
                run.logs.append({"node": current, "msg": "start"})

                tool_name = node_spec.get("tool")
                tool = get_tool(tool_name)

                if tool:
                    if asyncio.iscoroutinefunction(tool):
                        out = await tool(state, node_spec.get("params", {}))
                    else:
                        out = tool(state, node_spec.get("params", {}))
                    run.logs.append({"node": current, "msg": "done", "output": out})
                else:
                    run.logs.append({"node": current, "msg": f"Unknown tool {tool_name}"})

                # PROCESS EDGES
                edges = graph.get("edges", {}).get(current, [])
                next_node = None

                for e in edges:
                    cond = e.get("cond")
                    if not cond:
                        next_node = e.get("next")
                        break
                    if safe_eval_condition(cond, state):
                        next_node = e.get("next")
                        break

                current = next_node

            self.store.update_run(
                run_id,
                status=RunStatus.COMPLETED,
                finished_at=time.time(),
                state=state,
                logs=run.logs,
            )

        except Exception as ex:
            run.logs.append({"node": current, "msg": f"error: {ex}"})
            self.store.update_run(
                run_id,
                status=RunStatus.FAILED,
                finished_at=time.time(),
                state=state,
                logs=run.logs,
            )
