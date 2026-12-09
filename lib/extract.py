"""Conservative structured-input normalization and explicit-statement extraction.

Automatic prose extraction is a recovery path, not a substitute for scientific review.
Every inferred graph is marked review_required and cannot become complete until the
Agent compares it with the original material and records that review.
"""
from __future__ import annotations

import copy
import hashlib
import re
from typing import Any

from caseio import SourceDoc


EDGE_SYNONYMS = {
    "activate": "activate", "activation": "activate", "activates": "activate", "promote": "activate", "promotes": "activate", "stimulate": "activate", "stimulates": "activate", "upregulate": "activate", "upregulates": "activate", "induce": "activate", "induces": "activate", "positive": "activate", "激活": "activate", "促进": "activate",
    "inhibit": "inhibit", "inhibition": "inhibit", "inhibits": "inhibit", "block": "inhibit", "blocks": "inhibit", "repress": "inhibit", "represses": "inhibit", "suppress": "inhibit", "suppresses": "inhibit", "downregulate": "inhibit", "downregulates": "inhibit", "negative": "inhibit", "抑制": "inhibit", "阻断": "inhibit",
    "bind": "bind", "binding": "bind", "binds": "bind", "associate": "bind", "associates": "bind", "interact": "bind", "interacts": "bind", "recruit": "bind", "recruits": "bind", "结合": "bind", "募集": "bind",
    "modify": "modify", "modification": "modify", "phosphorylate": "modify", "phosphorylates": "modify", "phosphorylation": "modify", "ubiquitinate": "modify", "ubiquitinates": "modify", "ubiquitination": "modify", "acetylate": "modify", "acetylates": "modify", "methylate": "modify", "methylates": "modify", "磷酸化": "modify", "泛素化": "modify", "乙酰化": "modify", "甲基化": "modify",
    "transport": "transport", "transports": "transport", "translocate": "transport", "translocates": "transport", "translocation": "transport", "move": "transport", "moves": "transport", "shuttle": "transport", "shuttles": "transport", "转运": "transport", "易位": "transport",
}
ENTITY_SYNONYMS = {
    "gene": "gene", "mrna": "gene", "transcript": "gene", "基因": "gene",
    "protein": "protein", "receptor": "protein", "kinase": "protein", "ligand": "protein", "蛋白": "protein", "受体": "protein", "激酶": "protein",
    "complex": "complex", "protein_complex": "complex", "复合物": "complex",
    "cell": "cell", "cell_type": "cell", "细胞": "cell",
    "compartment": "compartment", "organelle": "compartment", "区室": "compartment",
}
ZONE_SYNONYMS = {
    "extracellular": "extracellular", "extracellular_space": "extracellular", "outside": "extracellular", "胞外": "extracellular", "细胞外": "extracellular",
    "membrane": "membrane", "plasma_membrane": "membrane", "cell_membrane": "membrane", "膜": "membrane", "质膜": "membrane", "细胞膜": "membrane",
    "cytoplasm": "cytoplasm", "cytosol": "cytoplasm", "intracellular": "cytoplasm", "胞内": "cytoplasm", "胞质": "cytoplasm", "细胞质": "cytoplasm",
    "nucleus": "nucleus", "nuclear": "nucleus", "核": "nucleus", "核内": "nucleus", "细胞核": "nucleus",
    "unassigned": "unassigned",
}
PREFIXED_NAME = r"(?:(?:Nuclear|Cytoplasmic|Extracellular|Membrane-bound)\s+)?[A-Za-z][A-Za-z0-9_.:/+β-]*"
VERB_PATTERN = re.compile(
    rf"^(?P<src>{PREFIXED_NAME})\s+(?P<verb>activates|promotes|stimulates|upregulates|induces|inhibits|blocks|represses|suppresses|downregulates|binds|associates\s+with|interacts\s+with|recruits|phosphorylates|ubiquitinates|acetylates|methylates|modifies|transports|shuttles)\s+(?:the\s+)?(?P<dst>{PREFIXED_NAME})(?P<rest>.*)$",
    flags=re.IGNORECASE,
)
TRANSPORT_PATTERN = re.compile(
    rf"^(?P<name>{PREFIXED_NAME})\s+(?:translocates|moves|shuttles)\s+from\s+(?:the\s+)?(?P<srczone>cytoplasm|cytosol|nucleus|extracellular\s+space|plasma\s+membrane)\s+(?:to|into)\s+(?:the\s+)?(?P<dstzone>cytoplasm|cytosol|nucleus|extracellular\s+space|plasma\s+membrane)(?P<rest>.*)$",
    flags=re.IGNORECASE,
)
CHINESE_PATTERN = re.compile(
    r"^(?P<src>[A-Za-z][A-Za-z0-9_.:/+β-]*|[一-龥A-Za-z0-9_.:/+β-]{1,16}?)(?P<verb>促进|激活|抑制|阻断|结合|募集|磷酸化|泛素化|乙酰化|甲基化|转运|易位)(?P<dst>[A-Za-z][A-Za-z0-9_.:/+β-]*|[一-龥A-Za-z0-9_.:/+β-]{1,16}?)(?P<rest>[，,。；;、\s].*)?$"
)


def _edge_kind(value: Any) -> Any:
    if value is None:
        return None
    key = str(value).strip()
    normalized = key.casefold().replace("-", "_").replace(" ", "_")
    if normalized == "associates_with":
        normalized = "associates"
    if normalized == "interacts_with":
        normalized = "interacts"
    return EDGE_SYNONYMS.get(key, EDGE_SYNONYMS.get(normalized, key))


def _zone(value: Any) -> str:
    key = str(value or "unassigned").strip().casefold().replace("-", "_").replace(" ", "_")
    return ZONE_SYNONYMS.get(key, str(value or "unassigned"))


def _evidence(value: Any, fallback_field: str = "case.graph") -> list[dict[str, Any]]:
    if isinstance(value, dict):
        if "quote" in value:
            return [dict(value)]
        if "text" in value:
            record = dict(value)
            record["quote"] = record.pop("text")
            record.setdefault("field", fallback_field)
            return [record]
    if isinstance(value, str) and value.strip():
        return [{"field": fallback_field, "quote": value}]
    if isinstance(value, list):
        output: list[dict[str, Any]] = []
        for index, item in enumerate(value):
            output.extend(_evidence(item, f"{fallback_field}[{index}]"))
        return output
    return []


def normalize_graph_input(graph: dict[str, Any], template: dict[str, Any]) -> dict[str, Any]:
    """Map common explicit field aliases without adding biological claims."""
    normalized = copy.deepcopy(graph)
    entities = normalized.get("entities", normalized.get("nodes", []))
    edges = normalized.get("edges", normalized.get("relations", normalized.get("interactions", [])))
    if isinstance(entities, dict):
        entities = [dict(value, id=value.get("id", key)) if isinstance(value, dict) else {"id": key, "name": value} for key, value in entities.items()]
    if isinstance(edges, dict):
        edges = list(edges.values())
    normalized_entities = []
    for index, original in enumerate(entities if isinstance(entities, list) else []):
        if not isinstance(original, dict):
            continue
        item = copy.deepcopy(original)
        item["id"] = str(item.get("id", item.get("identifier", f"entity-{index + 1}")))
        item["name"] = str(item.get("name", item.get("label", item["id"])))
        raw_kind = item.get("kind", item.get("type"))
        kind_key = str(raw_kind or "").strip().casefold().replace("-", "_").replace(" ", "_")
        item["kind"] = ENTITY_SYNONYMS.get(kind_key, raw_kind)
        compartment = item.get("compartment", item.get("zone", item.get("location", "unassigned")))
        item["compartment"] = _zone(compartment)
        item["evidence"] = _evidence(item.get("evidence", item.get("source_quote")), f"entities[{index}]")
        normalized_entities.append(item)
    normalized_edges = []
    for index, original in enumerate(edges if isinstance(edges, list) else []):
        if not isinstance(original, dict):
            continue
        item = copy.deepcopy(original)
        item["id"] = str(item.get("id", f"edge-{index + 1}"))
        item["src"] = str(item.get("src", item.get("source", item.get("from", ""))))
        item["dst"] = str(item.get("dst", item.get("target", item.get("to", ""))))
        item["kind"] = _edge_kind(item.get("kind", item.get("type", item.get("relation", item.get("interaction")))))
        item["evidence"] = _evidence(item.get("evidence", item.get("source_quote")), f"edges[{index}]")
        normalized_edges.append(item)
    normalized["entities"] = normalized_entities
    normalized["edges"] = normalized_edges
    normalized.pop("nodes", None)
    normalized.pop("relations", None)
    normalized.pop("interactions", None)
    zones = copy.deepcopy(normalized.get("zones") or template.get("zones", []))
    if any(item["compartment"] == "unassigned" for item in normalized_entities):
        zones = [zone for zone in zones if zone.get("id") != "unassigned"]
        zones.append({"id": "unassigned", "label": "Compartment not established in input", "role": "custom", "height": 150})
    normalized["zones"] = zones
    return normalized


def _base_name(name: str) -> str:
    return re.sub(r"^(?:nuclear|cytoplasmic|extracellular|membrane-bound)\s+", "", name.strip(), flags=re.I).casefold()


def _entity_id(name: str, compartment: str = "") -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").casefold() or "entity"
    suffix = hashlib.sha1(f"{name}|{compartment}".encode("utf-8")).hexdigest()[:7]
    return f"{slug}-{suffix}"


def _explicit_entity_kind(sentence: str, name: str) -> tuple[str, bool]:
    escaped = re.escape(name)
    if re.search(rf"\b(?:gene|transcript|mRNA)\s+{escaped}\b|\b{escaped}\s+(?:gene|transcription)\b", sentence, re.I):
        return "gene", True
    if re.search(rf"\b{escaped}\s+complex\b|\bcomplex\s+{escaped}\b", sentence, re.I):
        return "complex", True
    if re.search(rf"\b{escaped}\s+cells?\b|\bcell\s+{escaped}\b", sentence, re.I):
        return "cell", True
    if re.search(rf"\b{escaped}\s+(?:protein|receptor|kinase)\b|\b(?:protein|receptor|kinase)\s+{escaped}\b", sentence, re.I):
        return "protein", True
    return "protein", False


def _explicit_compartment(sentence: str, name: str) -> tuple[str, bool]:
    prefix = name.casefold()
    if prefix.startswith("extracellular "):
        return "extracellular", True
    if prefix.startswith("membrane-bound "):
        return "membrane", True
    if prefix.startswith("nuclear "):
        return "nucleus", True
    if prefix.startswith("cytoplasmic "):
        return "cytoplasm", True
    escaped = re.escape(name)
    patterns = [
        ("extracellular", rf"\bextracellular\s+{escaped}\b|\b{escaped}\s+(?:in|within|outside)\s+(?:the\s+)?extracellular"),
        ("membrane", rf"\b{escaped}\s+(?:at|on|within|in)\s+(?:the\s+)?(?:plasma\s+membrane|cell\s+membrane)\b|\bmembrane-bound\s+{escaped}\b|\btransmembrane\s+{escaped}\b"),
        ("nucleus", rf"\bnuclear\s+{escaped}\b|\b{escaped}\s+(?:in|within|into)\s+(?:the\s+)?nucleus\b|\b{escaped}\s+(?:in|within|into)\s+(?:the\s+)?nuclear\b"),
        ("cytoplasm", rf"\bcytoplasmic\s+{escaped}\b|\b{escaped}\s+(?:in|within)\s+(?:the\s+)?(?:cytoplasm|cytosol)\b"),
    ]
    for compartment, pattern in patterns:
        if re.search(pattern, sentence, re.I):
            return compartment, True
    return "unassigned", False


def _sentences(doc: SourceDoc):
    for page, text in (doc.pages or {1: doc.text}).items():
        for line_number, line in enumerate(text.splitlines(), start=1):
            for sentence in re.split(r"(?<=[.!?。！？])\s+", line):
                candidate = sentence.strip().strip("-•* ")
                if 8 <= len(candidate) <= 420:
                    yield candidate, page, line_number


def auto_graph_from_sources(case_id: Any, docs: list[SourceDoc], template: dict[str, Any]) -> dict[str, Any]:
    graph: dict[str, Any] = {
        "case_id": case_id,
        "title": "Explicit-statement pathway extraction (Agent review required)",
        "mode": "create",
        "canvas": copy.deepcopy(template.get("canvas", {})),
        "zones": copy.deepcopy(template.get("zones", [])),
        "entities": [],
        "edges": [],
        "aliases": {},
        "legend_encoding": {"channels": [
            {"visual_channel": "node.shape_and_font", "data_field": "entities[].kind", "encoding": "template entity_shapes"},
            {"visual_channel": "edge.stroke_dash_and_terminal", "data_field": "edges[].kind", "encoding": "template edge_styles"},
        ]},
        "contract_values": {},
        "uncertainty": [],
        "change_log": [{"file": "graph.draft.json", "change": "Recovered explicit relationship statements only", "reason": "Provide an editable draft instead of a no-graph failure; scientific review remains mandatory."}],
        "_extraction": {"automatic": True, "review_required": True, "reviewed": False},
    }
    entities: dict[tuple[Any, ...], dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    edge_keys = set()
    uncertainty: list[dict[str, Any]] = []

    def add_entity(name: str, sentence: str, evidence: dict[str, Any], forced_zone: str | None = None) -> str:
        zone, zone_confirmed = _explicit_compartment(sentence, name)
        if forced_zone:
            zone, zone_confirmed = forced_zone, True
        kind, kind_confirmed = _explicit_entity_kind(sentence, name)
        key: tuple[Any, ...] = (_base_name(name), zone)
        previous = entities.get(key)
        if previous and previous.get("kind") != kind and (kind_confirmed or previous.get("type_confirmed")):
            # Do not conflate an explicitly named gene and protein merely because labels match.
            key = (_base_name(name), zone, kind)
        if key not in entities:
            entity_id = _entity_id(name, zone + ("|" + kind if len(key) == 3 else ""))
            entities[key] = {
                "id": entity_id, "name": name, "kind": kind, "compartment": zone,
                "type_confirmed": kind_confirmed, "compartment_confirmed": zone_confirmed,
                "transmembrane": bool(zone == "membrane" and re.search(rf"\btransmembrane\s+{re.escape(name)}\b", sentence, re.I)),
                "evidence": [dict(evidence)],
            }
        else:
            if kind_confirmed and not entities[key].get("type_confirmed"):
                entities[key]["kind"] = kind
                entities[key]["type_confirmed"] = True
            entities[key]["compartment_confirmed"] = bool(entities[key].get("compartment_confirmed") or zone_confirmed)
            entities[key]["transmembrane"] = bool(entities[key].get("transmembrane") or (zone == "membrane" and re.search(rf"\btransmembrane\s+{re.escape(name)}\b", sentence, re.I)))
            if all(item.get("quote") != evidence.get("quote") for item in entities[key]["evidence"]):
                entities[key]["evidence"].append(dict(evidence))
        return entities[key]["id"]

    allowed_doc_kinds = {"md", "txt", "text", "pdf", "virtual", "csv", "tsv"}
    for doc in docs:
        if doc.status != "read" or doc.kind not in allowed_doc_kinds:
            continue
        for sentence, page, line_number in _sentences(doc):
            evidence: dict[str, Any] = {"source": doc.name, "page": page, "field": f"line {line_number}", "quote": sentence}
            transport = TRANSPORT_PATTERN.match(sentence)
            if transport:
                name = transport.group("name")
                srczone, dstzone = _zone(transport.group("srczone")), _zone(transport.group("dstzone"))
                src_id = add_entity(name, sentence, evidence, srczone)
                # State/location-specific IDs preserve the same source label without renaming the biological entity.
                if srczone == dstzone:
                    continue
                # Add a separate location state using the original display name and explicit destination compartment.
                dst_id = add_entity(name, sentence, evidence, dstzone)
                key = (src_id, dst_id, "transport", "translocation")
                if key not in edge_keys:
                    edge_keys.add(key)
                    edges.append({"id": f"edge-{len(edges)+1}", "src": src_id, "dst": dst_id, "kind": "transport", "label": "translocation", "evidence": [dict(evidence)]})
                continue
            match = VERB_PATTERN.match(sentence) or CHINESE_PATTERN.match(sentence)
            if not match:
                continue
            kind = _edge_kind(match.group("verb").replace(" ", "_"))
            if kind not in {"activate", "inhibit", "bind", "modify", "transport"}:
                continue
            src_name = match.group("src").strip(" ,.;，。")
            dst_name = match.group("dst").strip(" ,.;，。")
            if not src_name or not dst_name or src_name == dst_name:
                continue
            src_id = add_entity(src_name, sentence, evidence)
            dst_id = add_entity(dst_name, sentence, evidence)
            edge_key = (src_id, dst_id, kind)
            if edge_key in edge_keys:
                continue
            edge_keys.add(edge_key)
            relation = {"id": f"edge-{len(edges)+1}", "src": src_id, "dst": dst_id, "kind": kind, "evidence": [dict(evidence)]}
            if re.search(r"\bfeedback\b|反馈", sentence, re.I):
                relation["feedback"] = True
            if kind == "modify" and match.group("verb"):
                relation["label"] = match.group("verb").casefold()
            edges.append(relation)
    established: dict[str, list[dict[str, Any]]] = {}
    for item in entities.values():
        if item["compartment"] != "unassigned":
            established.setdefault(_base_name(item["name"]), []).append(item)
    remap: dict[str, str] = {}
    for item in list(entities.values()):
        candidates = established.get(_base_name(item["name"]), [])
        if item["compartment"] == "unassigned" and len(candidates) == 1:
            target = candidates[0]
            if target.get("kind") != item.get("kind") and (target.get("type_confirmed") or item.get("type_confirmed")):
                continue
            remap[item["id"]] = target["id"]
            for quote in item["evidence"]:
                if all(existing.get("quote") != quote.get("quote") for existing in target["evidence"]):
                    target["evidence"].append(quote)
            if item.get("type_confirmed") and not target.get("type_confirmed"):
                target["kind"] = item["kind"]
                target["type_confirmed"] = True
    deduplicated_edges: list[dict[str, Any]] = []
    seen_edges: dict[tuple[Any, ...], dict[str, Any]] = {}
    for edge in edges:
        edge["src"] = remap.get(edge["src"], edge["src"])
        edge["dst"] = remap.get(edge["dst"], edge["dst"])
        if edge["src"] == edge["dst"]:
            continue
        marker = (edge["src"], edge["dst"], edge["kind"])
        if marker in seen_edges:
            target = seen_edges[marker]
            for quote in edge["evidence"]:
                if all(existing.get("quote") != quote.get("quote") for existing in target["evidence"]):
                    target["evidence"].append(quote)
            continue
        edge["id"] = f"edge-{len(deduplicated_edges)+1}"
        seen_edges[marker] = edge
        deduplicated_edges.append(edge)
    merged_entities = [item for item in entities.values() if item["id"] not in remap]
    graph["entities"] = merged_entities
    graph["edges"] = deduplicated_edges
    for item in merged_entities:
        if not item.get("type_confirmed"):
            uncertainty.append({"item": f"entity {item['id']} kind", "reason": "Provisional protein shape for drawing only; the statement does not explicitly confirm entity class. Agent review required."})
        if not item.get("compartment_confirmed") or item["compartment"] == "unassigned":
            uncertainty.append({"item": f"entity {item['id']} compartment", "reason": "Compartment is not explicit in the recovered statement and is intentionally shown as unassigned."})
    graph["uncertainty"] = uncertainty
    if any(item["compartment"] == "unassigned" for item in graph["entities"]):
        graph["zones"].append({"id": "unassigned", "label": "Compartment not established in source", "role": "custom", "height": 150})
    if not deduplicated_edges:
        graph["uncertainty"].append({"item": "explicit relation extraction", "reason": "No supported explicit relationship sentence was recovered. Read the original sources and construct graph.json; do not invent nodes or edges."})
    return graph
