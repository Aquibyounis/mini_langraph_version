from typing import Any, Dict, Optional, List
from pydantic import BaseModel

class NodeSpec(BaseModel):
    type: str
    tool: Optional[str] = None
    params: Optional[Dict[str, Any]] = {}

class GraphCreateRequest(BaseModel):
    start_node: str
    nodes: Dict[str, NodeSpec]
    edges: Dict[str, List[Dict[str, Any]]] = {}

class RunRequest(BaseModel):
    graph_id: str
    initial_state: Optional[Dict[str, Any]] = {}
