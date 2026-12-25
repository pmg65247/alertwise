# Alertwise

**Structural alerts, explained.**

Paste a SMILES string or type a compound name. Alertwise highlights risky chemical pieces (structural alerts) on a 2D structure, gives each one a plain-English card, and shows which FDA-approved drugs contain the same piece.

![Alertwise home page](docs/screenshots/desktop-1440-top.png)

Alertwise is an open-source teaching tool by [Pushpit Maggo](https://github.com/pmg65247). It is **not a safety verdict** and not medical advice.

## What it does

- **Scans 23 structural alerts** from the published PAINS, Brenk and NIH lists. The SMARTS patterns are copied verbatim from RDKit. None are invented.
- **Highlights each matched piece** in a different colour on a 2D drawing. Click a legend chip to jump to the card for that alert.
- **Explains the piece** in three short parts: what it is, why it can cause trouble, and what medicinal chemists usually change.
- **Answers the obvious question.** Each card shows how many of the 1,876 FDA-approved ingredient records in our DrugCentral snapshot contain the same alert, and lists real examples you can click and scan.
- **Shows five demo compounds** that make the point faster than a paragraph: a flagged antibiotic, a clean molecule, a famous supplement false lead, a lifesaving blood thinner, and a flagged blockbuster chemotherapy drug.

The wording stays careful on purpose. An alert is a reason to look closer, never proof that a compound is toxic.

| Desktop result | Phone result |
|---|---|
| ![Desktop result for nitrofurantoin](docs/screenshots/desktop-result-top.png) | <img src="docs/screenshots/mobile-result-top.png" width="270" alt="Phone result for nitrofurantoin"> |

## Why

Plenty of tools already highlight alerts. Plain highlighting is a solved problem. What is missing for students and new medicinal chemists is the context around the highlight:

1. **What is this piece?** A pattern name such as `ene_rhod_A(235)` teaches nothing by itself.
2. **Why would it matter?** Assay interference, reactivity, metabolic liability and toxicity risk are different problems. A student should know which one a flag points to.
3. **If it is so bad, why is it in drugs on the market?** Real approved drugs carry these pieces. Seeing them next to the alert turns a scary red flag into a better question about dose, exposure, selectivity and benefit.

Alertwise is built around those three questions. The alert library and every result card use the same plain-English teaching text, and the "Reality check" box uses real counts, not made-up examples.

## Demo compounds

| Demo | Why it is here | Alerts in this set |
|---|---|---|
| Nitrofurantoin | FDA-approved antibiotic for bladder infections. A real drug with a nitro group and a hydantoin ring. | Nitro group, Hydantoin ring (2) |
| Caffeine | The molecule in coffee. It passes this 23-pattern set with no alerts. That does not prove it is harmless. | None (0) |
| Curcumin | The turmeric supplement and famous false lead. It is not an FDA-approved drug. | Michael acceptor (2 sites), 1,3-Dicarbonyl (1 site) |
| Warfarin | FDA-approved blood thinner that prevents strokes. A lifesaver with a flagged coumarin ring. | Coumarin ring (1) |
| Doxorubicin | FDA-approved chemotherapy drug and flagged blockbuster. Its quinone can redox cycle. | Quinone (1) |

Beta-lactam antibiotics, artemisinin drugs, boron drugs and peptide disulfides all show the same point in the library.

## How it works

1. **Resolve the input.** Demo names, common aliases (for example `aspirin`, `acetaminophen`, `penicillin G`), and names in the local DrugCentral snapshot are matched offline. A string that RDKit can read as SMILES is used directly. Other names are looked up live on PubChem through its public PUG REST API.
2. **Match the patterns.** RDKit compiles the 23 SMARTS from [`data/alerts.json`](data/alerts.json) and runs `GetSubstructMatches` on an explicit-hydrogen copy of the molecule. The added hydrogens let patterns that name H atoms (catechol and phenol hydrazone) match correctly. At most 200 matches are counted per alert and all matched heavy atoms are unioned for highlighting.
3. **Attach the teaching card.** Each matched alert gets its card text, category, set badge, source paper and a colour. The colour is shared by the alert card, the legend and the halo on the structure.
4. **Add the reality check.** [`data/drug_stats.json`](data/drug_stats.json) holds the number of FDA-approved ingredient records in the snapshot that match each alert, plus up to four checked examples. Clicking an example runs a new scan.
5. **Draw the structure.** RDKit computes 2D coordinates and stereochemical wedges. A small SVG renderer in [`alertwise/render.py`](alertwise/render.py) draws the bonds, atom labels and coloured highlight halos. This avoids RDKit's compiled drawing backend and its X11 or cairo dependencies, so the app runs on a plain server.

The code uses Flask for the page and JSON API, with no JavaScript build step and no front-end framework. Fonts are bundled locally so the page does not call a font CDN.

## Quick start

Requires Python 3.10 or newer.

```bash
git clone https://github.com/pmg65247/alertwise.git
cd alertwise
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open <http://localhost:3000>. To use another port, set `PORT`, for example `PORT=8080 python app.py`.

PubChem name lookup needs an internet connection. If it is unavailable or the name is not found, the page says so. SMILES input, the demos and names in the local snapshot still work without PubChem.

### Tests and rebuilds

```bash
python -m unittest discover -s tests -v    # 11 tests, about 2 seconds
python scripts/build_data.py                # rebuild counts, examples and ALERTS.md
```

The tests check the 18 molecules in the table below, check every example on every card is a real match, recompute all 23 counts from the snapshot, and check input errors. They do not call the network.

## Command line and API

The same engine is available from a small CLI:

```bash
python cli.py imatinib
python cli.py "CC(=O)Oc1ccccc1C(=O)O"
python cli.py --json doxorubicin
python cli.py --library
python cli.py --table
```

The web API has three routes:

- `POST /api/analyze` with `{"input": "imatinib"}` returns the resolved compound, canonical SMILES, formula, molecular weight, number of heavy atoms, an SVG drawing, matched alerts with card text and counts, and examples.
- `GET /api/alerts` returns all teaching alerts and counts.
- `GET /api/health` returns a small status object.

## Tested molecules

Output of `python cli.py --table` on 25 December 2026. Every row was also checked by the test suite.

| Molecule | Formula | Alerts found | Matched patterns (sites) |
|---|---|---:|---|
| Nitrofurantoin | C8H6N4O5 | 2 | Nitro group (1), Hydantoin ring (1) |
| Caffeine | C8H10N4O2 | 0 | None in this teaching set |
| Warfarin | C19H16O4 | 1 | Coumarin ring (1) |
| Doxorubicin | C27H29NO11 | 1 | Quinone (1) |
| Curcumin | C21H20O6 | 2 | Michael acceptor (C=C-C=O or C=C-C=S) (2), 1,3-Dicarbonyl (beta-dicarbonyl) (1) |
| Imatinib | C29H31N7O | 0 | None in this teaching set |
| Atorvastatin | C33H35FN2O5 | 0 | None in this teaching set |
| Amoxicillin | C16H19N3O5S | 1 | Beta-lactam ring (1) |
| Aspirin | C9H8O4 | 1 | Phenyl ester (1) |
| Sulfasalazine | C18H14N4O5S | 1 | Aromatic azo group (Ar-N=N-Ar) (1) |
| Artemether | C16H26O5 | 1 | Peroxide (O-O) (1) |
| Bortezomib | C19H25BN4O4 | 1 | Boron attached to carbon (1) |
| Zidovudine | C10H13N5O4 | 1 | Azide (1) |
| Orlistat | C29H53NO5 | 1 | Beta-lactone ring (1) |
| Plerixafor | C28H54N8 | 1 | Crown-ether-like ring (8) |
| Ibrutinib | C25H24N6O2 | 1 | Michael acceptor (C=C-C=O or C=C-C=S) (1) |
| Phenytoin | C15H12N2O2 | 1 | Hydantoin ring (1) |
| Rifampicin | C43H58N4O12 | 1 | Phenol hydrazone (1) |

A live PubChem name lookup was also checked during development with `vanillin`, which resolves to PubChem CID 1183 and returns one aldehyde alert.

## Where the data comes from

- **Alert patterns:** copied verbatim from RDKit 2025.09.1 `FilterCatalog` source files (`pains_a.in`, `pains_b.in`, `pains_c.in`, `brenk.in`, `nih.in`). The teaching set uses 23 of the 765 RDKit entries. See [`ALERTS.md`](ALERTS.md) for every SMARTS, its source entry, its paper link and its drug count.
- **Drug counts and examples:** DrugCentral, licensed CC BY-SA 4.0. Downloaded on 25 December 2026 from `FDA_Approved.csv` and the DrugCentral 2027 `structures.molV2.sdf.gz` file. Joined on DrugCentral ID. Rows without a defined V2000 structure are left out, which gives **1,876 FDA-approved ingredient records**. Each record can be a parent drug, salt, ester or other listed form and counts once per alert.
- **Snapshot totals:** 394 of 1,876 records carry at least one of the 23 alerts, and 1,482 carry none. These are counts for one dated snapshot, not a prevalence estimate or a safety rate.
- **Name lookup:** PubChem PUG REST, used only for names that are not in the local data. There is no PubChem key.
- **Examples:** chosen by hand for teaching value, then checked by `scripts/build_data.py` against the real matches. If a picked example does not match its alert, the build stops.

The full DrugCentral-derived snapshot is shipped in [`data/drugcentral_fda_snapshot.csv`](data/drugcentral_fda_snapshot.csv), so the app and counts work offline and can be rebuilt without downloading it again. See [`data/README.md`](data/README.md) for the data license and fields.

## Limits

- **A curated teaching set, not the full filters.** Only 23 of 765 RDKit PAINS, Brenk and NIH entries are used. ZINC, ChEMBL, count-based rules and many rare or hard-to-explain patterns are left out. A missing flag is not a clean bill of health.
- **One fixed snapshot.** Counts are for 1,876 FDA-approved ingredient records in DrugCentral as downloaded on 25 December 2026. Newer approvals are not included. Salts and esters listed as separate records count separately. A count is not evidence that a drug is unsafe or that a new compound will fail.
- **SMARTS patterns are blunt.** They ignore most 3D shape, tautomers, protonation, salts, formulation, dose, metabolism and protein context. Some patterns are broad. For example, the nitro pattern also matches nitrate esters, and the crown-ether pattern catches large macrocycles such as plerixafor, where the ring is used on purpose. The cards say so. Perfect matching would need tautomer handling and expert review for every compound.
- **Matching on explicit hydrogens is a project choice.** Two selected RDKit patterns (`catechol_A` and `hzone_phenol_A`) use explicit hydrogen atoms. Running SMARTS on a molecule with added hydrogens makes those patterns work as intended, and it gives a higher count than a plain RDKit `FilterCatalog` call with implicit hydrogens would. This is stated in [`ALERTS.md`](ALERTS.md).
- **Name lookup can pick the wrong compound.** PubChem resolves a name to its first matching record. Names with salts, stereoisomers or common alternative meanings may need a SMILES string instead. Curcumin is in the demo list because it is not an FDA-approved drug; its presence is for teaching, not as a drug example.
- **No medical or regulatory use.** Alertwise is for learning and early conversation. It does not predict toxicity, clinical outcome, or whether a medicine is safe for a person. Do not use it for medical advice, regulatory filing or a real safety decision.

## Project layout

```text
app.py                      Flask page and JSON API
cli.py                      command line scanner
alertwise/engine.py         input lookup, RDKit matching, result assembly
alertwise/render.py         SVG drawing from RDKit 2D coordinates
data/alerts.json            23 teaching cards plus verbatim SMARTS
data/drug_stats.json        real counts and checked examples
data/drugcentral_fda_snapshot.csv   1,876 FDA-approved ingredient records
data/demo_compounds.json    five demo compounds
scripts/build_data.py       recompute counts and regenerate ALERTS.md
templates/index.html        page markup
static/styles.css           layout and design
static/app.js               search, demo, card, library and dialog behaviour
static/fonts/               bundled fonts (SIL OFL 1.1)
tests/test_engine.py        checks for counts, matches, examples and errors
ALERTS.md                   generated source, pattern and count record
```

## Credits and citations

Created by **Pushpit Maggo** ([@pmg65247](https://github.com/pmg65247)).

Alert sets and papers:

- Baell, J. B.; Holloway, G. A. New Substructure Filters for Removal of Pan Assay Interference Compounds (PAINS) from Screening Libraries and for Their Exclusion in Bioassays. *J. Med. Chem.* **2010**, 53, 2719-2740. <https://doi.org/10.1021/jm901137j>
- Baell, J. B.; Nissink, J. W. M. Seven Year Itch: Pan-Assay Interference Compounds (PAINS) in 2017: Utility and Limitations. *ACS Chem. Biol.* **2018**, 13, 36-44. <https://doi.org/10.1021/acschembio.7b00903>
- Brenk, R.; Schipani, A.; James, D.; Krasowski, A.; Gilbert, I. H.; Frearson, J.; Wyatt, P. G. Lessons Learnt from Assembling Screening Libraries for Drug Discovery for Neglected Diseases. *ChemMedChem* **2008**, 3, 435-444. <https://doi.org/10.1002/cmdc.200700139>
- Jadhav, A.; Ferreira, R. S.; Klumpp, C.; et al. Quantitative Analyses of Aggregation, Autofluorescence, and Reactivity Artifacts in a Screen for Inhibitors of a Thiol Protease. *J. Med. Chem.* **2010**, 53, 37-51. <https://doi.org/10.1021/jm901070c>
- Doveston, R.; Tosatti, P.; Dow, M.; et al. A Unified Lead-Oriented Synthesis of over Fifty Molecular Scaffolds. *Org. Biomol. Chem.* **2015**, 13, 859-865. <https://doi.org/10.1039/C4OB02287D>
- Stepan, A. F.; Walker, D. P.; Bauman, J.; et al. Structural Alert/Reactive Metabolite Concept as Applied in Medicinal Chemistry to Mitigate the Risk of Idiosyncratic Drug Toxicity. *Chem. Res. Toxicol.* **2011**, 24, 1345-1410. <https://doi.org/10.1021/tx200168d>
- Nepali, K.; Lee, H.-Y.; Liou, J.-P. Nitro-Group-Containing Drugs. *J. Med. Chem.* **2019**, 62, 2851-2893. <https://doi.org/10.1021/acs.jmedchem.8b00147>

Data and software:

- **RDKit:** open-source cheminformatics, version 2025.09.1. <https://www.rdkit.org> (BSD 3-Clause). The alert patterns come from its `FilterCatalog` files.
- **DrugCentral:** Avram, S.; Ghiandoni, G. M.; Panthi, B. S.; et al. DrugCentral 2027: Expanded Drug Annotations, Predicted Pharmacokinetic Profiles, and Improved Data Access. *Nucleic Acids Res.* **2026**, gkag1171. <https://doi.org/10.1093/nar/gkag1171>. Data under CC BY-SA 4.0. <https://drugcentral.org>
- **PubChem PUG REST:** National Library of Medicine. <https://pubchem.ncbi.nlm.nih.gov/docs/pug-rest>
- **Fonts:** Fraunces, Public Sans and IBM Plex Mono, all under the SIL Open Font License 1.1. See [`static/fonts/README.md`](static/fonts/README.md).

The teaching card text is original and written for this project. It is based on the cited alert papers and the shared reading list in [`ALERTS.md`](ALERTS.md).

## License

- **Code and original text:** MIT License. See [`LICENSE`](LICENSE).
- **DrugCentral-derived data** in `data/` (`drugcentral_fda_snapshot.csv` and `drug_stats.json`): CC BY-SA 4.0. Attribution is in [`data/README.md`](data/README.md) and [`ALERTS.md`](ALERTS.md). If you share a changed version of those data files, share them under the same license.
- **RDKit SMARTS patterns:** copied from RDKit, BSD 3-Clause.
- **Fonts:** SIL Open Font License 1.1.

## Repository

The project is published at <https://github.com/pmg65247/alertwise>. Clone it with:

```bash
git clone https://github.com/pmg65247/alertwise.git
```
