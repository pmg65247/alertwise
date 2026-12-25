import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rdkit import Chem

from alertwise import engine
from alertwise.engine import AnalysisError, analyze, library_alerts

EXPECTED = {
    "nitrofurantoin": ["nitro", "hydantoin"],
    "caffeine": [],
    "warfarin": ["coumarin"],
    "doxorubicin": ["quinone"],
    "curcumin": ["michael-acceptor", "dicarbonyl"],
    "imatinib": [],
    "atorvastatin": [],
    "amoxicillin": ["beta-lactam"],
    "aspirin": ["phenol-ester"],
    "sulfasalazine": ["azo-aryl"],
    "artemether": ["peroxide"],
    "bortezomib": ["boron"],
    "zidovudine": ["azide"],
    "orlistat": ["beta-lactone"],
    "plerixafor": ["crown-ether"],
    "ibrutinib": ["michael-acceptor"],
    "phenytoin": ["hydantoin"],
    "rifampicin": ["phenol-hydrazone"],
}


class AlertwiseTests(unittest.TestCase):
    def test_snapshot_and_set_size(self):
        self.assertEqual(engine.TOTAL_DRUGS, 1876)
        self.assertEqual(len(engine.ALERT_DEFS), 23)
        self.assertEqual(len(engine.SNAPSHOT_ROWS), 1876)
        self.assertEqual({a["set"] for a in engine.ALERT_DEFS}, {"PAINS", "Brenk", "NIH"})
        self.assertEqual(engine.STATS["overall"]["with_any_alert"] + engine.STATS["overall"]["with_none"], 1876)

    def test_expected_molecules(self):
        for query, alert_ids in EXPECTED.items():
            with self.subTest(query=query):
                result = analyze(query)
                self.assertEqual([a["id"] for a in result["alerts"]], alert_ids)
                self.assertEqual(result["summary"]["alert_count"], len(alert_ids))
                self.assertIn("<svg", result["svg"])
                self.assertNotIn("<script", result["svg"])
                self.assertTrue(result["smiles"])
                self.assertTrue(result["formula"])

    def test_caffeine_has_no_highlight_halo(self):
        result = analyze("caffeine")
        self.assertEqual(result["alerts"], [])
        self.assertNotIn('opacity="0.34"', result["svg"])

    def test_colors_are_distinct_for_two_alerts(self):
        result = analyze("curcumin")
        colors = [a["color"] for a in result["alerts"]]
        self.assertEqual(len(colors), 2)
        self.assertEqual(len(set(colors)), 2)
        for color in colors:
            self.assertIn(color, result["svg"])
        self.assertIn('opacity="0.34"', result["svg"])

    def test_smiles_path_matches_name_path(self):
        by_name = analyze("aspirin")
        by_smiles = analyze("CC(=O)Oc1ccccc1C(=O)O")
        self.assertEqual([a["id"] for a in by_smiles["alerts"]], [a["id"] for a in by_name["alerts"]])
        self.assertEqual(by_smiles["query"]["query_type"], "smiles")
        self.assertEqual(by_smiles["query"]["resolved_name"], "SMILES input")
        self.assertEqual(by_smiles["formula"], "C9H8O4")
        self.assertIsNone(by_smiles["query"]["drugcentral_id"])

    def test_alias_name_lookup(self):
        result = analyze("acetaminophen")
        self.assertEqual(result["query"]["resolved_name"], "Paracetamol")
        self.assertEqual(result["query"]["drugcentral_id"], 52)
        # Paracetamol is an amide, not a phenyl ester, so this teaching set finds no alert.
        self.assertEqual(result["alerts"], [])

    def test_every_example_really_matches_its_alert(self):
        library = library_alerts()
        for alert in library:
            self.assertGreaterEqual(len(alert["examples"]), 1, alert["id"])
            self.assertLessEqual(len(alert["examples"]), 4, alert["id"])
            self.assertGreater(alert["drug_count"], 0, alert["id"])
            for example in alert["examples"]:
                with self.subTest(alert=alert["id"], example=example["name"]):
                    result = analyze(example["query"])
                    ids = [a["id"] for a in result["alerts"]]
                    self.assertIn(alert["id"], ids)
                    self.assertEqual(result["query"]["drugcentral_id"], example["drugcentral_id"])

    def test_recomputed_counts_match_stats(self):
        mols = [Chem.AddHs(Chem.MolFromSmiles(row["smiles"])) for row in engine.SNAPSHOT_ROWS]
        for alert in engine.ALERT_DEFS:
            with self.subTest(alert=alert["id"]):
                count = sum(1 for mol in mols if mol.HasSubstructMatch(alert["_query"], useChirality=False))
                self.assertEqual(count, alert["drug_count"])
                self.assertEqual(alert["drug_count"], engine.STATS["alerts"][alert["id"]]["drug_count"])
                self.assertAlmostEqual(alert["drug_percent"], round(100.0 * count / 1876, 2), places=2)

    def test_sources_are_linked(self):
        by_id = {a["id"]: a for a in engine.ALERT_DEFS}
        self.assertIn("10.1021/jm901137j", by_id["quinone"]["set_url"])
        self.assertIn("10.1002/cmdc.200700139", by_id["nitro"]["set_url"])
        self.assertIn("10.1021/jm901070c", by_id["beta-lactam"]["set_url"])
        self.assertIn("10.1039/C4OB02287D", by_id["beta-lactam"]["set_url2"])
        for alert in engine.ALERT_DEFS:
            self.assertTrue(alert["smarts"], alert["id"])
            self.assertTrue(alert["rdkit_name"], alert["id"])
            self.assertIn(alert["rdkit_set"], {"PAINS_A", "PAINS_B", "PAINS_C", "BRENK", "NIH"})

    def test_input_errors(self):
        for bad in ["", "   ", "a\nb"]:
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(AnalysisError) as ctx:
                    analyze(bad)
                self.assertEqual(ctx.exception.status, 400)
        with self.assertRaises(AnalysisError) as ctx:
            analyze("x" * 2500)
        self.assertEqual(ctx.exception.status, 400)
        with self.assertRaises(AnalysisError) as ctx:
            analyze("C" * 200)
        self.assertEqual(ctx.exception.status, 400)
        self.assertIn("heavy atoms", ctx.exception.message)

    def test_boot_payload(self):
        boot = engine.boot_payload()
        self.assertEqual(boot["meta"]["alert_total"], 23)
        self.assertEqual(boot["meta"]["drug_total"], 1876)
        self.assertEqual(len(boot["demos"]), 5)
        self.assertEqual(len(boot["alerts"]), 23)
        self.assertEqual(boot["meta"]["default_demo"], "nitrofurantoin")


if __name__ == "__main__":
    unittest.main()
