#!/usr/bin/env python3
"""Valida una scheda di dimensionamento di mercato (TAM, SAM, SOM).

Controlla forma, ricalcolabilità e coerenza; non valuta la bontà della stima.
Regole: perimetro e unità omogenei, TAM >= SAM >= SOM, SOM mai VERIFICATO (è una stima di
capacità), stime ricalcolate dagli input, ipotesi esplicite, dato mancante null (mai 0),
nessuna promessa di ricavi.
"""
import json
import math
import re
import sys
from datetime import date

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
LEVELS = ("TAM", "SAM", "SOM")
METHODS = {"top_down", "bottom_up", "dichiarato"}
FORBIDDEN_KEYS = {
    "ricavi_garantiti", "guaranteed_revenue", "previsione_certa", "quota_certa", "garantito",
}
ID_RE = re.compile(r"^[A-Z]{2,5}-\d{2,}$")
REL_TOL = 1e-9


def _iso(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessuna promessa di ricavi)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)


def _recompute(est, tag, errors):
    """Ricalcola la stima dagli input. Restituisce (calcolabile, valore atteso)."""
    method, inp = est.get("method"), est.get("inputs")
    if method == "dichiarato" or inp is None:
        return False, None
    if method == "bottom_up":
        keys = ("quantity", "unit_value")
    else:
        keys = ("base", "share")
    if not isinstance(inp, dict) or set(inp) != set(keys):
        errors.append(f"{tag}.inputs: chiavi attese {keys}")
        return False, None
    if any(inp[k] is None for k in keys):
        return False, None
    if not all(_num(inp[k]) for k in keys) or inp[keys[0]] < 0 or inp[keys[1]] < 0:
        errors.append(f"{tag}.inputs: valori numerici finiti non negativi oppure null (il dato mancante non è 0)")
        return False, None
    if method == "top_down" and inp["share"] > 1:
        errors.append(f"{tag}.inputs.share: quota tra 0 e 1")
        return False, None
    return True, inp[keys[0]] * inp[keys[1]]


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    ests = doc.get("estimates")
    all_null = isinstance(ests, list) and all(
        isinstance(e, dict) and e.get("value") is None for e in ests)
    blocked = doc.get("outcome") in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI") and all_null
    for f in ("subject", "geography", "category", "unit", "currency"):
        if _text(ctx.get(f)):
            continue
        if f in ("unit", "currency") and blocked and ctx.get(f) is None:
            continue  # nessun valore stimato: unità e valuta ancora ignote, non si inventano
        errors.append(f"context.{f}: richiesto (perimetro e unità definiti)")
    for f in ("segment", "period"):
        v = ctx.get(f)
        if v is not None and not _text(v):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
        elif v is None and doc.get("outcome") == "COMPLETO":
            errors.append(f"context.{f}: null incompatibile con esito COMPLETO")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {sorted(OUTCOMES)}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")

    ests = doc.get("estimates")
    if not isinstance(ests, list) or not ests:
        errors.append("estimates: elenco non vuoto richiesto")
        return errors

    seen, by_level = set(), {lv: [] for lv in LEVELS}
    for n, est in enumerate(ests):
        eid = est.get("id") if isinstance(est, dict) else None
        tag = eid if isinstance(eid, str) else f"estimates[{n}]"
        if not isinstance(est, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(eid, str) or not ID_RE.match(eid):
            errors.append(f"{tag}: id nel formato XX-nn (es. MKT-01)")
        elif eid in seen:
            errors.append(f"{tag}: id duplicato")
        seen.add(eid)
        level, status, value, method = est.get("level"), est.get("status"), est.get("value"), est.get("method")
        if level not in LEVELS:
            errors.append(f"{tag}.level: uno tra {LEVELS}")
        if method not in METHODS:
            errors.append(f"{tag}.method: uno tra {sorted(METHODS)}")
        if status not in STATUSES:
            errors.append(f"{tag}.status: fuori dal vocabolario comune")
        if value is not None and (not _num(value) or value < 0):
            errors.append(f"{tag}.value: numero finito non negativo oppure null")
        for f in ("unit", "currency", "period"):
            if est.get(f) != ctx.get(f):
                errors.append(f"{tag}.{f}: diverso dal contesto ({est.get(f)!r} vs {ctx.get(f)!r}): stime non omogenee")

        if level == "SOM" and status in ("VERIFICATO", "DICHIARATO"):
            errors.append(f"{tag}: il SOM è una stima di capacità, ammessi IPOTESI o PROPOSTA (non {status})")
        src = est.get("source")
        has_ref = isinstance(src, dict) and _text(src.get("ref"))
        sdate = src.get("date") if isinstance(src, dict) else None
        if status in ("VERIFICATO", "DICHIARATO") and not has_ref:
            errors.append(f"{tag}.source: ref richiesto per uno stato {status}; una cifra senza fonte identificabile è IPOTESI")
        if sdate is not None and not _iso(sdate):
            errors.append(f"{tag}.source.date: data ISO oppure null se non nota")
        if status == "VERIFICATO" and sdate is None:
            errors.append(f"{tag}.source.date: richiesta per uno stato VERIFICATO")
        assumptions = est.get("assumptions")
        if value is not None and method in ("top_down", "bottom_up"):
            if not isinstance(assumptions, list) or not assumptions:
                errors.append(f"{tag}.assumptions: ipotesi esplicite richieste per una stima {method}")
        if isinstance(assumptions, list):
            for a in assumptions:
                if not isinstance(a, dict) or not _text(a.get("text")) or a.get("status") not in STATUSES:
                    errors.append(f"{tag}.assumptions: ogni ipotesi richiede text e status del vocabolario")

        computable, expected = _recompute(est, tag, errors)
        if computable:
            if value is None or abs(value - expected) > max(REL_TOL * abs(expected), 1e-9):
                errors.append(f"{tag}.value: {value!r} diverso dal valore ricalcolato {expected!r}")
        else:
            inp = est.get("inputs")
            if isinstance(inp, dict) and any(v is None for v in inp.values()):
                if value is not None:
                    errors.append(f"{tag}.value: input mancanti, il valore deve essere null (non 0)")
                if status != "MANCANTE" or not _text(est.get("reason")):
                    errors.append(f"{tag}: input mancanti, richiesti status MANCANTE e reason")
            elif value is not None and method != "dichiarato" and inp is None:
                errors.append(f"{tag}: valore senza input ricalcolabili, usare method 'dichiarato' con fonte")
        if level in by_level:
            by_level[level].append(est)

    # coerenza TAM >= SAM >= SOM (stime con valore, stesso metodo di riferimento non richiesto)
    def vals(lv):
        return [e["value"] for e in by_level[lv] if isinstance(e.get("value"), (int, float))]
    for hi, lo in (("TAM", "SAM"), ("SAM", "SOM"), ("TAM", "SOM")):
        if vals(hi) and vals(lo) and min(vals(hi)) < max(vals(lo)):
            errors.append(f"{hi} inferiore a {lo}: perimetri non annidati o stime incoerenti")

    # più metodi per lo stesso livello: nota di confronto obbligatoria
    for lv in LEVELS:
        methods = {e.get("method") for e in by_level[lv] if e.get("value") is not None}
        if {"top_down", "bottom_up"} <= methods and not _text(doc.get("cross_check_note")):
            errors.append(f"{lv}: stime top_down e bottom_up presenti, richiesta cross_check_note con la differenza e la sua lettura")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_market.py <scheda.json>", file=sys.stderr)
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
