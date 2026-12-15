import copy
import json
import pathlib
import unittest

from scripts.validate_market import validate

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "marketing-market-analyzer" / "references" / "example-market-analysis.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def est(doc, eid):
    return next(e for e in doc["estimates"] if e["id"] == eid)


class ValidateMarket(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_top_down_recomputed(self):
        a = sample(); est(a, "MKT-02")["value"] = 500000000
        self.bad(a, "diverso dal valore ricalcolato")

    def test_bottom_up_recomputed(self):
        a = sample(); est(a, "MKT-03")["value"] = 1000000
        self.bad(a, "diverso dal valore ricalcolato")

    def test_som_cannot_be_verified_or_declared(self):
        for st in ("VERIFICATO", "DICHIARATO"):
            a = sample(); est(a, "MKT-03")["status"] = st
            self.bad(a, "stima di capacità")

    def test_nested_scopes(self):
        a = sample(); e = est(a, "MKT-03"); e["inputs"]["quantity"] = 400000000; e["value"] = 1200000000
        self.bad(a, "SAM inferiore a SOM")

    def test_missing_input_is_null_not_zero(self):
        a = sample(); e = est(a, "MKT-03"); e["inputs"]["quantity"] = None
        self.bad(a, "deve essere null (non 0)")
        e["value"] = None; e["status"] = "MANCANTE"; e["reason"] = "capacità produttiva non fornita"
        self.assertEqual(validate(a), [])

    def test_homogeneous_unit_currency_period(self):
        for f, v in (("unit", "kg"), ("currency", "USD"), ("period", "2024")):
            a = sample(); est(a, "MKT-02")[f] = v
            self.bad(a, "stime non omogenee")

    def test_assumptions_required(self):
        a = sample(); est(a, "MKT-02")["assumptions"] = []
        self.bad(a, "ipotesi esplicite richieste")

    def test_declared_needs_source_ref_not_necessarily_date(self):
        a = sample(); est(a, "MKT-01")["source"]["date"] = None
        self.assertEqual(validate(a), [])
        est(a, "MKT-01")["source"]["date"] = "n.d."
        self.bad(a, "oppure null se non nota")
        a = sample(); est(a, "MKT-01")["source"] = None
        self.bad(a, "una cifra senza fonte identificabile è IPOTESI")

    def test_verified_needs_date(self):
        a = sample(); e = est(a, "MKT-01"); e["status"] = "VERIFICATO"; e["source"]["date"] = None
        self.bad(a, "richiesta per uno stato VERIFICATO")

    def test_unknown_segment_and_period_are_null_not_placeholders(self):
        a = sample(); a["context"]["segment"] = None; a["context"]["period"] = None
        for e in a["estimates"]: e["period"] = None
        self.assertEqual(validate(a), [])
        a["context"]["segment"] = ""
        self.bad(a, "non un segnaposto")
        a["context"]["segment"] = None; a["outcome"] = "COMPLETO"
        self.bad(a, "incompatibile con esito COMPLETO")

    def test_two_methods_need_cross_check(self):
        a = sample()
        a["estimates"].append({"id": "MKT-04", "level": "SOM", "method": "top_down", "value": 450000,
                               "inputs": {"base": 450000000, "share": 0.001}, "unit": "EUR", "currency": "EUR",
                               "period": "2025", "status": "IPOTESI", "reason": None, "source": None,
                               "assumptions": [{"text": "Quota 0,1% del SAM", "status": "IPOTESI"}]})
        self.bad(a, "cross_check_note")
        a["cross_check_note"] = "Differenza 50% tra i due metodi: la capacità produttiva sostiene il bottom_up; il top_down è una quota ipotizzata."
        self.assertEqual(validate(a), [])

    def test_no_guaranteed_revenue(self):
        a = sample(); est(a, "MKT-03")["ricavi_garantiti"] = 900000
        self.bad(a, "campo non ammesso")

    def test_context_and_outcome(self):
        a = sample(); a["context"]["geography"] = ""
        self.bad(a, "context.geography")
        a = sample(); a.pop("outcome_reason")
        self.bad(a, "outcome_reason")

    def test_blocked_without_values_allows_null_unit(self):
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        a["context"]["unit"] = None; a["context"]["currency"] = None
        for e in a["estimates"]:
            e["value"] = None; e["inputs"] = None; e["unit"] = None; e["currency"] = None
            e["source"] = None; e["status"] = "IPOTESI"; e["assumptions"] = []
            e["reason"] = "dati mancanti"
        a["cross_check_note"] = None
        self.assertEqual(validate(a), [])

    def test_null_unit_not_allowed_with_values(self):
        a = sample(); a["context"]["unit"] = None
        self.bad(a, "context.unit")

    def test_null_unit_not_allowed_when_complete(self):
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"; a["context"]["currency"] = None
        self.bad(a, "context.currency")

    def test_status_outside_vocabulary(self):
        a = sample(); est(a, "MKT-02")["status"] = "STATO_INESISTENTE"
        self.bad(a, "fuori dal vocabolario")

    def test_value_without_inputs_must_be_declared(self):
        a = sample(); e = est(a, "MKT-02"); e["inputs"] = None
        self.bad(a, "usare method 'dichiarato'")


if __name__ == "__main__":
    unittest.main()
