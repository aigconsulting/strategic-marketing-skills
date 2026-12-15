#!/usr/bin/env python3
"""Valida una scheda di dimensionamento di mercato (TAM, SAM, SOM).

Controlla forma, ricalcolabilità e coerenza; non valuta la bontà della stima.
Regole: perimetro e unità omogenei, TAM >= SAM >= SOM, SOM mai VERIFICATO (è una stima di
capacità), stime ricalcolate dagli input, ipotesi esplicite, dato mancante null (mai 0),
nessuna promessa di ricavi.
"""
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marketing_common import (  # noqa: E402
    STATUSES, STATUS_LIST, OUTCOMES, PLACEHOLDERS, _PH, _iso, _src_date, _after, _text, _real_text, _num, _run, check_as_of,
    common_sections, check_outcome_precedence, cited_unexamined,
)

LEVELS = ("TAM", "SAM", "SOM")
METHODS = {"top_down", "bottom_up", "dichiarato"}
FORBIDDEN_KEYS = {
    "ricavi_garantiti", "guaranteed_revenue", "previsione_certa", "quota_certa", "garantito",
}
ID_RE = re.compile(r"^[A-Z]{2,5}-\d{2,}$")
REL_TOL = 1e-9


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
    complete = doc.get("outcome") == "COMPLETO"
    ests = doc.get("estimates")
    has_value = isinstance(ests, list) and any(
        isinstance(e, dict) and e.get("value") is not None for e in ests)
    # campi del perimetro non forniti: null (mai un segnaposto), ammesso con esito non COMPLETO;
    # unità e valuta servono appena una stima ha un valore (non si inventano prima)
    for f in ("subject", "geography", "category", "segment", "period", "unit", "currency"):
        v = ctx.get(f)
        if v is not None:
            if not _real_text(v):
                errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
            continue
        if complete:
            errors.append(f"context.{f}: null incompatibile con esito COMPLETO")
        elif f in ("unit", "currency") and has_value:
            errors.append(f"context.{f}: richiesto quando una stima ha un valore (unità e valuta del perimetro)")
    check_as_of(ctx, errors, complete)

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {sorted(OUTCOMES)}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")

    ests = doc.get("estimates")
    blocked = outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
    _n_ref, n_ms = common_sections(doc, errors)
    if not isinstance(ests, list) or (not ests and not blocked):
        errors.append("estimates: elenco richiesto, non vuoto salvo esito BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI (scheda minima: nessuna stima fittizia)")
        return errors
    check_outcome_precedence(doc, errors, has_value, n_ms > 0 or cited_unexamined(doc))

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
        if sdate is not None and not _src_date(sdate):
            errors.append(f"{tag}.source.date: data ISO (AAAA-MM-GG) o mensile (AAAA-MM) oppure null se non nota")
        if isinstance(src, dict) and "examined" in src and not isinstance(src["examined"], bool):
            errors.append(f"{tag}.source.examined: true o false")
        if status == "VERIFICATO" and sdate is None:
            errors.append(f"{tag}.source.date: richiesta per uno stato VERIFICATO")
        if status == "VERIFICATO" and not (isinstance(src, dict) and src.get("examined") is True):
            errors.append(f"{tag}.source.examined: VERIFICATO richiede il testo della fonte esaminato (incollato o allegato, examined true); una fonte citata e non fornita resta DICHIARATO")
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


if __name__ == "__main__":
    sys.exit(_run(validate, sys.argv, "validate_market.py"))
