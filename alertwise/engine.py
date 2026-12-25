"""Core analysis: resolve an input, match SMARTS, attach teaching cards and drug counts."""

from __future__ import annotations

import csv
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, rdMolDescriptors

from .render import render_svg

RDLogger.DisableLog("rdApp.*")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

MAX_INPUT_CHARS = 2000
MAX_HEAVY_ATOMS = 180
MAX_NAME_CHARS = 200
MAX_MATCHES_PER_ALERT = 200
MAX_HIGHLIGHT_MATCHES = 40

# Different alerts in one result get different colours. The order follows the
# alert definition order, so the first card and the first colour always agree.
PALETTE = [
    "#E4572E",
    "#0E8C7F",
    "#3F63D8",
    "#C38A00",
    "#B44B9A",
    "#5D8A2A",
    "#C2185B",
    "#00838F",
]

DISPLAY_ALIASES = {
    "acetylsalicylic acid": "aspirin",
    "benzylpenicillin": "penicillin G",
}

NAME_ALIASES = {
    "aspirin": "acetylsalicylic acid",
    "acetaminophen": "paracetamol",
    "tylenol": "paracetamol",
    "penicillin g": "benzylpenicillin",
    "vitamin c": "ascorbic acid",
    "coenzyme q10": "ubidecarenone",
    "coq10": "ubidecarenone",
    "advil": "ibuprofen",
    "coumadin": "warfarin",
}


class AnalysisError(Exception):
    """An error with a message that is safe to show to the user."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _norm(name: str) -> str:
    return " ".join(name.strip().lower().split())


def _title(name: str) -> str:
    name = name.strip()
    if not name:
        return name
    return name[0].upper() + name[1:]


def _load_json(filename: str):
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


def _load_alerts() -> list[dict]:
    raw = _load_json("alerts.json")
    stats = _load_json("drug_stats.json")
    out = []
    for alert in raw["alerts"]:
        item = dict(alert)
        query = Chem.MolFromSmarts(alert["smarts"])
        if query is None:
            raise RuntimeError(f"Could not compile SMARTS for {alert['id']}")
        item["_query"] = query
        stat = stats["alerts"].get(alert["id"], {})
        item["drug_count"] = stat.get("drug_count", 0)
        item["drug_percent"] = stat.get("drug_percent", 0.0)
        item["examples"] = stat.get("examples", [])
        out.append(item)
    return out


def _load_snapshot() -> list[dict]:
    rows = []
    with (DATA_DIR / "drugcentral_fda_snapshot.csv").open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rows.append(
                {
                    "id": int(row["drugcentral_id"]),
                    "name": row["name"],
                    "smiles": row["smiles"],
                }
            )
    return rows


ALERT_DEFS = _load_alerts()
STATS = _load_json("drug_stats.json")
TOTAL_DRUGS = STATS["snapshot"]["total"]
DEMOS = _load_json("demo_compounds.json")["compounds"]
SNAPSHOT_ROWS = _load_snapshot()
SNAPSHOT_BY_NAME = {_norm(r["name"]): r for r in SNAPSHOT_ROWS}
DEMO_BY_QUERY = {_norm(d["query"]): d for d in DEMOS}


def _snapshot_record(name: str, input_alias: str | None = None) -> dict:
    row = SNAPSHOT_BY_NAME[_norm(name)]
    display = DISPLAY_ALIASES.get(row["name"].lower(), row["name"])
    title = _title(display)
    label = f"FDA-approved ingredient \u00b7 DrugCentral ID {row['id']}"
    if display.lower() != row["name"].lower():
        label += f" \u00b7 listed as {row['name']}"
    return {
        "query_type": "name",
        "resolved_name": title,
        "source_label": label,
        "source_url": f"https://drugcentral.org/drugcard/{row['id']}",
        "drugcentral_id": row["id"],
        "cid": None,
        "smiles": row["smiles"],
        "eyebrow": None,
        "blurb": None,
        "input_alias": input_alias,
    }


def _demo_record(demo: dict) -> dict:
    if demo.get("smiles"):
        smiles = demo["smiles"]
    else:
        row = SNAPSHOT_BY_NAME[_norm(demo["query"])]
        smiles = row["smiles"]
    return {
        "query_type": "demo",
        "resolved_name": demo["display_name"],
        "source_label": demo["source_label"],
        "source_url": demo["source_url"],
        "drugcentral_id": SNAPSHOT_BY_NAME.get(_norm(demo["query"]), {}).get("id"),
        "cid": demo.get("cid"),
        "smiles": smiles,
        "eyebrow": demo["eyebrow"],
        "blurb": demo["blurb"],
        "input_alias": None,
    }


def _pubchem_record(name: str) -> dict:
    if len(name) > MAX_NAME_CHARS:
        raise AnalysisError("That name is too long. Check the spelling or paste a SMILES string.", 400)
    quoted = urllib.parse.quote(name, safe="")
    url = (
        "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/"
        f"{quoted}/property/SMILES,Title/JSON"
    )
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Alertwise/1.0 (open-source structural alert teaching tool)"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise AnalysisError(
                f"We could not find a compound named \u201c{name}\u201d. Check the spelling or paste a SMILES string.",
                404,
            ) from exc
        raise AnalysisError(
            "PubChem name lookup did not answer. Try again, paste a SMILES string, or pick a demo.",
            502,
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise AnalysisError(
            "PubChem name lookup is not reachable right now. Paste a SMILES string or pick a demo compound.",
            503,
        ) from exc

    try:
        prop = payload["PropertyTable"]["Properties"][0]
        smiles = prop["SMILES"]
        title = prop.get("Title") or name
        cid = prop.get("CID")
    except (KeyError, IndexError, TypeError) as exc:
        raise AnalysisError(
            "PubChem returned an unexpected answer for that name. Try a different name or paste a SMILES string.",
            502,
        ) from exc
    if not smiles:
        raise AnalysisError("PubChem has no structure for that name. Try a different name or paste a SMILES string.", 404)
    return {
        "query_type": "name",
        "resolved_name": str(title),
        "source_label": f"Name matched on PubChem \u00b7 CID {cid}" if cid else "Name matched on PubChem",
        "source_url": f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}" if cid else "https://pubchem.ncbi.nlm.nih.gov/",
        "drugcentral_id": None,
        "cid": cid,
        "smiles": smiles,
        "eyebrow": None,
        "blurb": None,
        "input_alias": None,
    }


def resolve_input(raw_input: str) -> dict:
    """Find a structure and display metadata for a SMILES string or compound name."""
    if not isinstance(raw_input, str):
        raise AnalysisError("Send a compound name or a SMILES string.", 400)
    text = raw_input.strip()
    if not text:
        raise AnalysisError("Enter a compound name or paste a SMILES string.", 400)
    if len(text) > MAX_INPUT_CHARS:
        raise AnalysisError("That input is too long. Alertwise is built for small molecules.", 400)
    if "\n" in text or "\r" in text:
        raise AnalysisError("Enter one compound at a time, with a name or a single SMILES string.", 400)

    key = _norm(text)
    # 1. Demo compounds come first so the demo buttons always show their own note.
    if key in DEMO_BY_QUERY:
        return _demo_record(DEMO_BY_QUERY[key])
    # 2. Common alternative names for records in our snapshot.
    if key in NAME_ALIASES:
        target = NAME_ALIASES[key]
        rec = _snapshot_record(target, input_alias=_title(text))
        rec["resolved_name"] = _title(DISPLAY_ALIASES.get(target.lower(), target))
        return rec
    # 3. Exact DrugCentral preferred name.
    if key in SNAPSHOT_BY_NAME:
        return _snapshot_record(SNAPSHOT_BY_NAME[key]["name"])
    # 4. A valid SMILES string. This is checked before PubChem because SMILES
    #    strings are not names and should not cost a network request.
    mol = Chem.MolFromSmiles(text)
    if mol is not None and mol.GetNumAtoms() > 0:
        return {
            "query_type": "smiles",
            "resolved_name": "SMILES input",
            "source_label": "Structure read directly from SMILES",
            "source_url": None,
            "drugcentral_id": None,
            "cid": None,
            "smiles": text,
            "eyebrow": None,
            "blurb": None,
            "input_alias": None,
        }
    # 5. Live name lookup on PubChem for names outside our local snapshot.
    return _pubchem_record(text)


def _analyze_mol(mol, meta: dict, input_text: str, supplied_smiles: str) -> dict:
    heavy_atoms = mol.GetNumHeavyAtoms()
    if heavy_atoms > MAX_HEAVY_ATOMS:
        raise AnalysisError(
            f"This structure has {heavy_atoms} heavy atoms. Alertwise is built for small molecules (up to {MAX_HEAVY_ATOMS} heavy atoms).",
            400,
        )
    if heavy_atoms == 0:
        raise AnalysisError("That structure has no heavy atoms to scan.", 400)

    mol_h = Chem.AddHs(mol)
    n_heavy = mol.GetNumAtoms()
    found = []
    highlights = []

    for index, alert in enumerate(ALERT_DEFS):
        matches = mol_h.GetSubstructMatches(
            alert["_query"],
            uniquify=True,
            useChirality=False,
            maxMatches=MAX_MATCHES_PER_ALERT,
        )
        heavy_sets = []
        for match in matches[:MAX_HIGHLIGHT_MATCHES]:
            atoms = {idx for idx in match if idx < n_heavy}
            if atoms:
                heavy_sets.append(atoms)
        if not heavy_sets:
            continue

        color = PALETTE[len(found) % len(PALETTE)]
        highlights.append((set().union(*heavy_sets), color))
        site_count = len(matches)
        found.append(
            {
                "id": alert["id"],
                "title": alert["title"],
                "category": alert["category"],
                "set": alert["set"],
                "set_name": alert["set"],
                "set_full_name": alert["set_full_name"],
                "rdkit_set": alert["rdkit_set"],
                "rdkit_name": alert["rdkit_name"],
                "smarts": alert["smarts"],
                "what": alert["what"],
                "why": alert["why"],
                "change": alert["change"],
                "set_source": alert["set_source"],
                "set_url": alert["set_url"],
                "set_url2": alert.get("set_url2"),
                "color": color,
                "match_count": site_count,
                "match_label": f"{site_count}+" if site_count >= MAX_MATCHES_PER_ALERT else str(site_count),
                "drug_count": alert["drug_count"],
                "drug_percent": alert["drug_percent"],
                "drug_total": TOTAL_DRUGS,
                "examples": alert["examples"],
            }
        )

    canonical = Chem.MolToSmiles(mol, isomericSmiles=True, canonical=True)
    try:
        formula = rdMolDescriptors.CalcMolFormula(mol)
    except Exception:
        formula = ""
    try:
        mw = round(Descriptors.MolWt(mol), 2)
    except Exception:
        mw = None

    svg = render_svg(mol, highlights)
    result = {
        "input": input_text,
        "query": {
            "resolved_name": meta["resolved_name"],
            "source_label": meta["source_label"],
            "source_url": meta["source_url"],
            "query_type": meta["query_type"],
            "drugcentral_id": meta.get("drugcentral_id"),
            "cid": meta.get("cid"),
            "eyebrow": meta.get("eyebrow"),
            "blurb": meta.get("blurb"),
            "input_alias": meta.get("input_alias"),
        },
        "smiles": canonical,
        "supplied_smiles": supplied_smiles,
        "formula": formula,
        "molecular_weight": mw,
        "heavy_atoms": heavy_atoms,
        "svg": svg,
        "alerts": found,
        "summary": {
            "alert_count": len(found),
            "alert_total": len(ALERT_DEFS),
            "drug_total": TOTAL_DRUGS,
            "snapshot_date": STATS["generated"],
        },
    }
    return result


def analyze(raw_input: str) -> dict:
    """Analyze a SMILES string or compound name and return the full teaching result."""
    meta = resolve_input(raw_input)
    mol = Chem.MolFromSmiles(meta["smiles"])
    if mol is None or mol.GetNumAtoms() == 0:
        if meta["query_type"] == "smiles":
            message = "That SMILES string did not parse. Check the brackets, rings and charges, then try again."
        else:
            message = "The structure for that compound did not parse. Try a different name or paste a SMILES string."
        raise AnalysisError(message, 400)
    return _analyze_mol(mol, meta, raw_input.strip(), meta["smiles"])


def library_alerts() -> list[dict]:
    """All alerts with card text and real drug counts, for the library and dialog."""
    out = []
    for alert in ALERT_DEFS:
        out.append(
            {
                "id": alert["id"],
                "title": alert["title"],
                "category": alert["category"],
                "set": alert["set"],
                "set_full_name": alert["set_full_name"],
                "rdkit_set": alert["rdkit_set"],
                "rdkit_name": alert["rdkit_name"],
                "smarts": alert["smarts"],
                "what": alert["what"],
                "why": alert["why"],
                "change": alert["change"],
                "set_source": alert["set_source"],
                "set_url": alert["set_url"],
                "set_url2": alert.get("set_url2"),
                "drug_count": alert["drug_count"],
                "drug_percent": alert["drug_percent"],
                "drug_total": TOTAL_DRUGS,
                "examples": alert["examples"],
            }
        )
    return out


def boot_payload() -> dict:
    """Everything the page needs on first load. No network call is needed for this."""
    return {
        "meta": {
            "alert_total": len(ALERT_DEFS),
            "drug_total": TOTAL_DRUGS,
            "drugs_with_any": STATS["overall"]["with_any_alert"],
            "drugs_with_none": STATS["overall"]["with_none"],
            "snapshot_date": STATS["generated"],
            "snapshot_source": STATS["snapshot"]["source"],
            "snapshot_citation": STATS["snapshot"]["citation"],
            "default_demo": _load_json("demo_compounds.json")["default"],
            "palette": PALETTE,
        },
        "demos": [
            {
                "id": d["id"],
                "query": d["query"],
                "display_name": d["display_name"],
                "eyebrow": d["eyebrow"],
                "blurb": d["blurb"],
            }
            for d in DEMOS
        ],
        "alerts": library_alerts(),
    }
