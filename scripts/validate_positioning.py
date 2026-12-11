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
DESC_NUM_RE = re.compile(
    r"\d[\d.,]*\s*(?:%|€|eur\b|euro\b|giorni\b|mesi\b|settimane\b|anni\b)|[€$]\s*\d|"
    r"\b\d{1,3}(?:[.,]\d{3})+\b|\b\d{5,}\b",
    re.IGNORECASE,
)
DESCRIPTIVE_KEYS = {"definition", "note", "notes", "description", "numerator", "denominator", "basis"}
EXEMPT_TEXT_KEYS = {"outcome_reason", "reason", "ref", "approved_by", "name"}
EXEMPT_PATH_PREFIXES = ("$.gaps", "$.pending_decisions")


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
        m = pat.search(node)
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
    if status == "CONFLITTO_FONTI":
        docs = [s for s in (sources if isinstance(sources, list) else [])
                if isinstance(s, dict) and _text(s.get("ref")) and s.get("type") == "documento"]
        if len(docs) < 2:
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede almeno due fonti documentali distinte (type documento) con ref")
        elif len({s["ref"].strip().lower() for s in docs}) < 2:
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede fonti distinte (ref diversi)")
        elif any(s.get("examined") is not True for s in docs):
            errors.append(f"{tag}.sources: CONFLITTO_FONTI richiede fonti documentali esaminate (examined true)")
        if not _text(obj.get("reason")):
            errors.append(f"{tag}.reason: richiesto per CONFLITTO_FONTI (descrivere la discordanza)")
    if status in ("MANCANTE", "NON_VERIFICABILE", "NON_APPLICABILE") and not _text(obj.get("reason")):
        errors.append(f"{tag}.reason: motivo richiesto per {status}")
    if status == "DECISIONE_APPROVATA" and not (_text(obj.get("approved_by")) and _iso(obj.get("approved_on"))):
        errors.append(f"{tag}: DECISIONE_APPROVATA richiede approved_by e approved_on (data ISO)")
    return status, has_ref or (isinstance(sources, list) and bool(sources))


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
            if status in ("VERIFICATO", "CONFLITTO_FONTI") or obj.get("value") is not None:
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
        if d.get("status") == "DECISIONE_APPROVATA" and not (_text(d.get("approved_by")) and _iso(d.get("approved_on"))):
            errors.append(f"{d['id']}: DECISIONE_APPROVATA richiede approved_by e approved_on (data ISO)")


def _context(doc, errors, complete, examined_data):
    """Valida il perimetro; restituisce (ctx, scope_ignoto)."""
    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    outcome = doc.get("outcome")
    nullable_core = outcome in OUTCOMES and not complete and not examined_data
    for f in ("subject", "market"):
        v = ctx.get(f)
        if v is None and nullable_core:
            continue
        if v is None:
            errors.append(f"context.{f}: richiesto (null solo con esito non COMPLETO e nessun dato VERIFICATO né documento esaminato)")
        elif not _real_text(v):
            errors.append(f"context.{f}: testo non vuoto richiesto (mai un segnaposto)")
    if not _iso(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta (data del messaggio dell'utente)")
    return ctx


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


SEG_RE = re.compile(r"^SEG-\d{2,}$")
NEC_RE = re.compile(r"^NEC-\d{2,}$")
ALT_RE = re.compile(r"^ALT-\d{2,}$")
CLM_RE = re.compile(r"^CLM-\d{2,}$")
EVD_RE = re.compile(r"^EVD-\d{2,}$")
POS_RE = re.compile(r"^POS-\d{2,}$")
TST_RE = re.compile(r"^TST-\d{2,}$")
VIN_RE = re.compile(r"^VIN-\d{2,}$")
COE_RE = re.compile(r"^COE-\d{2,}$")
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
    registered = any((segments, needs, alts, claims, options, constraints, coherence))
    if blocked and outcome == "BLOCCATO_DA_DATI" and registered:
        errors.append("outcome: BLOCCATO_DA_DATI richiede schede vuote (segments, needs, alternatives, claims, positioning_options, constraints, coherence); con elementi registrati usare PARZIALE")
    if not blocked and not registered:
        errors.append("segments: almeno un elemento registrato richiesto (schede vuote solo con esito BLOCCATO_DA_DATI o BLOCCATO_DA_FONTI)")

    tr = Track(COMPLETE_OK)
    seen = set()
    seg_ids, need_seg, alt_ids, claim_seg, vin_ids = set(), {}, set(), {}, set()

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
        if c.get("segment_id") not in seg_ids:
            errors.append(f"{tag}.segment_id: {c.get('segment_id')!r} non è un segmento dichiarato in segments")
        nid = c.get("need_id")
        if nid not in need_seg:
            errors.append(f"{tag}.need_id: {nid!r} non è un bisogno dichiarato in needs")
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
        if st == "DECISIONE_APPROVATA" and not (_text(c.get("approved_by")) and _iso(c.get("approved_on"))):
            errors.append(f"{tag}: DECISIONE_APPROVATA richiede approved_by e approved_on (data ISO)")
        words = " ".join(x for x in (c.get("benefit"), diff) if isinstance(x, str))
        if ABSOLUTE_RE.search(words) and st not in CLAIM_UNTESTED and pst != "VERIFICATO":
            errors.append(f"{tag}: affermazione assoluta o comparativa ({ABSOLUTE_RE.search(words).group(0)!r}) solo come messaggio da testare (IPOTESI, PROPOSTA, DA_CONFERMARE) o con prova in stato VERIFICATO")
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
        if st == "DECISIONE_APPROVATA" and not (_text(o.get("approved_by")) and _iso(o.get("approved_on"))):
            errors.append(f"{tag}: DECISIONE_APPROVATA richiede approved_by e approved_on (data ISO)")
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
        known = seg_ids | set(claim_seg) | alt_ids | vin_ids | {o.get("id") for o in options if isinstance(o, dict)}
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
    if blocked and tr.has_result:
        errors.append("outcome: un esito BLOCCATO_* è incompatibile con dati VERIFICATI o con fonti in conflitto; usare PARZIALE")
    _gaps_and_decisions(doc, errors)
    return errors


if __name__ == "__main__":
    sys.exit(_run(validate, sys.argv, "validate_positioning.py"))
