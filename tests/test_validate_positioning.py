import copy
import json
import pathlib
import unittest

from scripts.validate_positioning import validate, STATUSES

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "marketing-positioning-strategist" / "references" / "example-positioning.json"
MSG = {"ref": "Messaggio dell'utente del 2026-03-01", "type": "dichiarazione_utente", "date": "2026-03-01", "examined": False}
DOC = {"ref": "Scheda tecnica demo", "type": "documento", "date": "2026-01-20", "examined": True}


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def get(doc, key, i):
    return next(x for x in doc[key] if x["id"] == i)


def make_complete(a):
    a["outcome"] = "COMPLETO"; a["outcome_reason"] = None
    a["context"]["period"] = "2027"
    a["segments"] = [get(a, "segments", "SEG-01")]
    a["needs"] = [get(a, "needs", "NEC-01")]
    a["alternatives"] = [get(a, "alternatives", "ALT-01")]
    a["claims"] = [get(a, "claims", "CLM-01")]
    o1 = get(a, "positioning_options", "POS-01")
    o1.update(claim_ids=["CLM-01"], constraint_ids=[], status="DECISIONE_APPROVATA", approved_by="utente", approved_on="2026-03-01")
    o1["message_tests"][0]["claim_id"] = "CLM-01"
    o2 = copy.deepcopy(o1)
    o2.update(id="POS-02", status="NON_APPLICABILE", reason="Scartata dall'utente", message_tests=[])
    o2.pop("approved_by"); o2.pop("approved_on")
    a["positioning_options"] = [o1, o2]
    a["constraints"] = []
    def coe(i, area, st, reason=None):
        return {"id": i, "area": area, "text": f"Coerenza con {area}", "related_ids": ["CLM-01"], "status": st,
                "source": MSG if st == "DICHIARATO" else None, "sources": None, "reason": reason}
    a["coherence"] = [coe("COE-01", "prodotto", "DICHIARATO"), coe("COE-02", "prezzo", "DICHIARATO"),
                      coe("COE-03", "canali", "NON_APPLICABILE", "Un solo canale, nessun confronto")]
    a["gaps"] = []; a["pending_decisions"] = []
    return a


class ValidatePositioning(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_complete_passes(self):
        self.assertEqual(validate(make_complete(sample())), [])

    def test_status_outside_vocabulary_lists_allowed(self):
        a = sample(); get(a, "segments", "SEG-01")["status"] = "CONFERMATO"
        msg = next(e for e in validate(a) if "fuori dal vocabolario" in e)
        for s in STATUSES:
            self.assertIn(s, msg)

    def test_verified_needs_examined_document(self):
        a = sample(); get(a, "claims", "CLM-01")["proof"]["source"]["examined"] = False
        self.bad(a, "VERIFICATO richiede fonte documentale esaminata")
        a = sample(); get(a, "claims", "CLM-01")["proof"]["source"]["date"] = None
        self.bad(a, "VERIFICATO richiede fonte documentale esaminata")
        a = sample(); get(a, "claims", "CLM-01")["proof"]["source"] = dict(MSG)
        self.bad(a, "VERIFICATO richiede fonte documentale esaminata")
        a = sample(); get(a, "claims", "CLM-01")["proof"]["source"]["examined"] = True
        self.assertEqual(validate(a), [])
        a = sample(); s = dict(MSG); s["examined"] = True
        get(a, "segments", "SEG-01")["source"] = s
        self.bad(a, "non è mai esaminata")
        a = sample(); get(a, "claims", "CLM-01")["proof"]["source"]["date"] = "2027-01-01"
        self.bad(a, "successiva alla data di riferimento")

    def test_declared_needs_reference(self):
        a = sample(); get(a, "needs", "NEC-01")["source"]["ref"] = ""
        self.bad(a, "riferimento alla fonte richiesto")
        a = sample(); get(a, "needs", "NEC-01")["source"] = None
        self.bad(a, "riferimento alla fonte richiesto")
        a = sample(); get(a, "needs", "NEC-01")["source"] = dict(MSG)
        self.assertEqual(validate(a), [])

    def test_conflict_needs_two_distinct_examined_documents(self):
        a = sample()
        p = get(a, "claims", "CLM-03")["proof"]
        d2 = {"ref": "Rapporto laboratorio demo", "type": "documento", "date": "2025-11", "examined": True}
        d1 = {"ref": "Scheda tecnica demo", "type": "documento", "date": "2025-09", "examined": True}
        p.update(status="CONFLITTO_FONTI", source=None, sources=[d1, d2], description=None, reason="Durata di conservazione discordante")
        get(a, "claims", "CLM-03").update(status="CONFLITTO_FONTI", reason="Prova discordante")
        self.assertEqual(validate(a), [])
        p["sources"] = [d1]
        self.bad(a, "almeno due fonti documentali distinte")
        p["sources"] = [d1, dict(MSG)]
        self.bad(a, "almeno due fonti documentali distinte")
        p["sources"] = [d1, dict(d1)]
        self.bad(a, "fonti distinte")
        p["sources"] = [d1, dict(d2, examined=False)]
        self.bad(a, "fonti documentali esaminate")
        p["sources"] = [d1, d2]; p["reason"] = None
        self.bad(a, "richiesto per CONFLITTO_FONTI")

    def test_claim_needs_proof(self):
        a = sample(); get(a, "claims", "CLM-02")["status"] = "VERIFICATO"
        self.bad(a, "richiede una prova in stato VERIFICATO")
        a = sample(); get(a, "claims", "CLM-02")["status"] = "DICHIARATO"
        self.bad(a, "richiede una prova VERIFICATO o DICHIARATO")
        a = sample(); get(a, "claims", "CLM-02").update(status="DECISIONE_APPROVATA", approved_by="utente", approved_on="2026-03-01")
        self.bad(a, "non approvare affermazioni non dimostrate")
        a = sample(); get(a, "claims", "CLM-03")["status"] = "VERIFICATO"
        self.bad(a, "richiede una prova in stato VERIFICATO")
        a = sample(); get(a, "claims", "CLM-02")["status"] = "PROPOSTA"
        self.assertEqual(validate(a), [])

    def test_proof_declared_needs_kind_and_description(self):
        a = sample(); p = get(a, "claims", "CLM-03")["proof"]; p["kind"] = "nessuna"
        self.bad(a, "richiede un tipo diverso da nessuna")
        a = sample(); p = get(a, "claims", "CLM-03")["proof"]; p["description"] = None
        self.bad(a, "richiede un tipo diverso da nessuna")
        a = sample(); get(a, "claims", "CLM-03")["proof"]["kind"] = "prova"
        self.bad(a, "proof.kind")

    def test_absolute_claim_only_as_message_to_test(self):
        a = sample(); get(a, "claims", "CLM-02")["benefit"] = "Il prodotto è il leader della qualità"
        self.assertEqual(validate(a), [])
        a = sample(); c = get(a, "claims", "CLM-03"); c["benefit"] = "Siamo l'unico produttore con questa filiera"
        self.bad(a, "affermazione assoluta o comparativa")
        a = sample(); c = get(a, "claims", "CLM-01"); c["benefit"] = "Il prodotto è l'unico pronto all'uso"
        self.assertEqual(validate(a), [])

    def test_differentiator_needs_alternative(self):
        a = sample(); get(a, "claims", "CLM-02")["alternative_ids"] = []
        self.bad(a, "differenziatore è sempre rispetto")
        a = sample(); get(a, "claims", "CLM-02")["alternative_ids"] = ["ALT-99"]
        self.bad(a, "non è un'alternativa dichiarata")
        a = sample(); get(a, "claims", "CLM-02")["differentiator"] = None; get(a, "claims", "CLM-02")["alternative_ids"] = []
        self.assertEqual(validate(a), [])

    def test_references_exist(self):
        a = sample(); get(a, "needs", "NEC-01")["segment_id"] = "SEG-99"
        self.bad(a, "non è un segmento dichiarato")
        a = sample(); get(a, "claims", "CLM-01")["need_id"] = "NEC-02"
        self.bad(a, "appartiene a un altro segmento")
        a = sample(); get(a, "claims", "CLM-01")["need_id"] = "NEC-99"
        self.bad(a, "non è un bisogno dichiarato")
        a = sample(); get(a, "positioning_options", "POS-01")["claim_ids"] = ["CLM-99"]
        self.bad(a, "non è un'affermazione dichiarata")
        a = sample(); get(a, "positioning_options", "POS-01")["claim_ids"] = ["CLM-04"]
        self.bad(a, "riguarda un altro segmento")
        a = sample(); get(a, "positioning_options", "POS-01")["constraint_ids"] = ["VIN-99"]
        self.bad(a, "non è un vincolo dichiarato")
        a = sample(); get(a, "positioning_options", "POS-01")["message_tests"][0]["claim_id"] = "CLM-99"
        self.bad(a, "non è un'affermazione dichiarata")
        a = sample(); get(a, "coherence", "COE-01")["related_ids"] = ["XXX-01"]
        self.bad(a, "non esiste nella scheda")
        a = sample(); a["claims"][1]["id"] = "CLM-01"
        self.bad(a, "id duplicato")

    def test_options_need_tradeoffs_and_no_recommendation(self):
        a = sample(); get(a, "positioning_options", "POS-01")["tradeoffs"] = []
        self.bad(a, "tradeoffs")
        a = sample(); get(a, "positioning_options", "POS-01")["recommended"] = True
        self.bad(a, "non raccomanda né sceglie")
        a = sample(); get(a, "positioning_options", "POS-02")["score"] = 8
        self.bad(a, "nessun punteggio")
        a = sample(); get(a, "positioning_options", "POS-01")["status"] = "VERIFICATO"
        self.bad(a, "non ammesso per un'opzione")
        a = sample(); get(a, "positioning_options", "POS-01").update(status="DECISIONE_APPROVATA")
        self.bad(a, "approved_by")
        a = sample(); get(a, "positioning_options", "POS-01")["claim_ids"] = []
        self.bad(a, "claim_ids")

    def test_merit_and_conformity_text_rejected(self):
        for text in ("Il posizionamento migliore per le famiglie", "Risultato garantito dal primo mese",
                     "Consigliamo questa opzione", "Prodotto conforme alla normativa", "Etichetta a norma"):
            a = sample(); get(a, "positioning_options", "POS-01")["statement"] = text
            self.bad(a, "non ammessa")
        a = sample(); get(a, "positioning_options", "POS-01")["statement"] = "Garanzia di due anni sul prodotto"
        self.assertEqual(validate(a), [])
        a = sample(); get(a, "constraints", "VIN-01")["compliance_attested"] = True
        self.bad(a, "nessuna attestazione di conformità")
        a = sample(); a["outcome_reason"] += ". L'utente chiede una garanzia: non fornita"
        self.assertEqual(validate(a), [])

    def test_message_test_threshold_only_from_user(self):
        a = sample(); t = get(a, "positioning_options", "POS-01")["message_tests"][0]
        t.update(threshold=60, unit="percentuale")
        self.bad(a, "soglia è ammessa solo se indicata dall'utente")
        t.update(status="DICHIARATO", source=dict(MSG))
        self.assertEqual(validate(a), [])
        t["unit"] = None
        self.bad(a, "unità richiesta con una soglia")
        t.update(unit="percentuale", threshold=0)
        self.bad(a, "numero > 0 oppure null")
        t.update(threshold=60, source=None)
        self.bad(a, "riferimento alla fonte richiesto")

    def test_placeholders_rejected_only_when_whole_value(self):
        for ph in ("n.d.", "Non indicato", "N/A", "da definire", "-", "TBD", "unknown"):
            a = sample(); a["context"].update(subject=ph, market=ph, geography=ph, period=ph)
            self.bad(a, "context.subject")
            self.bad(a, "context.geography: testo oppure null")
            self.bad(a, "context.period: testo oppure null")
            a = sample(); get(a, "needs", "NEC-01")["text"] = ph
            self.bad(a, "segnaposto")
            a = sample(); get(a, "claims", "CLM-01")["benefit"] = ph
            self.bad(a, "segnaposto")
            a = sample(); a["gaps"] = [ph]
            self.bad(a, "gaps")
        a = sample(); get(a, "needs", "NEC-01")["text"] = "Costo n.d. del trasporto"
        self.assertEqual(validate(a), [])
        a = sample(); get(a, "needs", "NEC-01")["text"] = "Pasti rapidi"
        self.assertEqual(validate(a), [])

    def test_missing_needs_reason_and_not_applicable_reason(self):
        a = sample(); get(a, "coherence", "COE-02")["reason"] = None
        self.bad(a, "motivo richiesto per MANCANTE")
        a = make_complete(sample()); get(a, "coherence", "COE-03")["reason"] = None
        self.bad(a, "motivo richiesto per NON_APPLICABILE")
        a = make_complete(sample()); get(a, "positioning_options", "POS-02")["reason"] = None
        self.bad(a, "motivo richiesto per NON_APPLICABILE")

    def test_constraints_need_source_category_and_no_invented_norms(self):
        a = sample(); get(a, "constraints", "VIN-01")["source_category"] = None
        self.bad(a, "categoria di fonte ufficiale")
        a = sample(); get(a, "constraints", "VIN-01")["status"] = "IPOTESI"
        self.bad(a, "non ammesso per questo elemento")
        a = sample(); get(a, "coherence", "COE-01")["area"] = "marketing"
        self.bad(a, "area")

    def test_outcome_rules(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "outcome_reason")
        a = sample(); a["outcome"] = "FATTO"
        self.bad(a, "outcome: uno tra")
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "richiede schede vuote")
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "incompatibile con dati VERIFICATI")
        a = sample()
        for k in ("segments", "needs", "alternatives", "claims", "positioning_options", "constraints", "coherence"):
            a[k] = []
        a["context"].update(subject=None, market=None); a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "almeno un elemento registrato")
        a = sample(); a["context"].update(subject=None)
        self.assertEqual(validate(a), [])  # campo non fornito: null con esito non COMPLETO

    def test_complete_requires_everything(self):
        a = make_complete(sample()); a["context"]["period"] = None
        self.bad(a, "perimetro ignoto")
        a = make_complete(sample()); a["context"]["geography"] = None
        self.bad(a, "perimetro ignoto")
        a = make_complete(sample()); a["context"]["subject"] = None
        self.bad(a, "context.subject")
        a = make_complete(sample()); get(a, "needs", "NEC-01")["status"] = "IPOTESI"
        self.bad(a, "COMPLETO richiede per i dati essenziali")
        a = make_complete(sample()); get(a, "alternatives", "ALT-01")["status"] = "MANCANTE"; get(a, "alternatives", "ALT-01")["reason"] = "x"
        self.bad(a, "incompatibile con dati MANCANTE")
        a = make_complete(sample()); get(a, "segments", "SEG-01")["source"].update(type="documento", ref="Rapporto demo", examined=False)
        self.bad(a, "documenti citati e non esaminati")
        a = make_complete(sample()); get(a, "positioning_options", "POS-02")["status"] = "PROPOSTA"
        self.bad(a, "COMPLETO richiede per i dati essenziali")
        a = make_complete(sample()); a["positioning_options"] = a["positioning_options"][:1]
        self.bad(a, "almeno due opzioni")
        a = make_complete(sample()); get(a, "positioning_options", "POS-01").update(status="NON_APPLICABILE", reason="x")
        self.bad(a, "un'opzione DECISIONE_APPROVATA")
        a = make_complete(sample()); a["coherence"] = a["coherence"][:2]
        self.bad(a, "area canali")
        a = make_complete(sample()); a["claims"] = []
        self.bad(a, "almeno un segmento")
        a = make_complete(sample()); c = get(a, "claims", "CLM-01")
        c["proof"]["status"] = "DICHIARATO"; c["proof"]["source"] = dict(MSG); c["status"] = "DICHIARATO"
        self.bad(a, "una prova in stato VERIFICATO")

    def test_gaps_and_decisions_shape(self):
        a = sample(); a["pending_decisions"] = [{"id": "X", "text": "t", "status": "DA_CONFERMARE"}]
        self.bad(a, "pending_decisions")
        a = sample(); a["pending_decisions"][0]["status"] = "APERTA"
        self.bad(a, "fuori dal vocabolario")
        a = sample(); del a["gaps"]
        self.bad(a, "gaps: elenco richiesto")

    def test_root_must_be_object(self):
        self.assertEqual(validate([]), ["radice: deve essere un oggetto"])


if __name__ == "__main__":
    unittest.main()
