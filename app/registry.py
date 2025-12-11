# app/registry.py
from typing import Callable, Dict, Any
import asyncio
import re
import statistics

_TOOL_REGISTRY: Dict[str, Callable] = {}

def register_tool(name: str, func=None):
    # decorator mode
    if func is None:
        def wrapper(f):
            _TOOL_REGISTRY[name] = f
            return f
        return wrapper

    # direct call mode
    _TOOL_REGISTRY[name] = func
    return func

def get_tool(name: str):
    return _TOOL_REGISTRY.get(name)


# ----------------------------
# Built-in test tools (simple)
# ----------------------------

@register_tool("clean_text")
def clean_text(state: dict, params: dict):
    txt = state.get("text", "")
    cleaned = " ".join(txt.lower().split())
    state["cleaned_text"] = cleaned
    return {"cleaned_text": cleaned}

@register_tool("word_count")
def word_count(state: dict, params: dict):
    txt = state.get("cleaned_text", "")
    count = len(txt.split()) if txt else 0
    state["word_count"] = count
    return {"word_count": count}

@register_tool("score_quality")
def score_quality(state: dict, params: dict):
    wc = state.get("word_count", 0)
    score = 1.0 if wc < 5 else 0.5
    state["quality_score"] = score
    return {"quality_score": score}


# ------------------------------------------------
# Option A: Code Review Mini-Agent nodes
# ------------------------------------------------

@register_tool("extract_functions")
def extract_functions(state: dict, params: dict):
    """
    Naive extraction of function names from Python-like code.
    Writes: state['functions'] = [names]
    """
    code = state.get("code", "") or ""
    funcs = []
    for line in code.splitlines():
        l = line.strip()
        if l.startswith("def "):
            name = l.split("(")[0].replace("def ", "").strip()
            funcs.append(name)
    state["functions"] = funcs
    return {"functions": funcs}

@register_tool("check_complexity")
def check_complexity(state: dict, params: dict):
    """
    Simple complexity: number of non-empty lines + naive nesting penalty.
    Writes: state['complexity']
    """
    code = state.get("code", "") or ""
    lines = [l for l in code.splitlines() if l.strip()]
    count = len(lines)
    # naive nesting: count leading spaces / tabs increases
    nesting = 0
    for l in lines:
        stripped = l.lstrip()
        indent = len(l) - len(stripped)
        if indent >= 8:
            nesting += 1
    complexity = count + nesting * 2
    state["complexity"] = complexity
    return {"complexity": complexity}

@register_tool("detect_issues")
def detect_issues(state: dict, params: dict):
    """
    Detect basic issues: TODOs, prints, bare exceptions, long functions (by lines).
    Writes: state['issues']
    """
    code = state.get("code", "") or ""
    issues = []
    if "TODO" in code:
        issues.append("contains TODO")
    if "print(" in code:
        issues.append("has print statements")
    # detect bare except
    if re.search(r"\bexcept\s*:\s*$", code, flags=re.MULTILINE):
        issues.append("uses bare except")
    # detect very long function (naive: 'def' then many lines until next def)
    functions = {}
    curr = None
    for line in code.splitlines():
        if line.strip().startswith("def "):
            curr = line.strip().split("(")[0].replace("def ", "").strip()
            functions[curr] = 0
        elif curr:
            if line.strip():
                functions[curr] += 1
    for fn, ln in functions.items():
        if ln > 200:
            issues.append(f"function {fn} is very long ({ln} lines)")
    state["issues"] = issues
    return {"issues": issues}

@register_tool("suggest_improvements")
def suggest_improvements(state: dict, params: dict):
    """
    Suggest improvements and compute quality_score (0..1).
    Writes: state['suggestions'], state['quality_score']
    """
    suggestions = []
    complexity = state.get("complexity", 0)
    issues = state.get("issues", [])
    if complexity > 100:
        suggestions.append("Refactor large functions or split modules.")
    elif complexity > 50:
        suggestions.append("Consider refactoring to reduce complexity.")
    else:
        suggestions.append("Complexity seems reasonable.")
    if issues:
        for it in issues:
            if "print" in it:
                suggestions.append("Remove debugging print statements.")
            elif "TODO" in it:
                suggestions.append("Address TODO items.")
            else:
                suggestions.append(f"Resolve issue: {it}")
    # quality score: combined heuristic
    q = max(0.0, 1.0 - (complexity / 150.0))
    # penalize for issues
    if issues:
        q = q * 0.85
    q = round(min(1.0, q), 3)
    state["suggestions"] = suggestions
    state["quality_score"] = q
    return {"quality_score": q, "suggestions": suggestions}


# ------------------------------------------------
# Option B: Summarization + Refinement nodes
# ------------------------------------------------

@register_tool("split_text")
def split_text(state: dict, params: dict):
    """
    Split text into chunks by words. Params: max_chunk_words (default 40).
    Writes: state['chunks'] (list of strings)
    """
    text = state.get("text", "") or ""
    max_words = int(params.get("max_chunk_words", 40)) if isinstance(params, dict) else 40
    words = text.split()
    chunks = []
    for i in range(0, len(words), max_words):
        chunks.append(" ".join(words[i:i+max_words]))
    state["chunks"] = chunks
    return {"chunks": chunks}

@register_tool("summarize_chunks")
def summarize_chunks(state: dict, params: dict):
    """
    Naive summarizer for each chunk: return first sentence or first N chars.
    Writes: state['summaries']
    """
    chunks = state.get("chunks", []) or []
    max_chars = int(params.get("max_chars", 120)) if isinstance(params, dict) else 120
    summaries = []
    for c in chunks:
        # try simple sentence split
        sentences = re.split(r'(?<=[.!?])\s+', c.strip())
        if sentences and sentences[0]:
            s = sentences[0]
        else:
            s = c[:max_chars]
        # ensure not too long
        summaries.append(s.strip()[:max_chars])
    state["summaries"] = summaries
    return {"summaries": summaries}

@register_tool("merge_summaries")
def merge_summaries(state: dict, params: dict):
    """
    Merge chunk summaries into a single text. Optionally limit length.
    Writes: state['merged']
    """
    summaries = state.get("summaries", []) or []
    merged = " ".join(summaries)
    max_len = int(params.get("max_len", 1000)) if isinstance(params, dict) else 1000
    if len(merged) > max_len:
        merged = merged[:max_len]
    state["merged"] = merged
    return {"merged": merged}

@register_tool("refine_summary")
def refine_summary(state: dict, params: dict):
    """
    Naive refinement: shorten merged summary to target_length by truncation of sentences.
    Params: target_length (int) default 100
    Writes: state['final_summary']
    """
    merged = state.get("merged", "") or ""
    target = int(params.get("target_length", 100)) if isinstance(params, dict) else 100
    if len(merged) <= target:
        final = merged.strip()
    else:
        # attempt sentence-wise trimming
        sentences = re.split(r'(?<=[.!?])\s+', merged)
        final = ""
        for s in sentences:
            if len(final) + len(s) <= target:
                final = (final + " " + s).strip()
            else:
                break
        if not final:
            final = merged[:target].rsplit(" ", 1)[0]
    state["final_summary"] = final
    return {"final_summary": final}


# ------------------------------------------------
# Option C: Data Quality Pipeline nodes
# ------------------------------------------------

@register_tool("profile_data")
def profile_data(state: dict, params: dict):
    """
    Build a tiny profile: count,min,max,mean,median.
    Writes: state['profile']
    """
    data = state.get("data", []) or []
    nums = [x for x in data if isinstance(x, (int, float))]
    if not nums:
        prof = {"count": 0, "min": None, "max": None, "mean": None, "median": None}
    else:
        prof = {
            "count": len(nums),
            "min": min(nums),
            "max": max(nums),
            "mean": sum(nums)/len(nums),
            "median": statistics.median(nums)
        }
    state["profile"] = prof
    return {"profile": prof}

@register_tool("detect_anomalies")
def detect_anomalies(state: dict, params: dict):
    """
    Naive anomaly detection:
      - negative values flagged as 'negative'
      - values > mean * factor flagged as 'far_outlier'
    Params: factor (default 3)
    Writes: state['anomalies'], state['anomaly_count']
    """
    data = state.get("data", []) or []
    prof = state.get("profile", {}) or {}
    mean = prof.get("mean") or 0
    factor = float(params.get("factor", 3)) if isinstance(params, dict) else 3.0
    anomalies = []
    for i, v in enumerate(data):
        if not isinstance(v, (int, float)):
            anomalies.append({"index": i, "value": v, "reason": "non_numeric"})
            continue
        if v < 0:
            anomalies.append({"index": i, "value": v, "reason": "negative"})
        elif mean and v > mean * factor:
            anomalies.append({"index": i, "value": v, "reason": "far_outlier"})
    state["anomalies"] = anomalies
    state["anomaly_count"] = len(anomalies)
    return {"anomalies": anomalies, "anomaly_count": len(anomalies)}

@register_tool("generate_rules")
def generate_rules(state: dict, params: dict):
    """
    Generate simple cleaning rules from anomalies.
    Writes: state['rules']
    """
    anomalies = state.get("anomalies", []) or []
    rules = []
    # if negatives present, remove them
    if any(a.get("reason") == "negative" for a in anomalies):
        rules.append({"type": "remove_negative"})
    # if far outliers exist, propose cap_max using median of non-anomalous numeric values
    outliers = [a for a in anomalies if a.get("reason") == "far_outlier"]
    if outliers:
        data = state.get("data", []) or []
        non_anoms = [v for i,v in enumerate(data) if not any(a["index"]==i for a in anomalies) and isinstance(v, (int,float))]
        if non_anoms:
            cap = int(statistics.median(non_anoms))
        else:
            nums = [v for v in data if isinstance(v, (int,float))]
            cap = int(statistics.median(nums)) if nums else None
        if cap is not None:
            rules.append({"type": "cap_max", "value": cap})
    state["rules"] = rules
    return {"rules": rules}

@register_tool("apply_rules")
def apply_rules(state: dict, params: dict):
    """
    Apply rules to state['data'] and write 'cleaned_data'.
    Also update 'anomaly_count' to allow loop termination.
    """
    data = state.get("data", []) or []
    rules = state.get("rules", []) or []
    cleaned = list(data)  # shallow copy
    for r in rules:
        if r.get("type") == "remove_negative":
            cleaned = [x for x in cleaned if not (isinstance(x, (int,float)) and x < 0)]
        if r.get("type") == "cap_max":
            cap = r.get("value")
            cleaned = [min(x, cap) if isinstance(x, (int,float)) else x for x in cleaned]
    # recompute anomalies after cleaning (naive)
    nums = [x for x in cleaned if isinstance(x, (int,float))]
    anomaly_count = 0
    # negative check and extreme check
    if nums:
        mean = sum(nums)/len(nums)
        for v in nums:
            if v < 0:
                anomaly_count += 1
            elif mean and v > mean * 3:
                anomaly_count += 1
    state["cleaned_data"] = cleaned
    state["anomaly_count"] = anomaly_count
    return {"cleaned_data": cleaned, "anomaly_count": anomaly_count}
