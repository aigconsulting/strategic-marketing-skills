import copy
import json
import pathlib
import unittest

from scripts.validate_segmentation import validate, STATUSES

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "marketing-segmentation-designer" / "references" / "example-segmentation.json"
CHAT = {"ref": "Dichiarazione dell'utente, messaggio del 2026-03-01", "date": None, "examined": False}
EXAM = {"ref": "Rapporto demo", "date": "2026-01-15", "examined": True}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def seg(doc, sid):
    return next(s for s in doc["segments"] if s["id"] == sid)


def item(doc, eid):
    for s in doc["segments"]:
        if s["size"]["id"] == eid:
            return s["size"]
        for k in ("characteristics", "needs"):
            for e in s[k]:
                if e["id"] == eid:
                    return e
    raise KeyError(eid)


def make_complete(a):
    """Rende COMPLETO la scheda di esempio: tutto VERIFICATO con fonti esaminate, criteri approvati."""
    a["outcome"] = "COMPLETO"; a["outcome_reason"] = None
    a["criteria"][1].update(status="DECISIONE_APPROVATA", approved_by="utente", approved_on="2026-03-01")
    a["segments"] = [seg(a, "SEG-01")]
    a["segments"][0]["characteristics"] = [e for e in a["segments"][0]["characteristics"] if e["status"] == "VERIFICATO"]
    a["gaps"] = []; a["pending_decisions"] = []
    a["market_total"] = None
    return a


class ValidateSegmentation(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_status_outside_vocabulary_lists_allowed(self):
        a = sample(); seg(a, "SEG-01")["status"] = "CONFERMATO"
        msg = next(e for e in validate(a) if "fuori dal vocabolario" in e)
        for s in STATUSES:
            self.assertIn(s, msg)

    def test_verified_needs_examined_and_dated_source(self):
        a = sample(); seg(a, "SEG-01")["source"]["examined"] = False
        self.bad(a, "VERIFICATO richiede fonte esaminata")
        a = sample(); item(a, "EVD-02")["source"]["date"] = None
        self.bad(a, "VERIFICATO richiede fonte esaminata")
        a = sample(); item(a, "EVD-02")["source"] = None
        self.bad(a, "VERIFICATO richiede fonte")
        a = sample(); seg(a, "SEG-01")["source"]["date"] = "2027-01-01"
        self.bad(a, "successiva alla data di riferimento")

    def test_declared_needs_reference_not_date(self):
        a = sample(); e = item(a, "EVD-02"); e.update(status="DICHIARATO", source=dict(CHAT))
        self.assertEqual(validate(a), [])
        e["source"]["ref"] = ""
        self.bad(a, "riferimento alla fonte richiesto")
        e["source"] = None
        self.bad(a, "riferimento alla fonte richiesto")

    def test_conflict_needs_two_distinct_documentary_sources(self):
        a = sample(); e = item(a, "EVD-07"); e["sources"] = e["sources"][:1]
        self.bad(a, "almeno due fonti")
        a = sample(); e = item(a, "EVD-07"); e["sources"][1]["ref"] = e["sources"][0]["ref"]
        self.bad(a, "fonti distinte")
        a = sample(); item(a, "EVD-07")["reason"] = None
        self.bad(a, "richiesto per CONFLITTO_FONTI")
        a = sample(); item(a, "EVD-07")["value"] = 1000
        self.bad(a, "richiede valore null")

    def test_size_value_only_with_dated_source(self):
        a = sample(); item(a, "EVD-01")["source"]["date"] = None
        self.bad(a, "fonte datata")
        a = sample(); e = item(a, "EVD-01"); e.update(status="DICHIARATO", source=dict(CHAT))
        self.bad(a, "fonte datata")
        a = sample(); e = item(a, "EVD-01"); e.update(status="DICHIARATO", source={"ref": "Listino XY", "date": "2025-12-01", "examined": False})
        self.assertEqual(validate(a), [])
        a = sample(); item(a, "EVD-01")["period"] = None
        self.bad(a, "periodo di riferimento")
        a = sample(); item(a, "EVD-01")["unit"] = None
        self.bad(a, "unità richiesta")

    def test_size_not_estimated(self):
        a = sample(); e = item(a, "EVD-01"); e.update(status="IPOTESI", source=None)
        self.bad(a, "non stimato né inventato")
        self.bad(a, "solo con stato VERIFICATO o DICHIARATO")

    def test_hypothetical_segment_has_no_size(self):
        a = sample(); self.assertEqual(seg(a, "SEG-02")["status"], "IPOTESI")
        e = item(a, "EVD-05"); e.update(value=5000, unit="ristoranti", period="2025", status="DICHIARATO", reason=None,
                                        source={"ref": "Elenco camerale", "date": "2025-12-01", "examined": False})
        self.bad(a, "segmento IPOTESI non ha dimensione")

    def test_missing_is_null_not_zero(self):
        a = sample(); item(a, "EVD-05")["value"] = 0
        self.bad(a, "MANCANTE richiede valore null")
        a = sample(); e = item(a, "EVD-01"); e["value"] = 0
        self.bad(a, "deve essere > 0 oppure null")
        a = sample(); item(a, "EVD-05")["reason"] = None
        self.bad(a, "motivo richiesto")
        a = sample(); item(a, "EVD-03")["status"] = "DICHIARATO"
        self.bad(a, "riferimento alla fonte richiesto")

    def test_text_placeholders_rejected(self):
        for ph in ("n.d.", "Non indicato", "N/A", "da definire", "-", "TBD", "unknown"):
            a = sample(); a["context"].update(subject=ph, market=ph, geography=ph, period=ph)
            self.bad(a, "context.subject")
            self.bad(a, "context.geography: testo oppure null")
            self.bad(a, "context.period: testo oppure null")
            a = sample(); item(a, "EVD-02")["value"] = ph
            self.bad(a, "segnaposto")
            a = sample(); seg(a, "SEG-01")["name"] = ph
            self.bad(a, "segnaposto")
        a = sample(); a["context"].update(geography=None, period=None)
        self.assertEqual(validate(a), [])

    def test_willingness_to_pay_needs_source_unit_currency(self):
        a = sample(); e = item(a, "EVD-03")
        e.update(value=3.2, unit="EUR/confezione", currency="EUR", status="DICHIARATO", reason=None,
                 source={"ref": "Listino demo", "date": "2026-02-01", "examined": False})
        self.assertEqual(validate(a), [])
        e["currency"] = None
        self.bad(a, "valuta richiesta")
        e.update(currency="EUR", status="IPOTESI", source=None)
        self.bad(a, "non stimato né inventato")
        e.update(status="DICHIARATO", source=dict(CHAT), value=-1)
        self.bad(a, "deve essere > 0")

    def test_numbers_only_where_allowed(self):
        a = sample(); e = item(a, "EVD-02"); e["value"] = 0.3
        self.bad(a, "valore numerico è ammesso solo")

    def test_judgment_dimensions_are_qualitative_hypotheses(self):
        a = sample()
        a["segments"][0]["characteristics"].append({
            "id": "EVD-20", "dimension": "attrattivita", "value": "Segmento ampio e raggiungibile",
            "unit": None, "currency": None, "period": None, "status": "IPOTESI",
            "source": None, "sources": None, "reason": None})
        self.assertEqual(validate(a), [])
        e = a["segments"][0]["characteristics"][-1]
        e["status"] = "VERIFICATO"; e["source"] = dict(EXAM)
        self.bad(a, "è una valutazione, non un dato")
        e.update(status="IPOTESI", source=None, value=8)
        self.bad(a, "nessun punteggio")
        e.update(value="ok", status="DECISIONE_APPROVATA")
        self.bad(a, "approved_by")
        e.update(approved_by="utente", approved_on="2026-03-01")
        self.assertEqual(validate(a), [])

    def test_criteria_must_be_observable_and_allowed_type(self):
        a = sample(); a["criteria"][0]["observable"] = False
        self.bad(a, "devono essere osservabili")
        a = sample(); a["criteria"][0]["type"] = "religione"
        self.bad(a, ".type: uno tra")
        a = sample(); a["criteria"][1]["type"] = "firmografico"
        self.assertEqual(validate(a), [])

    def test_approved_criterion_needs_approver(self):
        a = sample(); del a["criteria"][0]["approved_by"]
        self.bad(a, "approved_by")
        a = sample(); a["criteria"][0]["status"] = "VERIFICATO"
        self.bad(a, ".status: uno tra")

    def test_segment_criteria_must_exist(self):
        a = sample(); seg(a, "SEG-01")["criteria_ids"] = ["CRT-09"]
        self.bad(a, "non è un criterio dichiarato")

    def test_forbidden_keys_scores_and_sensitive(self):
        for k in ("punteggio", "score", "ranking", "target_consigliato", "previsione_garantita", "ricavi_attesi",
                  "etnia", "religione", "salute", "orientamento_sessuale", "opinioni_politiche"):
            a = sample(); seg(a, "SEG-01")[k] = 1
            self.bad(a, "campo non ammesso")
            a = sample(); a[k] = {"x": 1}
            self.bad(a, "campo non ammesso")

    def test_complete_allowed_when_all_verified(self):
        a = make_complete(sample())
        self.assertEqual(validate(a), [])

    def test_complete_incompatible_with_unknown_scope_or_subject(self):
        a = make_complete(sample()); a["context"]["period"] = None
        self.bad(a, "perimetro ignoto")
        a = make_complete(sample()); a["context"]["geography"] = None
        self.bad(a, "perimetro ignoto")
        a = make_complete(sample()); a["context"]["subject"] = None
        self.bad(a, "context.subject: richiesto")
        a = make_complete(sample()); a["context"]["market"] = None
        self.bad(a, "context.market: richiesto")

    def test_complete_incompatible_with_missing_or_to_confirm(self):
        a = make_complete(sample()); a["segments"][0]["characteristics"].append(item(sample(), "EVD-03"))
        self.bad(a, "incompatibile con dati MANCANTE")
        a = make_complete(sample()); item(a, "EVD-02").update(status="DA_CONFERMARE", source=None)
        self.bad(a, "incompatibile con dati MANCANTE")

    def test_complete_incompatible_with_unexamined_sources_or_hypotheses(self):
        a = make_complete(sample()); e = item(a, "EVD-02"); e.update(status="DICHIARATO", source=dict(CHAT))
        self.bad(a, "fonti non esaminate")
        a = make_complete(sample()); item(a, "EVD-04").update(status="IPOTESI", source=None)
        self.bad(a, "COMPLETO richiede stato VERIFICATO")

    def test_complete_requires_approved_criteria_and_links(self):
        a = make_complete(sample()); a["criteria"][1]["status"] = "PROPOSTA"
        self.bad(a, "CRT-02")
        a = make_complete(sample()); a["segments"][0]["criteria_ids"] = []
        self.bad(a, "almeno un criterio per segmento")
        a = make_complete(sample()); a["segments"][0]["needs"] = []
        self.bad(a, "almeno un bisogno")
        a = make_complete(sample()); a["criteria"] = []; a["segments"][0]["criteria_ids"] = []
        self.bad(a, "almeno un criterio")

    def test_outcome_reason_required_when_not_complete(self):
        a = sample(); a.pop("outcome_reason")
        self.bad(a, "outcome_reason")
        a = sample(); a["outcome"] = "SUPERATO"
        self.bad(a, "outcome: uno tra")

    def test_blocked_may_have_no_segments_and_null_subject(self):
        a = sample(); a["segments"] = []; a["market_total"] = None
        self.bad(a, "elenco non vuoto richiesto")
        a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "Nessun dato fornito"
        a["criteria"] = []
        a["context"].update(subject=None, market=None, geography=None, period=None)
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"; a["missing_sources"] = [{"ref": "Rapporto di settore citato dall'utente", "cited": True}]
        self.assertEqual(validate(a), [])

    def test_null_subject_allowed_with_examined_data_if_not_complete(self):
        # tema 10: un campo non fornito resta null anche con dati esaminati; solo COMPLETO lo esige
        a = sample(); a["context"]["subject"] = None
        self.assertEqual(validate(a), [])
        a = sample(); a["context"]["market"] = None
        self.assertEqual(validate(a), [])

    def test_null_subject_allowed_with_declared_only_data(self):
        a = sample(); a["segments"] = [seg(a, "SEG-03")]
        a["segments"][0]["size"].update(status="MANCANTE", sources=None, reason="Nessuna fonte datata")
        a["context"].update(subject=None, market=None)
        self.assertEqual(validate(a), [])

    def test_ids_unique_and_formatted(self):
        a = sample(); seg(a, "SEG-02")["id"] = "SEG-01"
        self.bad(a, "id duplicato")
        a = sample(); item(a, "EVD-04")["id"] = "EVD-01"
        self.bad(a, "id duplicato")
        a = sample(); seg(a, "SEG-01")["id"] = "S1"
        self.bad(a, "formato SEG-nn")
        a = sample(); a["criteria"][0]["id"] = "C1"
        self.bad(a, "formato CRT-nn")

    def test_pending_decision_rules(self):
        a = sample(); a["pending_decisions"][0]["status"] = "DECISIONE_APPROVATA"
        self.bad(a, "approved_by")
        a = sample(); a["pending_decisions"][0]["status"] = "APPROVATA"
        self.bad(a, "fuori dal vocabolario")
        a = sample(); a["gaps"].append("n.d.")
        self.bad(a, "gaps")

    def test_size_required_object(self):
        a = sample(); del seg(a, "SEG-01")["size"]
        self.bad(a, "size: oggetto richiesto")

    # --- correzioni dopo la prova con agente isolato (eval-results.md) ---
    def test_market_total_declared_with_unit_period_source(self):
        a = sample(); self.assertEqual(a["market_total"]["status"], "DICHIARATO")
        self.assertEqual(validate(a), [])
        a = sample(); a.pop("market_total")
        self.assertEqual(validate(a), [])
        a = sample(); a["market_total"]["unit"] = None
        self.bad(a, "unità richiesta")
        a = sample(); a["market_total"]["period"] = None
        self.bad(a, "periodo a cui la fonte riferisce il totale")
        a = sample(); a["market_total"]["source"] = None
        self.bad(a, "totale di mercato solo con fonte identificabile")
        a = sample(); a["market_total"].update(status="IPOTESI", source=None)
        self.bad(a, "totale_mercato con valore solo con stato")
        a = sample(); a["market_total"]["value"] = 0
        self.bad(a, "deve essere > 0")

    def test_market_total_incomplete_figure_is_to_confirm(self):
        a = sample(); m = a["market_total"]
        m.update(status="DA_CONFERMARE", unit=None, period=None, reason="Periodo e unità non indicati dall'utente")
        self.assertEqual(validate(a), [])
        m["reason"] = None
        self.bad(a, "richiesto per un totale DA_CONFERMARE")

    def test_market_total_conflict_and_complete(self):
        a = sample(); m = a["market_total"]
        m.update(value=None, status="CONFLITTO_FONTI", reason="A 2 milioni, B 3,2 milioni", source=None,
                 sources=[{"ref": "Report A", "date": "2026-03", "examined": True, "value": 2000000},
                          {"ref": "Report B", "date": "2026-02", "examined": True, "value": 3200000}])
        self.assertEqual(validate(a), [])
        for s in m["sources"]:
            s["examined"] = False  # rapporti solo citati: nessun conflitto registrabile (tema 2)
        self.bad(a, "CONFLITTO_FONTI richiede fonti documentali esaminate")
        m["status"] = "DA_CONFERMARE"
        self.assertEqual(validate(a), [])
        a = make_complete(sample()); a["market_total"] = copy.deepcopy(sample()["market_total"])
        self.bad(a, "fonti non esaminate")
        a["market_total"].update(status="VERIFICATO", source=dict(EXAM))
        self.assertEqual(validate(a), [])

    def test_market_total_alone_allows_partial_without_segments(self):
        a = sample(); a["segments"] = []; a["criteria"] = []
        self.assertEqual(validate(a), [])
        a["market_total"] = None
        self.bad(a, "elenco non vuoto richiesto")

    def test_monthly_source_dates(self):
        a = sample(); item(a, "EVD-01")["source"]["date"] = "2026-01"
        self.assertEqual(validate(a), [])
        a = sample(); item(a, "EVD-01")["source"]["date"] = "2026-03"  # as_of 2026-03-01: stesso mese, ammesso
        self.assertEqual(validate(a), [])
        a = sample(); item(a, "EVD-01")["source"]["date"] = "2026-04"
        self.bad(a, "successiva alla data di riferimento")
        for bad in ("2026", "2026-13", "marzo 2026", "2026-3"):
            a = sample(); item(a, "EVD-01")["source"]["date"] = bad
            self.bad(a, "mai un anno solo")
        a = sample(); a["context"]["as_of"] = "2026-03"
        self.bad(a, "context.as_of")

    def test_blocked_incompatible_with_results(self):
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"; a["segments"] = []
        self.bad(a, "incompatibile con dati VERIFICATI")  # market_total DICHIARATO con valore
        a["market_total"] = None; a["missing_sources"] = [{"ref": "Rapporto di settore citato dall'utente", "cited": True}]
        self.assertEqual(validate(a), [])
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"; a["market_total"] = None
        self.bad(a, "incompatibile con dati VERIFICATI")  # segmenti con dati verificati
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"; a["market_total"] = None
        self.bad(a, "un esito BLOCCATO_* è incompatibile")

    def test_blocked_from_sources_allows_nominated_segments_without_values(self):
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"; a["market_total"] = None
        a["segments"] = [seg(a, "SEG-02")]
        a["segments"][0]["characteristics"] = []; a["segments"][0]["needs"] = []
        a["segments"][0]["size"].update(value=None, status="MANCANTE", reason="Rapporto citato non fornito", source=None, sources=None)
        a["missing_sources"] = [{"ref": "Rapporto di settore citato dall'utente", "cited": True}]
        self.assertEqual(validate(a), [])

    def test_criterion_types_technical_and_use(self):
        for t in ("tecnico", "uso"):
            a = sample(); a["criteria"][1]["type"] = t
            self.assertEqual(validate(a), [])
        a = sample(); a["criteria"][1]["type"] = "settore"
        self.bad(a, "tecnico")

    def test_empty_criteria_allowed_when_not_complete(self):
        a = sample(); a["criteria"] = []
        for sg in a["segments"]:
            sg["criteria_ids"] = []
        self.assertEqual(validate(a), [])
        a = make_complete(sample()); a["criteria"] = []; a["segments"][0]["criteria_ids"] = []
        self.bad(a, "almeno un criterio")

    def test_pasted_excerpt_is_declared_not_verified(self):
        a = sample(); m = a["market_total"]
        m["status"] = "VERIFICATO"; m["source"]["examined"] = False
        self.bad(a, "VERIFICATO richiede fonte esaminata")


USER = {"ref": "Messaggio dell'utente del 2026-03-01", "date": "2026-03-01", "examined": False}


class Themes679(unittest.TestCase):
    """Tema 6 (segmenti dell'utente), 7 (criteri non applicabili) e 9 (acquirenti di tipo diverso)."""

    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_excluded_criteria(self):
        a = sample(); s = seg(a, "SEG-01")
        s["excluded_criteria"] = [{"criterion_id": "CRT-02", "status": "NON_APPLICABILE",
                                   "reason": "L'utente non applica la frequenza a questo segmento", "source": dict(USER)}]
        self.assertEqual(validate(a), [])
        s["excluded_criteria"][0]["status"] = "DA_CONFERMARE"
        self.bad(a, "excluded_criteria[0].status")
        s["excluded_criteria"][0].update(status="NON_APPLICABILE", reason=None)
        self.bad(a, "excluded_criteria[0].reason")
        s["excluded_criteria"][0].update(reason="Motivo", criterion_id="CRT-01")
        self.bad(a, "anche fra i criteri che definiscono il segmento")
        s["excluded_criteria"][0].update(criterion_id="CRT-02", source=None)
        self.bad(a, "excluded_criteria[0].source.ref")

    def test_excluded_criteria_do_not_block_complete(self):
        a = make_complete(sample())
        a["segments"][0]["criteria_ids"] = ["CRT-01"]
        a["segments"][0]["excluded_criteria"] = [{"criterion_id": "CRT-02", "status": "NON_APPLICABILE",
                                                  "reason": "Non applicato dall'utente", "source": dict(USER)}]
        self.assertEqual(validate(a), [])

    def test_mixed_buyer_types_need_approved_criterion(self):
        a = make_complete(sample())
        s2 = copy.deepcopy(a["segments"][0]); s2["id"] = "SEG-09"; s2["name"] = "Ristoranti"
        s2["size"] = dict(s2["size"], id="EVD-90", unit="locali", value=40000)
        for off, k in ((91, "characteristics"), (101, "needs")):
            for i, e in enumerate(s2[k]):
                e["id"] = f"EVD-{off + i}"
        a["segments"].append(s2)
        self.bad(a, "tipo_acquirente DECISIONE_APPROVATA")
        a["criteria"].append({"id": "CRT-03", "name": "Tipo di acquirente (famiglia o locale)", "type": "tipo_acquirente",
                              "observable": True, "status": "DECISIONE_APPROVATA", "approved_by": "utente",
                              "approved_on": "2026-03-01"})
        self.assertEqual(validate(a), [])

    def test_user_named_segment_declared_is_a_result(self):
        a = sample()
        a["segments"] = [seg(a, "SEG-02")]
        s = a["segments"][0]; s.update(status="DICHIARATO", source=dict(USER))
        a["market_total"] = None; a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "un esito BLOCCATO_* è incompatibile")
        a["outcome"] = "PARZIALE"
        self.assertEqual(validate(a), [])


if __name__ == "__main__":
    unittest.main()
