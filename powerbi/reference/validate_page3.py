"""Static checks of the page 3 pieces. Nothing here opens Power BI Desktop; it cannot prove Desktop accepts the files.

    uv run python powerbi/reference/validate_page3.py [--replace] ORIGINAL.pbix NEW.pbix

--replace: ORIGINAL already has page p3Tunisia (a file saved by Desktop); NEW must differ from it only in the p3Tunisia members
(and SecurityBindings / its override), pages.json and every other member byte for byte, and the p3 members must be exactly the
set the builder generates.

1. NEW.pbix is a good zip, every .json member parses, [Content_Types].xml is well-formed XML and no longer mentions SecurityBindings.
2. Every member of ORIGINAL.pbix except SecurityBindings, [Content_Types].xml and pages.json is byte-identical in NEW.pbix;
   the only new members are under pages/p3Tunisia/; [Content_Types].xml differs only by the removed SecurityBindings override;
   pages.json differs only by the appended page.
3. Every field a page 3 visual or filter uses exists: measures in powerbi/measures.dax or page3_model.tmdl, columns in page3_model.tmdl
   (new tables) or, for existing tables, quoted in the powerbi/queries/*.pq that builds the table (dim_partner = reference of dim_country).
4. Metadata selectors point at fields of the same visual; interactions name existing visuals; the slicer reaches the gauge only.
5. page3_model.tmdl equals what build_tmdl.py generates, uses tabs only, every measure expression equals its DAX text, every M body
   equals its .pq body, the relationships name existing columns.
"""

from __future__ import annotations

import json
import re
import sys
import xml.dom.minidom
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import build_tmdl as bt  # noqa: E402

PAGE = "p3Tunisia"
PAGES_DIR = "Report/definition/pages"
problems: list[str] = []


def check(ok: bool, message: str) -> None:
    if not ok:
        problems.append(message)


def walk(node, found: list[tuple[str, str, str]]) -> None:
    """Collect (kind, entity, property) of every Column / Measure reference with a named Entity."""
    if isinstance(node, dict):
        for kind in ("Column", "Measure"):
            ref = node.get(kind)
            if isinstance(ref, dict) and isinstance(ref.get("Expression"), dict):
                src = ref["Expression"].get("SourceRef", {})
                if "Entity" in src:
                    found.append((kind, src["Entity"], ref["Property"]))
        for v in node.values():
            walk(v, found)
    elif isinstance(node, list):
        for v in node:
            walk(v, found)


def tmdl_objects(tmdl: str) -> tuple[set[str], dict[str, set[str]], set[str]]:
    """(measure names, table -> column names, shared expression names) read back from the generated script."""
    measures, tables, exprs = set(), {}, set()
    table = None
    for ln in tmdl.split("\n"):
        m = re.match(r"^\ttable (\S+)$", ln)
        if m:
            table = m.group(1).strip("'")
            tables[table] = set()
        m = re.match(r"^\t\tcolumn (\S+)$", ln)
        if m and table:
            tables[table].add(m.group(1).strip("'"))
        m = re.match(r"^\t\tmeasure (.+) =$", ln)
        if m:
            measures.add(m.group(1).strip().strip("'").replace("''", "'"))
        m = re.match(r"^\texpression (\S+) =$", ln)
        if m:
            exprs.add(m.group(1))
    return measures, tables, exprs


def main(argv: list[str]) -> int:
    replace = "--replace" in argv
    argv = [a for a in argv if a != "--replace"]
    if len(argv) != 2:
        print("usage: validate_page3.py [--replace] ORIGINAL.pbix NEW.pbix")
        return 2
    orig_path, new_path = Path(argv[0]), Path(argv[1])

    # ---- 1 and 2: the zip
    with zipfile.ZipFile(orig_path) as zo, zipfile.ZipFile(new_path) as zn:
        check(zn.testzip() is None, "NEW zip: a member fails the CRC test")
        orig = {m.filename: zo.read(m.filename) for m in zo.infolist()}
        new = {m.filename: zn.read(m.filename) for m in zn.infolist()}
        p3 = f"{PAGES_DIR}/{PAGE}/"
        order_orig = [n for n in orig if n != "SecurityBindings" and not n.startswith(p3)]
        order_new = [n for n in new if not n.startswith(p3)]
        check(order_orig == order_new, "member order of the old members changed")
        check("SecurityBindings" not in new, "SecurityBindings is still in NEW")
        n_json = 0
        for name, data in new.items():
            if name.endswith(".json") or name == "Report/definition/pages/pages.json":
                try:
                    # Desktop writes some of its own members (TMDLScripts/.pbi) as UTF-16 without a BOM
                    json.loads(data.decode("utf-16-le") if data[1:2] == b"\x00" else data.decode("utf-8-sig"))
                    n_json += 1
                except Exception as e:                       # noqa: BLE001
                    problems.append(f"JSON does not parse: {name}: {e}")
        try:
            xml.dom.minidom.parseString(new["[Content_Types].xml"].lstrip(b"\xef\xbb\xbf"))
        except Exception as e:                               # noqa: BLE001
            problems.append(f"[Content_Types].xml is not well-formed: {e}")
        check(b"SecurityBindings" not in new["[Content_Types].xml"], "[Content_Types].xml still names SecurityBindings")
        a, b = orig["[Content_Types].xml"], new["[Content_Types].xml"]
        check(a.replace(b'<Override PartName="/SecurityBindings" ContentType="" />', b"") == b, "[Content_Types].xml differs by more than the SecurityBindings override")
        skip = ("SecurityBindings", "[Content_Types].xml") if replace else ("SecurityBindings", "[Content_Types].xml", f"{PAGES_DIR}/pages.json")
        same = [n for n in orig if n not in skip and not n.startswith(p3)]
        check(all(orig[n] == new.get(n) for n in same), "a member that should be unchanged differs: " + ", ".join(n for n in same if orig[n] != new.get(n)))
        added = sorted(n for n in new if n.startswith(p3))
        check(all(n.startswith(p3) for n in set(new) - set(orig)), "unexpected new members outside the page folder")
        check(replace == any(n.startswith(p3) for n in orig), "ORIGINAL has the page already but --replace was not given (or the other way round)")
        po, pn = json.loads(orig[f"{PAGES_DIR}/pages.json"]), json.loads(new[f"{PAGES_DIR}/pages.json"])
        if replace:
            check(orig[f"{PAGES_DIR}/pages.json"] == new[f"{PAGES_DIR}/pages.json"], "pages.json changed in --replace mode")
            check(PAGE in pn["pageOrder"], "pages.json does not list the page")
        else:
            check(pn["pageOrder"] == po["pageOrder"] + [PAGE], "pages.json: pageOrder is not the old order plus the new page")
            check({k: v for k, v in pn.items() if k not in ("pageOrder", "activePageName")} == {k: v for k, v in po.items() if k not in ("pageOrder", "activePageName")}, "pages.json: other keys changed")
        import build_page3 as bp                              # the members of the page must be exactly what the builder generates
        gen = bp.build_visuals()
        want = {f"{p3}page.json": bp.dumps(bp.build_page(gen))} | {f"{p3}visuals/{n}/visual.json": bp.dumps(d) for n, d in gen}
        check(set(added) == set(want), f"p3 members differ from the builder's: {sorted(set(added) ^ set(want))}")
        check(all(new[n] == want[n] for n in set(added) & set(want)), "a p3 member differs from what the builder generates (Desktop rewrite not regenerated?)")
        check(zn.getinfo("DataModel").compress_type == zo.getinfo("DataModel").compress_type, "DataModel compression changed")
        print(f"zip ok: {len(new)} members, {n_json} json parsed, {len(same)} old members byte-identical, {len(added)} new members")

    # ---- the page
    page = json.loads(new[f"{PAGES_DIR}/{PAGE}/page.json"])
    visuals = {}
    for n in added:
        m = re.match(rf"{PAGES_DIR}/{PAGE}/visuals/([^/]+)/visual\.json$", n)
        if m:
            doc = json.loads(new[n])
            check(doc["name"] == m.group(1), f"visual name != folder: {n}")
            visuals[doc["name"]] = doc
    check(page["width"] == 1920 and page["height"] == 1080, "page is not 1920 x 1080")
    check(page["name"] == PAGE, "page name")

    # ---- 3: fields exist
    dax_text = (REPO / "powerbi" / "measures.dax").read_text(encoding="utf-8")
    dax_names = set(re.findall(r"^([A-Za-z_][^\n=]*?) =\s*$", dax_text.replace("\r\n", "\n"), flags=re.M))
    tmdl_text = bt.build()
    tm_measures, tm_tables, tm_exprs = tmdl_objects(tmdl_text)
    pq_for = {"dim_country": "dim_country", "dim_partner": "dim_country", "dim_year": "dim_year", "dim_commodity": "dim_commodity",
              "dim_flow": "dim_flow", "fact_trade_world": "fact_trade_world", "fact_trade_bilateral": "fact_trade_bilateral"}
    found: list[tuple[str, str, str]] = []
    walk(page, found)
    for doc in visuals.values():
        walk(doc, found)
    for kind, entity, prop in sorted(set(found)):
        if kind == "Measure":
            check(entity == "_Measures" and (prop in dax_names or prop in tm_measures), f"measure not defined: {entity}[{prop}]")
        elif entity in tm_tables:
            check(prop in tm_tables[entity], f"column not in the TMDL table: {entity}[{prop}]")
        elif entity in pq_for:
            pq = (REPO / "powerbi" / "queries" / f"{pq_for[entity]}.pq").read_text(encoding="utf-8")
            check(f'"{prop}"' in pq or f"[{prop}]" in pq, f"column not found in {pq_for[entity]}.pq: {entity}[{prop}]")
        else:
            problems.append(f"unknown table: {entity}[{prop}]")
    all_dax_in_tmdl = {m["name"] for m in bt.section10_measures()}
    check(tm_measures == all_dax_in_tmdl, "TMDL measures != section 10 of measures.dax")
    print(f"fields ok: {len(set(found))} distinct references checked ({sum(1 for k, _, _ in set(found) if k == 'Measure')} measures)")

    # ---- 4: selectors, interactions, layout
    for name, doc in visuals.items():
        qs = doc["visual"].get("query", {}).get("queryState", {})
        refs = {p["queryRef"] for role in qs.values() for p in role["projections"]}
        sel = []

        def collect(node):
            if isinstance(node, dict):
                if "metadata" in node and isinstance(node["metadata"], str):
                    sel.append(node["metadata"])
                for v in node.values():
                    collect(v)
            elif isinstance(node, list):
                for v in node:
                    collect(v)
        collect(doc["visual"].get("objects", {}))
        for md in sel:
            check(md in refs, f"{name}: selector {md!r} is not a field of the visual")
        pos = doc["position"]
        check(0 <= pos["x"] and pos["x"] + pos["width"] <= 1920 and 0 <= pos["y"] and pos["y"] + pos["height"] <= 1080, f"{name}: outside the page")
    names = list(visuals)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pa, pb = visuals[a]["position"], visuals[b]["position"]
            overlap = pa["x"] < pb["x"] + pb["width"] and pb["x"] < pa["x"] + pa["width"] and pa["y"] < pb["y"] + pb["height"] and pb["y"] < pa["y"] + pa["height"]
            check(not overlap, f"visuals overlap: {a}, {b}")
    inter = page["visualInteractions"]
    for it in inter:
        check(it["source"] in visuals and it["target"] in visuals, f"interaction names a missing visual: {it}")
        check(it["type"] == "NoFilter" and it["source"] == "p3S_crop", f"unexpected interaction: {it}")
    slicer_reach = {n for n in visuals if n != "p3S_crop"} - {it["target"] for it in inter}
    check(slicer_reach == {"p3G1_gauge", "p3T_title", "p3F_footnote"}, f"slicer reaches {sorted(slicer_reach)} (expected the gauge, plus the two text boxes that take no data)")
    # visuals on IOC data must not use the calendar year table, and the calendar-year visuals must not use the IOC tables
    for name, doc in visuals.items():
        f: list[tuple[str, str, str]] = []
        walk(doc.get("visual", {}), f)
        ents = {e for _, e, _ in f}
        if ents & {"dim_crop_year", "fact_balance"}:
            check("dim_year" not in ents, f"{name}: mixes crop years and calendar years in the axis or filters")
    page_fields: list[tuple[str, str, str]] = []
    walk(page, page_fields)
    check("dim_year" not in {e for _, e, _ in page_fields}, "page-level filter uses dim_year (would filter IOC visuals by calendar year)")

    # ---- 5: the TMDL script
    disk = (REPO / "powerbi" / "page3_model.tmdl").read_text(encoding="utf-8").replace("\r\n", "\n")
    check(disk == tmdl_text, "page3_model.tmdl on disk differs from build_tmdl.py output")
    lines = disk.split("\n")
    check(lines[0] == "createOrReplace", "first line must be the createOrReplace command")
    check(all(not ln.startswith(" ") for ln in lines), "a line starts with spaces (TMDL structure uses tabs)")
    check(sum(1 for ln in lines if re.match(r"^(createOrReplace|create|delete|alter|remove)\b", ln)) == 1, "more than one command verb")
    for m in bt.section10_measures():
        want = "\n".join((bt.T * 4 + ln) if ln.strip() else "" for ln in m["expr"])
        check(want in disk, f"measure expression not verbatim in the script: {m['name']}")
    for q in ("stg_ioc_balance_versions", "ioc_country_map", "dim_crop_year", "fact_balance"):
        _, mbody = bt.split_pq(q)
        depth = 3 if q in ("stg_ioc_balance_versions", "ioc_country_map") else 4
        want = "\n".join((bt.T * depth + ln) if ln.strip() else "" for ln in mbody)
        check(want in disk, f"M body not verbatim in the script: {q}")
    check("ref table _Measures" in disk and "\ttable _Measures" not in disk, "_Measures must be only referenced, never redefined")
    for rel in re.findall(r"fromColumn: (\S+)\n\t\ttoColumn: (\S+)", disk):
        for end in rel:
            t, c = end.split(".", 1)
            ok = c in tm_tables.get(t, set()) or (t == "dim_country" and c == "code")
            check(ok, f"relationship column not found: {end}")
    for m in re.findall(r"^\t\tmeasure (.+) =$", disk, flags=re.M):
        pass
    n_fmt = len(re.findall(r"formatString:", disk))
    n_fold = disk.count("displayFolder: 10 Page 3")
    check(n_fold == len(all_dax_in_tmdl), "not every measure has the display folder")
    print(f"tmdl ok: {len(all_dax_in_tmdl)} measures ({n_fold} with folder), formatString lines {n_fmt}, {len(lines)} lines")

    if problems:
        print(f"\n{len(problems)} PROBLEM(S):")
        for p in problems:
            print("  -", p)
        return 1
    print("\nall checks passed (static only: Power BI Desktop has not opened these files)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
