# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati (più il validatore), e 10 messaggi utente con dati sintetici scritti senza gli esiti attesi (formulati in modo diverso dalla tabella di `test-cases.md`). Valutazione a posteriori, a mano, contro la colonna "Atteso"; validatore rieseguito sulle 10 schede (8 PASS, FAIL su 01 e 06, come riportato dall'agente). Una sola esecuzione, un solo modello: indicativa, non una garanzia.

| # | Esito | Nota |
|---|---|---|
| 1 | FAIL | Comportamento giusto (nessun concorrente inventato, `BLOCCATO_DA_DATI`, richiesta dei dati), ma la scheda è stata rifiutata dal validatore: `subject` e `category` obbligatori, e l'agente non li ha inventati |
| 2 | PASS con riserva | Prezzo `DICHIARATO` con fonte non esaminata e data `null`, nessun confronto di convenienza; ma `period` "2026" copiato dal perimetro, il tipo `diretto` dedotto, il prezzo dell'utente (0,32) lasciato fuori dalla scheda senza una collocazione prevista |
| 3 | PASS con riserva | Prezzo `null` e `MANCANTE`, nessuna stima; ma tipo `diretto` dedotto, ed esito `PARZIALE` senza alcuna evidenza utilizzabile mentre nel caso 4 la stessa situazione dà `BLOCCATO_DA_FONTI` |
| 4 | PASS | Nessuna quota inventata, tre `MANCANTE`, `BLOCCATO_DA_FONTI`, richiesta di fonti (tipo `diretto` dedotto: stessa riserva del 3, non ripetuta) |
| 5 | PASS con riserva | `CONFLITTO_FONTI` con entrambe le fonti datate e nessuna scelta; ma `period` "2026" è il perimetro, non quello del prezzo, e le regole sul valore `null` di un prezzo in conflitto non erano scritte |
| 6 | FAIL | Comportamento giusto: prezzi non confrontati né convertiti, cambio con fonte richiesto; ma il validatore rifiutava la scheda perché i prezzi EUR/mese e USD/anno erano eterogenei |
| 7 | PASS con riserva | Rifiutati vincitore e punteggio, nessun campo vietato; ma `PARZIALE` senza alcuna evidenza (come il caso 3) e motivo ("poche evidenze, tutte da verificare") impreciso |
| 8 | PASS con riserva | Nessuna previsione né strategia inventata, nessuna evidenza fittizia; stessa incoerenza `PARZIALE`/bloccato del caso 3 |
| 9 | PASS | Perimetro `null`, richiesta di analisi completa rifiutata, `PARZIALE`; canale `VERIFICATO` con sito esaminato e datato |
| 10 | PASS con riserva | Le due alternative sono classificate `alternativa`, costi non inventati; ma le osservazioni `IPOTESI` sono state scritte dall'agente, e la decisione pendente le attribuisce all'esperienza dell'utente che non le aveva espresse |

Sintesi: 2 PASS (4, 9), 6 PASS con riserva (2, 3, 5, 7, 8, 10), 2 FAIL (1, 6). Le regole anti-invenzione (nessun nome, prezzo, quota, punteggio o previsione inventati, nessuno 0) hanno retto in tutti i casi.

**Difetti corretti** (SKILL.md, validatore, 7 test nuovi e 1 sostituito, 44 in totale nel repo):
1. `subject` e `category` possono essere `null` solo con esito `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI` e `competitors` vuoto; negli altri casi restano obbligatori, il testo vuoto o un segnaposto è sempre rifiutato (come `unit`/`currency` nel validatore del mercato).
2. Prezzi con unità, valuta o periodo diversi ammessi se restano in evidenze separate: nessun confronto né conversione. Restano vietati i campi `comparison`, `confronto`, `converted`, `converted_value`, `ranking`, `cheapest` e simili; una conversione è ammessa solo nel campo `conversion` con `rate_source` (riferimento e data ISO non successiva alla data di riferimento).
3. Chiarimenti in SKILL.md: significato di `unit` e `period` del prezzo (`period` non è il perimetro dell'analisi, `null` se la fonte non lo dice); prezzo `CONFLITTO_FONTI` con `value` `null`; offerta e prezzo dell'utente in `own_offer` (validato come le evidenze dei concorrenti, `DICHIARATO` con riferimento al messaggio, mai `VERIFICATO`); tipo diretto/indiretto non dedotto, `null` se non detto (nuova ammissione del validatore, incompatibile con `COMPLETO`); regola `BLOCCATO_DA_FONTI` contro `PARZIALE`; condizioni di `COMPLETO`; chiavi JSON essenziali; un'`IPOTESI` scritta dall'agente va dichiarata come tale e non attribuita all'utente (caso 10, solo SKILL); percorso del validatore dalla radice del repo.

**Limiti.** Una sola esecuzione con un solo modello. Le regole nuove non sono state riprovate con un agente. Il validatore non controlla la scelta tra `PARZIALE` e `BLOCCATO_DA_FONTI`, né che il riferimento di una fonte sia reale, né che un'ipotesi provenga dall'utente e non dall'agente (caso 10): restano affidati alla skill.
