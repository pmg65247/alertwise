"""Rebuild drug counts, examples, and ALERTS.md from the snapshot and alerts.json.

Run from the project root:
    python scripts/build_data.py

The snapshot is data/drugcentral_fda_snapshot.csv. Each row is one FDA-approved
ingredient from DrugCentral with a defined structure. Matching uses RDKit and
the SMARTS patterns in data/alerts.json. The drug examples below are checked
against the computed matches, so an example can never be invented here.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TOTAL_EXPECTED = 1876
SNAPSHOT_DATE = "2026-12-25"

# Display names for records whose DrugCentral preferred name is less familiar.
DISPLAY_ALIASES = {
    "acetylsalicylic acid": "aspirin",
    "benzylpenicillin": "penicillin G",
}

# Extra search names that point to a record in the snapshot. Keep this list short
# and verified; every target must exist in the snapshot.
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

# Chosen by hand for teaching value, then verified against the real matches.
# If a name here does not match the alert, the build stops with an error.
EXAMPLE_PICKS = {
    "quinone": ["doxorubicin", "atovaquone", "mitomycin", "ubidecarenone"],
    "catechol": ["levodopa", "carbidopa", "epinephrine", "dobutamine"],
    "phenol-hydrazone": ["rifampicin", "rifapentine"],
    "nitro": ["nitrofurantoin", "metronidazole", "chloramphenicol", "nifedipine"],
    "aniline": ["sulfamethoxazole", "dapsone", "benzocaine", "metoclopramide"],
    "alkyl-halide": ["cyclophosphamide", "chlorambucil", "clindamycin", "isoflurane"],
    "azide": ["zidovudine"],
    "hydrazine": ["isoniazid", "hydralazine", "phenelzine", "carbidopa"],
    "michael-acceptor": ["ibrutinib", "osimertinib", "sotorasib", "dimethyl fumarate"],
    "coumarin": ["warfarin", "phenprocoumon", "novobiocin", "methoxsalen"],
    "hydantoin": ["phenytoin", "nitrofurantoin", "dantrolene", "allantoin"],
    "phenol-ester": ["acetylsalicylic acid", "salsalate", "bisacodyl", "alpha-tocopherol acetate"],
    "dicarbonyl": ["cabozantinib", "avobenzone", "pentobarbital", "nitisinone"],
    "disulfide": ["disulfiram", "oxytocin", "desmopressin", "octreotide"],
    "sulfonic-acid": ["taurine", "mesna", "acamprosate", "docusate sodium"],
    "three-membered-ring": ["fosfomycin", "eplerenone", "carfilzomib", "mitomycin"],
    "azo-aryl": ["sulfasalazine", "balsalazide", "olsalazine", "phenazopyridine"],
    "aldehyde": ["pyridoxal phosphate", "streptomycin", "alcaftadine", "protocatechualdehyde"],
    "beta-lactam": ["amoxicillin", "cefalexin", "meropenem", "ezetimibe"],
    "peroxide": ["artemether", "artesunate", "benzoyl peroxide"],
    "boron": ["bortezomib", "crisaborole", "ixazomib", "vaborbactam"],
    "beta-lactone": ["orlistat", "propiolactone"],
    "crown-ether": ["plerixafor", "copper dotatate Cu-64", "lutetium (177Lu) vipivotide tetraxetan"],
}

READING_LIST = [
    ("Baell, J. B.; Holloway, G. A. New Substructure Filters for Removal of Pan Assay Interference Compounds (PAINS) from Screening Libraries and for Their Exclusion in Bioassays. J. Med. Chem. 2010, 53, 2719-2740.", "https://doi.org/10.1021/jm901137j"),
    ("Baell, J. B.; Nissink, J. W. M. Seven Year Itch: Pan-Assay Interference Compounds (PAINS) in 2017: Utility and Limitations. ACS Chem. Biol. 2018, 13, 36-44.", "https://doi.org/10.1021/acschembio.7b00903"),
    ("Brenk, R.; Schipani, A.; James, D.; Krasowski, A.; Gilbert, I. H.; Frearson, J.; Wyatt, P. G. Lessons Learnt from Assembling Screening Libraries for Drug Discovery for Neglected Diseases. ChemMedChem 2008, 3, 435-444.", "https://doi.org/10.1002/cmdc.200700139"),
    ("Jadhav, A.; Ferreira, R. S.; Klumpp, C.; et al. Quantitative Analyses of Aggregation, Autofluorescence, and Reactivity Artifacts in a Screen for Inhibitors of a Thiol Protease. J. Med. Chem. 2010, 53, 37-51.", "https://doi.org/10.1021/jm901070c"),
    ("Doveston, R.; Tosatti, P.; Dow, M.; et al. A Unified Lead-Oriented Synthesis of over Fifty Molecular Scaffolds. Org. Biomol. Chem. 2015, 13, 859-865.", "https://doi.org/10.1039/C4OB02287D"),
    ("Stepan, A. F.; Walker, D. P.; Bauman, J.; et al. Structural Alert/Reactive Metabolite Concept as Applied in Medicinal Chemistry to Mitigate the Risk of Idiosyncratic Drug Toxicity. Chem. Res. Toxicol. 2011, 24, 1345-1410.", "https://doi.org/10.1021/tx200168d"),
    ("Nepali, K.; Lee, H.-Y.; Liou, J.-P. Nitro-Group-Containing Drugs. J. Med. Chem. 2019, 62, 2851-2893.", "https://doi.org/10.1021/acs.jmedchem.8b00147"),
    ("Avram, S.; Ghiandoni, G. M.; Panthi, B. S.; et al. DrugCentral 2027: Expanded Drug Annotations, Predicted Pharmacokinetic Profiles, and Improved Data Access. Nucleic Acids Res. 2026, gkag1171.", "https://doi.org/10.1093/nar/gkag1171"),
]


def load_rows():
    rows = []
    with (DATA / "drugcentral_fda_snapshot.csv").open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            mol = Chem.MolFromSmiles(row["smiles"])
            if mol is None:
                raise ValueError(f"Snapshot SMILES does not parse for {row['name']!r}")
            rows.append(
                {
                    "id": int(row["drugcentral_id"]),
                    "name": row["name"],
                    "smiles": row["smiles"],
                    "mol_h": Chem.AddHs(mol),
                }
            )
    if len(rows) != TOTAL_EXPECTED:
        raise ValueError(f"Expected {TOTAL_EXPECTED} snapshot rows, found {len(rows)}")
    names = {r["name"].lower() for r in rows}
    for alias, target in NAME_ALIASES.items():
        if target.lower() not in names:
            raise ValueError(f"Alias {alias!r} points to missing record {target!r}")
    return rows


def display_name(name):
    return DISPLAY_ALIASES.get(name.lower(), name)


def example_query(name):
    return DISPLAY_ALIASES.get(name.lower(), name)


def build():
    alerts = json.loads((DATA / "alerts.json").read_text(encoding="utf-8"))["alerts"]
    rows = load_rows()
    by_name = {r["name"].lower(): r for r in rows}

    matches_by_alert = {}
    for alert in alerts:
        query = Chem.MolFromSmarts(alert["smarts"])
        if query is None:
            raise ValueError(f"Bad SMARTS for {alert['id']}")
        matched = [r for r in rows if r["mol_h"].HasSubstructMatch(query, useChirality=False)]
        matches_by_alert[alert["id"]] = matched

    any_alert = set()
    for matched in matches_by_alert.values():
        any_alert.update(r["id"] for r in matched)

    stats = {
        "generated": SNAPSHOT_DATE,
        "snapshot": {
            "name": "DrugCentral FDA-approved ingredients with a structure",
            "source": "DrugCentral (drugcentral.org)",
            "downloaded": SNAPSHOT_DATE,
            "approval_file": "https://drugcentral.org/static/FDA_Approved.csv",
            "structure_file": "https://unmtid-dbs.net/download/DrugCentral/2027/structures.molV2.sdf.gz",
            "citation": "Avram et al., Nucleic Acids Res 2026, doi:10.1093/nar/gkag1171",
            "license": "CC BY-SA 4.0",
            "total": len(rows),
        },
        "overall": {
            "with_any_alert": len(any_alert),
            "with_none": len(rows) - len(any_alert),
        },
        "alerts": {},
    }

    for alert in alerts:
        aid = alert["id"]
        matched = matches_by_alert[aid]
        matched_names = {r["name"].lower(): r for r in matched}
        picks = EXAMPLE_PICKS.get(aid, [])
        examples = []
        for picked in picks:
            key = picked.lower()
            if key not in matched_names:
                raise ValueError(f"Example {picked!r} does not match alert {aid!r}")
            r = matched_names[key]
            if r["id"] in {ex["drugcentral_id"] for ex in examples}:
                continue
            examples.append(
                {
                    "name": display_name(r["name"]),
                    "drugcentral_name": r["name"],
                    "drugcentral_id": r["id"],
                    "query": example_query(r["name"]),
                }
            )
        # Fill to four examples with other matches when fewer than four were picked.
        for r in sorted(matched, key=lambda x: x["name"].lower()):
            if len(examples) >= 4:
                break
            if r["id"] not in {ex["drugcentral_id"] for ex in examples}:
                examples.append(
                    {
                        "name": display_name(r["name"]),
                        "drugcentral_name": r["name"],
                        "drugcentral_id": r["id"],
                        "query": example_query(r["name"]),
                    }
                )
        count = len(matched)
        stats["alerts"][aid] = {
            "drug_count": count,
            "drug_percent": round(100.0 * count / len(rows), 2),
            "examples": examples,
        }

    (DATA / "drug_stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_alerts_md(alerts, stats)
    print(f"Wrote drug_stats.json and ALERTS.md: {stats['overall']['with_any_alert']} of {len(rows)} records have at least one alert")
    for alert in alerts:
        s = stats["alerts"][alert["id"]]
        print(f"  {alert['id']:20} {s['drug_count']:3} examples: {', '.join(e['name'] for e in s['examples'])}")


def write_alerts_md(alerts, stats):
    total = stats["snapshot"]["total"]
    lines = []
    lines.append("# Alert sources, patterns, and drug counts")
    lines.append("")
    lines.append("This file is generated by `scripts/build_data.py`. The counts and examples come from the real snapshot in `data/drugcentral_fda_snapshot.csv`; the SMARTS strings come from RDKit 2025.09.1. Do not type counts by hand.")
    lines.append("")
    lines.append("## What is in the teaching set")
    lines.append("")
    lines.append(f"Alertwise uses **{len(alerts)} patterns** out of {765} entries in RDKit's PAINS, Brenk and NIH catalogs. This is a curated teaching set, not the full filter collection. We left out ZINC and ChEMBL, count-based rules (such as more than two ester groups), and patterns that are hard to explain or rarely match approved drugs. Every SMARTS below is copied verbatim from the named RDKit source file. No pattern was invented or edited.")
    lines.append("")
    lines.append("- RDKit version: 2025.09.1 (`Release_2025_09_1`)")
    lines.append("- RDKit source directory: `Code/GraphMol/FilterCatalog/`")
    lines.append("- Files used: `pains_a.in`, `pains_b.in`, `pains_c.in`, `brenk.in`, `nih.in`")
    lines.append("- RDKit license: BSD 3-Clause")
    lines.append("- PAINS families used: A and B only. The PAINS paper and later work note that family C is broad and weaker; see Baell and Nissink (2018) in the reading list.")
    lines.append("")
    lines.append("Matching note: the app adds explicit hydrogens to a copy of the molecule before it runs SMARTS. Two selected patterns contain an explicit hydrogen (`[#1]`). Without added hydrogens, RDKit's plain substructure search would miss catechols and phenol hydrazones. Heavy-atom indices are kept, so highlights still land on the drawn atoms. This is a project choice and does not change the SMARTS.")
    lines.append("")
    lines.append("## Where the drug counts and examples come from")
    lines.append("")
    lines.append(f"- Source: **{stats['snapshot']['source']}**, licensed CC BY-SA 4.0.")
    lines.append(f"- Downloaded on {stats['snapshot']['downloaded']}: `FDA_Approved.csv` (the FDA-approved drug list) and `structures.molV2.sdf.gz` (the DrugCentral 2027 structure file).")
    lines.append("- Join: DrugCentral ID, keeping records that have a structure in the V2000 structure file. Records without a defined structure are left out. The result is **1,876 FDA-approved ingredient records**. Each record can be a parent drug, salt, ester or other listed form, and is counted once per alert.")
    lines.append("- Counts use exactly the same SMARTS and matching method as the app. Examples are chosen by hand for teaching value, then checked by `scripts/build_data.py` against the real matches. If a picked example does not match, the build fails.")
    lines.append(f"- In this snapshot, {stats['overall']['with_any_alert']:,} of {total:,} records carry at least one of the {len(alerts)} alerts, and {stats['overall']['with_none']:,} carry none. This is not a prevalence estimate and says nothing about approval probability or safety.")
    lines.append("- The examples are not endorsements. A drug can be approved and still carry an alert. The alert is a reason to look at the whole molecule, dose, exposure and benefit.")
    lines.append("")
    lines.append("## Alert set sources")
    lines.append("")
    for key in ("PAINS", "Brenk", "NIH"):
        s = json.loads((DATA / "alerts.json").read_text(encoding="utf-8"))["sets"][key]
        lines.append(f"### {s['name']}: {s['full_name']}")
        lines.append("")
        lines.append(f"- {s['source']}")
        lines.append(f"- <{s['url']}>")
        if s.get("url2"):
            lines.append(f"- <{s['url2']}>")
        lines.append(f"- {s['note']}")
        lines.append("")
    lines.append("## Counts and drug examples")
    lines.append("")
    lines.append(f"Denominator: {total:,} FDA-approved ingredient records in the DrugCentral snapshot (downloaded {SNAPSHOT_DATE}).")
    lines.append("")
    lines.append("| Alert | Set | Category | Records | Share | Examples with the same alert |")
    lines.append("|---|---|---|---:|---:|---|")
    for alert in alerts:
        s = stats["alerts"][alert["id"]]
        ex = ", ".join(e["name"] for e in s["examples"])
        lines.append(f"| {alert['title']} | {alert['set']} | {alert['category']} | {s['drug_count']} | {s['drug_percent']:.2f}% | {ex} |")
    lines.append("")
    lines.append("## Pattern details")
    lines.append("")
    for alert in alerts:
        lines.append(f"### {alert['title']} (`{alert['id']}`)")
        lines.append("")
        lines.append(f"- Set: **{alert['set']}** ({alert['set_full_name']})")
        lines.append(f"- RDKit catalog: `{alert['rdkit_set']}`; RDKit entry: `{alert['rdkit_name']}`")
        lines.append(f"- Source: {alert['set_source']}, <{alert['set_url']}>")
        if alert.get("set_url2"):
            lines.append(f"- Second source paper: <{alert['set_url2']}>")
        lines.append("- SMARTS (verbatim from RDKit):")
        lines.append("")
        lines.append("```smarts")
        lines.append(alert["smarts"])
        lines.append("```")
        lines.append("")
    lines.append("## Shared reading list")
    lines.append("")
    for citation, url in READING_LIST:
        lines.append(f"- {citation} <{url}>")
    lines.append("")
    lines.append("Other sources: RDKit (https://www.rdkit.org), PubChem PUG REST (https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest) for live compound name lookup, and DrugCentral (https://drugcentral.org) for the FDA-approved list and structures.")
    lines.append("")
    lines.append("The code in this repository is MIT licensed. The DrugCentral-derived data in `data/` is CC BY-SA 4.0 and carries the attribution above.")
    lines.append("")
    (ROOT / "ALERTS.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    build()
