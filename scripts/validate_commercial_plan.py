#!/usr/bin/env python3
"""Valida una scheda di piano commerciale (obiettivi, canali, attività, budget, funnel, KPI).

Controlla forma e coerenza di obiettivi, budget, canali, attività, ingressi del modello (volumi,
conversioni, prezzi, margini, costi), funnel, scenario di ricavi e definizioni dei KPI; non valuta
la qualità del piano né la sostenibilità finanziaria.
Regole: stati del vocabolario comune; obiettivi, budget e ingressi numerici solo dichiarati
dall'utente (DICHIARATO o IPOTESI con riferimento al messaggio), da documento esaminato e datato
(VERIFICATO) o approvati (DECISIONE_APPROVATA), mai formulati dall'agente; dato mancante null
(mai 0 né segnaposto); periodi e date mai come testo libero (YYYY, YYYY-MM, YYYY-MM-DD); valuta
unica; somma delle voci di budget non oltre il totale; funnel con volumi non crescenti e conversioni
coerenti coi volumi; scenario di ricavi ricalcolato dagli ingressi (volume x conversione x prezzo),
sempre ipotetico; CAC, LTV e ROAS con definizione, finestra, coorte e modello di attribuzione,
mai causale, denominatore nullo = non calcolabile; riferimenti (id) esistenti; nessuna promessa di
risultati, nessuna valutazione di sostenibilità, nessuna azione automatica; COMPLETO incompatibile
con perimetro, periodo o valuta ignoti, dati mancanti o da confermare, ipotesi, proposte
e documenti non esaminati.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from marketing_common import *  # noqa: E402,F401,F403
from marketing_common import _iso, _text, _real_text, _num, _walk, _id, _gaps_and_decisions, _context, _outcome, _run, _any_examined, _status_and_sources, _pdate, _bounds  # noqa: E402,F401
from marketing_common import common_sections, check_outcome_precedence, cited_unexamined, check_approvals  # noqa: E402

OBJ_RE = re.compile(r"^OBJ-\d{2,}$")
CHN_RE = re.compile(r"^CHN-\d{2,}$")
BUD_RE = re.compile(r"^BUD-\d{2,}$")
ACT_RE = re.compile(r"^ACT-\d{2,}$")
MTR_RE = re.compile(r"^MTR-\d{2,}$")
FNL_RE = re.compile(r"^FNL-\d{2,}$")
IPO_RE = re.compile(r"^IPO-\d{2,}$")
RIC_RE = re.compile(r"^RIC-\d{2,}$")
KPI_RE = re.compile(r"^KPI-\d{2,}$")
CUR_RE = re.compile(r"^[A-Z]{3}$")
COMPLETE_OK = ("VERIFICATO", "DICHIARATO", "NON_APPLICABILE", "DECISIONE_APPROVATA")
VALUE_STATUSES = ("VERIFICATO", "DICHIARATO", "IPOTESI", "DECISIONE_APPROVATA")
OBJECTIVE_STATUSES = ("DICHIARATO", "IPOTESI", "PROPOSTA", "DA_CONFERMARE", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE")
MODEL_STATUSES = ("IPOTESI", "PROPOSTA", "DA_CONFERMARE", "DECISIONE_APPROVATA", "NON_APPLICABILE")
ASSUMPTION_STATUSES = ("IPOTESI", "PROPOSTA", "DA_CONFERMARE", "DICHIARATO", "DECISIONE_APPROVATA")
MTR_KINDS = ("volume", "conversione", "prezzo", "margine", "costo")
KPI_KINDS = ("CAC", "LTV", "ROAS", "CONVERSIONE", "ALTRO")
MARGIN_BASES = ("margine", "ricavi")
WINDOW_UNITS = ("giorni", "mesi")
FACT_KINDS = ("margine", "costo")
FORBIDDEN = {}
for _k in ("punteggio", "score", "ranking", "rank", "winner", "vincitore", "migliore", "canale_migliore",
           "best_channel", "raccomandata", "recommended", "preferred", "preferita"):
    FORBIDDEN[_k] = "nessun punteggio, classifica o raccomandazione: la scelta resta all'utente"
for _k in ("previsione_garantita", "guaranteed_forecast", "ricavi_garantiti", "ricavi_attesi", "expected_revenue",
           "forecast", "previsione", "roi_garantito", "guaranteed_roi"):
    FORBIDDEN[_k] = "nessuna promessa di risultati: lo scenario di ricavi è un'ipotesi di calcolo"
for _k in ("sostenibilita_finanziaria", "financial_sustainability", "break_even", "payback", "npv", "van", "tir", "irr"):
    FORBIDDEN[_k] = "la sostenibilità finanziaria non è valutata qui: delegata ai cataloghi finanziari"
for _k in ("launch", "auto_launch", "campagna_automatica", "esegui", "publish", "pubblica", "invia"):
    FORBIDDEN[_k] = "nessuna campagna o azione esterna automatica"
for _k in ("attribuzione_causale", "causal_attribution", "effetto_causale"):
    FORBIDDEN[_k] = "nessuna attribuzione causale presunta"


def _period(p, tag, errors):
    """Periodo {start, end}, ciascuno null o data anche incompleta. Restituisce (inizio, fine) o None."""
    if p is None:
        return None
    if not isinstance(p, dict):
        errors.append(f"{tag}: oggetto {{start, end}} oppure null (mai un testo libero)")
        return None
    ok = True
    for k in ("start", "end"):
        v = p.get(k)
        if v is not None and not _pdate(v):
            errors.append(f"{tag}.{k}: data YYYY, YYYY-MM o YYYY-MM-DD oppure null (mai un testo libero)")
            ok = False
    if not ok or p.get("start") is None or p.get("end") is None:
        return None
    a, b = _bounds(p["start"])[0], _bounds(p["end"])[1]
    if a > b:
        errors.append(f"{tag}: start successivo a end")
        return None
    return a, b


def _inside(inner, outer, tag, errors):
    if inner and outer and (inner[0] < outer[0] or inner[1] > outer[1]):
        errors.append(f"{tag}: periodo fuori dal periodo del piano")


def _item(obj, tag, rx, example, seen, errors, as_of, allowed=None):
    if not isinstance(obj, dict):
        errors.append(f"{tag}: deve essere un oggetto")
        return None, None
    i = _id(obj, rx, tag, seen, errors, example)
    status, _ = _status_and_sources(obj, tag, as_of, errors, allowed)
    return i, status


def _number(obj, key, tag, errors, status, has_source, unit_needed=True, currency_needed=False, what="valore"):
    """Valore numerico: > 0 o null; con valore servono unità, stato ammesso e fonte con riferimento."""
    v = obj.get(key)
    for f in ("unit", "currency"):
        if obj.get(f) is not None and not _real_text(obj.get(f)):
            errors.append(f"{tag}.{f}: testo oppure null (mai un segnaposto)")
    if obj.get("currency") is not None and _real_text(obj.get("currency")) and not CUR_RE.match(obj["currency"]):
        errors.append(f"{tag}.currency: codice di tre lettere maiuscole (es. EUR) oppure null")
    if v is None:
        return None
    if not _num(v) or v <= 0:
        errors.append(f"{tag}.{key}: numero > 0 oppure null (il dato mancante non è 0)")
        return None
    if status not in VALUE_STATUSES:
        errors.append(f"{tag}: un {what} numerico è ammesso solo con stato VERIFICATO (documento esaminato), DICHIARATO o IPOTESI (indicati dall'utente, con riferimento) o DECISIONE_APPROVATA; mai formulato dall'agente (stati ammessi: {STATUS_LIST})")
    elif not has_source:
        errors.append(f"{tag}.source.ref: {what} numerico solo con riferimento a chi lo ha indicato (messaggio e data) o al documento")
    if unit_needed and not _real_text(obj.get("unit")):
        errors.append(f"{tag}.unit: unità richiesta per un valore numerico")
    if currency_needed and not _real_text(obj.get("currency")):
        errors.append(f"{tag}.currency: valuta richiesta")
    return v


def _simple_list(doc, key, errors):
    v = doc.get(key)
    if not isinstance(v, list):
        errors.append(f"{key}: elenco richiesto (anche vuoto)")
        return []
    return v


def _close(a, b, rel=0.01):
    return abs(a - b) <= rel * max(abs(a), abs(b))


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors, FORBIDDEN)
    outcome = doc.get("outcome")
    complete = outcome == "COMPLETO"
    blocked = outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
    ctx = _context(doc, errors, complete, _any_examined(doc))
    as_of = ctx.get("as_of")
    plan = _period(ctx.get("period"), "context.period", errors)
    pnull = ctx.get("period") is None or not isinstance(ctx.get("period"), dict) or \
        ctx["period"].get("start") is None or ctx["period"].get("end") is None
    if not _real_text(ctx.get("geography")) and ctx.get("geography") is not None:
        errors.append("context.geography: testo oppure null se non fornito (non un segnaposto)")
    cur = ctx.get("currency")
    if cur is not None and not (isinstance(cur, str) and CUR_RE.match(cur)):
        errors.append("context.currency: codice di tre lettere maiuscole (es. EUR) oppure null")
    if complete and (ctx.get("geography") is None or pnull or cur is None):
        errors.append("context: geography, period (start e end) o currency null (perimetro ignoto) incompatibile con esito COMPLETO")
    _outcome(doc, errors)

    objectives, channels = _simple_list(doc, "objectives", errors), _simple_list(doc, "channels", errors)
    bitems, activities = _simple_list(doc, "budget_items", errors), _simple_list(doc, "activities", errors)
    inputs, funnel = _simple_list(doc, "inputs", errors), _simple_list(doc, "funnel", errors)
    assumptions, kpis = _simple_list(doc, "assumptions", errors), _simple_list(doc, "kpis", errors)
    btotal, model = doc.get("budget_total"), doc.get("revenue_model")
    if btotal is not None and not isinstance(btotal, dict):
        errors.append("budget_total: oggetto oppure null")
        btotal = None
    if model is not None and not isinstance(model, dict):
        errors.append("revenue_model: oggetto oppure null")
        model = None
    registered = any((objectives, channels, bitems, activities, inputs, funnel, assumptions, kpis, btotal, model))
    if not blocked and not registered:
        errors.append("objectives: almeno un elemento registrato richiesto (scheda vuota solo con esito BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI)")

    tr = Track(COMPLETE_OK)
    seen, currencies = set(), set()
    obj_ids, chn_ids, bud_amount, mtr, ipo_ids = set(), set(), {}, {}, set()

    for n, o in enumerate(objectives):
        tag = o.get("id") if isinstance(o, dict) and isinstance(o.get("id"), str) else f"objectives[{n}]"
        i, st = _item(o, tag, OBJ_RE, "OBJ-nn (es. OBJ-01)", seen, errors, as_of, OBJECTIVE_STATUSES)
        if not isinstance(o, dict):
            continue
        if not _real_text(o.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        if o.get("metric") is not None and not _real_text(o.get("metric")):
            errors.append(f"{tag}.metric: testo oppure null (mai un segnaposto)")
        osrc = o.get("source")
        v = _number(o, "target_value", tag, errors, st, isinstance(osrc, dict) and _text(osrc.get("ref")), what="obiettivo")
        per = _period(o.get("period"), f"{tag}.period", errors)
        _inside(per, plan, f"{tag}.period", errors)
        if complete and (v is None or per is None):
            errors.append(f"{tag}: COMPLETO richiede per ogni obiettivo target_value, unit e period (start e end)")
        if i:
            obj_ids.add(i)
        tr.add(tag, {**o, "value": v}, st)
    for n, c in enumerate(channels):
        tag = c.get("id") if isinstance(c, dict) and isinstance(c.get("id"), str) else f"channels[{n}]"
        i, st = _item(c, tag, CHN_RE, "CHN-nn (es. CHN-01)", seen, errors, as_of)
        if not isinstance(c, dict):
            continue
        if not _real_text(c.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        if i:
            chn_ids.add(i)
        tr.add(tag, c, st)

    def money(o, tag, st, key, what):
        src = o.get("source")
        v = _number(o, key, tag, errors, st, isinstance(src, dict) and _text(src.get("ref")), unit_needed=False, what=what)
        if v is not None:
            if not _real_text(o.get("currency")):
                errors.append(f"{tag}.currency: valuta richiesta per un importo")
            else:
                currencies.add(o["currency"])
        return v

    if btotal is not None:
        tag = "budget_total"
        _, st = _item(btotal, tag, BUD_RE, "BUD-nn (es. BUD-90)", seen, errors, as_of)
        total_v = money(btotal, tag, st, "amount", "importo")
        _inside(_period(btotal.get("period"), f"{tag}.period", errors), plan, f"{tag}.period", errors)
        tr.add(tag, {**btotal, "value": total_v}, st)
    else:
        total_v = None
    sum_items, all_known = 0, True
    for n, b in enumerate(bitems):
        tag = b.get("id") if isinstance(b, dict) and isinstance(b.get("id"), str) else f"budget_items[{n}]"
        i, st = _item(b, tag, BUD_RE, "BUD-nn (es. BUD-01)", seen, errors, as_of)
        if not isinstance(b, dict):
            continue
        if not _real_text(b.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        v = money(b, tag, st, "amount", "importo")
        _inside(_period(b.get("period"), f"{tag}.period", errors), plan, f"{tag}.period", errors)
        if b.get("channel_id") is not None and b.get("channel_id") not in chn_ids:
            errors.append(f"{tag}.channel_id: {b.get('channel_id')!r} non è un canale dichiarato in channels")
        if v is None:
            all_known = False
        else:
            sum_items += v
        if i:
            bud_amount[i] = v
        if complete and v is None:
            errors.append(f"{tag}.amount: COMPLETO richiede un importo per ogni voce di budget")
        tr.add(tag, {**b, "value": v}, st)
    if total_v is not None and bitems and sum_items > total_v * 1.0000001:
        errors.append("budget_items: la somma delle voci supera budget_total")
    if complete and total_v is None:
        errors.append("budget_total: COMPLETO richiede un budget totale con importo")
    if complete and not bitems:
        errors.append("budget_items: COMPLETO richiede almeno una voce di budget")
    if len(currencies) > 1:
        errors.append("budget: importi in valute diverse; una sola valuta per scheda")
    elif currencies and cur is not None and currencies != {cur}:
        errors.append(f"budget: la valuta degli importi {sorted(currencies)[0]} è diversa da context.currency {cur}")
    elif currencies and cur is None:
        errors.append("context.currency: richiesta quando sono presenti importi")

    for n, a in enumerate(assumptions):
        tag = a.get("id") if isinstance(a, dict) and isinstance(a.get("id"), str) else f"assumptions[{n}]"
        i, st = _item(a, tag, IPO_RE, "IPO-nn (es. IPO-01)", seen, errors, as_of, ASSUMPTION_STATUSES)
        if not isinstance(a, dict):
            continue
        if not _real_text(a.get("text")):
            errors.append(f"{tag}.text: testo non vuoto richiesto (mai un segnaposto)")
        # ipotesi numerica dell'utente (es. retention annua): valore nel campo numerico, mai nel testo
        asrc = a.get("source")
        _number(a, "value", tag, errors, st, isinstance(asrc, dict) and _text(asrc.get("ref")), what="valore di ipotesi")
        if i:
            ipo_ids.add(i)

    for n, m in enumerate(inputs):
        tag = m.get("id") if isinstance(m, dict) and isinstance(m.get("id"), str) else f"inputs[{n}]"
        i, st = _item(m, tag, MTR_RE, "MTR-nn (es. MTR-01)", seen, errors, as_of)
        if not isinstance(m, dict):
            continue
        kind = m.get("kind")
        if kind not in MTR_KINDS:
            errors.append(f"{tag}.kind: uno tra {', '.join(MTR_KINDS)}")
        if not _real_text(m.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        src = m.get("source")
        v = _number(m, "value", tag, errors, st, isinstance(src, dict) and _text(src.get("ref")))
        per = _period(m.get("period"), f"{tag}.period", errors)
        hist = m.get("historical", False)
        if not isinstance(hist, bool):
            errors.append(f"{tag}.historical: true (dato consuntivo di un periodo passato) o false")
            hist = False
        if not hist:
            _inside(per, plan, f"{tag}.period", errors)
        elif st not in ("VERIFICATO", "DICHIARATO", "MANCANTE", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI"):
            errors.append(f"{tag}: un dato storico (historical true) è un fatto: VERIFICATO, DICHIARATO o, se manca, MANCANTE/DA_CONFERMARE (mai IPOTESI o PROPOSTA)")
        if complete and v is not None and (hist or kind in FACT_KINDS) and st != "VERIFICATO":
            errors.append(f"{tag}: COMPLETO richiede VERIFICATO per un fatto (margine, costo o dato storico) con valore; {st} non basta")
        if v is not None:
            if kind == "conversione" and (m.get("unit") != "rapporto" or v > 1):
                errors.append(f"{tag}: una conversione è un rapporto con unit 'rapporto' e valore tra 0 (escluso) e 1")
            if kind == "margine" and m.get("unit") == "rapporto" and v > 1:
                errors.append(f"{tag}: un margine in rapporto ha valore tra 0 (escluso) e 1")
            if kind == "margine" and m.get("unit") != "rapporto" and not _real_text(m.get("currency")):
                errors.append(f"{tag}.currency: valuta richiesta per un margine in importo")
            if kind in ("prezzo", "costo") and not _real_text(m.get("currency")):
                errors.append(f"{tag}.currency: valuta richiesta per {kind}")
            if kind == "volume" and per is None and (complete or hist):
                errors.append(f"{tag}.period: un volume con valore richiede period con start e end (senza periodo è ammesso solo con esito non COMPLETO e non entra nello scenario di ricavi)")
            if m.get("currency") is not None and cur is not None and m["currency"] != cur:
                errors.append(f"{tag}.currency: diversa da context.currency {cur}")
            if m.get("currency") is not None and cur is None:
                errors.append("context.currency: richiesta quando sono presenti importi")
        if i:
            mtr[i] = (kind, v, m.get("unit"), m.get("currency"), per)
        tr.add(tag, {**m, "value": v}, st)

    stages = []
    for n, f in enumerate(funnel):
        tag = f.get("id") if isinstance(f, dict) and isinstance(f.get("id"), str) else f"funnel[{n}]"
        if not isinstance(f, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        _id(f, FNL_RE, tag, seen, errors, "FNL-nn (es. FNL-01)")
        if not _real_text(f.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        order = f.get("order")
        if not isinstance(order, int) or isinstance(order, bool) or order < 1:
            errors.append(f"{tag}.order: intero >= 1")
            order = None
        if f.get("channel_id") is not None and f.get("channel_id") not in chn_ids:
            errors.append(f"{tag}.channel_id: {f.get('channel_id')!r} non è un canale dichiarato in channels")
        for key, kind in (("volume_id", "volume"), ("conversion_id", "conversione")):
            ref = f.get(key)
            if ref is None:
                continue
            if ref not in mtr:
                errors.append(f"{tag}.{key}: {ref!r} non è un ingresso dichiarato in inputs")
            elif mtr[ref][0] != kind:
                errors.append(f"{tag}.{key}: {ref} non è di tipo {kind}")
        stages.append((order, tag, f))
    orders = [s[0] for s in stages if s[0] is not None]
    if len(orders) != len(set(orders)):
        errors.append("funnel: order duplicato")
    stages.sort(key=lambda s: (s[0] is None, s[0]))
    prev = None
    for idx, (order, tag, f) in enumerate(stages):
        vol = mtr.get(f.get("volume_id"))
        conv = mtr.get(f.get("conversion_id"))
        if idx == 0 and f.get("conversion_id") is not None:
            errors.append(f"{tag}.conversion_id: il primo stadio del funnel non ha conversione dallo stadio precedente")
        if prev and vol and prev[1] is not None and vol[1] is not None and vol[2] == prev[2] and vol[4] == prev[4]:
            if vol[1] > prev[1]:
                errors.append(f"{tag}: il volume dello stadio supera quello dello stadio precedente")
            elif conv and conv[1] is not None and not _close(conv[1], vol[1] / prev[1], 0.02):
                errors.append(f"{tag}: la conversione non coincide con il rapporto fra i volumi degli stadi")
        prev = vol

    if model is not None:
        tag = "revenue_model"
        _id(model, RIC_RE, tag, seen, errors, "RIC-nn (es. RIC-01)")
        st = model.get("status")
        if st not in MODEL_STATUSES:
            errors.append(f"{tag}.status: {st!r} non ammesso per uno scenario; stati ammessi: {', '.join(MODEL_STATUSES)} (mai VERIFICATO o DICHIARATO: è un calcolo da ipotesi, non un dato)")
        if st == "NON_APPLICABILE" and not _text(model.get("reason")):
            errors.append(f"{tag}.reason: motivo richiesto per NON_APPLICABILE")
        aids = model.get("assumption_ids")
        if not isinstance(aids, list) or not aids:
            errors.append(f"{tag}.assumption_ids: elenco non vuoto di IPO-nn (ogni scenario dichiara le sue ipotesi)")
            aids = []
        for a in aids:
            if a not in ipo_ids:
                errors.append(f"{tag}.assumption_ids: {a!r} non è un'ipotesi dichiarata in assumptions")
        refs = {}
        for key, kind, req in (("volume_id", "volume", True), ("conversion_id", "conversione", False), ("price_id", "prezzo", True)):
            ref = model.get(key)
            if ref is None:
                if req:
                    errors.append(f"{tag}.{key}: richiesto (ingresso di tipo {kind})")
                continue
            if ref not in mtr:
                errors.append(f"{tag}.{key}: {ref!r} non è un ingresso dichiarato in inputs")
            elif mtr[ref][0] != kind:
                errors.append(f"{tag}.{key}: {ref} non è di tipo {kind}")
            else:
                refs[key] = mtr[ref]
        res = model.get("result")
        if res is not None and (not _num(res) or res <= 0):
            errors.append(f"{tag}.result: numero > 0 oppure null (il dato mancante non è 0)")
        elif res is not None:
            needed = ["volume_id", "price_id"] + (["conversion_id"] if model.get("conversion_id") is not None else [])
            if any(k not in refs or refs[k][1] is None for k in needed):
                errors.append(f"{tag}.result: richiede valori noti per tutti gli ingressi; altrimenti null (non calcolabile)")
            elif refs["volume_id"][4] is None:
                errors.append(f"{tag}.result: il volume non ha periodo (start e end): result null finché l'utente non lo indica")
            else:
                exp = refs["volume_id"][1] * refs["price_id"][1] * (refs["conversion_id"][1] if "conversion_id" in refs else 1)
                if not _close(res, exp):
                    errors.append(f"{tag}.result: non coincide con volume x conversione x prezzo degli ingressi dichiarati")
                if refs["volume_id"][2] != refs["price_id"][2]:
                    errors.append(f"{tag}: unità del volume e del prezzo diverse")
                if model.get("currency") != refs["price_id"][3]:
                    errors.append(f"{tag}.currency: diversa dalla valuta del prezzo")
        if model.get("currency") is not None and not _real_text(model.get("currency")):
            errors.append(f"{tag}.currency: testo oppure null")

    for n, a in enumerate(activities):
        tag = a.get("id") if isinstance(a, dict) and isinstance(a.get("id"), str) else f"activities[{n}]"
        i, st = _item(a, tag, ACT_RE, "ACT-nn (es. ACT-01)", seen, errors, as_of)
        if not isinstance(a, dict):
            continue
        if not _real_text(a.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        if a.get("channel_id") not in chn_ids:
            errors.append(f"{tag}.channel_id: {a.get('channel_id')!r} non è un canale dichiarato in channels")
        oids = a.get("objective_ids")
        if not isinstance(oids, list):
            errors.append(f"{tag}.objective_ids: elenco di OBJ-nn (anche vuoto)")
            oids = []
        for o in oids:
            if o not in obj_ids:
                errors.append(f"{tag}.objective_ids: {o!r} non è un obiettivo dichiarato in objectives")
        if complete and not oids:
            errors.append(f"{tag}.objective_ids: COMPLETO richiede almeno un obiettivo per attività")
        if a.get("budget_item_id") is not None and a.get("budget_item_id") not in bud_amount:
            errors.append(f"{tag}.budget_item_id: {a.get('budget_item_id')!r} non è una voce di budget dichiarata in budget_items")
        if a.get("owner") is not None and not _real_text(a.get("owner")):
            errors.append(f"{tag}.owner: testo oppure null (mai un segnaposto)")
        _inside(_period(a.get("period"), f"{tag}.period", errors), plan, f"{tag}.period", errors)
        tr.add(tag, a, st)

    for n, k in enumerate(kpis):
        tag = k.get("id") if isinstance(k, dict) and isinstance(k.get("id"), str) else f"kpis[{n}]"
        i, st = _item(k, tag, KPI_RE, "KPI-nn (es. KPI-01)", seen, errors, as_of)
        if not isinstance(k, dict):
            continue
        kind = k.get("kind")
        if kind not in KPI_KINDS:
            errors.append(f"{tag}.kind: uno tra {', '.join(KPI_KINDS)}")
        if not _real_text(k.get("name")):
            errors.append(f"{tag}.name: testo non vuoto richiesto (mai un segnaposto)")
        if not _real_text(k.get("definition")):
            errors.append(f"{tag}.definition: definizione in testo richiesta (senza cifre: i numeri stanno nei campi numerici)")
        if k.get("causal_claim") not in (None, False):
            errors.append(f"{tag}.causal_claim: l'attribuzione non è presunta causale (false oppure assente)")
        for f in ("cohort", "attribution_model"):
            if k.get(f) is not None and not _real_text(k.get(f)):
                errors.append(f"{tag}.{f}: testo oppure null (mai un segnaposto)")
        for f in ("window_days", "horizon_months"):
            v = k.get(f)
            if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v <= 0):
                errors.append(f"{tag}.{f}: intero > 0 oppure null")
        w = k.get("window")
        if w is not None:
            if not isinstance(w, dict) or not isinstance(w.get("value"), int) or isinstance(w.get("value"), bool) \
                    or w["value"] <= 0 or w.get("unit") not in WINDOW_UNITS:
                errors.append(f"{tag}.window: oggetto {{value (intero > 0), unit ({' o '.join(WINDOW_UNITS)})}} oppure null, nell'unità indicata dall'utente (nessuna conversione)")
            elif k.get("window_days") is not None:
                errors.append(f"{tag}: window e window_days insieme; indicare la finestra una sola volta")
        _reported(k, tag, errors, as_of, complete)
        if k.get("margin_basis") is not None and k.get("margin_basis") not in MARGIN_BASES:
            errors.append(f"{tag}.margin_basis: uno tra {', '.join(MARGIN_BASES)} oppure null")
        if k.get("objective_id") is not None and k.get("objective_id") not in obj_ids:
            errors.append(f"{tag}.objective_id: {k.get('objective_id')!r} non è un obiettivo dichiarato in objectives")
        rid = k.get("retention_assumption_id")
        if rid is not None and rid not in ipo_ids:
            errors.append(f"{tag}.retention_assumption_id: {rid!r} non è un'ipotesi dichiarata in assumptions")
        src = k.get("source")
        v = _number(k, "value", tag, errors, st, isinstance(src, dict) and _text(src.get("ref")))
        for f in ("numerator_value", "denominator_value"):
            x = k.get(f)
            if x is not None and (not _num(x) or x < 0):
                errors.append(f"{tag}.{f}: numero >= 0 oppure null")
        num, den = k.get("numerator_value"), k.get("denominator_value")
        if _num(den) and den == 0:
            if v is not None or st not in ("NON_APPLICABILE", "MANCANTE"):
                errors.append(f"{tag}: denominatore nullo: indicatore non calcolabile (value null, stato NON_APPLICABILE o MANCANTE con motivo)")
        if v is not None:
            if not (_num(num) and _num(den) and den > 0):
                errors.append(f"{tag}: un indicatore con valore richiede numeratore e denominatore noti (denominatore > 0)")
            elif not _close(v, num / den):
                errors.append(f"{tag}.value: non coincide con numeratore / denominatore")
            if kind == "ROAS" and k.get("unit") != "rapporto":
                errors.append(f"{tag}.unit: il ROAS è un rapporto ricavi attribuiti / spesa pubblicitaria (unit 'rapporto'), non un profitto")
            if kind in ("CAC", "LTV") and not _real_text(k.get("currency")):
                errors.append(f"{tag}.currency: valuta richiesta per {kind}")
            miss = _missing_kpi_fields(k, kind)
            if miss:
                errors.append(f"{tag}: un {kind} con valore richiede {', '.join(miss)} (finestra, coorte, attribuzione, orizzonte e ipotesi di retention non si presumono)")
        elif complete and kind in ("CAC", "LTV", "ROAS"):
            miss = _missing_kpi_fields(k, kind)
            if miss:
                errors.append(f"{tag}: COMPLETO richiede per {kind} {', '.join(miss)}")
        tr.add(tag, {**k, "value": v}, st)

    if complete:
        if not (objectives and channels and activities and kpis):
            errors.append("outcome: COMPLETO richiede almeno un obiettivo, un canale, un'attività e un indicatore")
        tr.check_complete(errors)
    _n_ref, n_ms = common_sections(doc, errors)
    check_outcome_precedence(doc, errors, tr.has_result, n_ms > 0 or cited_unexamined(doc, typed=True))
    _gaps_and_decisions(doc, errors)
    check_approvals(doc, errors, complete)
    return errors


def _required_kpi_fields(kind):
    """Campi di definizione richiesti; «window_days» è soddisfatto anche da «window» (giorni o mesi).
    L'LTV non richiede una finestra: è definito da orizzonte, base e ipotesi di retention (passo 7)."""
    return {
        "CAC": ("window_days", "cohort", "attribution_model"),
        "ROAS": ("window_days", "attribution_model"),
        "LTV": ("cohort", "horizon_months", "margin_basis", "retention_assumption_id"),
    }.get(kind, ())


def _missing_kpi_fields(k, kind):
    miss = []
    for f in _required_kpi_fields(kind):
        if f == "window_days":
            if k.get("window_days") is None and k.get("window") is None:
                miss.append("window_days o window")
        elif k.get(f) is None:
            miss.append(f)
    return miss


def _reported(k, tag, errors, as_of, complete):
    """kpis[].reported: valore consuntivo dell'indicatore riferito dall'utente o da un documento
    (es. «il CAC l'anno scorso è stato…»). Distinto da value (calcolato da numeratore e denominatore):
    non si usa come costo unitario né come obiettivo."""
    r = k.get("reported")
    if r is None:
        return
    rtag = f"{tag}.reported"
    if not isinstance(r, dict):
        errors.append(f"{rtag}: oggetto {{value, unit, currency, period, status, source}} oppure null")
        return
    st, _ = _status_and_sources(r, rtag, as_of, errors, ("VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "CONFLITTO_FONTI", "NON_VERIFICABILE"))
    src = r.get("source")
    v = _number(r, "value", rtag, errors, st, isinstance(src, dict) and _text(src.get("ref")), what="valore riportato")
    if v is None and st in ("VERIFICATO", "DICHIARATO"):
        errors.append(f"{rtag}.value: un valore riportato {st} ha un numero")
    _period(r.get("period"), f"{rtag}.period", errors)
    if complete and v is not None and st != "VERIFICATO":
        errors.append(f"{rtag}: COMPLETO richiede VERIFICATO per un consuntivo riportato; {st} non basta")


if __name__ == "__main__":
    sys.exit(_run(validate, sys.argv, "validate_commercial_plan.py"))
