# Data files and licenses

The code in this repository is MIT licensed. The files below that are derived from DrugCentral are **CC BY-SA 4.0** and need attribution if you share them or a changed version.

| File | What it is | License |
|---|---|---|
| `alerts.json` | The 23 teaching alerts: plain-English card text, category, RDKit source entry, and verbatim SMARTS pattern. | Card text: MIT. SMARTS: copied from RDKit (BSD 3-Clause). |
| `demo_compounds.json` | Five hand-picked demo compounds with notes and source labels. | MIT. |
| `drugcentral_fda_snapshot.csv` | 1,876 FDA-approved ingredient records with a structure, taken from DrugCentral. Columns: DrugCentral ID, preferred name, SMILES. | CC BY-SA 4.0 |
| `drug_stats.json` | Counts and example records computed from the snapshot and the SMARTS patterns. | CC BY-SA 4.0 |

## Source of the snapshot

- FDA-approved list: <https://drugcentral.org/static/FDA_Approved.csv>
- Structures: <https://unmtid-dbs.net/download/DrugCentral/2027/structures.molV2.sdf.gz>
- Downloaded: 25 December 2026.
- Join: DrugCentral ID. Rows with no structure in the V2000 structure file are not included. The V2000 file leaves out records with undefined structures, so the snapshot is 1,876 records and not the full FDA list.
- Name and SMILES fields: `PREFERRED_NAME` (renamed to `name`) and RDKit canonical SMILES from the parsed structure.

## Attribution for DrugCentral data

This product uses data from **DrugCentral** (<https://drugcentral.org>), licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Citation: Avram, S.; Ghiandoni, G. M.; Panthi, B. S.; et al. DrugCentral 2027: Expanded Drug Annotations, Predicted Pharmacokinetic Profiles, and Improved Data Access. *Nucleic Acids Research* 2026, gkag1171. <https://doi.org/10.1093/nar/gkag1171>

## How to rebuild counts

Counts were made with `python scripts/build_data.py`. That script reads the snapshot and `alerts.json`, matches every SMARTS with RDKit, checks every chosen example is a real match, and rewrites `drug_stats.json` and `ALERTS.md`.

The examples are a teaching aid, not a recommendation. A count says how many records match a pattern in one dated snapshot. It does not say that those drugs are unsafe, or that a new compound with the alert will fail.
