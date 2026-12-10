#!/usr/bin/env python3
"""Valida una scheda di analisi competitiva.

Controlla forma e coerenza delle evidenze; non valuta la qualità dell'analisi.
Regole: stati del vocabolario comune, VERIFICATO solo con fonte esaminata e datata,
DICHIARATO con riferimento alla fonte, CONFLITTO_FONTI con almeno due fonti, prezzi e quote
solo con fonte, prezzi eterogenei ammessi se separati (nessun confronto né conversione
senza fonte datata della conversione), dato mancante null (mai 0 né segnaposto), COMPLETO
incompatibile con perimetro ignoto, nessun punteggio di superiorità o vincitore.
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
TYPES = ("diretto", "indiretto", "alternativa")
DIMENSIONS = ("offerta", "prezzo", "canali", "differenziazione", "limiti", "quota_di_mercato")
SOURCED_ONLY = ("prezzo", "quota_di_mercato")
FORBIDDEN_KEYS = {
    "punteggio", "score", "punteggio_superiorita", "superiority_score", "ranking",
    "vincitore", "winner", "migliore", "previsione_garantita", "guaranteed_forecast",
    "previsione_certa",
    # confronti o conversioni di prezzi senza fonte: la sola conversione ammessa e' `conversion`
    # con `rate_source` datata
    "comparison", "confronto", "converted", "converted_value", "convertito",
    "normalized_value", "cheapest", "piu_conveniente",
}
FLAGGED = ("MANCANTE", "CONFLITTO_FONTI", "NON_VERIFICABILE")
CMP_RE = re.compile(r"^CMP-\d{2,}$")
EVD_RE = re.compile(r"^EVD-\d{2,}$")
DEC_RE = re.compile(r"^DEC-\d{2,}$")


def _iso(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _text(v):
    return isinstance(v, str) and v.strip() != ""


PLACEHOLDERS = {
    "n.d.", "nd", "n/d", "n.a.", "na", "n/a", "non indicato", "non indicata", "non noto", "non nota",
    "non specificato", "non specificata", "non disponibile", "da definire", "da indicare", "tbd",
    "sconosciuto", "sconosciuta", "ignoto", "ignota", "unknown", "-", "--", "?", "xxx", "null", "none",
}


def _real_text(v):
    """Testo non vuoto e non un segnaposto (n.d., non indicato...): per i campi del perimetro."""
    return _text(v) and v.strip().lower().rstrip(".") not in {p.rstrip(".") for p in PLACEHOLDERS}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessun punteggio di superiorità, vincitore o previsione garantita)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)


def _check_source(src, tag, as_of, errors, need_examined):
    """Valida una fonte; restituisce True se ha un riferimento."""
    if not isinstance(src, dict):
        return False
    has_ref = _text(src.get("ref"))
    d = src.get("date")
    if d is not None and not _iso(d):
        errors.append(f"{tag}.date: data ISO oppure null se non nota")
    elif d is not None and _iso(as_of) and d > as_of:
        errors.append(f"{tag}.date: successiva alla data di riferimento {as_of}")
    if "examined" in src and not isinstance(src["examined"], bool):
        errors.append(f"{tag}.examined: true o false")
    if need_examined:
        if src.get("examined") is not True or d is None:
            errors.append(f"{tag}: VERIFICATO richiede fonte esaminata (examined true) e datata; altrimenti DICHIARATO (stati ammessi: {STATUS_LIST})")
    return has_ref


def _evidence(ev, tag, ctx, errors):
    if not isinstance(ev, dict):
        errors.append(f"{tag}: deve essere un oggetto")
        return
    eid = ev.get("id")
    if not isinstance(eid, str) or not EVD_RE.match(eid):
        errors.append(f"{tag}.id: formato EVD-nn (es. EVD-01)")
    dim, status, value = ev.get("dimension"), ev.get("status"), ev.get("value")
    if dim not in DIMENSIONS:
        errors.append(f"{tag}.dimension: una tra {', '.join(DIMENSIONS)}")
    if status not in STATUSES:
        errors.append(f"{tag}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
    as_of = ctx.get("as_of")
    src = ev.get("source")
    sources = ev.get("sources")
    has_ref = _check_source(src, f"{tag}.source", as_of, errors, status == "VERIFICATO") if src is not None else False
    if src is not None and not isinstance(src, dict):
        errors.append(f"{tag}.source: oggetto con ref e date oppure null")
    if status == "VERIFICATO" and src is None:
        errors.append(f"{tag}.source: VERIFICATO richiede fonte esaminata e datata")
    if status in ("VERIFICATO", "DICHIARATO") and not has_ref:
        errors.append(f"{tag}.source.ref: riferimento alla fonte richiesto per uno stato {status}; senza fonte identificabile usare IPOTESI (stati ammessi: {STATUS_LIST})")
    if status == "CONFLITTO_FONTI":
        if not isinstance(sources, list) or sum(
                1 for s in sources if isinstance(s, dict) and _text(s.get("ref"))) < 2:
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede almeno due fonti con ref")
        if not _text(ev.get("reason")):
            errors.append(f"{tag}.reason: richiesto per CONFLITTO_FONTI (descrivere la discordanza)")
    if isinstance(sources, list):
        for j, s in enumerate(sources):
            if not isinstance(s, dict) or not _text(s.get("ref")):
                errors.append(f"{tag}.sources[{j}]: oggetto con ref richiesto")
            else:
                _check_source(s, f"{tag}.sources[{j}]", as_of, errors, False)
    elif sources is not None:
        errors.append(f"{tag}.sources: elenco oppure null")

    if value is None:
        if status not in ("MANCANTE", "NON_VERIFICABILE", "DA_CONFERMARE", "NON_APPLICABILE", "CONFLITTO_FONTI"):
            errors.append(f"{tag}: valore null richiede uno stato tra MANCANTE, NON_VERIFICABILE, DA_CONFERMARE, NON_APPLICABILE, CONFLITTO_FONTI (stati ammessi: {STATUS_LIST})")
        if status in ("MANCANTE", "NON_VERIFICABILE") and not _text(ev.get("reason")):
            errors.append(f"{tag}.reason: motivo richiesto per {status}")
    else:
        if status == "MANCANTE":
            errors.append(f"{tag}: MANCANTE richiede valore null (il dato mancante non è 0 né un segnaposto)")
        if isinstance(value, str) and not _text(value):
            errors.append(f"{tag}.value: testo vuoto non ammesso, usare null")
        elif not (_num(value) or isinstance(value, str)):
            errors.append(f"{tag}.value: numero finito, testo oppure null")
        if dim in SOURCED_ONLY:
            if not _num(value):
                errors.append(f"{tag}.value: numero oppure null per {dim}")
            elif value <= 0:
                errors.append(f"{tag}.value: {dim} deve essere > 0 oppure null (il dato mancante non è 0)")
            if status in ("IPOTESI", "PROPOSTA") or not (has_ref or (isinstance(sources, list) and sources)):
                errors.append(f"{tag}: {dim} solo con fonte identificabile, non stimato né inventato")
            if dim == "quota_di_mercato" and _num(value) and value > 1:
                errors.append(f"{tag}.value: quota tra 0 e 1")
    if dim == "prezzo" and _num(value):
        if not (_text(ev.get("unit")) and _text(ev.get("currency"))):
            errors.append(f"{tag}: un prezzo richiede unit e currency")
    conv = ev.get("conversion")
    if conv is not None:
        if dim != "prezzo" or not _num(value):
            errors.append(f"{tag}.conversion: ammessa solo per un prezzo con valore")
        elif not isinstance(conv, dict):
            errors.append(f"{tag}.conversion: oggetto con value, unit, currency e rate_source")
        else:
            if not _num(conv.get("value")) or conv["value"] <= 0:
                errors.append(f"{tag}.conversion.value: numero > 0")
            if not (_text(conv.get("unit")) and _text(conv.get("currency"))):
                errors.append(f"{tag}.conversion: unit e currency richiesti")
            rs = conv.get("rate_source")
            if not (isinstance(rs, dict) and _text(rs.get("ref")) and _iso(rs.get("date"))):
                errors.append(f"{tag}.conversion.rate_source: conversione solo con fonte della conversione (ref) e data ISO")
            elif _iso(as_of) and rs["date"] > as_of:
                errors.append(f"{tag}.conversion.rate_source.date: successiva alla data di riferimento {as_of}")


def _examined_data(doc):
    """True se una evidenza ha stato VERIFICATO o ha una fonte esaminata (soggetto e categoria diventano obbligatori)."""
    evs = []
    for c in doc.get("competitors") or []:
        if isinstance(c, dict) and isinstance(c.get("evidence"), list):
            evs += c["evidence"]
    own = doc.get("own_offer")
    if isinstance(own, dict) and isinstance(own.get("evidence"), list):
        evs += own["evidence"]
    for e in evs:
        if not isinstance(e, dict):
            continue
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
    comps = doc.get("competitors")
    blocked = outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
    # subject e category possono essere null (mai un segnaposto di testo) se la scheda non e' COMPLETO
    # e: (a) e' bloccata e senza concorrenti, oppure (b) registra concorrenti nominati (con o senza dati
    # dichiarati dall'utente), purche' nessun dato sia VERIFICATO o tratto da una fonte esaminata
    # (solo DICHIARATO/IPOTESI/MANCANTE e simili, riferiti al messaggio dell'utente)
    named = isinstance(comps, list) and bool(comps)
    nullable_core = outcome in OUTCOMES and outcome != "COMPLETO" and (
        (blocked and isinstance(comps, list) and not comps) or (named and not _examined_data(doc)))
    for f in ("subject", "category"):
        v = ctx.get(f)
        if v is None and nullable_core:
            continue
        if v is None:
            errors.append(f"context.{f}: richiesto (null solo con esito non COMPLETO e: bloccata senza concorrenti, oppure dati tutti DICHIARATO/IPOTESI/MANCANTE riferiti al messaggio dell'utente, nessun VERIFICATO né fonte esaminata)")
        elif not _real_text(v):
            errors.append(f"context.{f}: testo non vuoto richiesto (mai un segnaposto)")
    unknown_scope = False
    for f in ("geography", "segment", "period"):
        v = ctx.get(f)
        if v is None:
            unknown_scope = True
        elif not _real_text(v):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    if unknown_scope and outcome == "COMPLETO":
        errors.append("context: geography, segment o period null (perimetro ignoto) incompatibile con esito COMPLETO")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")

    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {', '.join(OUTCOMES)}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")

    if not isinstance(comps, list):
        errors.append("competitors: elenco richiesto")
        return errors
    if not comps and not blocked:
        errors.append("competitors: elenco non vuoto richiesto (vuoto solo con esito BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI)")

    seen, flagged, null_type = set(), False, False
    for n, c in enumerate(comps):
        cid = c.get("id") if isinstance(c, dict) else None
        tag = cid if isinstance(cid, str) else f"competitors[{n}]"
        if not isinstance(c, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(cid, str) or not CMP_RE.match(cid):
            errors.append(f"{tag}.id: formato CMP-nn (es. CMP-01)")
        elif cid in seen:
            errors.append(f"{tag}: id duplicato")
        seen.add(cid)
        if not _text(c.get("name")):
            errors.append(f"{tag}.name: richiesto")
        if c.get("type") is None:
            null_type = True  # tipo non indicato dall'utente: non dedotto
        elif c.get("type") not in TYPES:
            errors.append(f"{tag}.type: uno tra {', '.join(TYPES)} oppure null se non indicato")
        evs = c.get("evidence")
        if not isinstance(evs, list):
            errors.append(f"{tag}.evidence: elenco richiesto (anche vuoto)")
            continue
        for m, ev in enumerate(evs):
            eid = ev.get("id") if isinstance(ev, dict) else None
            etag = eid if isinstance(eid, str) else f"{tag}.evidence[{m}]"
            if isinstance(eid, str):
                if eid in seen:
                    errors.append(f"{etag}: id duplicato")
                seen.add(eid)
            if isinstance(ev, dict) and ev.get("status") in FLAGGED:
                flagged = True
            _evidence(ev, etag, ctx, errors)

    # offerta dell'utente stesso (facoltativa): stesse regole delle evidenze dei concorrenti
    own = doc.get("own_offer")
    if own is not None:
        if not isinstance(own, dict) or not isinstance(own.get("evidence"), list):
            errors.append("own_offer: oggetto con elenco evidence oppure null")
        else:
            for m, ev in enumerate(own["evidence"]):
                eid = ev.get("id") if isinstance(ev, dict) else None
                etag = eid if isinstance(eid, str) else f"own_offer.evidence[{m}]"
                if isinstance(eid, str):
                    if eid in seen:
                        errors.append(f"{etag}: id duplicato")
                    seen.add(eid)
                if isinstance(ev, dict) and ev.get("status") in FLAGGED:
                    flagged = True
                _evidence(ev, etag, ctx, errors)
    if flagged and outcome == "COMPLETO":
        errors.append("outcome: esito COMPLETO incompatibile con evidenze MANCANTE, CONFLITTO_FONTI o NON_VERIFICABILE")
    if null_type and outcome == "COMPLETO":
        errors.append("outcome: esito COMPLETO incompatibile con tipo di concorrente null (non indicato)")

    for key in ("gaps", "pending_decisions"):
        if not isinstance(doc.get(key), list):
            errors.append(f"{key}: elenco richiesto (anche vuoto)")
    for g in doc.get("gaps") or []:
        if not _text(g):
            errors.append("gaps: ogni voce è un testo non vuoto")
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
        print("uso: validate_competitive.py <scheda.json>", file=sys.stderr)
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
