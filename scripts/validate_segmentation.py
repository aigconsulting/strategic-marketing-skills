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
import json
import math
import re
import sys
from datetime import date

STATUSES = (
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
)
STATUS_LIST = ", ".join(STATUSES)
OUTCOMES = ("COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
CRITERION_TYPES = (
    "geografico", "demografico", "firmografico", "comportamentale", "bisogni", "canale", "valore",
    "tecnico", "uso",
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
PLACEHOLDERS = {
    "n.d.", "nd", "n/d", "n.a.", "na", "n/a", "non indicato", "non indicata", "non noto", "non nota",
    "non specificato", "non specificata", "non disponibile", "da definire", "da indicare", "tbd",
    "sconosciuto", "sconosciuta", "ignoto", "ignota", "unknown", "-", "--", "?", "xxx", "null", "none",
}
_PH = {p.rstrip(".") for p in PLACEHOLDERS}


def _iso(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _src_date(v):
    """Data di una fonte: ISO completa (YYYY-MM-DD) oppure mensile (YYYY-MM)."""
    if _iso(v):
        return True
    if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}", v):
        return _iso(v + "-01")
    return False


def _after(d, as_of):
    """True se la data della fonte (anche mensile) è successiva alla data di riferimento."""
    full = d + "-01" if len(d) == 7 else d
    return full > as_of


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def _real_text(v):
    return _text(v) and v.strip().lower().rstrip(".") not in _PH


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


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
    if status == "CONFLITTO_FONTI":
        if not isinstance(sources, list) or sum(
                1 for s in sources if isinstance(s, dict) and _text(s.get("ref"))) < 2:
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede almeno due fonti documentali distinte con ref")
        elif len({s["ref"].strip().lower() for s in sources if isinstance(s, dict) and _text(s.get("ref"))}) < 2:
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede fonti distinte (ref diversi)")
        if not _text(obj.get("reason")):
            errors.append(f"{tag}.reason: richiesto per CONFLITTO_FONTI (descrivere la discordanza)")
    if status in ("MANCANTE", "NON_VERIFICABILE") and not _text(obj.get("reason")):
        errors.append(f"{tag}.reason: motivo richiesto per {status}")
    if status == "DECISIONE_APPROVATA" and not (_text(obj.get("approved_by")) and _iso(obj.get("approved_on"))):
        errors.append(f"{tag}: DECISIONE_APPROVATA richiede approved_by e approved_on (data ISO)")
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
        for k in ("characteristics", "needs"):
            if isinstance(s.get(k), list):
                items += [e for e in s[k] if isinstance(e, dict)]
    return items


def _has_result(doc):
    """Un risultato registrato: dato VERIFICATO, valore con fonte o conflitto fra fonti."""
    return any(e.get("status") in ("VERIFICATO", "CONFLITTO_FONTI") or e.get("value") is not None
               for e in _all_items(doc))


def _examined_data(doc):
    items = []
    if isinstance(doc.get("market_total"), dict):
        items.append(doc["market_total"])
    for s in doc.get("segments") or []:
        if not isinstance(s, dict):
            continue
        items.append(s)
        for k in ("size",):
            if isinstance(s.get(k), dict):
                items.append(s[k])
        for k in ("characteristics", "needs"):
            if isinstance(s.get(k), list):
                items += [e for e in s[k] if isinstance(e, dict)]
    for e in items:
        if e.get("status") == "VERIFICATO":
            return True
        srcs = [e.get("source")] + (e.get("sources") if isinstance(e.get("sources"), list) else [])
        if any(isinstance(x, dict) and x.get("examined") is True for x in srcs):
            return True
    return False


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
    nullable_core = outcome in OUTCOMES and not complete and not _examined_data(doc)
    for f in ("subject", "market"):
        v = ctx.get(f)
        if v is None and nullable_core:
            continue
        if v is None:
            errors.append(f"context.{f}: richiesto (null solo con esito non COMPLETO e nessun dato VERIFICATO né fonte esaminata)")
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
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    as_of = ctx.get("as_of")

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
    if outcome == "BLOCCATO_DA_DATI" and segs:
        errors.append("outcome: BLOCCATO_DA_DATI richiede segments vuoto; con segmenti registrati (anche IPOTESI) usare PARZIALE")
    if blocked and _has_result(doc):
        errors.append("outcome: un esito BLOCCATO_* è incompatibile con dati VERIFICATI, con valori con fonte o con fonti in conflitto; usare PARZIALE")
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
        elif c["status"] == "DECISIONE_APPROVATA" and not (_text(c.get("approved_by")) and _iso(c.get("approved_on"))):
            errors.append(f"{tag}: DECISIONE_APPROVATA richiede approved_by e approved_on (data ISO)")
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
        if d.get("status") == "DECISIONE_APPROVATA" and not (_text(d.get("approved_by")) and _iso(d.get("approved_on"))):
            errors.append(f"{d['id']}: DECISIONE_APPROVATA richiede approved_by e approved_on (data ISO)")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_segmentation.py <scheda.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 1
    errors = validate(doc)
    for e in errors:
        print("ERRORE:", e)
    print("PASS" if not errors else f"FAIL: {len(errors)} errori")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
