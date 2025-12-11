import ast
from typing import Any, Dict

def safe_eval_condition(expr: str, state: Dict[str, Any]) -> bool:
    """
    Evaluate simple boolean expressions referencing `state`.
    Example: "state['quality_score'] >= 0.8"
    """
    try:
        node = ast.parse(expr, mode="eval")
    except Exception:
        return False

    try:
        return bool(eval(
            compile(node, "<expr>", "eval"),
            {"__builtins__": {}},
            {"state": state}
        ))
    except Exception:
        return False
