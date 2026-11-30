"""Write the asset lineage of the Dagster definitions into docs/LINEAGE.md as a Mermaid diagram (M6, D29).

    uv run python -m oliveoil.orchestrate.lineage            # print the diagram
    uv run python -m oliveoil.orchestrate.lineage --write    # replace the generated part of docs/LINEAGE.md

The diagram is generated from the same Definitions that Dagster runs, so it cannot drift from the code:
tests/test_orchestration.py fails when docs/LINEAGE.md is out of date.
"""

import sys
from collections import Counter

from ..client import PROJECT_ROOT

DOC = PROJECT_ROOT / "docs" / "LINEAGE.md"
BEGIN, END = "<!-- BEGIN GENERATED: python -m oliveoil.orchestrate.lineage --write -->", "<!-- END GENERATED -->"
GROUPS = [   # (group name, label), upstream to downstream
    ("raw", "Raw landing zone (outside Dagster)"),
    ("guards", "Build guards"),
    ("ioc", "IOC extraction (Python)"),
    ("dbt_seeds", "dbt seeds"),
    ("dbt_staging", "dbt staging"),
    ("dbt_intermediate", "dbt intermediate"),
    ("dbt_marts", "dbt marts (Parquet for Power BI)"),
    ("checks", "Independent checks"),
    ("docs", "Docs"),
    ("serving", "Serving (outside Dagster)"),
]


def node_id(key) -> str:
    return "__".join(key.path)


def mermaid(defs) -> str:
    graph = defs.resolve_asset_graph()
    nodes = {node.key: node for node in graph.asset_nodes}
    checks = Counter(check.asset_key for check in graph.asset_check_keys)
    unknown = {node.group_name for node in nodes.values()} - {g for g, _ in GROUPS}
    if unknown:
        raise ValueError(f"asset groups without a place in the diagram: {sorted(unknown)}")

    lines = ["```mermaid", "flowchart LR"]
    for group, label in GROUPS:
        members = sorted((n for n in nodes.values() if n.group_name == group), key=lambda n: n.key.to_user_string())
        lines.append(f'  subgraph {group}["{label}"]')
        for n in members:
            text = n.key.to_user_string()
            if checks[n.key]:
                text += f"<br/><small>{checks[n.key]} check{'s' if checks[n.key] > 1 else ''}</small>"
            lines.append(f'    {node_id(n.key)}["{text}"]' + ("" if n.is_materializable else ":::external"))
        lines.append("  end")
    for n in sorted(nodes.values(), key=lambda n: n.key.to_user_string()):
        for parent in sorted(n.parent_keys, key=lambda k: k.to_user_string()):
            lines.append(f"  {node_id(parent)} --> {node_id(n.key)}")
    lines += ["  classDef external stroke-dasharray: 5 5", "```"]

    n_checks = sum(checks.values())
    n_external = sum(not n.is_materializable for n in nodes.values())
    summary = (f"{len(nodes)} assets ({len(nodes) - n_external} built by Dagster, {n_external} external, dashed) and "
               f"{n_checks} asset checks (every dbt test plus the two checks of `powerbi_expected_values`).")
    return "\n".join([summary, "", *lines])


def updated_doc(text: str, diagram: str) -> str:
    head, rest = text.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{BEGIN}\n{diagram}\n{END}{tail}"


def main(argv: list[str]) -> int:
    from .definitions import defs

    diagram = mermaid(defs)
    if "--write" in argv:
        DOC.write_text(updated_doc(DOC.read_text(encoding="utf-8"), diagram), encoding="utf-8")
        print(f"written: {DOC}")
    else:
        print(diagram)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
