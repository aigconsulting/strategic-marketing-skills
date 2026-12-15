import copy
import json
import pathlib
import unittest

from scripts.validate_commercial_plan import validate, STATUSES

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "marketing-commercial-plan" / "references" / "example-commercial-plan.json"
MSG = {"ref": "Messaggio dell'utente del 2026-03-01", "type": "dichiarazione_utente", "date": "2026-03-01", "examined": False}
DOC = {"ref": "Budget approvato demo", "type": "documento", "date": "2026-02-20", "examined": True}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def get(doc, key, i):
    return next(x for x in doc[key] if x["id"] == i)


def make_complete(a):
    a["outcome"] = "COMPLETO"; a["outcome_reason"] = None
    a["objectives"] = [get(a, "objectives", "OBJ-01")]
    a["channels"] = [get(a, "channels", "CHN-01")]
    a["budget_items"] = [get(a, "budget_items", "BUD-01")]
    a["inputs"] = [m for m in a["inputs"] if m["id"] != "MTR-06"]
    for m in a["inputs"]:
        m["status"] = "DICHIARATO"
    get(a, "activities", "ACT-01").update(status="DECISIONE_APPROVATA", approved_by="utente", approved_on="2026-03-01")
    k1 = get(a, "kpis", "KPI-01")
    k1.update(status="DICHIARATO", source=dict(MSG), window_days=90, cohort="Clienti acquisiti nel trimestre",
              attribution_model="Ultimo contatto")
    get(a, "kpis", "KPI-02")["status"] = "DICHIARATO"
    a["gaps"] = []; a["pending_decisions"] = []
    return a


class ValidateCommercialPlan(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_complete_passes(self):
        self.assertEqual(validate(make_complete(sample())), [])

    def test_status_outside_vocabulary_lists_allowed(self):
        a = sample(); get(a, "channels", "CHN-01")["status"] = "CONFERMATO"
        msg = next(e for e in validate(a) if "fuori dal vocabolario" in e)
        for s in STATUSES:
            self.assertIn(s, msg)

    def test_verified_needs_examined_document(self):
        a = sample(); b = get(a, "budget_items", "BUD-01"); b.update(status="VERIFICATO")
        self.bad(a, "VERIFICATO richiede fonte documentale esaminata")
        b["source"] = dict(DOC, examined=False)
        self.bad(a, "VERIFICATO richiede fonte documentale esaminata")
        b["source"] = dict(DOC, date=None)
        self.bad(a, "VERIFICATO richiede fonte documentale esaminata")
        b["source"] = dict(DOC)
        self.assertEqual(validate(a), [])
        b["source"] = None
        self.bad(a, "VERIFICATO richiede fonte")
        b["source"] = dict(DOC, date="2027-01-01")
        self.bad(a, "successiva alla data di riferimento")

    def test_declared_user_statement_never_examined(self):
        a = sample(); get(a, "objectives", "OBJ-01")["source"] = dict(MSG, examined=True)
        self.bad(a, "non è mai esaminata")

    def test_declared_needs_reference(self):
        a = sample(); get(a, "objectives", "OBJ-01")["source"]["ref"] = ""
        self.bad(a, "riferimento alla fonte richiesto")
        a = sample(); get(a, "objectives", "OBJ-01")["source"] = None
        self.bad(a, "riferimento alla fonte richiesto")

    def test_conflict_needs_two_distinct_examined_documents(self):
        a = sample(); b = a["budget_total"]
        d1 = {"ref": "Budget approvato demo", "type": "documento", "date": "2026-03", "examined": True}
        d2 = {"ref": "Piano finanziario demo", "type": "documento", "date": "2026-04", "examined": True}
        a["context"]["as_of"] = "2026-05-01"
        b.update(status="CONFLITTO_FONTI", amount=None, currency=None, source=None, sources=[d1, d2],
                 reason="Budget discordante fra i due documenti")
        self.assertEqual(validate(a), [])
        b["sources"] = [d1]
        self.bad(a, "almeno due fonti documentali distinte")
        b["sources"] = [d1, dict(MSG)]
        self.bad(a, "almeno due fonti documentali distinte")
        b["sources"] = [d1, dict(d1)]
        self.bad(a, "fonti distinte")
        b["sources"] = [d1, dict(d2, examined=False)]
        self.bad(a, "fonti documentali esaminate")
        b["sources"] = [d1, d2]; b["amount"] = 120000; b["currency"] = "EUR"
        self.bad(a, "solo con stato VERIFICATO")
        b["amount"] = None; b["currency"] = None; b["reason"] = None
        self.bad(a, "richiesto per CONFLITTO_FONTI")

    def test_numbers_come_from_the_user_not_the_agent(self):
        a = sample(); o = get(a, "objectives", "OBJ-01"); o["status"] = "PROPOSTA"
        self.bad(a, "mai formulato dall'agente")
        a = sample(); o = get(a, "objectives", "OBJ-01"); o["status"] = "IPOTESI"
        self.assertEqual(validate(a), [])
        o["source"] = None
        self.bad(a, "solo con riferimento a chi lo ha indicato")
        a = sample(); get(a, "budget_items", "BUD-01")["status"] = "PROPOSTA"
        self.bad(a, "mai formulato dall'agente")
        a = sample(); get(a, "inputs", "MTR-01")["status"] = "DA_CONFERMARE"
        self.bad(a, "mai formulato dall'agente")
        a = sample(); get(a, "inputs", "MTR-01")["source"] = None
        self.bad(a, "solo con riferimento a chi lo ha indicato")
        a = sample(); get(a, "inputs", "MTR-01")["unit"] = None
        self.bad(a, "unità richiesta")

    def test_missing_is_null_not_zero(self):
        for key, i, field in (("budget_items", "BUD-01", "amount"), ("objectives", "OBJ-01", "target_value"),
                              ("inputs", "MTR-01", "value"), ("kpis", "KPI-02", "value")):
            a = sample(); get(a, key, i)[field] = 0
            self.bad(a, "oppure null")
        a = sample(); get(a, "budget_items", "BUD-02")["reason"] = None
        self.bad(a, "motivo richiesto per MANCANTE")
        a = sample(); get(a, "budget_items", "BUD-02")["status"] = "DICHIARATO"
        self.bad(a, "riferimento alla fonte richiesto")
        a = sample(); get(a, "objectives", "OBJ-01")["target_value"] = "tanti"
        self.bad(a, "oppure null")

    def test_text_placeholders_rejected_only_when_whole_value(self):
        for ph in ("n.d.", "Non indicato", "N/A", "da definire", "-", "TBD", "unknown"):
            a = sample(); a["context"].update(subject=ph, market=ph, geography=ph)
            self.bad(a, "context.subject")
            self.bad(a, "context.geography: testo oppure null")
            a = sample(); get(a, "channels", "CHN-01")["name"] = ph
            self.bad(a, "segnaposto")
            a = sample(); get(a, "activities", "ACT-01")["owner"] = ph
            self.bad(a, "owner")
            a = sample(); a["gaps"] = [ph]
            self.bad(a, "gaps")
        a = sample(); get(a, "channels", "CHN-01")["name"] = "Canale n.d. per ora"
        self.assertEqual(validate(a), [])

    def test_periods_are_dates_not_free_text(self):
        a = sample(); a["context"]["period"] = "anno 2027"
        self.bad(a, "oggetto {start, end}")
        a = sample(); a["context"]["period"] = {"start": "primo trimestre", "end": "2027-12"}
        self.bad(a, "context.period.start")
        for good in ({"start": "2027", "end": "2027"}, {"start": "2027-01", "end": "2027-12-31"}, {"start": None, "end": None}, None):
            a = sample(); a["context"]["period"] = good
            for o in a["objectives"]: o["period"] = None
            for b in [a["budget_total"]] + a["budget_items"]: b["period"] = None
            for m in a["inputs"]: m["period"] = None
            for x in a["activities"]: x["period"] = None
            a["inputs"] = [m for m in a["inputs"] if m["kind"] != "volume"]
            a["funnel"] = []; a["revenue_model"] = None
            a["kpis"] = [k for k in a["kpis"] if k["id"] != "KPI-02"]
            a["kpis"][0]["objective_id"] = "OBJ-01"
            self.assertEqual(validate(a), [], good)
        a = sample(); a["context"]["period"] = {"start": "2027-12", "end": "2027-01"}
        self.bad(a, "start successivo a end")
        a = sample(); get(a, "activities", "ACT-01")["period"] = {"start": "2026-11", "end": "2027-02"}
        self.bad(a, "fuori dal periodo del piano")
        a = sample(); get(a, "budget_items", "BUD-01")["period"] = {"start": "2027-13", "end": "2027-14"}
        self.bad(a, "BUD-01.period.start")

    def test_currency_single_and_coherent(self):
        a = sample(); get(a, "budget_items", "BUD-01")["currency"] = "USD"
        self.bad(a, "valute diverse")
        a = sample(); a["budget_total"]["currency"] = "USD"; get(a, "budget_items", "BUD-01")["currency"] = "USD"
        self.bad(a, "diversa da context.currency")
        a = sample(); get(a, "budget_items", "BUD-01")["currency"] = None
        self.bad(a, "valuta richiesta per un importo")
        a = sample(); get(a, "budget_items", "BUD-01")["currency"] = "euro"
        self.bad(a, "codice di tre lettere")
        a = sample(); a["context"]["currency"] = None
        self.bad(a, "context.currency: richiesta")
        a = sample(); a["context"]["currency"] = "eur"
        self.bad(a, "context.currency: codice")
        a = sample(); get(a, "inputs", "MTR-05")["currency"] = "USD"
        self.bad(a, "diversa da context.currency")

    def test_budget_items_do_not_exceed_total(self):
        a = sample(); get(a, "budget_items", "BUD-01")["amount"] = 130000
        self.bad(a, "somma delle voci supera")
        a = sample(); get(a, "budget_items", "BUD-01")["amount"] = 120000
        self.assertEqual(validate(a), [])
        a = sample(); a["budget_items"].append(dict(get(a, "budget_items", "BUD-01"), id="BUD-03", amount=60000))
        self.bad(a, "somma delle voci supera")

    def test_funnel_consistency(self):
        a = sample(); get(a, "inputs", "MTR-02")["value"] = 150000
        self.bad(a, "supera quello dello stadio precedente")
        a = sample(); get(a, "inputs", "MTR-03")["value"] = 0.2
        self.bad(a, "non coincide con il rapporto")
        a = sample(); get(a, "funnel", "FNL-01")["conversion_id"] = "MTR-03"
        self.bad(a, "primo stadio")
        a = sample(); get(a, "funnel", "FNL-02")["order"] = 1
        self.bad(a, "order duplicato")
        a = sample(); get(a, "funnel", "FNL-02")["volume_id"] = "MTR-99"
        self.bad(a, "non è un ingresso dichiarato")
        a = sample(); get(a, "funnel", "FNL-02")["conversion_id"] = "MTR-05"
        self.bad(a, "non è di tipo conversione")
        a = sample(); get(a, "funnel", "FNL-02")["channel_id"] = "CHN-99"
        self.bad(a, "non è un canale dichiarato")
        a = sample(); get(a, "inputs", "MTR-02")["unit"] = "clienti"; get(a, "inputs", "MTR-02")["value"] = 150000
        self.assertEqual(validate(a), [])

    def test_input_kinds(self):
        a = sample(); get(a, "inputs", "MTR-03")["value"] = 5
        self.bad(a, "rapporto con unit 'rapporto'")
        a = sample(); get(a, "inputs", "MTR-03")["unit"] = "percentuale"
        self.bad(a, "rapporto con unit 'rapporto'")
        a = sample(); get(a, "inputs", "MTR-05")["currency"] = None
        self.bad(a, "valuta richiesta per prezzo")
        a = sample(); get(a, "inputs", "MTR-04")["period"] = None
        self.bad(a, "il volume non ha periodo")  # tema 5: volume senza periodo ammesso, ma lo scenario resta null
        a["revenue_model"]["result"] = None
        self.assertEqual(validate(a), [])
        a = make_complete(sample()); get(a, "inputs", "MTR-01")["period"] = None
        self.bad(a, "volume con valore richiede period")
        a = sample(); get(a, "inputs", "MTR-01")["kind"] = "ricavo"
        self.bad(a, "kind: uno tra")
        a = sample(); m = get(a, "inputs", "MTR-06"); m.update(status="DICHIARATO", source=dict(MSG), value=1.2, unit="euro", currency=None)
        self.bad(a, "valuta richiesta per costo")

    def test_revenue_model_recomputed_and_only_hypothetical(self):
        a = sample(); a["revenue_model"]["result"] = 90000
        self.bad(a, "non coincide con volume x conversione x prezzo")
        a = sample(); get(a, "inputs", "MTR-04")["value"] = None
        get(a, "inputs", "MTR-04").update(status="MANCANTE", reason="x")
        self.bad(a, "richiede valori noti")
        a["revenue_model"]["result"] = None
        errs = validate(a)
        self.assertFalse(any("revenue_model" in e for e in errs), errs)
        a = sample(); a["revenue_model"]["status"] = "VERIFICATO"
        self.bad(a, "mai VERIFICATO o DICHIARATO")
        a = sample(); a["revenue_model"]["status"] = "DICHIARATO"
        self.bad(a, "mai VERIFICATO o DICHIARATO")
        a = sample(); a["revenue_model"]["assumption_ids"] = []
        self.bad(a, "assumption_ids")
        a = sample(); a["revenue_model"]["assumption_ids"] = ["IPO-99"]
        self.bad(a, "non è un'ipotesi dichiarata")
        a = sample(); a["revenue_model"]["price_id"] = "MTR-01"
        self.bad(a, "non è di tipo prezzo")
        a = sample(); get(a, "inputs", "MTR-05")["unit"] = "casse"
        self.bad(a, "unità del volume e del prezzo diverse")
        a = sample(); a["revenue_model"]["result"] = -5
        self.bad(a, "oppure null")
        a = sample(); a["revenue_model"]["status"] = "DECISIONE_APPROVATA"
        self.bad(a, "approved_by")
        a = sample(); a["revenue_model"]["conversion_id"] = "MTR-03"; a["revenue_model"]["result"] = 5000
        self.assertEqual(validate(a), [])

    def test_kpi_definitions(self):
        a = sample(); get(a, "kpis", "KPI-02")["value"] = 0.2
        self.bad(a, "non coincide con numeratore / denominatore")
        a = sample(); get(a, "kpis", "KPI-02")["denominator_value"] = None
        self.bad(a, "richiede numeratore e denominatore noti")
        a = sample(); k = get(a, "kpis", "KPI-02"); k.update(denominator_value=0)
        self.bad(a, "denominatore nullo")
        k.update(value=None, status="NON_APPLICABILE", reason="Nessun contatto nel periodo", source=None)
        self.assertEqual(validate(a), [])
        a = sample(); get(a, "kpis", "KPI-02")["causal_claim"] = True
        self.bad(a, "non è presunta causale")
        a = sample(); get(a, "kpis", "KPI-02")["kind"] = "ROAS"
        self.bad(a, "richiede window_days o window, attribution_model")
        a = sample(); k = get(a, "kpis", "KPI-02"); k.update(kind="ROAS", window_days=30, attribution_model="Ultimo contatto", unit="euro")
        self.bad(a, "non un profitto")
        k["unit"] = "rapporto"
        self.assertEqual(validate(a), [])
        a = sample(); k = get(a, "kpis", "KPI-02"); k.update(kind="LTV", unit="euro", currency="EUR", window_days=90, cohort="Coorte 2027")
        self.bad(a, "richiede horizon_months, margin_basis, retention_assumption_id")
        k.update(horizon_months=24, margin_basis="margine", retention_assumption_id="IPO-01")
        self.assertEqual(validate(a), [])
        k["retention_assumption_id"] = "IPO-99"
        self.bad(a, "non è un'ipotesi dichiarata")
        k["retention_assumption_id"] = "IPO-01"; k["margin_basis"] = "profitto"
        self.bad(a, "margin_basis")
        a = sample(); get(a, "kpis", "KPI-01")["definition"] = "Costo medio di 35 euro per cliente"
        self.bad(a, "cifre, importi o soglie nei campi descrittivi")
        a = sample(); get(a, "kpis", "KPI-01")["definition"] = "Costi attribuibili diviso nuovi clienti del Q3 2027"
        self.assertEqual(validate(a), [])
        a = sample(); get(a, "kpis", "KPI-01")["objective_id"] = "OBJ-99"
        self.bad(a, "non è un obiettivo dichiarato")
        a = sample(); get(a, "kpis", "KPI-01")["window_days"] = 0
        self.bad(a, "intero > 0")

    def test_references_exist(self):
        a = sample(); get(a, "activities", "ACT-01")["channel_id"] = "CHN-99"
        self.bad(a, "non è un canale dichiarato")
        a = sample(); get(a, "activities", "ACT-01")["objective_ids"] = ["OBJ-99"]
        self.bad(a, "non è un obiettivo dichiarato")
        a = sample(); get(a, "activities", "ACT-01")["budget_item_id"] = "BUD-99"
        self.bad(a, "non è una voce di budget dichiarata")
        a = sample(); get(a, "budget_items", "BUD-01")["channel_id"] = "CHN-99"
        self.bad(a, "non è un canale dichiarato")
        a = sample(); a["channels"][1]["id"] = "CHN-01"
        self.bad(a, "id duplicato")

    def test_forbidden_keys_and_text(self):
        for key, frag in (("ricavi_garantiti", "nessuna promessa"), ("score", "nessun punteggio"), ("break_even", "delegata ai cataloghi"),
                          ("auto_launch", "nessuna campagna"), ("attribuzione_causale", "nessuna attribuzione causale"),
                          ("recommended", "nessun punteggio, classifica o raccomandazione")):
            a = sample(); get(a, "channels", "CHN-01")[key] = True
            self.bad(a, frag)
        for text in ("Canale migliore per il periodo", "Ricavi garantiti dal primo anno", "Consigliamo questa attività", "Budget ottimale"):
            a = sample(); get(a, "activities", "ACT-01")["name"] = text
            self.bad(a, "non ammessa")
        a = sample(); get(a, "activities", "ACT-01")["name"] = "Garanzia sul prodotto in promozione"
        self.assertEqual(validate(a), [])
        a = sample(); a["revenue_model"]["name"] = "Previsione di ricavi sicuramente raggiunti"
        self.bad(a, "non ammessa")

    def test_description_fields_have_no_numbers(self):
        a = sample(); get(a, "assumptions", "IPO-02")["note"] = "Prezzo a 2,50 euro"
        self.bad(a, "campi descrittivi")
        a = sample(); get(a, "assumptions", "IPO-02")["note"] = "Prezzo come da listino"
        self.assertEqual(validate(a), [])

    def test_outcome_rules(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "outcome_reason")
        a = sample(); a["outcome"] = "FATTO"
        self.bad(a, "outcome: uno tra")
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "un esito BLOCCATO_* è incompatibile")
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "incompatibile con dati VERIFICATI")
        a = sample()
        for k in ("objectives", "channels", "budget_items", "activities", "inputs", "funnel", "assumptions", "kpis"):
            a[k] = []
        a["budget_total"] = None; a["revenue_model"] = None
        a["context"].update(subject=None, market=None, geography=None, period=None, currency=None)
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "BLOCCATO_DA_FONTI richiede almeno una fonte necessaria")
        a["missing_sources"] = [{"ref": "Rapporto di settore citato dall'utente", "cited": True}]
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "almeno un elemento registrato")
        a = sample(); a["context"]["subject"] = None
        self.assertEqual(validate(a), [])
        get(a, "budget_items", "BUD-01").update(status="VERIFICATO", source=dict(DOC))
        self.assertEqual(validate(a), [])  # campo non fornito: null anche con dati esaminati, esito non COMPLETO

    def test_complete_requires_everything(self):
        a = make_complete(sample()); a["context"]["period"] = None
        for o in a["objectives"]: o["period"] = None
        self.bad(a, "perimetro ignoto")
        a = make_complete(sample()); a["context"]["period"]["end"] = None
        self.bad(a, "perimetro ignoto")
        a = make_complete(sample()); a["context"]["geography"] = None
        self.bad(a, "perimetro ignoto")
        a = make_complete(sample()); a["context"]["currency"] = None
        self.bad(a, "perimetro ignoto")
        a = make_complete(sample()); a["context"]["market"] = None
        self.bad(a, "context.market")
        a = make_complete(sample()); get(a, "inputs", "MTR-01")["status"] = "IPOTESI"
        self.bad(a, "COMPLETO richiede per i dati essenziali")
        a = make_complete(sample()); get(a, "activities", "ACT-01")["status"] = "PROPOSTA"
        self.bad(a, "COMPLETO richiede per i dati essenziali")
        a = make_complete(sample()); a["inputs"].append(get(sample(), "inputs", "MTR-06"))
        self.bad(a, "incompatibile con dati MANCANTE")
        a = make_complete(sample()); get(a, "objectives", "OBJ-01")["status"] = "DA_CONFERMARE"
        self.bad(a, "incompatibile con dati MANCANTE, DA_CONFERMARE")
        a = make_complete(sample()); get(a, "objectives", "OBJ-01")["target_value"] = None
        self.bad(a, "COMPLETO richiede per ogni obiettivo")
        a = make_complete(sample()); get(a, "objectives", "OBJ-01")["period"] = None
        self.bad(a, "COMPLETO richiede per ogni obiettivo")
        a = make_complete(sample()); a["budget_total"] = None
        self.bad(a, "COMPLETO richiede un budget totale")
        a = make_complete(sample()); a["budget_items"] = []
        self.bad(a, "almeno una voce di budget")
        a = make_complete(sample()); get(a, "budget_items", "BUD-01").update(amount=None, status="MANCANTE", reason="x")
        self.bad(a, "un importo per ogni voce")
        a = make_complete(sample()); get(a, "budget_items", "BUD-01")["source"] = dict(DOC, ref="Budget demo", examined=False)
        self.bad(a, "documenti citati e non esaminati")
        a = make_complete(sample()); get(a, "activities", "ACT-01")["objective_ids"] = []
        self.bad(a, "almeno un obiettivo per attività")
        a = make_complete(sample()); a["kpis"] = []
        self.bad(a, "almeno un obiettivo, un canale, un'attività e un indicatore")
        a = make_complete(sample()); get(a, "kpis", "KPI-01")["cohort"] = None
        self.bad(a, "COMPLETO richiede per CAC")
        a = make_complete(sample()); a["kpis"].append(dict(get(a, "kpis", "KPI-01"), id="KPI-03", kind="LTV", cohort="x"))
        self.bad(a, "COMPLETO richiede per LTV")
        a = make_complete(sample()); get(a, "budget_items", "BUD-01").update(status="VERIFICATO", source=dict(DOC))
        self.assertEqual(validate(a), [])

    def test_gaps_and_decisions_shape(self):
        a = sample(); a["pending_decisions"] = [{"id": "X", "text": "t", "status": "DA_CONFERMARE"}]
        self.bad(a, "pending_decisions")
        a = sample(); a["pending_decisions"][0]["status"] = "APERTA"
        self.bad(a, "fuori dal vocabolario")
        a = sample(); del a["gaps"]
        self.bad(a, "gaps: elenco richiesto")

    def test_root_must_be_object(self):
        self.assertEqual(validate([]), ["radice: deve essere un oggetto"])


class Theme5(unittest.TestCase):
    """Tema 3 e 5: finestre in mesi, LTV senza finestra, dati storici, consuntivi riportati, ipotesi numeriche."""

    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_window_in_months(self):
        a = make_complete(sample()); k = get(a, "kpis", "KPI-01")
        k["window_days"] = None; k["window"] = {"value": 12, "unit": "mesi"}
        self.assertEqual(validate(a), [])
        k["window"] = {"value": 12, "unit": "anni"}
        self.bad(a, "KPI-01.window")
        k["window"] = {"value": 12, "unit": "mesi"}; k["window_days"] = 365
        self.bad(a, "window e window_days insieme")

    def test_ltv_needs_no_window(self):
        a = sample(); k = get(a, "kpis", "KPI-02")
        k.update(kind="LTV", unit="euro", currency="EUR", cohort="Coorte 2027", horizon_months=36,
                 margin_basis="margine", retention_assumption_id="IPO-01")
        self.assertEqual(validate(a), [])

    def test_historical_input_outside_plan(self):
        a = sample()
        a["inputs"].append({"id": "MTR-07", "kind": "volume", "name": "Nuovi clienti acquisiti nell'anno precedente",
                            "value": 4200, "unit": "persone", "currency": None, "historical": True,
                            "period": {"start": "2026-01", "end": "2026-12"}, "status": "DICHIARATO",
                            "source": dict(MSG), "sources": None, "reason": None})
        self.assertEqual(validate(a), [])
        a["inputs"][-1]["historical"] = False
        self.bad(a, "fuori dal periodo del piano")
        a["inputs"][-1]["historical"] = True; a["inputs"][-1]["status"] = "IPOTESI"
        self.bad(a, "un dato storico (historical true) è un fatto")

    def test_complete_needs_verified_facts(self):
        a = make_complete(sample())
        a["inputs"].append({"id": "MTR-07", "kind": "margine", "name": "Margine lordo medio per cliente",
                            "value": 18, "unit": "EUR/cliente/anno", "currency": "EUR",
                            "period": None, "status": "DICHIARATO", "source": dict(MSG), "sources": None, "reason": None})
        self.bad(a, "COMPLETO richiede VERIFICATO per un fatto")
        a["inputs"][-1]["status"] = "VERIFICATO"
        a["inputs"][-1]["source"] = {"ref": "Consuntivo vendite, testo incollato dall'utente", "type": "documento",
                                     "date": "2026-02-28", "examined": True}
        self.assertEqual(validate(a), [])

    def test_reported_kpi_value(self):
        a = sample(); k = get(a, "kpis", "KPI-01")
        k["reported"] = {"value": 35, "unit": "EUR/cliente", "currency": "EUR", "period": None,
                         "status": "DICHIARATO", "source": dict(MSG), "reason": None}
        self.assertEqual(validate(a), [])
        k["reported"]["source"] = None
        self.bad(a, "KPI-01.reported")
        k["reported"]["source"] = dict(MSG); k["reported"]["status"] = "PROPOSTA"
        self.bad(a, "KPI-01.reported")
        a = make_complete(sample())
        get(a, "kpis", "KPI-01")["reported"] = {"value": 35, "unit": "EUR/cliente", "currency": "EUR", "period": None,
                                                "status": "DICHIARATO", "source": dict(MSG), "reason": None}
        self.bad(a, "COMPLETO richiede VERIFICATO per un consuntivo riportato")

    def test_numeric_assumption(self):
        a = sample(); ip = get(a, "assumptions", "IPO-01")
        ip.update(value=0.6, unit="rapporto", status="DICHIARATO", source=dict(MSG))
        self.assertEqual(validate(a), [])
        ip["source"] = None
        self.bad(a, "IPO-01.source.ref")
        ip["source"] = dict(MSG); ip["status"] = "PROPOSTA"
        self.bad(a, "mai formulato dall'agente")

    def test_declared_zero_denominator(self):
        a = sample(); k = get(a, "kpis", "KPI-02")
        k.update(kind="ROAS", unit="rapporto", window_days=30, attribution_model="Ultimo clic", numerator_value=None,
                 denominator_value=0, value=None, status="NON_APPLICABILE",
                 reason="Vendite dirette senza spesa pubblicitaria (dichiarato dall'utente)")
        self.assertEqual(validate(a), [])
        k["value"] = 0
        self.bad(a, "numero > 0 oppure null")


if __name__ == "__main__":
    unittest.main()
