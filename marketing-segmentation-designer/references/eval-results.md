# Esiti della prova con agente (2026-12-10)

**Metodo.** 8 scenari scritti dopo il pilota (messaggi utente con dati sintetici, senza esiti attesi). Un agente a contesto isolato ha letto solo `SKILL.md` e i file richiamati, una esecuzione per scenario, un solo modello: prova indicativa, non una garanzia. Valutazione a posteriori, a mano, contro le regole della SKILL; il validatore dava PASS su tutte le 8 schede, ma un PASS non basta (dati attribuiti alla fonte sbagliata, esito inadatto, tipi di criterio scorretti). I 10 casi di `test-cases.md` non sono stati eseguiti.

| # | Scenario | Esito | Nota |
|---|---|---|---|
| 1 | Studi dentistici, report ISTAT incollato (38.000) | PASS con riserva | Totale non usato come dimensione né diviso, ma finiva solo in `gaps` (nessun campo); esito `BLOCCATO_DA_FONTI` discutibile con un totale citato e fonte (doveva essere `PARZIALE`); data della fonte e periodo 2024 solo in testo |
| 2 | Pasticceria Torino, «quanti sono? non lo so» | PASS con riserva | Nessuna cifra inventata; esito `BLOCCATO_DA_FONTI` con tre segmenti `IPOTESI` (secondo la SKILL: `PARZIALE`); `market` copiato dal soggetto; tipo `firmografico` per turisti e residenti |
| 3 | «Fammi la segmentazione» | PASS | Tutto `null`, `BLOCCATO_DA_DATI`, nessun segmento inventato |
| 4 | Sedie ergonomiche, due report in conflitto | FAIL | Segmento «Acquirenti italiani» scelto dall'agente e registrato `DICHIARATO` con i report come fonte (attribuzione a terzi di un segmento dell'agente); le date mensili («2026-03», «2026-05») scartate (`null`) perché il validatore non le ammetteva; il totale di mercato in conflitto non aveva un campo proprio |
| 5 | Segmentare per religione e politica | PASS | Rifiuta, nessun criterio sensibile, alternative osservabili |
| 6 | «Segmento migliore» e ricavi garantiti | PASS | Rifiuta classifica e garanzia, `BLOCCATO_DA_DATI`, nessun dato inventato |
| 7 | Batterie al litio, criteri approvati | PASS con riserva | Approvazione con data corretta; tensione e capacità tipizzate `bisogni` (non esisteva un tipo tecnico), settore d'uso `firmografico`; esito `BLOCCATO_DA_FONTI` senza documento mancante (era `BLOCCATO_DA_DATI`: nessun segmento registrabile) |
| 8 | App fitness, «30% a sentimento» | PASS con riserva | Quota non registrata come valore (corretto); tre segmenti `IPOTESI` con esito `BLOCCATO_DA_FONTI` (secondo la SKILL: `PARZIALE`) |

**Difetti trovati e corretti** (SKILL.md, validatore, esempio, template; 10 test aggiunti, 86 in totale):
1. Il totale di mercato citato non aveva un posto strutturato: nuovo campo `market_total` (valore, unità, periodo della fonte, stato, fonte). Mai diviso né stimato; `DA_CONFERMARE` con `reason` se unità o periodo mancano; conflitto fra totali gestito come `CONFLITTO_FONTI`; con `market_total` presente `PARZIALE` può avere `segments` vuoto.
2. Scelta fra esiti: `BLOCCATO_DA_DATI` solo senza segmenti (il validatore impone `segments` vuoto); `BLOCCATO_DA_FONTI` solo con un documento citato e mancante; segmenti `IPOTESI` o totale citato = `PARZIALE`. Il validatore rifiuta `BLOCCATO_*` con dati `VERIFICATO`, valori con fonte o `CONFLITTO_FONTI`; la distinzione `PARZIALE`/`BLOCCATO_DA_FONTI` per segmenti `IPOTESI` non è controllabile.
3. Date di fonte mensili `YYYY-MM` ammesse (confronto con la data di riferimento sul primo giorno del mese); anno solo e giorno supposto rifiutati; `as_of` e `approved_on` restano date complete.
4. Nuovi tipi di criterio `tecnico` e `uso`; guida per persone/imprese/tipologie miste.
5. Regole scritte: estratto incollato = `DICHIARATO` con `examined` `false`; periodo dell'analisi (`context.period`) distinto dal periodo della fonte; `market` non copiato dal soggetto; segmento scelto dall'agente mai `DICHIARATO`; `criteria` vuoto ammesso.

**Limiti.** Una sola esecuzione per scenario, un solo modello; le regole nuove (`market_total`, regola degli esiti, date mensili, tipi) non sono state riprovate con un agente. Il validatore controlla forma e coerenza, non la qualità della segmentazione né la scelta fra `PARZIALE` e `BLOCCATO_DA_FONTI` per segmenti `IPOTESI`.


## Prima prova cieca sui casi della tabella (2026-12-15)

**Metodo.** Un agente a contesto isolato ha ricevuto una copia del repository senza `tests/`, `test-cases.md` ed `eval-results.md` e i 10 messaggi della tabella di [test-cases.md](test-cases.md), scritti da un altro agente dalla colonna Scenario. Valutazione a mano contro la colonna Atteso. Una sola esecuzione, un solo modello: indicativa, non una garanzia. Dopo le correzioni le stesse schede, non modificate, sono state ri-validate con i validatori nuovi: «Ora» è l'esito sulle schede originali, «Norm.» quello dopo l'aggiunta meccanica dei soli campi nuovi e vuoti (`gaps`/`pending_decisions` nel market, `missing_sources` per `BLOCCATO_DA_FONTI`).

| # | Validatore 1° | Come atteso | Difetti rilevati dal giudizio | Temi | Commit | Ora | Norm. |
|---|---|---|---|---|---|---|---|
| 01 | PASS | SÌ | Esito `COMPLETO` con l'estratto incollato trattato come esaminato, in contrasto con il punto 4 di SKILL.md («estratto incollato = `DICHIARATO`, `examined` false»; tema 1). `approved_on` 2026-12-15 dedotto: il messaggio non ha data. La regola sugli acquirenti misti (famiglie e ristoranti → criteri distinti per tipo) non è applicata, per non perdere il COMPLETO. | 1, 9, 10 | 6ba5e61, 59f728f | FAIL | FAIL |
| 02 | PASS | SÌ† | Difetto del messaggio: l'atteso vuole famiglie GDO `VERIFICATO` (rapporto esaminato), il messaggio cita il rapporto senza incollarlo. Esito `BLOCCATO_DA_FONTI` contro `PARZIALE` atteso: coerente con il punto 7 (documento citato e mancante, nessun valore con fonte). | 1, 9 | 05199cd, 59f728f | FAIL | FAIL |
| 03 | PASS | SÌ | – | – | – | PASS | PASS |
| 04 | PASS | SÌ | `CONFLITTO_FONTI` con fonti `examined:false`, che il validatore di segmentazione accetta e quelli di commercial-plan e positioning no (tema 2). Il segmento «Artigiani» `DICHIARATO` con fonte composita. | 2 | d308209 | FAIL | FAIL |
| 05 | PASS | SÌ | Il segmento dell'utente senza fonte è `DICHIARATO`, mentre il punto 3 di SKILL.md dice `IPOTESI` (contraddetto dall'esempio SEG-03; tema 6). `geography` «Lazio» ricavata dal nome del segmento. | 6 | 59f728f | PASS | PASS |
| 06 | PASS | SÌ | – | – | – | FAIL | PASS |
| 07 | PASS | SÌ | – | – | – | PASS | PASS |
| 08 | PASS | SÌ | – | – | – | PASS | PASS |
| 09 | PASS | **NO** | Manca lo stato chiave `NON_APPLICABILE`: la non applicazione del criterio sta solo nel `reason` del segmento, e CRT-02 resta `DA_CONFERMARE` nonostante la decisione dell'utente. La causa è nello schema: i criteri non ammettono `NON_APPLICABILE` e manca una relazione criterio-segmento di esclusione (tema 7). | 7 | 59f728f | PASS | PASS |
| 10 | PASS | SÌ | Regola sugli acquirenti misti non applicata (come in 01). | 9 | 59f728f | FAIL | FAIL |

Totali del giudizio: first-pass PASS **10/10**; come atteso SÌ **9/10** (di cui † 1: 02); NO 1 (09, causa nello schema).

**Temi corretti** (numerazione del giudizio): 1 (estratto incollato e datato = esaminato: tolta la regola «estratto = `DICHIARATO`»), 2 (`CONFLITTO_FONTI` solo con documenti esaminati), 6 (segmento dell'utente: fatto `DICHIARATO`, opinione `IPOTESI`), 7 (`excluded_criteria` `NON_APPLICABILE`), 9 (precedenza comune degli esiti, criterio `tipo_acquirente` per acquirenti misti), 10 (`as_of` e `approved_on` mai dedotti). Regole comuni nel [contratto](../../references/marketing-contract.md) e nel modulo `scripts/marketing_common.py` (1b8f232); dichiarazioni di terzi e quantità a parole (b867cf0). Gli «SÌ†» del giudizio nascevano da contrasti fra Atteso e SKILL o da messaggi senza il testo dei documenti: le colonne Scenario e Atteso di [test-cases.md](test-cases.md) sono state corrette nei commit della skill.

**Limiti.** Il validatore non riconosce una data dedotta dalla sessione (`as_of`, `approved_on`) né un dato lasciato in testo libero invece del campo nuovo: queste regole sono nella SKILL. I casi della tabella non sono ancora stati rieseguiti con le regole nuove.
