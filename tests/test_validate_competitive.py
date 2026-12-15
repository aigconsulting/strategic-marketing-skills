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

    def hetero(self):
        a = sample()
        a["competitors"][2]["evidence"][0].update(
            value=30.0, unit="USD/anno", currency="USD", period="2025", status="DICHIARATO",
            source={"ref": "Listino Beta", "date": "2026-02-01", "examined": False}, reason=None)
        return a

    def test_heterogeneous_prices_allowed_if_separate(self):
        self.assertEqual(validate(self.hetero()), [])

    def test_heterogeneous_prices_no_comparison_or_conversion_fields(self):
        for k in ("comparison", "confronto", "converted", "converted_value", "ranking", "cheapest"):
            a = self.hetero(); a["competitors"][2]["evidence"][0][k] = "x"
            self.bad(a, "campo non ammesso")
            a = self.hetero(); a[k] = {"x": 1}
            self.bad(a, "campo non ammesso")

    def test_conversion_needs_dated_rate_source(self):
        a = self.hetero()
        conv = {"value": 28.0, "unit": "EUR/anno", "currency": "EUR",
                "rate_source": {"ref": "BCE tasso di riferimento", "date": "2026-02-02"}}
        a["competitors"][2]["evidence"][0]["conversion"] = conv
        self.assertEqual(validate(a), [])
        conv["rate_source"]["date"] = None
        self.bad(a, "conversione solo con fonte della conversione")
        conv["rate_source"] = None
        self.bad(a, "conversione solo con fonte della conversione")
        conv["rate_source"] = {"ref": "BCE", "date": "2027-01-01"}
        self.bad(a, "successiva alla data di riferimento")
        a = sample(); ev(a, "EVD-04")["conversion"] = conv
        self.bad(a, "ammessa solo per un prezzo con valore")

    def test_conflicting_price_has_null_value(self):
        a = sample(); e = ev(a, "EVD-02")
        e.update(dimension="prezzo", unit="EUR/mese", currency="EUR", period=None, value=None)
        self.assertEqual(validate(a), [])
        e["value"] = 0
        self.bad(a, "deve essere > 0 oppure null")

    def test_null_subject_category_only_if_blocked_and_no_competitors(self):
        a = sample(); a["competitors"] = []; a["own_offer"] = None
        a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "Nessun dato"
        a["context"].update(subject=None, category=None, geography=None, segment=None, period=None)
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"; a["missing_sources"] = [{"ref": "Rapporto di settore citato dall'utente", "cited": True}]
        self.assertEqual(validate(a), [])
        a = sample(); a["context"]["subject"] = None
        self.assertEqual(validate(a), [])  # tema 10: campo non fornito null con esito non COMPLETO
        a["outcome"] = "COMPLETO"
        self.bad(a, "context.subject: richiesto con esito COMPLETO")
        a = sample(); a["competitors"] = []; a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "x"
        a["context"]["subject"] = "  "
        self.bad(a, "mai un segnaposto")
        a["context"]["subject"] = None; a["outcome_reason"] = None
        self.bad(a, "outcome_reason")

    def _declared_only(self):
        """Scheda senza soggetto/categoria: concorrenti nominati, dati solo dichiarati dall'utente."""
        a = sample(); a["own_offer"] = None
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "Dati solo dichiarati dall'utente"
        a["context"].update(subject=None, category=None, geography=None, segment=None, period=None)
        for c in a["competitors"]:
            for e in c["evidence"]:
                if e["status"] == "VERIFICATO":
                    e.update(status="DICHIARATO", source={
                        "ref": "Dichiarazione dell'utente, messaggio del 2026-03-01", "date": None, "examined": False})
        for c in a["competitors"]:
            for e in c["evidence"]:
                for s in ([e["source"]] if e.get("source") else []) + (e.get("sources") or []):
                    s["examined"] = False
                if e["status"] == "CONFLITTO_FONTI":  # fonti solo citate: niente conflitto (tema 2)
                    e["status"] = "DA_CONFERMARE"
        return a

    def test_null_subject_category_allowed_with_named_competitors_if_declared_only(self):
        a = self._declared_only()
        self.assertEqual(validate(a), [])
        # concorrente nominato senza dati, evidenza MANCANTE
        a = self._declared_only()
        a["competitors"] = [{"id": "CMP-01", "name": "AlfaDent", "type": None, "evidence": [{
            "id": "EVD-01", "dimension": "quota_di_mercato", "value": None, "unit": None, "currency": None,
            "period": None, "status": "MANCANTE", "source": None, "sources": None,
            "reason": "Nessuna fonte identificabile"}]}]
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "BLOCCATO_DA_FONTI richiede almeno una fonte necessaria")
        a["missing_sources"] = [{"ref": "Rapporto di settore sulle quote di mercato", "cited": False}]
        self.assertEqual(validate(a), [])
        # concorrenti senza evidenze
        a["competitors"] = [{"id": "CMP-01", "name": "GammaTech", "type": None, "evidence": []}]
        self.assertEqual(validate(a), [])

    def test_null_subject_category_allowed_with_examined_data_but_not_complete(self):
        a = self._declared_only()
        e = next(e for c in a["competitors"] for e in c["evidence"] if e["status"] == "DICHIARATO")
        e["status"] = "VERIFICATO"; e["source"] = {"ref": "Listino", "date": "2026-02-10", "examined": True}
        self.assertEqual(validate(a), [])
        a = self._declared_only(); a["outcome"] = "COMPLETO"; a["outcome_reason"] = None
        self.bad(a, "context.subject: richiesto")
        self.bad(a, "perimetro ignoto")

    def test_text_placeholders_always_rejected(self):
        for ph in ("n.d.", "Non indicato", "N/A", "da definire", "-", "TBD"):
            a = self._declared_only()
            a["context"].update(subject=ph, category=ph, geography=ph)
            self.bad(a, "context.subject: testo non vuoto richiesto")
            self.bad(a, "context.geography: testo oppure null")
        a = self._declared_only(); a["context"].update(subject="Software gestionale", category="gestionali")
        self.assertEqual(validate(a), [])

    def test_own_offer_validated_like_evidence(self):
        a = sample()
        a["own_offer"] = {"name": "Offerta dell'utente", "evidence": [{
            "id": "EVD-10", "dimension": "prezzo", "value": 2.5, "unit": "EUR/confezione", "currency": "EUR",
            "period": None, "status": "DICHIARATO",
            "source": {"ref": "Dichiarazione dell'utente, messaggio del 2026-03-01", "date": None, "examined": False},
            "sources": None, "reason": None}]}
        self.assertEqual(validate(a), [])
        a["own_offer"]["evidence"][0]["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede fonte esaminata")
        a["own_offer"]["evidence"][0]["status"] = "IPOTESI"
        self.bad(a, "solo con fonte identificabile")
        a["own_offer"]["evidence"][0].update(status="DICHIARATO", id="EVD-01")
        self.bad(a, "id duplicato")
        a["own_offer"] = {"evidence": "x"}
        self.bad(a, "own_offer")

    def test_competitor_type_null_if_not_stated_but_not_complete(self):
        a = sample(); a["competitors"][0]["type"] = None
        self.assertEqual(validate(a), [])
        a["competitors"][0]["type"] = "rivale"
        self.bad(a, "type")
        a = sample(); a["competitors"][0]["type"] = None; a["outcome"] = "COMPLETO"
        for c in a["competitors"]:
            for e in c["evidence"]:
                if e["status"] == "CONFLITTO_FONTI":
                    e.update(status="IPOTESI", value="Solo GDO", reason=None, sources=None)
                elif e["status"] == "MANCANTE":
                    e.update(status="NON_APPLICABILE", reason=None)
        self.bad(a, "tipo di concorrente null")
        a["competitors"][0]["type"] = "diretto"
        self.assertEqual([e for e in validate(a) if "tipo" in e], [])

    def test_complete_incompatible_with_unknown_scope(self):
        a = sample(); a["outcome"] = "COMPLETO"; a["outcome_reason"] = None
        for c in a["competitors"]:
            for e in c["evidence"]:
                if e["status"] == "CONFLITTO_FONTI":
                    e.update(status="IPOTESI", value="Solo GDO", reason=None, sources=None)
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
        a = sample(); a["competitors"] = []; a["own_offer"] = None
        self.bad(a, "elenco non vuoto richiesto")
        a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "Nessun concorrente indicato"
        self.assertEqual(validate(a), [])

    def test_source_date_not_after_as_of(self):
        a = sample(); ev(a, "EVD-01")["source"]["date"] = "2027-01-01"
        self.bad(a, "successiva alla data di riferimento")

    def test_approved_decision_needs_approver(self):
        a = sample(); a["pending_decisions"][0]["status"] = "DECISIONE_APPROVATA"
        self.bad(a, "approved_by")


class Diffusion(unittest.TestCase):
    def test_diffusion_is_qualitative(self):
        a = sample(); ev = a["competitors"][0]["evidence"][0]
        ev.update(dimension="diffusione", value="Molti ristoratori preparano le conserve da sé", unit=None, currency=None,
                  status="DICHIARATO", conversion=None)
        ev.pop("conversion", None)
        self.assertEqual([e for e in validate(a) if ev["id"] in e], [])
        ev["value"] = 0.4
        self.assertTrue(any("diffusione è una descrizione qualitativa" in e for e in validate(a)))
        ev["value"] = "Molti"; ev["status"] = "PROPOSTA"
        self.assertTrue(any("diffusione con stato" in e for e in validate(a)))


if __name__ == "__main__":
    unittest.main()
