#!/usr/bin/env python3
"""Valida una scheda di posizionamento (segmento, bisogno, beneficio, differenziatore, prova).

Controlla forma e coerenza di segmenti, bisogni, alternative del cliente, affermazioni con prova,
opzioni di posizionamento con compromessi, test dei messaggi, vincoli e coerenza con prodotto,
prezzo e canali; non valuta la qualità del posizionamento.
Regole: stati del vocabolario comune, VERIFICATO solo con documento esaminato e datato, DICHIARATO
con riferimento (messaggio e data o documento), CONFLITTO_FONTI con almeno due documenti esaminati
e distinti, ogni affermazione con la sua prova (altrimenti IPOTESI o PROPOSTA), affermazioni assolute
o comparative solo come messaggio da testare o con prova in stato VERIFICATO, differenziatore sempre rispetto
ad alternative dichiarate, riferimenti (id) esistenti, nessuna opzione raccomandata né punteggio,
nessuna attestazione di conformità, dato mancante null (mai segnaposto), COMPLETO incompatibile con
perimetro o soggetto ignoto, dati mancanti o da confermare, affermazioni senza prova verificata
e documenti non esaminati.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marketing_common import *  # noqa: E402,F401,F403
from marketing_common import _iso, _text, _real_text, _num, _walk, _id, _gaps_and_decisions, _context, _outcome, _run, _any_examined, _status_and_sources, _pdate, _bounds  # noqa: E402,F401
from marketing_common import common_sections, check_outcome_precedence, cited_unexamined, check_approvals  # noqa: E402

SEG_RE = re.compile(r"^SEG-\d{2,}$")
NEC_RE = re.compile(r"^NEC-\d{2,}$")
ALT_RE = re.compile(r"^ALT-\d{2,}$")
CLM_RE = re.compile(r"^CLM-\d{2,}$")
EVD_RE = re.compile(r"^EVD-\d{2,}$")
POS_RE = re.compile(r"^POS-\d{2,}$")
TST_RE = re.compile(r"^TST-\d{2,}$")
VIN_RE = re.compile(r"^VIN-\d{2,}$")
COE_RE = re.compile(r"^COE-\d{2,}$")
FAT_RE = re.compile(r"^FAT-\d{2,}$")
ALT_KINDS = ("concorrente_diretto", "sostituto", "status_quo", "soluzione_interna")
PROOF_KINDS = ("dato_misurato", "test", "testimonianza", "certificazione", "documento", "nessuna")
COHERENCE_AREAS = ("prodotto", "prezzo", "canali", "vincoli")
COMPLETE_OK = ("VERIFICATO", "DICHIARATO", "NON_APPLICABILE", "DECISIONE_APPROVATA")
OPTION_STATUSES = ("PROPOSTA", "IPOTESI", "DA_CONFERMARE", "DECISIONE_APPROVATA", "NON_APPLICABILE")
CLAIM_UNTESTED = ("IPOTESI", "PROPOSTA", "DA_CONFERMARE")
TEST_STATUSES = ("PROPOSTA", "IPOTESI", "DA_CONFERMARE", "DICHIARATO", "DECISIONE_APPROVATA", "NON_APPLICABILE")
CONSTRAINT_STATUSES = ("VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "MANCANTE", "NON_APPLICABILE")
COHERENCE_STATUSES = ("VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "MANCANTE", "IPOTESI", "NON_APPLICABILE")
CLAIM_KEYS = ("benefit", "differentiator")
ABSOLUTE_RE = re.compile(
    r"\b(?:unico|unica|unici|uniche|migliore|migliori|miglior|numero\s+uno|leader|il\s+primo|la\s+prima|"
    r"il\s+solo|la\s+sola|sempre|mai|il\s+più|la\s+più|senza\s+rivali|nessun\s+altro)\b",
    re.IGNORECASE,
)
COMPARATIVE_RE = re.compile(
    r"\b(?:più|meno|superiore|superiori|inferiore|inferiori|rispetto\s+a(?:l|lla|lle|i|gli)?|"
    r"meglio|peggio|maggiore|minore)\b",
    re.IGNORECASE,
)
VALUE_STATUSES = ("VERIFICATO", "DICHIARATO", "IPOTESI", "DECISIONE_APPROVATA")


def _absolute_or_comparative(text):
    m = ABSOLUTE_RE.search(text) or COMPARATIVE_RE.search(text)
    return m.group(0) if m else None


FORBIDDEN = {}
for _k in ("punteggio", "score", "ranking", "rank", "vincitore", "winner", "migliore"):
    FORBIDDEN[_k] = "nessun punteggio, classifica o vincitore"
for _k in ("raccomandata", "recommended", "preferred", "preferita", "scelta_consigliata", "chosen",
           "selected_option", "opzione_consigliata"):
    FORBIDDEN[_k] = "la scheda non raccomanda né sceglie un'opzione: la scelta resta all'utente (DECISIONE_APPROVATA)"
for _k in ("previsione_garantita", "guaranteed_forecast", "ricavi_garantiti", "ricavi_attesi", "expected_revenue"):
    FORBIDDEN[_k] = "nessuna promessa di risultati"
for _k in ("conformita", "conforme", "compliant", "compliance", "attestazione_conformita", "compliance_attested"):
    FORBIDDEN[_k] = "nessuna attestazione di conformità"


def _entity(obj, tag, rx, example, seen, errors, as_of, allowed=None):
    if not isinstance(obj, dict):
        errors.append(f"{tag}: deve essere un oggetto")
        return None, None
    i = _id(obj, rx, tag, seen, errors, example)
    status, _ = _status_and_sources(obj, tag, as_of, errors, allowed)
    return i, status


def _simple_list(doc, key, errors):
    v = doc.get(key)
    if not isinstance(v, list):
        errors.append(f"{key}: elenco richiesto (anche vuoto)")
        return []
    return v


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors, FORBIDDEN, claim_keys=CLAIM_KEYS)
    outcome = doc.get("outcome")
    complete = outcome == "COMPLETO"
    blocked = outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
    ctx = _context(doc, errors, complete, _any_examined(doc))
    as_of = ctx.get("as_of")
    unknown_scope = False
    for f in ("geography", "period"):
        v = ctx.get(f)
        if v is None:
            unknown_scope = True
        elif not _real_text(v):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    if unknown_scope and complete:
        errors.append("context: geography o period null (perimetro ignoto) incompatibile con esito COMPLETO")
    _outcome(doc, errors)

    segments, needs = _simple_list(doc, "segments", errors), _simple_list(doc, "needs", errors)
    alts, claims = _simple_list(doc, "alternatives", errors), _simple_list(doc, "claims", errors)
    options = _simple_list(doc, "positioning_options", errors)
    constraints, coherence = _simple_list(doc, "constraints", errors), _simple_list(doc, "coherence", errors)
    facts = _simple_list(doc, "product_facts", errors) if "product_facts" in doc else []
    registered = any((segments, needs, alts, claims, options, constraints, coherence, facts))
    if not blocked and not registered:
        errors.append("segments: almeno un elemento registrato richiesto (schede vuote solo con esito BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI)")

    tr = Track(COMPLETE_OK)
    seen = set()
    seg_ids, need_seg, alt_ids, claim_seg, vin_ids = set(), {}, set(), {}, set()
    claim_proof = {}

    for n, s in enumerate(segments):
        tag = s.get("id") if isinstance(s, dict) and isinstance(s.get("id"), str) else f"segments[{n}]"
        i, st = _entity(s, tag, SEG_RE, "SEG-nn (es. SEG-01)", seen, errors, as_of)
        if not isinstance(s, dict):
            continue
        if not _real_text(s.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        if i:
            seg_ids.add(i)
        tr.add(tag, s, st)
    for n, e in enumerate(needs):
        tag = e.get("id") if isinstance(e, dict) and isinstance(e.get("id"), str) else f"needs[{n}]"
        i, st = _entity(e, tag, NEC_RE, "NEC-nn (es. NEC-01)", seen, errors, as_of)
        if not isinstance(e, dict):
            continue
        if not _real_text(e.get("text")):
            errors.append(f"{tag}.text: testo non vuoto richiesto (mai un segnaposto)")
        if e.get("segment_id") not in seg_ids:
            errors.append(f"{tag}.segment_id: {e.get('segment_id')!r} non è un segmento dichiarato in segments")
        if i:
            need_seg[i] = e.get("segment_id")
        tr.add(tag, e, st)
    for n, a in enumerate(alts):
        tag = a.get("id") if isinstance(a, dict) and isinstance(a.get("id"), str) else f"alternatives[{n}]"
        i, st = _entity(a, tag, ALT_RE, "ALT-nn (es. ALT-01)", seen, errors, as_of)
        if not isinstance(a, dict):
            continue
        if not _real_text(a.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        if a.get("kind") not in ALT_KINDS:
            errors.append(f"{tag}.kind: uno tra {', '.join(ALT_KINDS)}")
        if i:
            alt_ids.add(i)
        tr.add(tag, a, st)

    fat_ids = set()
    for n, f in enumerate(facts):
        tag = f.get("id") if isinstance(f, dict) and isinstance(f.get("id"), str) else f"product_facts[{n}]"
        i, st = _entity(f, tag, FAT_RE, "FAT-nn (es. FAT-01)", seen, errors, as_of)
        if not isinstance(f, dict):
            continue
        if not _real_text(f.get("name")):
            errors.append(f"{tag}.name: che cosa descrive il dato di prodotto (testo, le cifre nel campo value)")
        v = f.get("value")
        if v is not None:
            if not _num(v) or v <= 0:
                errors.append(f"{tag}.value: numero > 0 oppure null (il dato mancante non è 0)")
            elif st not in VALUE_STATUSES:
                errors.append(f"{tag}: un valore numerico solo con stato VERIFICATO, DICHIARATO, IPOTESI o DECISIONE_APPROVATA (con CONFLITTO_FONTI il valore è null)")
            if not _real_text(f.get("unit")):
                errors.append(f"{tag}.unit: unità richiesta per un valore numerico")
        if complete and v is not None and st != "VERIFICATO":
            errors.append(f"{tag}: COMPLETO richiede VERIFICATO per un dato di prodotto con valore; {st} non basta")
        if i:
            fat_ids.add(i)
        tr.add(tag, f, st)

    for n, v in enumerate(constraints):
        tag = v.get("id") if isinstance(v, dict) and isinstance(v.get("id"), str) else f"constraints[{n}]"
        i, st = _entity(v, tag, VIN_RE, "VIN-nn (es. VIN-01)", seen, errors, as_of, CONSTRAINT_STATUSES)
        if not isinstance(v, dict):
            continue
        for f in ("text", "source_category"):
            if not _real_text(v.get(f)):
                errors.append(f"{tag}.{f}: testo non vuoto richiesto (la categoria di fonte ufficiale da consultare, non una norma inventata)")
        if i:
            vin_ids.add(i)
        tr.add(tag, v, st)

    for n, c in enumerate(claims):
        tag = c.get("id") if isinstance(c, dict) and isinstance(c.get("id"), str) else f"claims[{n}]"
        if not isinstance(c, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        i = _id(c, CLM_RE, tag, seen, errors, "CLM-nn (es. CLM-01)")
        if i:
            claim_seg[i] = c.get("segment_id")
        st = c.get("status")
        if st not in STATUSES:
            errors.append(f"{tag}.status: {st!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
        # un'affermazione dell'utente ancora da collegare (IPOTESI o PROPOSTA) può avere segmento e bisogno null,
        # con esito non COMPLETO: si registra invece di perderla
        unlinked_ok = st in ("IPOTESI", "PROPOSTA") and not complete
        nid = c.get("need_id")
        if c.get("segment_id") is None and unlinked_ok:
            pass
        elif c.get("segment_id") not in seg_ids:
            errors.append(f"{tag}.segment_id: {c.get('segment_id')!r} non è un segmento dichiarato in segments (null ammesso solo per IPOTESI o PROPOSTA con esito non COMPLETO)")
        if nid is None and unlinked_ok:
            pass
        elif nid not in need_seg:
            errors.append(f"{tag}.need_id: {nid!r} non è un bisogno dichiarato in needs (null ammesso solo per IPOTESI o PROPOSTA con esito non COMPLETO)")
        elif need_seg[nid] != c.get("segment_id"):
            errors.append(f"{tag}.need_id: il bisogno {nid} appartiene a un altro segmento")
        if not _real_text(c.get("benefit")):
            errors.append(f"{tag}.benefit: testo non vuoto richiesto (mai un segnaposto)")
        diff = c.get("differentiator")
        if diff is not None and not _real_text(diff):
            errors.append(f"{tag}.differentiator: testo oppure null (mai un segnaposto)")
        aids = c.get("alternative_ids")
        if not isinstance(aids, list):
            errors.append(f"{tag}.alternative_ids: elenco di ALT-nn (anche vuoto)")
            aids = []
        for a in aids:
            if a not in alt_ids:
                errors.append(f"{tag}.alternative_ids: {a!r} non è un'alternativa dichiarata in alternatives")
        if diff is not None and not aids:
            errors.append(f"{tag}.alternative_ids: un differenziatore è sempre rispetto ad almeno un'alternativa dichiarata")
        proof = c.get("proof")
        pst = None
        if proof is not None:
            if not isinstance(proof, dict):
                errors.append(f"{tag}.proof: oggetto oppure null")
            else:
                ptag = f"{tag}.proof"
                _id(proof, EVD_RE, ptag, seen, errors, "EVD-nn (es. EVD-01)")
                pst, _ = _status_and_sources(proof, ptag, as_of, errors)
                if proof.get("kind") not in PROOF_KINDS:
                    errors.append(f"{ptag}.kind: uno tra {', '.join(PROOF_KINDS)}")
                if proof.get("description") is not None and not _real_text(proof.get("description")):
                    errors.append(f"{ptag}.description: testo oppure null (mai un segnaposto)")
                if pst in ("VERIFICATO", "DICHIARATO") and (proof.get("kind") == "nessuna" or not _real_text(proof.get("description"))):
                    errors.append(f"{ptag}: una prova {pst} richiede un tipo diverso da nessuna e una descrizione")
                tr.add(ptag, proof, pst)
        if st in ("VERIFICATO",) and pst != "VERIFICATO":
            errors.append(f"{tag}: affermazione VERIFICATO richiede una prova in stato VERIFICATO (documento esaminato e datato); senza prova usare IPOTESI o PROPOSTA")
        if st in ("DICHIARATO", "DECISIONE_APPROVATA") and pst not in ("VERIFICATO", "DICHIARATO"):
            errors.append(f"{tag}: affermazione {st} richiede una prova VERIFICATO o DICHIARATO; senza prova resta IPOTESI o PROPOSTA (non approvare affermazioni non dimostrate)")
        if st == "CONFLITTO_FONTI" and pst != "CONFLITTO_FONTI":
            errors.append(f"{tag}: CONFLITTO_FONTI sull'affermazione richiede una prova in CONFLITTO_FONTI")
        if st in ("MANCANTE", "NON_VERIFICABILE", "NON_APPLICABILE", "CONFLITTO_FONTI") and not _text(c.get("reason")):
            errors.append(f"{tag}.reason: motivo richiesto per {st}")
        words = " ".join(x for x in (c.get("benefit"), diff) if isinstance(x, str))
        hit = _absolute_or_comparative(words)
        if hit and st not in CLAIM_UNTESTED and pst != "VERIFICATO":
            errors.append(f"{tag}: affermazione assoluta o comparativa ({hit!r}) solo come messaggio da testare (IPOTESI, PROPOSTA, DA_CONFERMARE) o con prova in stato VERIFICATO")
        if i:
            claim_proof[i] = pst
        tr.add(tag, {k: v for k, v in c.items() if k not in ("source", "sources")}, st)

    for n, o in enumerate(options):
        tag = o.get("id") if isinstance(o, dict) and isinstance(o.get("id"), str) else f"positioning_options[{n}]"
        if not isinstance(o, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        _id(o, POS_RE, tag, seen, errors, "POS-nn (es. POS-01)")
        st = o.get("status")
        if st not in OPTION_STATUSES:
            errors.append(f"{tag}.status: {st!r} non ammesso per un'opzione; stati ammessi: {', '.join(OPTION_STATUSES)}")
        if st == "NON_APPLICABILE" and not _text(o.get("reason")):
            errors.append(f"{tag}.reason: motivo richiesto per NON_APPLICABILE (es. opzione scartata dall'utente)")
        if not _real_text(o.get("statement")):
            errors.append(f"{tag}.statement: testo non vuoto richiesto (mai un segnaposto)")
        if o.get("segment_id") not in seg_ids:
            errors.append(f"{tag}.segment_id: {o.get('segment_id')!r} non è un segmento dichiarato in segments")
        cids = o.get("claim_ids")
        if not isinstance(cids, list) or not cids:
            errors.append(f"{tag}.claim_ids: elenco non vuoto di CLM-nn")
            cids = []
        for cid in cids:
            if cid not in claim_seg:
                errors.append(f"{tag}.claim_ids: {cid!r} non è un'affermazione dichiarata in claims")
            elif claim_seg[cid] != o.get("segment_id"):
                errors.append(f"{tag}.claim_ids: {cid} riguarda un altro segmento")
        tr_off = o.get("tradeoffs")
        if not isinstance(tr_off, list) or not tr_off or not all(_real_text(t) for t in tr_off):
            errors.append(f"{tag}.tradeoffs: elenco non vuoto di compromessi (testo); un'opzione senza compromessi non è un confronto")
        vids = o.get("constraint_ids")
        if not isinstance(vids, list):
            errors.append(f"{tag}.constraint_ids: elenco di VIN-nn (anche vuoto)")
            vids = []
        for v in vids:
            if v not in vin_ids:
                errors.append(f"{tag}.constraint_ids: {v!r} non è un vincolo dichiarato in constraints")
        tests = o.get("message_tests")
        if not isinstance(tests, list):
            errors.append(f"{tag}.message_tests: elenco (anche vuoto)")
            tests = []
        for m, t in enumerate(tests):
            ttag = t.get("id") if isinstance(t, dict) and isinstance(t.get("id"), str) else f"{tag}.message_tests[{m}]"
            if not isinstance(t, dict):
                errors.append(f"{ttag}: deve essere un oggetto")
                continue
            _id(t, TST_RE, ttag, seen, errors, "TST-nn (es. TST-01)")
            tst, _ = _status_and_sources(t, ttag, as_of, errors, TEST_STATUSES)
            if t.get("claim_id") not in claim_seg:
                errors.append(f"{ttag}.claim_id: {t.get('claim_id')!r} non è un'affermazione dichiarata in claims")
            if not _real_text(t.get("hypothesis")):
                errors.append(f"{ttag}.hypothesis: testo non vuoto richiesto (mai un segnaposto)")
            for f in ("method", "metric", "unit"):
                if t.get(f) is not None and not _real_text(t.get(f)):
                    errors.append(f"{ttag}.{f}: testo oppure null (mai un segnaposto)")
            th = t.get("threshold")
            if th is not None:
                if not _num(th) or th <= 0:
                    errors.append(f"{ttag}.threshold: numero > 0 oppure null (il dato mancante non è 0)")
                if not _real_text(t.get("unit")):
                    errors.append(f"{ttag}.unit: unità richiesta con una soglia")
                if tst not in ("DICHIARATO", "DECISIONE_APPROVATA"):
                    errors.append(f"{ttag}: una soglia è ammessa solo se indicata dall'utente (DICHIARATO con riferimento o DECISIONE_APPROVATA), mai formulata dall'agente")
        hit = _absolute_or_comparative(o.get("statement")) if isinstance(o.get("statement"), str) else None
        if hit and st != "NON_APPLICABILE":
            unproven = [cid for cid in cids if claim_proof.get(cid) != "VERIFICATO"]
            if st == "DECISIONE_APPROVATA" and (unproven or not cids):
                errors.append(f"{tag}.statement: enunciato assoluto o comparativo ({hit!r}) approvato senza prova VERIFICATO per ogni affermazione collegata ({', '.join(unproven) or 'nessuna'}): la parte non provata va in un messaggio da testare e l'enunciato resta da approvare")
            elif st != "DECISIONE_APPROVATA" and unproven and not tests:
                errors.append(f"{tag}.statement: enunciato assoluto o comparativo ({hit!r}) senza prova VERIFICATO: richiede almeno un messaggio da testare (message_tests)")
        if complete and st == "DECISIONE_APPROVATA":
            for t in tests:
                if isinstance(t, dict) and t.get("status") in CLAIM_UNTESTED:
                    errors.append(f"{tag}: COMPLETO incompatibile con un messaggio dell'opzione approvata ancora da testare ({t.get('id')}, {t.get('status')})")
        tr.add(tag, {k: v for k, v in o.items() if k not in ("source", "sources")}, st)

    for n, c in enumerate(coherence):
        tag = c.get("id") if isinstance(c, dict) and isinstance(c.get("id"), str) else f"coherence[{n}]"
        i, st = _entity(c, tag, COE_RE, "COE-nn (es. COE-01)", seen, errors, as_of, COHERENCE_STATUSES)
        if not isinstance(c, dict):
            continue
        if c.get("area") not in COHERENCE_AREAS:
            errors.append(f"{tag}.area: una tra {', '.join(COHERENCE_AREAS)}")
        if not _real_text(c.get("text")):
            errors.append(f"{tag}.text: testo non vuoto richiesto (mai un segnaposto)")
        rel = c.get("related_ids")
        known = seg_ids | set(claim_seg) | alt_ids | vin_ids | fat_ids | {o.get("id") for o in options if isinstance(o, dict)}
        if not isinstance(rel, list):
            errors.append(f"{tag}.related_ids: elenco di id (anche vuoto)")
        else:
            for r in rel:
                if r not in known:
                    errors.append(f"{tag}.related_ids: {r!r} non esiste nella scheda")
        tr.add(tag, c, st)

    if complete:
        if not (segments and needs and alts and claims):
            errors.append("outcome: COMPLETO richiede almeno un segmento, un bisogno, un'alternativa e un'affermazione")
        if len(options) < 2:
            errors.append("positioning_options: COMPLETO richiede almeno due opzioni a confronto (una DECISIONE_APPROVATA, le altre scartate dall'utente come NON_APPLICABILE con motivo)")
        elif not any(isinstance(o, dict) and o.get("status") == "DECISIONE_APPROVATA" for o in options):
            errors.append("positioning_options: COMPLETO richiede un'opzione DECISIONE_APPROVATA dall'utente")
        for c in claims:
            if isinstance(c, dict):
                pr = c.get("proof")
                if not isinstance(pr, dict) or pr.get("status") != "VERIFICATO":
                    if c.get("status") != "NON_APPLICABILE":
                        errors.append(f"{c.get('id')}: COMPLETO richiede per ogni affermazione una prova in stato VERIFICATO (documento esaminato e datato)")
        for area in ("prodotto", "prezzo", "canali"):
            if not any(isinstance(c, dict) and c.get("area") == area and c.get("status") in COMPLETE_OK for c in coherence):
                errors.append(f"coherence: COMPLETO richiede un controllo di coerenza con area {area} in stato VERIFICATO, DICHIARATO o NON_APPLICABILE")
        tr.check_complete(errors)
    _n_ref, n_ms = common_sections(doc, errors)
    check_outcome_precedence(doc, errors, tr.has_result, n_ms > 0 or cited_unexamined(doc, typed=True))
    _gaps_and_decisions(doc, errors)
    check_approvals(doc, errors, complete)
    return errors


if __name__ == "__main__":
    sys.exit(_run(validate, sys.argv, "validate_positioning.py"))
