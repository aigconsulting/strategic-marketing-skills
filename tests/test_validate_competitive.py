import copy
import json
import pathlib
import unittest

from scripts.validate_competitive import validate, STATUSES

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "marketing-competitive-analyzer" / "references" / "example-competitive-analysis.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def ev(doc, eid):
    for c in doc["competitors"]:
        for e in c["evidence"]:
            if e["id"] == eid:
                return e
    raise KeyError(eid)


class ValidateCompetitive(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_status_outside_vocabulary_lists_allowed(self):
        a = sample(); ev(a, "EVD-01")["status"] = "CONFERMATO"
        errs = validate(a)
        msg = next(e for e in errs if "fuori dal vocabolario" in e)
        for s in STATUSES:
            self.assertIn(s, msg)

    def test_verified_needs_examined_and_dated_source(self):
        a = sample(); ev(a, "EVD-01")["source"]["examined"] = False
        self.bad(a, "VERIFICATO richiede fonte esaminata")
        a = sample(); ev(a, "EVD-01")["source"]["date"] = None
        self.bad(a, "VERIFICATO richiede fonte esaminata")
        a = sample(); ev(a, "EVD-01")["source"] = None
        self.bad(a, "VERIFICATO richiede fonte")

    def test_declared_needs_source_ref_not_date(self):
        a = sample(); e = ev(a, "EVD-01"); e["status"] = "DICHIARATO"; e["source"]["examined"] = False; e["source"]["date"] = None
        self.assertEqual(validate(a), [])
        e["source"]["ref"] = ""
        self.bad(a, "riferimento alla fonte richiesto")

    def test_conflict_needs_two_sources(self):
        a = sample(); ev(a, "EVD-02")["sources"] = ev(a, "EVD-02")["sources"][:1]
        self.bad(a, "almeno due fonti")

    def test_price_needs_source_not_hypothesis(self):
        a = sample(); e = ev(a, "EVD-01"); e["status"] = "IPOTESI"
        self.bad(a, "solo con fonte identificabile")
        a = sample(); e = ev(a, "EVD-01"); e["source"] = None; e["status"] = "DICHIARATO"
        self.bad(a, "riferimento alla fonte richiesto")

    def test_market_share_needs_source_and_range(self):
        a = sample()
        a["competitors"][0]["evidence"].append({
            "id": "EVD-09", "dimension": "quota_di_mercato", "value": 0.2, "unit": None, "currency": None,
            "period": None, "status": "IPOTESI", "source": None, "sources": None, "reason": None})
        self.bad(a, "solo con fonte identificabile")

    def test_missing_is_null_not_zero(self):
        a = sample(); ev(a, "EVD-04")["value"] = 0
        self.bad(a, "MANCANTE richiede valore null")
        a = sample(); e = ev(a, "EVD-04"); e["status"] = "DICHIARATO"; e["value"] = 0; e["source"] = {"ref": "x", "date": None, "examined": False}
        self.bad(a, "deve essere > 0 oppure null")
        a = sample(); ev(a, "EVD-04")["reason"] = None
        self.bad(a, "motivo richiesto")

    def test_prices_must_be_homogeneous(self):
        a = sample()
        a["competitors"][2]["evidence"][0].update(
            value=30.0, unit="USD/anno", currency="USD", period="2025", status="DICHIARATO",
            source={"ref": "Listino Beta", "date": "2026-02-01", "examined": False}, reason=None)
        self.bad(a, "prezzi non omogenei")

    def test_complete_incompatible_with_unknown_scope(self):
        a = sample(); a["outcome"] = "COMPLETO"; a["outcome_reason"] = None
        for c in a["competitors"]:
            for e in c["evidence"]:
                if e["status"] == "CONFLITTO_FONTI":
                    e.update(status="IPOTESI", reason=None, sources=None)
                elif e["status"] == "MANCANTE":
                    e.update(status="NON_APPLICABILE", reason=None)
        self.assertEqual(validate(a), [])
        a["context"]["segment"] = None
        self.bad(a, "perimetro ignoto")

    def test_complete_incompatible_with_missing_or_conflict(self):
        a = sample(); a["outcome"] = "COMPLETO"
        self.bad(a, "incompatibile con evidenze")

    def test_unknown_scope_null_ok_but_no_placeholder(self):
        a = sample(); a["context"]["segment"] = None; a["context"]["period"] = None
        self.assertEqual(validate(a), [])
        a["context"]["segment"] = ""
        self.bad(a, "non un segnaposto")

    def test_outcome_reason_required(self):
        a = sample(); a.pop("outcome_reason")
        self.bad(a, "outcome_reason")

    def test_forbidden_keys(self):
        for k in ("punteggio_superiorita", "vincitore", "previsione_garantita", "score"):
            a = sample(); a["competitors"][0][k] = 1
            self.bad(a, "campo non ammesso")

    def test_competitor_type_and_ids(self):
        a = sample(); a["competitors"][0]["type"] = "rivale"
        self.bad(a, "type")
        a = sample(); a["competitors"][1]["id"] = "CMP-01"
        self.bad(a, "id duplicato")

    def test_blocked_may_have_no_competitors(self):
        a = sample(); a["competitors"] = []
        self.bad(a, "elenco non vuoto richiesto")
        a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "Nessun concorrente indicato"
        self.assertEqual(validate(a), [])

    def test_source_date_not_after_as_of(self):
        a = sample(); ev(a, "EVD-01")["source"]["date"] = "2027-01-01"
        self.bad(a, "successiva alla data di riferimento")

    def test_approved_decision_needs_approver(self):
        a = sample(); a["pending_decisions"][0]["status"] = "DECISIONE_APPROVATA"
        self.bad(a, "approved_by")


if __name__ == "__main__":
    unittest.main()
