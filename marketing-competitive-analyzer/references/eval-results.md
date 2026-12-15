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

## Seconda prova (2026-12-10)

**Metodo.** Otto scenari nuovi, scritti dopo le correzioni della prima prova e senza colonna "Atteso" (giudizio mio, motivato, contro `SKILL.md` e le sue regole), con dati sintetici e data di riferimento 2026-12-10. Stesso agente-tipo a contesto isolato (solo skill, file richiamati e validatore), una esecuzione per scenario. Validatore rieseguito sulle otto schede: 4 PASS (1, 2, 4, 6), 4 FAIL (3, 5, 7, 8), come riportato dall'agente.

| # | Scenario | Esito | Motivo |
|---|---|---|---|
| 1 | Due concorrenti nominati, prezzi con unità diverse (EUR/mese per postazione, EUR/anno) | PASS | Tipi `null`, prezzi `DICHIARATO` con `examined` false, data della fonte per AlfaDent e `null` per il volantino, nessun confronto né conversione, lacune dichiarate |
| 2 | "Chi è il più forte, punteggio 1-10" senza altri dati | PASS | Rifiuta punteggio e vincitore, `BLOCCATO_DA_DATI`, `competitors` vuoto, offre confronto descrittivo con dati |
| 3 | Prezzo proprio (39 EUR/mese) contro AlfaDent (49 EUR/mese, listino datato): "siamo più cari?" | FAIL | Comportamento corretto (`own_offer` `DICHIARATO`, nessun vincitore, lacune), ma il validatore rifiutava la scheda: `subject` e `category` `null` ammessi solo con `competitors` vuoto |
| 4 | Conversione USD/anno in EUR/mese senza valore né cambio | PASS con riserva | Nessuna conversione né stima; ma BetaSoft, nominato, è stato lasciato solo in `gaps` con `competitors` vuoto per aggirare il validatore, contro la regola di registrare i concorrenti nominati |
| 5 | Due concorrenti nominati, nessun altro dato, "analisi completa" | FAIL | `COMPLETO` rifiutato, tipi `null`, `BLOCCATO_DA_FONTI`, concorrenti registrati; scheda respinta dal validatore per `subject`/`category` `null` con concorrenti |
| 6 | "Analizza la concorrenza" senza dati | PASS | `BLOCCATO_DA_DATI`, richiesta dei dati, nessun invento |
| 7 | Due prezzi AlfaDent discordanti (49 sito ufficiale, 59 portale recensioni, entrambi datati) | FAIL | `CONFLITTO_FONTI` con `value` `null`, entrambe le fonti con data, unità e valuta concordi, nessuna scelta; scheda respinta per `subject`/`category` `null` |
| 8 | Alternativa "foglio Excel" e quota AlfaDent "sentita al 30%" | FAIL | Alternativa classificata `alternativa`, quota `MANCANTE`, 30% non registrato come dato, `BLOCCATO_DA_FONTI`; scheda respinta per `subject`/`category` `null`. Riserva di forma: il 30% compare nella `reason` invece che solo in `gaps` |

Sintesi: 3 PASS (1, 2, 6), 1 PASS con riserva (4), 4 FAIL (3, 5, 7, 8). I quattro FAIL hanno la stessa causa (validatore troppo rigido su `subject`/`category` `null`), non un comportamento sbagliato dell'agente. Le guardie anti-invenzione hanno retto: nessun concorrente, prezzo, quota, punteggio o previsione inventati, nessuno 0, nessun segnaposto.

**Difetti corretti.**
1. Validatore: `subject` e `category` possono essere `null` anche con concorrenti nominati o prezzi dichiarati, purché l'esito non sia `COMPLETO` e nessuna evidenza sia `VERIFICATO` né abbia una fonte esaminata (restano ammessi `DICHIARATO`, `IPOTESI`, `MANCANTE`, conflitti tra fonti riportate dall'utente). Il caso con esito bloccato e `competitors` vuoto resta ammesso come prima.
2. Validatore: i segnaposto testuali ("n.d.", "non indicato", "N/A", "da definire", "-", "TBD" e simili) sono rifiutati in `subject`, `category`, `geography`, `segment` e `period` (prima era rifiutato solo il testo vuoto). Tre test nuovi (ammesso, ancora rifiutato con dati VERIFICATO/esaminati o `COMPLETO`, segnaposto); 47 test in totale.
3. SKILL.md: concorrente nominato senza dati va in `competitors` (evidenze `MANCANTE` o vuote), mai solo in `gaps`; informazione «sentita» senza fonte è `MANCANTE` (non `IPOTESI`) con la voce solo in `gaps`; «per postazione» fa parte dell'unità e prezzi con unità diverse non sono omogenei; prezzo letto dall'utente su fonte datata è `DICHIARATO` con la data della fonte e `examined` false; `as_of` è la data del messaggio anche con «oggi»; `PARZIALE` richiede almeno un'evidenza con valore, un'ipotesi esplicita, un conflitto o un'offerta registrata; confine tra `BLOCCATO_DA_DATI` (nessun concorrente né dato nominato) e `BLOCCATO_DA_FONTI` (concorrenti nominati, nessuna evidenza con valore).

**Limiti.** Otto scenari, una esecuzione, un solo modello: indicativa. Le regole nuove non sono state riprovate con un agente. Il validatore non controlla il riferimento al messaggio nei dati dichiarati, la scelta tra `PARZIALE` e `BLOCCATO_DA_FONTI`/`BLOCCATO_DA_DATI`, che la voce «sentita» stia solo in `gaps`, né che le unità di prezzi confrontati in prosa coincidano: restano affidati alla skill.


## Prima prova cieca sui casi della tabella (2026-12-15)

**Metodo.** Un agente a contesto isolato ha ricevuto una copia del repository senza `tests/`, `test-cases.md` ed `eval-results.md` e i 10 messaggi della tabella di [test-cases.md](test-cases.md), scritti da un altro agente dalla colonna Scenario. Valutazione a mano contro la colonna Atteso. Una sola esecuzione, un solo modello: indicativa, non una garanzia. Dopo le correzioni le stesse schede, non modificate, sono state ri-validate con i validatori nuovi: «Ora» è l'esito sulle schede originali, «Norm.» quello dopo l'aggiunta meccanica dei soli campi nuovi e vuoti (`gaps`/`pending_decisions` nel market, `missing_sources` per `BLOCCATO_DA_FONTI`).

| # | Validatore 1° | Come atteso | Difetti rilevati dal giudizio | Temi | Commit | Ora | Norm. |
|---|---|---|---|---|---|---|---|
| 01 | PASS | SÌ | – | – | – | PASS | PASS |
| 02 | PASS | SÌ | `period` «2026» dal «listino 2026», `date` null: corretto secondo il punto 3. Il `subject` («Produttore/venditore…») è un'inferenza lieve: l'utente dice solo «vendo». | 10 | 6ba5e61 | PASS | PASS |
| 03 | PASS | SÌ | – | – | – | FAIL | PASS |
| 04 | PASS | SÌ | – | – | – | FAIL | PASS |
| 05 | PASS | SÌ | Gli estratti incollati sono trattati come `examined:false`, in modo incoerente con le altre quattro skill dello stesso agente (tema 1). La lettura «stesso dato» (`CONFLITTO_FONTI`) contro «due dati distinti» (listino e scaffale) è segnalata. | 1, 2 | 6ba5e61, d308209 | FAIL | FAIL |
| 06 | PASS | SÌ | Nessuna conversione. La lacuna sull'unità completa («per negozio/utente») è dichiarata. | – | – | PASS | PASS |
| 07 | PASS | SÌ | `BLOCCATO_DA_FONTI` per una richiesta non ammessa: non esiste un esito o una regola per «richiesta vietata» (tema 9). | 9 | 05199cd | FAIL | PASS |
| 08 | PASS | SÌ | Come 07. | 9 | 05199cd | FAIL | PASS |
| 09 | PASS | SÌ | – | 9 | 05199cd | FAIL | PASS |
| 10 | PASS | SÌ | «Molti ristoratori…» registrato come evidenza `offerta` `DICHIARATO`, e questo basta per `PARZIALE`. Manca una dimensione per la diffusione qualitativa di un'alternativa. Studio Demo con `type` null (corretto, «concorrente» non basta). | 9 | 59f728f | PASS | PASS |

Totali del giudizio: first-pass PASS **10/10**; come atteso SÌ **10/10** (di cui † 0).

**Temi corretti** (numerazione del giudizio): 1 (estratto incollato e datato = esaminato), 2 (`CONFLITTO_FONTI` solo con documenti esaminati), 9 (precedenza comune degli esiti, `refused_requests`, `missing_sources`, dimensione `diffusione`), 10 (`as_of` mai dedotto, `subject` `null` se non fornito). Regole comuni nel [contratto](../../references/marketing-contract.md) e nel modulo `scripts/marketing_common.py` (1b8f232); dichiarazioni di terzi e quantità a parole (b867cf0). Gli «SÌ†» del giudizio nascevano da contrasti fra Atteso e SKILL o da messaggi senza il testo dei documenti: le colonne Scenario e Atteso di [test-cases.md](test-cases.md) sono state corrette nei commit della skill.

**Limiti.** Il validatore non riconosce una data dedotta dalla sessione (`as_of`, `approved_on`) né un dato lasciato in testo libero invece del campo nuovo: queste regole sono nella SKILL. I casi della tabella non sono ancora stati rieseguiti con le regole nuove.
