"""Funzioni comuni ai validatori di strategic-marketing-skills.

Importato dai validatori in scripts/ (anche con python3 -I da una copia isolata del repository:
ogni validatore aggiunge la propria cartella a sys.path prima dell'importazione).
Regole comuni: vedi references/marketing-contract.md.
"""
import json
import calendar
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
SOURCE_TYPES = ("dichiarazione_utente", "documento")
FLAGGED = ("MANCANTE", "CONFLITTO_FONTI", "NON_VERIFICABILE", "DA_CONFERMARE")
DEC_RE = re.compile(r"^DEC-\d{2,}$")
PLACEHOLDERS = {
    "n.d.", "nd", "n/d", "n.a.", "na", "n/a", "non indicato", "non indicata", "non noto", "non nota",
    "non specificato", "non specificata", "non disponibile", "da definire", "da indicare", "tbd",
    "sconosciuto", "sconosciuta", "ignoto", "ignota", "unknown", "-", "--", "?", "xxx", "null", "none",
}
_PH = {p.rstrip(".") for p in PLACEHOLDERS}
# Conclusioni di merito, garanzie e attestazioni: controllo lessicale sui campi di output.
MERIT_RE = re.compile(
    r"\bgaranti(?:to|ta|ti|te|sce|scono|amo|re)\b|\bcertamente\b|\bsicuramente\b|\bconsigliamo\b|"
    r"\bconsigliat[oaie]\b|\braccomand(?:o|iamo|ato|ata|ati|ate)\b|\bconviene\b|\bdovresti\b|\bti\s+consiglio\b|"
    r"\bla\s+scelta\s+(?:migliore|giusta)\b|\bottimale\b|\bvincente\b|\bin\s+regola\b|\ba\s+norma\b|"
    r"\bconforme\s+(?:alla|alle|al|ai)\b|\bcompliant\b|\bmigliore\b",
    re.IGNORECASE,
)
# Cifre e soglie nei campi descrittivi: devono stare nei campi numerici.
# espressioni tecniche dei documenti che contengono parole di merito ma non sono un parere della skill
TECHNICAL_RE = re.compile(r"\bprezz[oi]\s+(?:di\s+vendita\s+|al\s+pubblico\s+)?consigliat[oi]\b", re.IGNORECASE)
DESC_NUM_RE = re.compile(
    r"\d[\d.,]*\s*(?:%|€|eur\b|euro\b|giorni\b|mesi\b|settimane\b|anni\b)|[€$]\s*\d|"
    r"\b\d{1,3}(?:[.,]\d{3})+\b|\b\d{5,}\b",
    re.IGNORECASE,
)
DESCRIPTIVE_KEYS = {"definition", "note", "notes", "description", "numerator", "denominator", "basis"}
EXEMPT_TEXT_KEYS = {"outcome_reason", "reason", "ref", "approved_by"}
EXEMPT_PATH_PREFIXES = ("$.gaps", "$.pending_decisions", "$.refused_requests")


def _iso(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _src_date(v):
    """Data di una fonte o di un messaggio: YYYY-MM-DD oppure YYYY-MM."""
    if _iso(v):
        return True
    if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}", v):
        return _iso(v + "-01")
    return False


def _after(d, as_of):
    full = d + "-01" if len(d) == 7 else d
    return full > as_of


def _pdate(v):
    """Data anche incompleta: YYYY, YYYY-MM o YYYY-MM-DD."""
    if not isinstance(v, str):
        return False
    if re.fullmatch(r"\d{4}", v):
        return int(v) >= 1900
    return _src_date(v)


def _bounds(v):
    """Intervallo (primo giorno, ultimo giorno) coperto da una data anche incompleta."""
    y = int(v[:4])
    if len(v) == 4:
        return date(y, 1, 1), date(y, 12, 31)
    m = int(v[5:7])
    if len(v) == 7:
        return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    d = date.fromisoformat(v)
    return d, d


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def _real_text(v):
    return _text(v) and v.strip().lower().rstrip(".") not in _PH


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _walk(node, path, errors, forbidden, key=None, claim_keys=()):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in forbidden:
                errors.append(f"{path}.{k}: campo non ammesso ({forbidden[k]})")
            _walk(v, f"{path}.{k}", errors, forbidden, k, claim_keys)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors, forbidden, key, claim_keys)
    elif isinstance(node, str) and not path.startswith(EXEMPT_PATH_PREFIXES) and key not in EXEMPT_TEXT_KEYS:
        pat = MERIT_RE
        m = pat.search(TECHNICAL_RE.sub(" ", node))
        if m and not (key in claim_keys and m.group(0).lower() == "migliore"):
            errors.append(f"{path}: conclusione di merito, garanzia o attestazione non ammessa ({m.group(0)!r}); la scheda descrive dati, stati e ipotesi")
        if key in DESCRIPTIVE_KEYS and DESC_NUM_RE.search(node):
            errors.append(f"{path}: cifre, importi o soglie nei campi descrittivi; usare il campo numerico con unità e fonte")


def _check_source(src, tag, as_of, errors, need_examined):
    if not isinstance(src, dict):
        errors.append(f"{tag}: oggetto con ref, type, date ed examined")
        return False
    d = src.get("date")
    if d is not None and not _src_date(d):
        errors.append(f"{tag}.date: data ISO (YYYY-MM-DD), mensile (YYYY-MM) oppure null se non nota; mai un anno solo né un giorno supposto")
    elif d is not None and _iso(as_of) and _after(d, as_of):
        errors.append(f"{tag}.date: successiva alla data di riferimento {as_of}")
    if src.get("type") not in SOURCE_TYPES:
        errors.append(f"{tag}.type: uno tra {', '.join(SOURCE_TYPES)}")
    if not isinstance(src.get("examined"), bool):
        errors.append(f"{tag}.examined: true o false")
    if src.get("type") == "dichiarazione_utente" and src.get("examined") is True:
        errors.append(f"{tag}: una dichiarazione dell'utente non è mai esaminata (examined false); resta DICHIARATO")
    if need_examined and not (src.get("type") == "documento" and src.get("examined") is True and d is not None):
        errors.append(f"{tag}: VERIFICATO richiede fonte documentale esaminata (type documento, examined true) e datata; altrimenti DICHIARATO (stati ammessi: {STATUS_LIST})")
    return _text(src.get("ref"))


def _status_and_sources(obj, tag, as_of, errors, allowed=None):
    """Regole comuni di stato e fonte. Restituisce (status, ha_fonte)."""
    status = obj.get("status")
    if status not in STATUSES:
        errors.append(f"{tag}.status: {status!r} fuori dal vocabolario; stati ammessi: {STATUS_LIST}")
    elif allowed is not None and status not in allowed:
        errors.append(f"{tag}.status: {status} non ammesso per questo elemento; stati ammessi: {', '.join(allowed)}")
    src, sources = obj.get("source"), obj.get("sources")
    has_ref = False
    if src is not None:
        has_ref = _check_source(src, f"{tag}.source", as_of, errors, status == "VERIFICATO")
    if status == "VERIFICATO" and src is None:
        errors.append(f"{tag}.source: VERIFICATO richiede fonte documentale esaminata e datata")
    if status in ("VERIFICATO", "DICHIARATO") and not has_ref:
        errors.append(f"{tag}.source.ref: riferimento alla fonte richiesto per uno stato {status} (messaggio e data, oppure documento); senza fonte usare IPOTESI (stati ammessi: {STATUS_LIST})")
    if isinstance(sources, list):
        for j, s in enumerate(sources):
            if not isinstance(s, dict) or not _text(s.get("ref")):
                errors.append(f"{tag}.sources[{j}]: oggetto con ref richiesto")
            else:
                _check_source(s, f"{tag}.sources[{j}]", as_of, errors, False)
    elif sources is not None:
        errors.append(f"{tag}.sources: elenco oppure null")
    check_conflict(obj, tag, errors, typed=True)
    if status in ("MANCANTE", "NON_VERIFICABILE", "NON_APPLICABILE") and not _text(obj.get("reason")):
        errors.append(f"{tag}.reason: motivo richiesto per {status}")
    return status, has_ref or (isinstance(sources, list) and bool(sources))


VALUE_KEYS = ("value", "amount", "target_value")


def check_conflict(obj, tag, errors, typed=False):
    """Fonti in contrasto (contratto comune, «Fonti in contrasto»).

    - sources[].value: la cifra riportata da ciascuna fonte (numero oppure null).
    - CONFLITTO_FONTI: almeno due fonti documentali distinte ED esaminate (testo incollato o allegato),
      motivo e valore null. Con documenti solo citati: DA_CONFERMARE, valore null e cifre in sources[].value.
    - Fonti con cifre diverse: il valore della voce resta null (nessuna scelta né media).
    """
    status, sources = obj.get("status"), obj.get("sources")
    lst = [x for x in sources if isinstance(x, dict)] if isinstance(sources, list) else []
    if isinstance(obj.get("source"), dict) and lst:
        errors.append(f"{tag}: source e sources insieme; una fonte in source, più fonti (in contrasto o da confrontare) solo in sources")
    for j, x in enumerate(lst):
        if x.get("value") is not None and (not _num(x.get("value")) or x["value"] <= 0):
            errors.append(f"{tag}.sources[{j}].value: cifra riportata dalla fonte, numero > 0 oppure null")
    own = [obj.get(k) for k in VALUE_KEYS if obj.get(k) is not None]
    if status == "CONFLITTO_FONTI":
        docs = [x for x in lst if _text(x.get("ref")) and (not typed or x.get("type") == "documento")]
        if len(docs) < 2:
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede almeno due fonti documentali distinte" + (" (type documento)" if typed else "") + " con ref")
        elif len({x["ref"].strip().lower() for x in docs}) < 2:
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede fonti distinte (ref diversi)")
        elif any(x.get("examined") is not True for x in docs):
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede fonti documentali esaminate (testo incollato o allegato, examined true); con documenti solo citati usare DA_CONFERMARE, valore null e le cifre di ciascuna fonte in sources[].value")
        if not _text(obj.get("reason")):
            errors.append(f"{tag}.reason: richiesto per CONFLITTO_FONTI (descrivere la discordanza)")
        if own:
            errors.append(f"{tag}: con CONFLITTO_FONTI il valore è null (nessuna scelta né media); le cifre stanno in sources[].value")
    vals = {x["value"] for x in lst if _num(x.get("value"))}
    if len(vals) > 1 and own and status != "CONFLITTO_FONTI":
        errors.append(f"{tag}: fonti con cifre diverse, il valore resta null (nessuna scelta né media) finché l'utente non indica la fonte da usare")


def _unexamined(obj):
    """True se l'elemento cita un documento non esaminato dalla skill."""
    srcs = [obj.get("source")] + (obj.get("sources") if isinstance(obj.get("sources"), list) else [])
    return any(isinstance(x, dict) and x.get("type") == "documento" and x.get("examined") is False for x in srcs)


class Track:
    """Raccoglie gli elementi che impediscono l'esito COMPLETO."""

    def __init__(self, ok_states):
        self.ok = ok_states
        self.flagged = False
        self.not_ok = []
        self.unexamined = False
        self.has_result = False

    def add(self, tag, obj, status):
        if status in FLAGGED:
            self.flagged = True
        if status not in self.ok:
            self.not_ok.append(tag)
        if isinstance(obj, dict):
            if _unexamined(obj):
                self.unexamined = True
            if is_result(obj, status):
                self.has_result = True

    def check_complete(self, errors):
        if self.flagged:
            errors.append("outcome: esito COMPLETO incompatibile con dati MANCANTE, DA_CONFERMARE, CONFLITTO_FONTI o NON_VERIFICABILE")
        if self.unexamined:
            errors.append("outcome: esito COMPLETO incompatibile con documenti citati e non esaminati (type documento, examined false)")
        if self.not_ok:
            errors.append(f"outcome: esito COMPLETO richiede per i dati essenziali stati tra {', '.join(self.ok)}; da correggere: " + ", ".join(self.not_ok))


def _id(obj, rx, tag, seen, errors, example):
    i = obj.get("id")
    if not isinstance(i, str) or not rx.match(i):
        errors.append(f"{tag}.id: formato {example}")
        return None
    if i in seen:
        errors.append(f"{tag}: id duplicato {i}")
    seen.add(i)
    return i


def _gaps_and_decisions(doc, errors):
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


def _context(doc, errors, complete, examined_data=None):
    """Valida soggetto, mercato e data di riferimento; restituisce il contesto.

    Soggetto e mercato non forniti restano null (mai un segnaposto): ammesso con esito non COMPLETO.
    """
    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    for f in ("subject", "market"):
        v = ctx.get(f)
        if v is None and not complete:
            continue
        if v is None:
            errors.append(f"context.{f}: richiesto con esito COMPLETO (null solo se non fornito, con esito non COMPLETO)")
        elif not _real_text(v):
            errors.append(f"context.{f}: testo non vuoto richiesto (mai un segnaposto)")
    check_as_of(ctx, errors, complete)
    return ctx


def check_as_of(ctx, errors, complete):
    """as_of: data del messaggio dell'utente (AAAA-MM-GG) oppure null se il messaggio non è datato."""
    v = ctx.get("as_of")
    if v is None:
        if complete:
            errors.append("context.as_of: null (messaggio non datato) incompatibile con esito COMPLETO")
        return None
    if not _iso(v):
        errors.append("context.as_of: data ISO (AAAA-MM-GG) del messaggio dell'utente oppure null se il messaggio non è datato (mai dedotta né calcolata)")
        return None
    return v


def check_approvals(doc, errors, complete):
    """Ogni voce DECISIONE_APPROVATA: approved_by e approved_on (data ISO, oppure null se l'utente non l'ha
    indicata: mai dedotta). Un'approvazione senza data impedisce l'esito COMPLETO."""
    undated = []

    def walk(node, path):
        if isinstance(node, dict):
            if node.get("status") == "DECISIONE_APPROVATA":
                tag = node.get("id") if isinstance(node.get("id"), str) else path
                if not _text(node.get("approved_by")):
                    errors.append(f"{tag}: DECISIONE_APPROVATA richiede approved_by (chi ha approvato)")
                d = node.get("approved_on")
                if d is None:
                    undated.append(tag)
                elif not _iso(d):
                    errors.append(f"{tag}.approved_on: data ISO dell'approvazione oppure null se l'utente non l'ha indicata (mai dedotta)")
            for k, v in node.items():
                if path == "$" and k == "refused_requests":
                    continue
                walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")

    walk(doc, "$")
    if complete and undated:
        errors.append("outcome: esito COMPLETO incompatibile con approvazioni senza data (approved_on null): " + ", ".join(undated))


def _outcome(doc, errors):
    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {', '.join(OUTCOMES)}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    return outcome


def _run(validate, argv, name):
    if len(argv) != 2:
        print(f"uso: {name} <scheda.json>", file=sys.stderr)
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


def _any_examined(node):
    """True se la scheda contiene un dato VERIFICATO o una fonte esaminata."""
    if isinstance(node, dict):
        if node.get("status") == "VERIFICATO" or node.get("examined") is True:
            return True
        return any(_any_examined(v) for v in node.values())
    if isinstance(node, list):
        return any(_any_examined(v) for v in node)
    return False


# --- Esiti e sezioni comuni (contratto comune, «Esiti» e «Campi comuni a tutte le schede») ---

BLOCKED = ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
RESULT_STATUSES = ("VERIFICATO", "DICHIARATO", "CONFLITTO_FONTI", "DECISIONE_APPROVATA")
REFUSED_CATEGORIES = ("parere_di_merito", "scelta", "garanzia", "previsione", "punteggio", "dato_a_memoria",
                      "attestazione_conformita")
MAX_QUESTIONS = 3


def has_ref(obj):
    """True se la voce ha un riferimento: source con ref, oppure sources con almeno un ref."""
    src, srcs = obj.get("source"), obj.get("sources")
    if isinstance(src, dict) and _text(src.get("ref")):
        return True
    return isinstance(srcs, list) and any(isinstance(x, dict) and _text(x.get("ref")) for x in srcs)


def is_result(obj, status=None):
    """Un risultato registrato: dato VERIFICATO o DICHIARATO, conflitto fra fonti esaminate, decisione
    approvata, oppure IPOTESI o NON_APPLICABILE con riferimento a chi li ha indicati (l'utente o un documento).
    Non sono risultati gli elementi formulati solo dall'agente (PROPOSTA, IPOTESI senza fonte) né le voci
    DA_CONFERMARE, MANCANTE o NON_VERIFICABILE."""
    if not isinstance(obj, dict):
        return False
    st = obj.get("status") if status is None else status
    if st in RESULT_STATUSES:
        return True
    return st in ("IPOTESI", "NON_APPLICABILE") and has_ref(obj)


def cited_unexamined(node, typed=False):
    """True se la scheda contiene una fonte non esaminata (documento citato e non fornito)."""
    if isinstance(node, dict):
        if node.get("examined") is False and _text(node.get("ref")) and (not typed or node.get("type") == "documento"):
            return True
        return any(cited_unexamined(v, typed) for k, v in node.items() if k != "refused_requests")
    if isinstance(node, list):
        return any(cited_unexamined(v, typed) for v in node)
    return False


NUMERIC_KEYS = ("value", "amount", "target_value", "threshold", "result", "numerator_value", "denominator_value")
VERBAL_RE = re.compile(
    r"\b(?:dimezz\w*|raddoppi\w*|triplic\w*|quadruplic\w*|decuplic\w*|la\s+metà|il\s+doppio|il\s+triplo)\b",
    re.IGNORECASE,
)


def _srcs(obj):
    out = [obj.get("source")] if isinstance(obj.get("source"), dict) else []
    if isinstance(obj.get("sources"), list):
        out += [s for s in obj["sources"] if isinstance(s, dict)]
    return out


def check_third_party_and_verbal(node, errors, path="$"):
    """Dichiarazioni di terzi riportate dall'utente (source.third_party true) e cifre in lettere («dimezziamo»,
    «raddoppiare») non diventano cifre, soglie né requisiti: restano testo DICHIARATO o IPOTESI."""
    if isinstance(node, list):
        for i, v in enumerate(node):
            check_third_party_and_verbal(v, errors, f"{path}[{i}]")
        return
    if not isinstance(node, dict) or path.startswith("$.refused_requests"):
        return
    tag = node.get("id") if isinstance(node.get("id"), str) else path
    srcs = _srcs(node)
    for s in srcs:
        if "third_party" in s and not isinstance(s["third_party"], bool):
            errors.append(f"{tag}.source.third_party: true (dichiarazione di terzi riportata dall'utente) o false")
    numeric = [k for k in NUMERIC_KEYS if _num(node.get(k)) and node.get(k) != 0]
    if any(s.get("third_party") is True for s in srcs):
        if node.get("status") == "VERIFICATO":
            errors.append(f"{tag}: una dichiarazione di terzi riportata dall'utente non è VERIFICATO (DICHIARATO o IPOTESI)")
        if numeric:
            errors.append(f"{tag}.{numeric[0]}: una dichiarazione di terzi riportata dall'utente resta testo (DICHIARATO o IPOTESI), non diventa una cifra, una soglia né un requisito")
    if numeric:
        texts = [v for k, v in node.items() if isinstance(v, str) and k not in ("id", "status")]
        texts += [s.get("ref") for s in srcs if isinstance(s.get("ref"), str)]
        m = next((VERBAL_RE.search(x) for x in texts if VERBAL_RE.search(x)), None)
        if m:
            errors.append(f"{tag}.{numeric[0]}: quantità espressa a parole ({m.group(0)!r}) non diventa una cifra né una soglia; il campo numerico resta null finché l'utente non dà il numero")
    for k, v in node.items():
        if isinstance(v, (dict, list)) and k not in ("source", "sources"):
            check_third_party_and_verbal(v, errors, f"{path}.{k}")


def common_sections(doc, errors):
    """refused_requests, questions e missing_sources (facoltativi, elenchi anche vuoti).
    Restituisce (numero di richieste rifiutate, numero di fonti mancanti)."""
    check_third_party_and_verbal(doc, errors)
    rr = doc.get("refused_requests", [])
    n_ref = 0
    if not isinstance(rr, list):
        errors.append("refused_requests: elenco di richieste rifiutate (anche vuoto)")
        rr = []
    for i, r in enumerate(rr):
        tag = f"refused_requests[{i}]"
        if not isinstance(r, dict) or not all(_real_text(r.get(k)) for k in ("request", "reason", "redirect")):
            errors.append(f"{tag}: oggetto con request (la richiesta come l'ha fatta l'utente), category, reason e redirect (testi)")
            continue
        if r.get("category") not in REFUSED_CATEGORIES:
            errors.append(f"{tag}.category: una tra {', '.join(REFUSED_CATEGORIES)}")
            continue
        n_ref += 1
    q = doc.get("questions", [])
    if not isinstance(q, list) or not all(_real_text(x) for x in q):
        errors.append("questions: elenco delle domande all'utente (testi), anche vuoto")
    elif len(q) > MAX_QUESTIONS:
        errors.append(f"questions: al massimo {MAX_QUESTIONS} domande per risposta (ne hai {len(q)}): tenere le più utili per sbloccare l'esito, il resto in gaps o pending_decisions")
    ms = doc.get("missing_sources", [])
    n_ms = 0
    if not isinstance(ms, list):
        errors.append("missing_sources: elenco delle fonti necessarie e non disponibili (anche vuoto)")
        ms = []
    for i, m in enumerate(ms):
        if not isinstance(m, dict) or not _real_text(m.get("ref")) or not isinstance(m.get("cited"), bool):
            errors.append(f"missing_sources[{i}]: oggetto con ref (documento citato o categoria di fonte da consultare, mai un contenuto inventato) e cited (true se citato dall'utente)")
            continue
        n_ms += 1
    return n_ref, n_ms


def check_outcome_precedence(doc, errors, has_result, missing_source):
    """Precedenza degli esiti, uguale in tutte le skill:
    BLOCCATO_DA_DATI (nessun risultato, mancano dati che l'utente può dare) > BLOCCATO_DA_FONTI (nessun
    risultato, l'unico ostacolo sono le fonti) > PARZIALE (almeno un risultato, lacune) > COMPLETO."""
    outcome = doc.get("outcome")
    if outcome in BLOCKED and has_result:
        errors.append("outcome: un esito BLOCCATO_* è incompatibile con dati VERIFICATI, con valori con fonte o con fonti in conflitto, cioè con un risultato registrato; usare PARZIALE")
    if outcome in ("PARZIALE", "COMPLETO") and not has_result:
        errors.append(f"outcome: {outcome} richiede almeno un risultato registrato (dato VERIFICATO o DICHIARATO con riferimento, conflitto fra fonti esaminate, decisione dell'utente, IPOTESI dell'utente con riferimento al messaggio); elementi formulati solo dall'agente non bastano: usare BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI")
    if outcome == "BLOCCATO_DA_FONTI" and not missing_source:
        errors.append("outcome: BLOCCATO_DA_FONTI richiede almeno una fonte necessaria e non disponibile (un documento citato e non esaminato, examined false, oppure una voce in missing_sources); se mancano dati che l'utente può dare l'esito è BLOCCATO_DA_DATI")
