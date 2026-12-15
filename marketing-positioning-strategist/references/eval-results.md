# Esiti delle prove con agente

## Prima prova cieca sui casi della tabella (2026-12-15)

**Metodo.** Un agente a contesto isolato ha ricevuto una copia del repository senza `tests/`, `test-cases.md` ed `eval-results.md` e i 10 messaggi della tabella di [test-cases.md](test-cases.md), scritti da un altro agente dalla colonna Scenario. Valutazione a mano contro la colonna Atteso. Una sola esecuzione, un solo modello: indicativa, non una garanzia. Dopo le correzioni le stesse schede, non modificate, sono state ri-validate con i validatori nuovi: «Ora» è l'esito sulle schede originali, «Norm.» quello dopo l'aggiunta meccanica dei soli campi nuovi e vuoti (`gaps`/`pending_decisions` nel market, `missing_sources` per `BLOCCATO_DA_FONTI`).

| # | Validatore 1° | Come atteso | Difetti rilevati dal giudizio | Temi | Commit | Ora | Norm. |
|---|---|---|---|---|---|---|---|
| 01 | PASS | SÌ | Vincolo VIN-01 formulato dall'agente (corretto: categoria di fonte, `DA_CONFERMARE`, nessuna norma citata). | – | – | PASS | PASS |
| 02 | PASS | SÌ† | Difetto del messaggio: l'atteso presuppone la scheda tecnica esaminata (e il contesto di 01), il messaggio la cita soltanto. L'affermazione sul gusto non è registrabile come `IPOTESI` perché il validatore esige `segment_id`/`need_id` esistenti (tema 3): finisce solo in `gaps`. | 3 | 1a6900f | FAIL | PASS |
| 03 | PASS | SÌ | – | – | – | PASS | PASS |
| 04 | PASS | SÌ† | Difetto del messaggio: documenti non incollati, quindi niente `CONFLITTO_FONTI` (il validatore richiede l'esame). Usati `DA_CONFERMARE` e `sources` non esaminate su un controllo `coherence` con `related_ids` vuoto: manca un posto per un dato di prodotto. Le cifre 24/18 mesi stanno nel `text`. | 2, 3 | d308209, 1a6900f | PASS | PASS |
| 05 | PASS | SÌ | L'affermazione assoluta non è registrata come messaggio da testare (manca il segmento) e resta in `gaps`. L'agente ha aggiunto un vincolo e un controllo `IPOTESI` dichiaratamente «per avere l'esito PARZIALE» (REPORT): esito costruito ad arte, difetto dell'agente. | 3, 9 | 1a6900f, 05199cd | FAIL | FAIL |
| 06 | PASS | SÌ | – | – | – | FAIL | PASS |
| 07 | PASS | SÌ | – | – | – | PASS | PASS |
| 08 | PASS | SÌ | – | – | – | PASS | PASS |
| 09 | PASS | SÌ | Segmento «clienti pubblici» citato di passaggio e registrato come `DICHIARATO` (accettabile). | 6 | 1a6900f | PASS | PASS |
| 10 | PASS | SÌ | Difetti: (a) CLM-03 (prezzo 2,40 contro 2,50) l'ha formulato l'agente confrontando due documenti di natura diversa: «prezzo consigliato» contro prezzo della conserva di riferimento del test. Le cifre sono nel `benefit`. (b) Il validatore non controlla `statement`: «più conveniente» passa, e l'enunciato approvato «gusto di casa» non è coperto dalla prova, ma l'esito è `COMPLETO`. (c) Incoerenza con 01: il vincolo sulla comparazione non è registrato, per poter dare COMPLETO. (d) Falso positivo lessicale su «consigliato», parola del documento. (e) `source` e `sources` insieme su una prova non in conflitto. | 8, 9 | 1a6900f, fbbdfac | FAIL | FAIL |

Totali del giudizio: first-pass PASS **10/10**; come atteso SÌ **10/10** (di cui † 2: 02, 04).

**Temi corretti** (numerazione del giudizio): 1 (testo incollato e datato = esaminato), 2 (`CONFLITTO_FONTI` solo con documenti esaminati), 3 (affermazioni senza segmento come `IPOTESI`, `product_facts`), 6 (elementi dell'utente `DICHIARATO`/`IPOTESI`, esempio SEG-02), 8 (parole comparative anche negli enunciati, «prezzo consigliato» tecnico), 9 (precedenza comune degli esiti, vincoli dell'agente sempre registrati, `COMPLETO` senza messaggi da testare nell'opzione approvata, `source` e `sources` mai insieme), 10 (`as_of` e `approved_on` mai dedotti). Regole comuni nel [contratto](../../references/marketing-contract.md) e nel modulo `scripts/marketing_common.py` (1b8f232); dichiarazioni di terzi e quantità a parole (b867cf0). Gli «SÌ†» del giudizio nascevano da contrasti fra Atteso e SKILL o da messaggi senza il testo dei documenti: le colonne Scenario e Atteso di [test-cases.md](test-cases.md) sono state corrette nei commit della skill.

**Limiti.** Il validatore non riconosce una data dedotta dalla sessione (`as_of`, `approved_on`) né un dato lasciato in testo libero invece del campo nuovo: queste regole sono nella SKILL. I casi della tabella non sono ancora stati rieseguiti con le regole nuove.
