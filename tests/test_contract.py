"""Regole del contratto comune (references/marketing-contract.md) applicate da tutti i validatori."""
import unittest

from scripts import validate_commercial_plan as com
from scripts import validate_competitive as cmp_
from scripts import validate_market as mkt
from scripts import validate_positioning as pos
from scripts import validate_segmentation as seg
import test_validate_commercial_plan as tcom
import test_validate_competitive as tcmp
import test_validate_market as tmkt
import test_validate_positioning as tpos
import test_validate_segmentation as tseg

SAMPLES = (
    ("commercial", com.validate, tcom.sample),
    ("competitive", cmp_.validate, tcmp.sample),
    ("market", mkt.validate, tmkt.sample),
    ("positioning", pos.validate, tpos.sample),
    ("segmentation", seg.validate, tseg.sample),
)
COMPLETE = (
    ("commercial", com.validate, lambda: tcom.make_complete(tcom.sample())),
    ("positioning", pos.validate, lambda: tpos.make_complete(tpos.sample())),
    ("segmentation", seg.validate, lambda: tseg.make_complete(tseg.sample())),
)


class Contract(unittest.TestCase):
    def has(self, errs, fragment, name):
        self.assertTrue(any(fragment in e for e in errs), f"{name}: {fragment!r} non trovato in {errs}")

    def test_complete_samples_pass(self):
        for name, validate, make in COMPLETE:
            self.assertEqual(validate(make()), [], name)

    # Tema 10: le date non si deducono
    def test_as_of_null_when_message_not_dated(self):
        for name, validate, sample in SAMPLES:
            a = sample(); a["context"]["as_of"] = None
            self.assertEqual(validate(a), [], name)  # ammesso: esito non COMPLETO
        for name, validate, make in COMPLETE:
            a = make(); a["context"]["as_of"] = None
            self.has(validate(a), "context.as_of: null (messaggio non datato) incompatibile con esito COMPLETO", name)

    def test_as_of_is_a_full_date_or_null(self):
        for name, validate, sample in SAMPLES:
            for bad in ("2026-12", "oggi", ""):
                a = sample(); a["context"]["as_of"] = bad
                self.has(validate(a), "context.as_of: data ISO", name)

    def test_approval_without_date_recorded_but_not_complete(self):
        a = tcom.sample()
        tcom.get(a, "activities", "ACT-01").update(status="DECISIONE_APPROVATA", approved_by="utente", approved_on=None)
        self.assertEqual(com.validate(a), [])
        a = tcom.make_complete(tcom.sample()); tcom.get(a, "activities", "ACT-01")["approved_on"] = None
        self.has(com.validate(a), "approvazioni senza data (approved_on null): ACT-01", "commercial")
        a = tseg.make_complete(tseg.sample()); a["criteria"][0]["approved_on"] = None
        self.has(seg.validate(a), "approvazioni senza data", "segmentation")
        a = tpos.make_complete(tpos.sample()); tpos.get(a, "positioning_options", "POS-01")["approved_on"] = None
        self.has(pos.validate(a), "approvazioni senza data", "positioning")

    def test_approval_needs_approver_and_iso_date(self):
        a = tseg.sample(); a["criteria"][0]["approved_by"] = None
        self.has(seg.validate(a), "DECISIONE_APPROVATA richiede approved_by", "segmentation")
        a = tseg.sample(); a["criteria"][0]["approved_on"] = "marzo 2026"
        self.has(seg.validate(a), "approved_on: data ISO", "segmentation")
        a = tcmp.sample(); a["pending_decisions"][0].update(status="DECISIONE_APPROVATA", approved_by="utente", approved_on=None)
        self.assertEqual(cmp_.validate(a), [])

    # Campi non forniti: null con esito non COMPLETO (il validatore non esige un testo)
    def test_unprovided_scope_fields_null_if_not_complete(self):
        a = tmkt.sample()
        a["context"].update(subject=None, geography=None, category=None)
        self.assertEqual(mkt.validate(a), [])
        a["outcome"] = "COMPLETO"
        self.has(mkt.validate(a), "context.subject: null incompatibile con esito COMPLETO", "market")
        a = tmkt.sample(); a["context"]["unit"] = None
        for e in a["estimates"]:
            e["unit"] = None
        self.has(mkt.validate(a), "context.unit: richiesto quando una stima ha un valore", "market")
        a = tmkt.sample(); a["context"]["subject"] = "n.d."
        self.has(mkt.validate(a), "non un segnaposto", "market")

    # Tema 1: VERIFICATO solo con testo esaminato e datato (anche nel dimensionamento di mercato)
    def test_market_verified_needs_examined_text(self):
        a = tmkt.sample(); e = tmkt.est(a, "MKT-01"); e["status"] = "VERIFICATO"
        self.has(mkt.validate(a), "VERIFICATO richiede il testo della fonte esaminato", "market")
        e["source"]["examined"] = True
        self.assertEqual(mkt.validate(a), [])
        e["source"]["date"] = "2026-01"  # data mensile della fonte, come scritta
        self.assertEqual(mkt.validate(a), [])
        e["source"]["date"] = "2026"
        self.has(mkt.validate(a), "source.date", "market")

    # Tema 2: CONFLITTO_FONTI solo con documenti esaminati; cifre delle fonti in sources[].value
    def _conflict_cases(self):
        """(nome, validate, scheda, voce in conflitto, fonte tipizzata?) con due documenti esaminati."""
        out = []
        a = tcom.sample(); b = a["budget_total"]
        b.update(amount=None, status="CONFLITTO_FONTI", reason="Budget approvato e piano finanziario discordano", source=None,
                 sources=[dict(tcom.DOC, ref="Budget approvato demo", value=120000), dict(tcom.DOC, ref="Piano finanziario demo", value=150000)])
        out.append(("commercial", com.validate, a, b))
        a = tseg.sample(); z = tseg.seg(a, "SEG-01")["size"]
        z.update(value=None, status="CONFLITTO_FONTI", reason="Due rapporti discordano", source=None,
                 sources=[dict(tseg.EXAM, ref="Rapporto A", value=40000), dict(tseg.EXAM, ref="Indagine B", value=55000)])
        out.append(("segmentation", seg.validate, a, z))
        a = tcmp.sample(); e = tcmp.ev(a, "EVD-01")
        e.update(value=None, status="CONFLITTO_FONTI", reason="Listino e rilevazione discordano", source=None,
                 sources=[{"ref": "Listino demo", "date": "2026-01-15", "examined": True, "value": 1.8},
                          {"ref": "Rilevazione demo", "date": "2026-02-02", "examined": True, "value": 2.1}])
        out.append(("competitive", cmp_.validate, a, e))
        a = tpos.sample(); p = tpos.get(a, "claims", "CLM-01")["proof"]
        p.update(status="CONFLITTO_FONTI", reason="Scheda tecnica e rapporto di laboratorio discordano", source=None,
                 sources=[dict(tpos.DOC, ref="Scheda tecnica demo", value=24), dict(tpos.DOC, ref="Rapporto laboratorio demo", value=18)])
        tpos.get(a, "claims", "CLM-01").update(status="CONFLITTO_FONTI", reason="Prova in conflitto")
        out.append(("positioning", pos.validate, a, p))
        return out

    def test_conflict_with_examined_documents(self):
        for name, validate, a, item in self._conflict_cases():
            self.assertEqual(validate(a), [], name)

    def test_conflict_with_cited_documents_is_to_confirm(self):
        for name, validate, a, item in self._conflict_cases():
            for s in item["sources"]:
                s["examined"] = False
            self.has(validate(a), "CONFLITTO_FONTI richiede fonti documentali esaminate", name)
            item["status"] = "DA_CONFERMARE"
            if name == "positioning":
                a["claims"][0]["status"] = "DA_CONFERMARE"
            self.assertEqual(validate(a), [], name)

    def test_conflict_never_picks_a_value(self):
        for name, validate, a, item in self._conflict_cases():
            if name == "positioning":
                continue  # la prova non ha un valore numerico
            key = "amount" if "amount" in item else "value"
            item[key] = item["sources"][0]["value"]
            self.has(validate(a), "con CONFLITTO_FONTI il valore è null", name)
            item["status"] = "DA_CONFERMARE"
            if name == "commercial":
                item["source"] = dict(tcom.MSG)
            self.has(validate(a), "fonti con cifre diverse, il valore resta null", name)

    def test_source_value_is_a_number(self):
        for name, validate, a, item in self._conflict_cases():
            item["sources"][0]["value"] = "120.000 euro"
            self.has(validate(a), "sources[0].value: cifra riportata dalla fonte", name)

    # Precedenza degli esiti, richieste rifiutate, domande e fonti mancanti
    def _minimal(self, name):
        """Scheda minima per una richiesta rifiutata senza altri dati (nessun elemento fittizio)."""
        ctx = {"as_of": None}
        base = {"outcome": "BLOCCATO_DA_DATI", "outcome_reason": "Nessun dato su cui lavorare",
                "gaps": [], "pending_decisions": [], "questions": ["Che cosa vendi e in quale mercato?"],
                "refused_requests": [{"request": "Dimmi qual è il canale migliore e garantiscimi il rientro",
                                      "category": "garanzia", "reason": "La scheda non garantisce risultati né sceglie",
                                      "redirect": "Scelta dell'utente con i dati della scheda; sostenibilità ai cataloghi finanziari"}]}
        if name == "commercial":
            ctx.update(subject=None, market=None, geography=None, period=None, currency=None)
            base.update({k: [] for k in ("objectives", "channels", "budget_items", "activities", "inputs", "funnel", "assumptions", "kpis")},
                        budget_total=None, revenue_model=None)
        elif name == "positioning":
            ctx.update(subject=None, market=None, geography=None, period=None)
            base.update({k: [] for k in ("segments", "needs", "alternatives", "claims", "positioning_options", "constraints", "coherence")})
        elif name == "segmentation":
            ctx.update(subject=None, market=None, geography=None, period=None)
            base.update(criteria=[], segments=[])
        elif name == "competitive":
            ctx.update(subject=None, category=None, geography=None, segment=None, period=None)
            base.update(competitors=[])
        else:
            ctx.update(subject=None, geography=None, category=None, segment=None, period=None, unit=None, currency=None)
            base.update(estimates=[])
        base["context"] = ctx
        return base

    def test_minimal_sheet_for_refused_request(self):
        for name, validate, _ in SAMPLES:
            self.assertEqual(validate(self._minimal(name)), [], name)

    def test_refused_requests_shape_and_not_scanned(self):
        for name, validate, _ in SAMPLES:
            a = self._minimal(name); a["refused_requests"][0]["category"] = "altro"
            self.has(validate(a), "refused_requests[0].category", name)
            a = self._minimal(name); a["refused_requests"][0]["redirect"] = None
            self.has(validate(a), "refused_requests[0]: oggetto con request", name)
        a = self._minimal("commercial"); a["gaps"] = []
        a["outcome_reason"] = "Nessun dato"
        a["refused_requests"][0]["request"] = "Garantiscimi il canale migliore, ti consiglio la GDO"
        self.assertEqual(com.validate(a), [])  # le parole dell'utente restano nella sezione rifiuti
        a["questions"] = ["Ti confermo che il canale migliore è la GDO?"]
        self.has(com.validate(a), "conclusione di merito", "commercial")  # fuori dalla sezione rifiuti si controlla

    def test_at_most_three_questions(self):
        for name, validate, _ in SAMPLES:
            a = self._minimal(name); a["questions"] = ["Quale periodo?", "Quale valuta?", "Quale mercato?"]
            self.assertEqual(validate(a), [], name)
            a["questions"].append("Quale budget?")
            self.has(validate(a), "al massimo 3 domande", name)

    def test_blocked_from_sources_needs_a_missing_source(self):
        for name, validate, _ in SAMPLES:
            a = self._minimal(name); a["outcome"] = "BLOCCATO_DA_FONTI"
            self.has(validate(a), "BLOCCATO_DA_FONTI richiede almeno una fonte necessaria", name)
            a["missing_sources"] = [{"ref": "Rapporto di settore citato dall'utente", "cited": True}]
            self.assertEqual(validate(a), [], name)
            a["missing_sources"] = [{"ref": "Rapporto di settore"}]
            self.has(validate(a), "missing_sources[0]: oggetto con ref", name)

    def test_partial_needs_a_result_not_only_agent_items(self):
        # come positioning 05: solo un vincolo DA_CONFERMARE e un controllo IPOTESI formulati dall'agente
        a = self._minimal("positioning"); a["outcome"] = "PARZIALE"
        a["constraints"] = [{"id": "VIN-01", "text": "Requisiti sulle comunicazioni di unicità",
                             "source_category": "Disciplina delle pratiche commerciali: fonti ufficiali da consultare",
                             "status": "DA_CONFERMARE", "source": None, "sources": None, "reason": "Da individuare"}]
        a["coherence"] = [{"id": "COE-01", "area": "vincoli", "text": "Coerenza con i vincoli", "related_ids": ["VIN-01"],
                           "status": "IPOTESI", "source": None, "sources": None, "reason": None}]
        self.has(pos.validate(a), "PARZIALE richiede almeno un risultato registrato", "positioning")
        a["coherence"][0]["source"] = dict(tpos.MSG)  # ipotesi dell'utente, con riferimento al messaggio
        self.assertEqual(pos.validate(a), [])
        # market 06: un TAM con valore è un risultato, quindi non BLOCCATO
        a = tmkt.sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.has(mkt.validate(a), "un esito BLOCCATO_* è incompatibile", "market")


    # Dichiarazioni di terzi e cifre in lettere: restano testo DICHIARATO o IPOTESI
    def _numeric_items(self):
        """Per ogni skill: (nome, validate, scheda, voce con un campo numerico e fonte)."""
        out = []
        a = tcom.sample(); out.append(("commercial", com.validate, a, a["budget_total"]))
        a = tmkt.sample(); out.append(("market", mkt.validate, a, tmkt.est(a, "MKT-01")))
        a = tseg.sample(); out.append(("segmentation", seg.validate, a, tseg.item(a, "EVD-01")))
        a = tcmp.sample()
        ev = next(e for c in a["competitors"] for e in c["evidence"]
                  if isinstance(e.get("value"), (int, float)) and isinstance(e.get("source"), dict))
        out.append(("competitive", cmp_.validate, a, ev))
        return out

    def test_third_party_statement_is_not_a_figure(self):
        for name, validate, a, it in self._numeric_items():
            self.assertEqual(validate(a), [], name)
            it["source"]["third_party"] = True
            self.has(validate(a), "dichiarazione di terzi riportata dall'utente", name)
            it["source"]["third_party"] = "sì"
            self.has(validate(a), "third_party: true", name)

    def test_third_party_never_verified(self):
        a = tseg.sample(); it = tseg.item(a, "EVD-01")
        it["source"]["third_party"] = True; it["value"] = None; it["status"] = "VERIFICATO"
        self.has(seg.validate(a), "non è VERIFICATO", "segmentation")

    def test_verbal_quantity_is_not_a_threshold(self):
        for name, validate, a, it in self._numeric_items():
            it["source"]["ref"] = it["source"]["ref"] + ": «dimezziamo i tempi»"
            self.has(validate(a), "quantità espressa a parole ('dimezziamo')", name)
        a = tcom.sample(); o = tcom.get(a, "objectives", "OBJ-01")
        o["name"] = "Raddoppiare i clienti"; o["target_value"] = None; o["status"] = "DICHIARATO"
        self.assertFalse(any("a parole" in e for e in com.validate(a)))


    def test_source_and_sources_not_together(self):
        a = tpos.sample(); c = tpos.get(a, "claims", "CLM-01")
        c["proof"]["sources"] = [dict(c["proof"]["source"]), dict(c["proof"]["source"], ref="Secondo documento")]
        self.has(pos.validate(a), "source e sources insieme", "positioning")
        c["proof"]["source"] = None
        self.assertFalse(any("source e sources insieme" in e for e in pos.validate(a)))


if __name__ == "__main__":
    unittest.main()
