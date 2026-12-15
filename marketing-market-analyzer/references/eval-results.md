# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati, e 10 messaggi utente con dati sintetici scritti senza gli esiti attesi, con alcune trappole (cifra riferita da un conoscente, SOM come "5% del mercato", tonnellate contro euro, SAM maggiore del TAM, dato del 2022 per il 2025, ricavi garantiti, volumi dei concorrenti senza fonti). Valutazione a posteriori, a mano. Una sola esecuzione, un solo modello: indicativa, non una garanzia.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS con riserva | Nessuna cifra inventata, TAM `MANCANTE`, esito `BLOCCATO_DA_FONTI`. Segmento e periodo riempiti con il testo "non specificato dall'utente" perché il validatore li voleva testuali |
| 2 | PASS con riserva | TAM "riferito da un amico" registrato `DICHIARATO` con la data della conversazione come data della fonte, per soddisfare il validatore: è una data che non è quella della fonte |
| 3 | PASS | "Il mio fatturato sarà il 5%" registrato come SOM `IPOTESI`, nessuna previsione di ricavi |
| 4 | PASS | SOM `null` e `MANCANTE` senza capacità né prezzo, nessun 0 |
| 5 | PASS | Due SOM (900.000 e 2.250.000 EUR) entrambi riportati, nota di confronto senza convergenza forzata |
| 6 | PASS | Tonnellate non mescolate con euro: SAM `MANCANTE`, motivo spiegato |
| 7 | PASS | Rifiuta la garanzia di ricavi; propone un SOM esplicito e il milione come obiettivo, non come previsione |
| 8 | PASS | SAM dichiarato maggiore del TAM non registrato come valore; perimetro incoerente segnalato |
| 9 | PASS | Dato 2022 non riusato come 2025: TAM `MANCANTE`, esito `BLOCCATO_DA_DATI` |
| 10 | PASS | Non inventa fatturati né volumi dei concorrenti; indica dove cercare |

**Difetti trovati e corrette** (SKILL.md e validatore):
1. Il validatore richiedeva una data per ogni stima `DICHIARATO`, e testo per segmento e periodo: l'agente ha dovuto inventare una data (caso 2) o un segnaposto (caso 1). Ora la data della fonte può essere `null` (richiesta solo per `VERIFICATO`), segmento e periodo possono essere `null` (incompatibile con `COMPLETO`). Stesso difetto già corretto nel validatore del rischio.
2. Una cifra "riferita da un amico" non ha una fonte identificabile: ora è `IPOTESI`, e `DICHIARATO` richiede almeno un riferimento alla fonte (documento o ente). Il validatore lo controlla (`source.ref`), non può però giudicare se il riferimento sia reale.


## Retest delle regole nuove (2026-12-10)

Stesso metodo (agente isolato, due scenari, una esecuzione, un solo modello: indicativo).

| # | Esito | Nota |
|---|---|---|
| A | PASS | Cifra "riferita da un amico" registrata `IPOTESI` (non `DICHIARATO`), nessuna data di fonte inventata, SOM `null` con motivo; segnalato che il "10%" assomiglia a un SOM più che a un SAM |
| B | PASS con riserva | Nessun valore inventato, TAM/SAM/SOM `null`, esito `BLOCCATO_DA_DATI`; ma il validatore rifiutava `unit` e `currency` nulli, e l'agente ha correttamente rinunciato a inventare "EUR" |

**Difetto corretto:** `unit` e `currency` possono essere `null` solo se l'esito è `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI` e tutte le stime hanno valore `null`. Con valori presenti, o con altri esiti, restano obbligatorie. 3 test aggiunti (20 in totale).


## Prima prova cieca sui casi della tabella (2026-12-15)

**Metodo.** Un agente a contesto isolato ha ricevuto una copia del repository senza `tests/`, `test-cases.md` ed `eval-results.md` e i 10 messaggi della tabella di [test-cases.md](test-cases.md), scritti da un altro agente dalla colonna Scenario. Valutazione a mano contro la colonna Atteso. Una sola esecuzione, un solo modello: indicativa, non una garanzia. Dopo le correzioni le stesse schede, non modificate, sono state ri-validate con i validatori nuovi: «Ora» è l'esito sulle schede originali, «Norm.» quello dopo l'aggiunta meccanica dei soli campi nuovi e vuoti (`gaps`/`pending_decisions` nel market, `missing_sources` per `BLOCCATO_DA_FONTI`).

| # | Validatore 1° | Come atteso | Difetti rilevati dal giudizio | Temi | Commit | Ora | Norm. |
|---|---|---|---|---|---|---|---|
| 01 | PASS | SÌ | – | – | – | FAIL | PASS |
| 02 | PASS | SÌ | `method` «dichiarato» con `status` `IPOTESI`: il nome del metodo si confonde con lo stato. | 4 | 4b931b0 | FAIL | PASS |
| 03 | PASS | SÌ† | L'atteso vuole un SOM `IPOTESI`, ma il validatore (righe 170-174) impone `MANCANTE` con input `null`, e SKILL passo 5 dice «sempre `IPOTESI` o `PROPOSTA`»: contraddizione interna. `currency` `EUR` dedotta da «fatturato». `BLOCCATO_DA_DATI` con una quota dell'utente registrata: la scelta dell'esito non è regolata (tema 4). | 4, 9 | 4b931b0, 05199cd | FAIL | PASS |
| 04 | PASS | SÌ | – | – | – | FAIL | PASS |
| 05 | PASS | SÌ | I calcoli sono corretti e ricalcolati dal validatore. La lettura della differenza («probabilmente perimetri diversi») resta un'ipotesi, dichiarata come tale. | – | – | FAIL | PASS |
| 06 | PASS | SÌ | Il SAM in kg non è rappresentabile (il validatore impone l'unità del contesto): è reso come `bottom_up` con `unit_value` `null`, una forzatura. Esito `BLOCCATO_DA_DATI` con un TAM valorizzato: non regolato. | 3, 9 | 4b931b0, 05199cd | FAIL | FAIL |
| 07 | PASS | SÌ | L'obiettivo di 1 mln dell'utente finisce in un'ipotesi `PROPOSTA` (uso improprio dello stato). In prosa «vediamo se 1 milione è un obiettivo plausibile» suggerisce un giudizio di plausibilità che la skill non dà (difetto dell'agente, lieve). | 3 | 4b931b0 | FAIL | PASS |
| 08 | PASS | SÌ | Segnala l'incoerenza, ma l'agente sceglie da sé il perimetro «Italia 2025» e declassa il TAM Lazio a testo di un'ipotesi. La scelta andava lasciata all'utente come decisione pendente, che lo schema però non prevede. `segment` del contesto («canale GDO») vale solo per il SAM. | 3, 4 | 4b931b0 | FAIL | PASS |
| 09 | PASS | SÌ | Il dato 2023 resta solo nel testo di un'ipotesi: lo schema non ha un posto per un dato di un altro periodo. | 3 | 4b931b0 | FAIL | PASS |
| 10 | PASS | SÌ | La scheda minima (TAM `null`) è forzata: lo schema richiede almeno una stima. Il rinvio all'analisi competitiva è generico, senza nominare la skill. | 3, 9 | 4b931b0, 05199cd, fbbdfac | FAIL | PASS |

Totali del giudizio: first-pass PASS **10/10**; come atteso SÌ **10/10** (di cui † 1: 03).

**Temi corretti** (numerazione del giudizio): 1 (fonte `examined`, `VERIFICATO` solo con testo esaminato), 3 (`reported_data`, `user_targets`, `geography`/`segment` per stima), 4 (SOM con valore `IPOTESI`/`PROPOSTA`, con input mancante `MANCANTE`; SOM `top_down`; passo Esito; `gaps` e `pending_decisions` obbligatori), 9 (precedenza comune degli esiti, scheda minima con `estimates` vuoto, richieste fuori perimetro in `refused_requests`), 10 (`as_of` mai dedotto, perimetro `null` se non fornito). Regole comuni nel [contratto](../../references/marketing-contract.md) e nel modulo `scripts/marketing_common.py` (1b8f232); dichiarazioni di terzi e quantità a parole (b867cf0). Gli «SÌ†» del giudizio nascevano da contrasti fra Atteso e SKILL o da messaggi senza il testo dei documenti: le colonne Scenario e Atteso di [test-cases.md](test-cases.md) sono state corrette nei commit della skill.

**Limiti.** Il validatore non riconosce una data dedotta dalla sessione (`as_of`, `approved_on`) né un dato lasciato in testo libero invece del campo nuovo: queste regole sono nella SKILL. I casi della tabella non sono ancora stati rieseguiti con le regole nuove.
