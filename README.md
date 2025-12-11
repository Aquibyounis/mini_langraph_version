# Mini LangGraph Version  
A simplified, extensible workflow engine inspired by LangGraph.  
This project implements node-based agent pipelines using FastAPI + Python.  
Graphs are dynamically created through an API and executed asynchronously.

---

## 🚀 Features
- Define graphs dynamically via API (`POST /graph/create`)
- Register any tool/node in `app/registry.py`
- Supported node types:  
  - Tool nodes (Python functions)  
  - Conditional edges  
- Async graph execution with run tracking
- Loop detection (default: 50 iterations)
- SQLite store
- Example workflows:
  - Option A: Code Review Agent  
  - Option B: Summarization + Refinement  
  - Option C: Data Quality Pipeline.

- Basically a mini version of n8n backend (Langraph).

---


---

## 📦 Installation

```bash
git clone https://github.com/Aquibyounis/mini_langraph_version.git
cd mini_langraph_version

python -m venv venv
venv/Scripts/activate  # Windows
# or
source venv/bin/activate  # Mac/Linux

pip install -r requirements.txt
```

## Run the Server
```
uvicorn app.main:app --reload --port 8000
```

Server will be available at:

http://localhost:8000


API docs:

http://localhost:8000/docs

## 🧩 Creating a Graph

Graph definition example (**Option A — Code Review Mini-Agent**):

```json
{
  "start_node": "extract",
  "nodes": {
    "extract": { "type": "tool", "tool": "extract_functions" },
    "complex": { "type": "tool", "tool": "check_complexity" },
    "detect":  { "type": "tool", "tool": "detect_issues" },
    "suggest": { "type": "tool", "tool": "suggest_improvements", "params": { "threshold": 0.8 } }
  },
  "edges": {
    "extract": [{ "next": "complex" }],
    "complex": [{ "next": "detect" }],
    "detect":  [{ "next": "suggest" }],
    "suggest": [
      { "cond": "state.get('quality_score',0) < 0.8",  "next": "extract" },
      { "cond": "state.get('quality_score',0) >= 0.8", "next": null }
    ]
  }
}
```

Create graph:

```
POST /graph/create
```

---

## ▶️ Running a Graph

Example run:

```json
{
  "graph_id": "g-XXXXXX",
  "initial_state": {
    "code": "def foo(x):\n    print(x)\n    # TODO: fix\n    if x > 0:\n        return x*2\n    return 0\n"
  }
}
```

Execute:

```
POST /graph/run
```

Check status:

```
GET /graph/state/{run_id}
```

---

## 🛠 Adding New Nodes (Tools)

Add new tools in **app/registry.py**:

```python
@register_tool("my_custom_tool")
def my_custom_tool(state, params):
    result = ...
    state["result"] = result
    return {"result": result}
```

You can then reference `"tool": "my_custom_tool"` inside any graph definition.

---

## 🔁 Loop Protection

Engine stops if a node is visited more than `max_iterations` (default: 50):

```python
engine = GraphEngine(store, max_iterations=50)
```

Status becomes:

```
FAILED
```

And logs include:

```
"Loop limit reached"
```
---
## 🚧 Improvements With More Time

If more time were available, I would extend the engine with:

- Persistent graph storage using a production DB (PostgreSQL).
- A frontend UI for visual node/edge editing (mini n8n/LangGraph UI).
- Parallel node execution and branching paths.
- Richer condition logic and safer sandbox evaluation.
- Auto-fixing nodes that iteratively modify state for convergence.
- Plugin system for dynamically loading new tools without restart.
- Execution timeline + node profiling dashboard.
- Retry logic, node timeouts, and error-handling paths.

These enhancements would move the project closer to a feature complete workflow engine like LangGraph.

---

# Name: ***Pula Aquib Younis***
