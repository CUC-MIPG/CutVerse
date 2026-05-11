#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
from typing import Any, Dict


def to_graph_node(node: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a single node dict into graph node shape.

    Accepts two shapes:
    - Full graph node with top-level keys id/type/data
    - Minimal node with id/type/title and optional data: {...}
    """
    nid = node.get("id", "node_1")
    top_type = node.get("type")
    data = node.get("data", {})
    title = node.get("title") or data.get("title") or node.get("name") or "Untitled Node"

    # If top-level type is not 'custom', treat it as the data.type
    if top_type and top_type != "custom":
        data = {
            **data,
            "type": top_type,
            "title": title,
        }
        top_type = "custom"
    else:
        # Ensure data.type exists
        if "type" not in data:
            data["type"] = "functional"
        data.setdefault("title", title)

    return {
        "id": nid,
        "type": top_type or "custom",
        "data": data,
    }


def build_base_graph(middle_node: Dict[str, Any]) -> Dict[str, Any]:
    """Create a simple start -> middle -> end graph containing the provided node."""
    start = {
        "id": "start_1",
        "type": "custom",
        "data": {"type": "start", "title": "Start", "desc": ""},
    }
    end = {
        "id": "end_1",
        "type": "custom",
        "data": {"type": "end", "title": "End", "desc": ""},
    }

    mid = to_graph_node(middle_node)

    def nodetype(n: Dict[str, Any]) -> str:
        return n.get("data", {}).get("type", "unknown")

    edges = [
        {
            "id": f"{start['id']}-source-{mid['id']}-target",
            "type": "custom",
            "source": start["id"],
            "target": mid["id"],
            "sourceHandle": "source",
            "targetHandle": "target",
            "data": {
                "sourceType": nodetype(start),
                "targetType": nodetype(mid),
                "isInLoop": False,
            },
        },
        {
            "id": f"{mid['id']}-source-{end['id']}-target",
            "type": "custom",
            "source": mid["id"],
            "target": end["id"],
            "sourceHandle": "source",
            "targetHandle": "target",
            "data": {
                "sourceType": nodetype(mid),
                "targetType": nodetype(end),
                "isInLoop": False,
            },
        },
    ]

    return {"nodes": [start, mid, end], "edges": edges}


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate a base example graph from a single node JSON")
    ap.add_argument("node_json", type=str, help="Path to node JSON file")
    ap.add_argument("--out", type=str, default=None, help="Output graph.json path (default: <node_dir>/graph_example.json)")
    args = ap.parse_args()

    node_path = Path(args.node_json)
    if not node_path.exists():
        raise SystemExit(f"Node file not found: {node_path}")

    with node_path.open("r", encoding="utf-8") as f:
        node_data = json.load(f)

    if isinstance(node_data, dict) and "nodes" in node_data:
        raise SystemExit("Provided JSON appears to be a full graph; expected a single node JSON.")

    graph = build_base_graph(node_data)

    out_path = Path(args.out) if args.out else node_path.parent / "graph_example.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(graph, f, indent=2, ensure_ascii=False)
    print(f"Wrote example graph to: {out_path}")


if __name__ == "__main__":
    main()

