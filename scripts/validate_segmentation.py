#!/usr/bin/env python3
"""Valida una scheda di segmentazione.

Controlla forma e coerenza di criteri, segmenti, dimensioni, caratteristiche e bisogni;
non valuta la qualità della segmentazione.
Regole: stati del vocabolario comune, VERIFICATO solo con fonte esaminata e datata,
DICHIARATO con riferimento alla fonte, CONFLITTO_FONTI con almeno due fonti (value null),
dimensione di un segmento con valore solo con fonte datata (mai stimata), segmento ipotetico
IPOTESI senza dimensione, criteri osservabili e di tipo ammesso (nessuna inferenza sensibile),
dato mancante null (mai 0 né segnaposto), totale di mercato (market_total) distinto dalla
dimensione dei segmenti, date di fonte anche mensili (YYYY-MM), esiti bloccati incompatibili
con dati con valore o fonti in conflitto, COMPLETO incompatibile con perimetro o soggetto
ignoto, dati MANCANTE/DA_CONFERMARE, ipotesi o fonti non esaminate, nessun punteggio,
ranking o previsione garantita.
"""
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marketing_common import (  # noqa: E402
    STATUSES, STATUS_LIST, OUTCOMES, PLACEHOLDERS, _PH, _iso, _src_date, _after, _text, _real_text, _num, _run, check_as_of, check_approvals, check_conflict,
    is_result, common_sections, check_outcome_precedence, cited_unexamined,
)

CRITERION_TYPES = (
    "geografico", "demografico", "firmografico", "comportamentale", "bisogni", "canale", "valore",
    "tecnico", "uso", "tipo_acquirente",
)
CRITERION_STATUSES = ("PROPOSTA", "DECISIONE_APPROVATA", "DA_CONFERMARE")
CHAR_DIMENSIONS = ("profilo", "comportamento", "canali", "disponibilita_a_pagare", "accessibilita", "attrattivita")
NEED_DIMENSIONS = ("bisogno",)
TOTAL_DIMENSIONS = ("totale_mercato",)
JUDGMENT = ("accessibilita", "attrattivita")
FORBIDDEN_KEYS = {
    # punteggi, classifiche, raccomandazioni di target, previsioni garantite
    "punteggio", "score", "attractiveness_score", "punteggio_attrattivita", "ranking", "rank",
    "vincitore", "winner", "migliore", "target_consigliato", "recommended_target",
    "previsione_garantita", "guaranteed_forecast", "previsione_certa", "ricavi_attesi",
    "ricavi_garantiti", "expected_revenue",
    # categorie sensibili: nessuna inferenza
    "etnia", "origine_etnica", "ethnicity", "religione", "religion", "salute", "health",
    "orientamento_sessuale", "sexual_orientation", "opinioni_politiche", "political_opinions",
    "appartenenza_sindacale", "dati_biometrici", "dati_genetici",
}
FLAGGED = ("MANCANTE", "CONFLITTO_FONTI", "NON_VERIFICABILE", "DA_CONFERMARE")
COMPLETE_OK = ("VERIFICATO", "NON_APPLICABILE", "DECISIONE_APPROVATA")
SEG_RE = re.compile(r"^SEG-\d{2,}$")
CRT_RE = re.compile(r"^CRT-\d{2,}$")
EVD_RE = re.compile(r"^EVD-\d{2,}$")
DEC_RE = re.compile(r"^DEC-\d{2,}$")
def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessun punteggio, classifica, target consigliato, previsione garantita o inferenza su categorie sensibili)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)


def _check_source(src, tag, as_of, errors, need_examined):
    if not isinstance(src, dict):
        errors.append(f"{tag}: oggetto con ref, date ed examined")
        return False
    d = src.get("date")
    if d is not None and not _src_date(d):
        errors.append(f"{tag}.date: data ISO (YYYY-MM-DD), mensile (YYYY-MM) oppure null se non nota; mai un anno solo né un giorno supposto")
    elif d is not None and _iso(as_of) and _after(d, as_of):
        errors.append(f"{tag}.date: successiva alla data di riferimento {as_of}")
    if "examined" in src and not isinstance(src["examined"], bool):
        errors.append(f"{tag}.examined: true o false")
    if need_examined and (src.get("examined") is not True or d is None):
        errors.append(f"{tag}: VERIFICATO richiede fonte esaminata (examined true) e datata; altrimenti DICHIARATO (stati ammessi: {STATUS_LIST})")
    return _text(src.get("ref"))


def _status_and_sources(obj, tag, as_of, errors):
    """Regole comuni di stato/fonte a segmenti ed evidenze. Restituisce (status, ha_fonte)."""
    status = obj.get("status")
    if status not in STATUSES:
        errors.append(f"{tag}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
    src, sources = obj.get("source"), obj.get("sources")
    has_ref = False
    if src is not None:
        has_ref = _check_source(src, f"{tag}.source", as_of, errors, status == "VERIFICATO")
    if status == "VERIFICATO" and src is None:
        errors.append(f"{tag}.source: VERIFICATO richiede fonte esaminata e datata")
    if status in ("VERIFICATO", "DICHIARATO") and not has_ref:
        errors.append(f"{tag}.source.ref: riferimento alla fonte richiesto per uno stato {status}; senza fonte identificabile usare IPOTESI (stati ammessi: {STATUS_LIST})")
    if isinstance(sources, list):
        for j, s in enumerate(sources):
            if not isinstance(s, dict) or not _text(s.get("ref")):
                errors.append(f"{tag}.sources[{j}]: oggetto con ref richiesto")
            else:
                _check_source(s, f"{tag}.sources[{j}]", as_of, errors, False)
    elif sources is not None:
        errors.append(f"{tag}.sources: elenco oppure null")
    check_conflict(obj, tag, errors)
    if status in ("MANCANTE", "NON_VERIFICABILE") and not _text(obj.get("reason")):
        errors.append(f"{tag}.reason: motivo richiesto per {status}")
    return status, has_ref or (isinstance(sources, list) and bool(sources))


def _evidence(ev, tag, dims, ctx, errors):
    if not isinstance(ev, dict):
        errors.append(f"{tag}: deve essere un oggetto")
        return None
    eid = ev.get("id")
    if not isinstance(eid, str) or not EVD_RE.match(eid):
        errors.append(f"{tag}.id: formato EVD-nn (es. EVD-01)")
    dim, value = ev.get("dimension"), ev.get("value")
    if dim not in dims:
        errors.append(f"{tag}.dimension: una tra {', '.join(dims)}")
    status, has_source = _status_and_sources(ev, tag, ctx.get("as_of"), errors)
    for f in ("unit", "currency", "period"):
        if ev.get(f) is not None and not _real_text(ev.get(f)):
            errors.append(f"{tag}.{f}: testo oppure null (mai un segnaposto)")
    src = ev.get("source")
    if value is None:
        if status not in ("MANCANTE", "NON_VERIFICABILE", "DA_CONFERMARE", "NON_APPLICABILE", "CONFLITTO_FONTI"):
            errors.append(f"{tag}: valore null richiede uno stato tra MANCANTE, NON_VERIFICABILE, DA_CONFERMARE, NON_APPLICABILE, CONFLITTO_FONTI (stati ammessi: {STATUS_LIST})")
        return status
    if status in ("MANCANTE", "CONFLITTO_FONTI"):
        errors.append(f"{tag}: {status} richiede valore null (il dato mancante non è 0 né un segnaposto)")
    if isinstance(value, str):
        if not _real_text(value):
            errors.append(f"{tag}.value: testo vuoto o segnaposto non ammesso, usare null")
    elif not _num(value):
        errors.append(f"{tag}.value: numero finito, testo oppure null")
    numeric_dims = ("dimensione", "disponibilita_a_pagare", "totale_mercato")
    if _num(value) and dim not in numeric_dims:
        errors.append(f"{tag}.value: un valore numerico è ammesso solo per dimensione, totale_mercato e disponibilita_a_pagare; negli altri casi testo")
    if dim in JUDGMENT:
        if _num(value):
            errors.append(f"{tag}.value: {dim} è una valutazione qualitativa (testo), nessun punteggio")
        if status in ("VERIFICATO", "DICHIARATO"):
            errors.append(f"{tag}: {dim} è una valutazione, non un dato: stato IPOTESI, PROPOSTA, DA_CONFERMARE o DECISIONE_APPROVATA")
    if _num(value) and dim in numeric_dims:
        if value <= 0:
            errors.append(f"{tag}.value: {dim} deve essere > 0 oppure null (il dato mancante non è 0)")
        if status in ("IPOTESI", "PROPOSTA") or not has_source:
            errors.append(f"{tag}: {dim} solo con fonte identificabile, non stimato né inventato")
        partial_total = dim == "totale_mercato" and status == "DA_CONFERMARE"
        if not _real_text(ev.get("unit")) and not partial_total:
            errors.append(f"{tag}.unit: unità richiesta per un valore numerico")
        if dim == "disponibilita_a_pagare" and not _real_text(ev.get("currency")):
            errors.append(f"{tag}.currency: valuta richiesta per la disponibilità a pagare")
        if dim == "totale_mercato":
            if status not in ("VERIFICATO", "DICHIARATO", "DA_CONFERMARE"):
                errors.append(f"{tag}: totale_mercato con valore solo con stato VERIFICATO, DICHIARATO o DA_CONFERMARE (stati ammessi: {STATUS_LIST})")
            if status == "DA_CONFERMARE" and not _text(ev.get("reason")):
                errors.append(f"{tag}.reason: richiesto per un totale DA_CONFERMARE (cosa manca: unità, periodo, conferma della fonte)")
            if status in ("VERIFICATO", "DICHIARATO") and not _real_text(ev.get("period")):
                errors.append(f"{tag}.period: periodo a cui la fonte riferisce il totale richiesto; se non noto usare DA_CONFERMARE con reason")
            if not has_source:
                errors.append(f"{tag}.source.ref: totale di mercato solo con fonte identificabile")
        if dim == "dimensione":
            if status not in ("VERIFICATO", "DICHIARATO"):
                errors.append(f"{tag}: dimensione con valore solo con stato VERIFICATO o DICHIARATO (stati ammessi: {STATUS_LIST})")
            if not (isinstance(src, dict) and _src_date(src.get("date"))):
                errors.append(f"{tag}.source.date: dimensione con valore solo con fonte datata (data della fonte, YYYY-MM-DD o YYYY-MM, non del messaggio)")
            if not _real_text(ev.get("period")):
                errors.append(f"{tag}.period: periodo di riferimento richiesto per una dimensione con valore")
    return status


def _excluded(s, tag, cids, crit_ids, as_of, errors):
    """excluded_criteria: criteri che l'utente dichiara non applicabili a un segmento (NON_APPLICABILE con motivo
    e riferimento a chi l'ha deciso). Una non applicazione decisa non è una lacuna e non impedisce COMPLETO."""
    ex = s.get("excluded_criteria", [])
    if not isinstance(ex, list):
        errors.append(f"{tag}.excluded_criteria: elenco (anche vuoto)")
        return
    for j, e in enumerate(ex):
        etag = f"{tag}.excluded_criteria[{j}]"
        if not isinstance(e, dict):
            errors.append(f"{etag}: oggetto con criterion_id, status, reason, source")
            continue
        cid = e.get("criterion_id")
        if cid not in crit_ids:
            errors.append(f"{etag}.criterion_id: {cid!r} non è un criterio dichiarato in criteria")
        elif cid in cids:
            errors.append(f"{etag}.criterion_id: {cid} è anche fra i criteri che definiscono il segmento")
        if e.get("status") != "NON_APPLICABILE":
            errors.append(f"{etag}.status: NON_APPLICABILE (criterio che non si applica al segmento)")
        if not _real_text(e.get("reason")):
            errors.append(f"{etag}.reason: motivo richiesto (perché il criterio non si applica)")
        src = e.get("source")
        if not (isinstance(src, dict) and _text(src.get("ref"))):
            errors.append(f"{etag}.source.ref: riferimento a chi ha deciso la non applicazione (messaggio dell'utente)")
        else:
            _check_source(src, f"{etag}.source", as_of, errors, False)


def _all_items(doc):
    items = []
    if isinstance(doc.get("market_total"), dict):
        items.append(doc["market_total"])
    for s in doc.get("segments") or []:
        if not isinstance(s, dict):
            continue
        items.append(s)
        if isinstance(s.get("size"), dict):
            items.append(s["size"])
        if isinstance(s.get("excluded_criteria"), list):
            items += [e for e in s["excluded_criteria"] if isinstance(e, dict)]
        for k in ("characteristics", "needs"):
            if isinstance(s.get(k), list):
                items += [e for e in s[k] if isinstance(e, dict)]
    return items


def _has_result(doc):
    """Un risultato registrato (contratto comune): segmento o dato VERIFICATO o DICHIARATO, totale di mercato
    con fonte, conflitto fra fonti esaminate, IPOTESI dell'utente con riferimento al messaggio."""
    return any(is_result(e) for e in _all_items(doc))


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    outcome = doc.get("outcome")
    segs, crits = doc.get("segments"), doc.get("criteria")
    blocked = outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
    complete = outcome == "COMPLETO"
    for f in ("subject", "market"):
        v = ctx.get(f)
        if v is None and not complete:
            continue
        if v is None:
            errors.append(f"context.{f}: richiesto con esito COMPLETO (null solo se non fornito, con esito non COMPLETO)")
        elif not _real_text(v):
            errors.append(f"context.{f}: testo non vuoto richiesto (mai un segnaposto)")
    unknown_scope = False
    for f in ("geography", "period"):
        v = ctx.get(f)
        if v is None:
            unknown_scope = True
        elif not _real_text(v):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    if unknown_scope and complete:
        errors.append("context: geography o period null (perimetro ignoto) incompatibile con esito COMPLETO")
    as_of = check_as_of(ctx, errors, complete)

    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {', '.join(OUTCOMES)}")
    elif not complete and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")

    if not isinstance(crits, list):
        errors.append("criteria: elenco richiesto (anche vuoto)")
        crits = []
    if not isinstance(segs, list):
        errors.append("segments: elenco richiesto")
        return errors
    mt = doc.get("market_total")
    if mt is not None and not isinstance(mt, dict):
        errors.append("market_total: oggetto oppure null")
        mt = None
    if not segs and not blocked and not (outcome == "PARZIALE" and mt is not None):
        errors.append("segments: elenco non vuoto richiesto (vuoto solo con esito BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI, oppure PARZIALE con market_total presente)")
    flagged = False
    not_ok = []  # elementi che impediscono COMPLETO (stato fuori da COMPLETE_OK)
    unexamined = False
    seen, crit_ids = set(), {}
    if mt is not None:
        st = _evidence(mt, "market_total", TOTAL_DIMENSIONS, ctx, errors)
        if isinstance(mt.get("id"), str):
            seen.add(mt["id"])
        if st in FLAGGED:
            flagged = True
        if st not in COMPLETE_OK:
            not_ok.append("market_total")
        ms = [mt.get("source")] + (mt.get("sources") if isinstance(mt.get("sources"), list) else [])
        if st == "DICHIARATO" or any(isinstance(x, dict) and x.get("examined") is False for x in ms):
            unexamined = True
    for n, c in enumerate(crits):
        cid = c.get("id") if isinstance(c, dict) else None
        tag = cid if isinstance(cid, str) else f"criteria[{n}]"
        if not isinstance(c, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(cid, str) or not CRT_RE.match(cid):
            errors.append(f"{tag}.id: formato CRT-nn (es. CRT-01)")
        elif cid in seen:
            errors.append(f"{tag}: id duplicato")
        seen.add(cid)
        if not _real_text(c.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        if c.get("type") not in CRITERION_TYPES:
            errors.append(f"{tag}.type: uno tra {', '.join(CRITERION_TYPES)} (nessuna inferenza su categorie sensibili)")
        if c.get("observable") is not True:
            errors.append(f"{tag}.observable: i criteri devono essere osservabili (true)")
        if c.get("status") not in CRITERION_STATUSES:
            errors.append(f"{tag}.status: uno tra {', '.join(CRITERION_STATUSES)}")
        if c.get("status") != "DECISIONE_APPROVATA":
            not_ok.append(tag)
        if isinstance(cid, str):
            crit_ids[cid] = c

    for n, s in enumerate(segs):
        sid = s.get("id") if isinstance(s, dict) else None
        tag = sid if isinstance(sid, str) else f"segments[{n}]"
        if not isinstance(s, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(sid, str) or not SEG_RE.match(sid):
            errors.append(f"{tag}.id: formato SEG-nn (es. SEG-01)")
        elif sid in seen:
            errors.append(f"{tag}: id duplicato")
        seen.add(sid)
        if not _real_text(s.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        status, _ = _status_and_sources(s, tag, as_of, errors)
        cids = s.get("criteria_ids")
        if not isinstance(cids, list):
            errors.append(f"{tag}.criteria_ids: elenco di CRT-nn (anche vuoto)")
            cids = []
        for cid in cids:
            if cid not in crit_ids:
                errors.append(f"{tag}.criteria_ids: {cid!r} non è un criterio dichiarato in criteria")
        if complete and not cids:
            errors.append(f"{tag}.criteria_ids: COMPLETO richiede almeno un criterio per segmento")
        _excluded(s, tag, cids, crit_ids, as_of, errors)
        if status in FLAGGED:
            flagged = True
        if status not in COMPLETE_OK:
            not_ok.append(tag)
        srcs = [s.get("source")] + (s.get("sources") if isinstance(s.get("sources"), list) else [])
        if status == "DICHIARATO" or any(isinstance(x, dict) and x.get("examined") is False for x in srcs):
            unexamined = True

        size = s.get("size")
        if not isinstance(size, dict):
            errors.append(f"{tag}.size: oggetto richiesto (value null con MANCANTE se la dimensione non è nota)")
        else:
            st = _evidence(size, f"{tag}.size", ("dimensione",), ctx, errors)
            if isinstance(size.get("id"), str):
                if size["id"] in seen:
                    errors.append(f"{size['id']}: id duplicato")
                seen.add(size["id"])
            if status == "IPOTESI" and size.get("value") is not None:
                errors.append(f"{tag}.size.value: un segmento IPOTESI non ha dimensione stimata (value null, stato MANCANTE o DA_CONFERMARE)")
            if st in FLAGGED:
                flagged = True
            if st not in COMPLETE_OK:
                not_ok.append(f"{tag}.size")
            sz_src = [size.get("source")] + (size.get("sources") if isinstance(size.get("sources"), list) else [])
            if st == "DICHIARATO" or any(isinstance(x, dict) and x.get("examined") is False for x in sz_src):
                unexamined = True
        for key, dims in (("characteristics", CHAR_DIMENSIONS), ("needs", NEED_DIMENSIONS)):
            lst = s.get(key)
            if not isinstance(lst, list):
                errors.append(f"{tag}.{key}: elenco richiesto (anche vuoto)")
                continue
            if complete and not lst and key == "needs":
                errors.append(f"{tag}.needs: COMPLETO richiede almeno un bisogno per segmento")
            for m, ev in enumerate(lst):
                eid = ev.get("id") if isinstance(ev, dict) else None
                etag = eid if isinstance(eid, str) else f"{tag}.{key}[{m}]"
                if isinstance(eid, str):
                    if eid in seen:
                        errors.append(f"{etag}: id duplicato")
                    seen.add(eid)
                st = _evidence(ev, etag, dims, ctx, errors)
                if st in FLAGGED:
                    flagged = True
                if st not in COMPLETE_OK:
                    not_ok.append(etag)
                if isinstance(ev, dict):
                    es = [ev.get("source")] + (ev.get("sources") if isinstance(ev.get("sources"), list) else [])
                    if st == "DICHIARATO" or any(isinstance(x, dict) and x.get("examined") is False for x in es):
                        unexamined = True

    if complete:
        if not crits:
            errors.append("criteria: COMPLETO richiede almeno un criterio")
        units = {s["size"].get("unit") for s in segs if isinstance(s, dict) and isinstance(s.get("size"), dict)
                 and s["size"].get("value") is not None}
        if len(units) > 1 and not any(c.get("type") == "tipo_acquirente" and c.get("status") == "DECISIONE_APPROVATA"
                                      for c in crit_ids.values()):
            errors.append(f"criteria: segmenti con acquirenti di tipo diverso (unità {', '.join(sorted(map(str, units)))}): COMPLETO richiede un criterio di tipo tipo_acquirente DECISIONE_APPROVATA")
        if flagged:
            errors.append("outcome: esito COMPLETO incompatibile con dati MANCANTE, DA_CONFERMARE, CONFLITTO_FONTI o NON_VERIFICABILE")
        if unexamined:
            errors.append("outcome: esito COMPLETO incompatibile con fonti non esaminate (DICHIARATO o examined false)")
        if not_ok:
            errors.append("outcome: esito COMPLETO richiede stato VERIFICATO, NON_APPLICABILE o DECISIONE_APPROVATA per criteri, segmenti e dati; da correggere: " + ", ".join(not_ok))

    for key in ("gaps", "pending_decisions"):
        if not isinstance(doc.get(key), list):
            errors.append(f"{key}: elenco richiesto (anche vuoto)")
    for g in doc.get("gaps") or []:
        if not _real_text(g):
            errors.append("gaps: ogni voce è un testo non vuoto e non un segnaposto")
    for d in doc.get("pending_decisions") or []:
        if not isinstance(d, dict) or not _text(d.get("text")) or not isinstance(d.get("id"), str) or not DEC_RE.match(d["id"]):
            errors.append("pending_decisions: ogni voce richiede id DEC-nn e text")
            continue
        if d.get("status") not in STATUSES:
            errors.append(f"{d['id']}.status: fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
    check_approvals(doc, errors, complete)
    _n_ref, n_ms = common_sections(doc, errors)
    check_outcome_precedence(doc, errors, _has_result(doc), n_ms > 0 or cited_unexamined(doc))
    return errors


if __name__ == "__main__":
    sys.exit(_run(validate, sys.argv, "validate_segmentation.py"))
