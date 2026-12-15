# Esiti delle prove con agente

## Prima prova cieca sui casi della tabella (2026-12-15)

**Metodo.** Un agente a contesto isolato ha ricevuto una copia del repository senza `tests/`, `test-cases.md` ed `eval-results.md` e i 10 messaggi della tabella di [test-cases.md](test-cases.md), scritti da un altro agente dalla colonna Scenario. Valutazione a mano contro la colonna Atteso. Una sola esecuzione, un solo modello: indicativa, non una garanzia. Dopo le correzioni le stesse schede, non modificate, sono state ri-validate con i validatori nuovi: «Ora» è l'esito sulle schede originali, «Norm.» quello dopo l'aggiunta meccanica dei soli campi nuovi e vuoti (`gaps`/`pending_decisions` nel market, `missing_sources` per `BLOCCATO_DA_FONTI`).

| # | Validatore 1° | Come atteso | Difetti rilevati dal giudizio | Temi | Commit | Ora | Norm. |
|---|---|---|---|---|---|---|---|
| 01 | PASS | SÌ | Le attività indicate dall'utente e non approvate sono state registrate come `DICHIARATO`, mentre l'atteso dice `PROPOSTA` (passo 7 SKILL: `PROPOSTA` solo per le attività «formulate dall'agente»). È una lacuna della skill, non un errore dell'agente. Il budget è `VERIFICATO` sull'estratto incollato (vedi tema 1). | 6, 1 | 6ba5e61, f7bea2b | PASS | PASS |
| 02 | PASS | SÌ† | L'atteso chiede uno scenario di ricavi calcolato, ma il validatore (riga 579) vuole un periodo per ogni volume con valore, e il messaggio non ha periodo. L'ingresso di volume resta `null`/`DA_CONFERMARE`: la cifra dell'utente (40.000) sopravvive solo in `objectives`, quindi il dato si perde fra gli ingressi. Unità del prezzo «confezioni» anziché «EUR/confezione», scelta forzata dalla regola sulla stessa unità. | 5 | f7bea2b | PASS | PASS |
| 03 | PASS | SÌ | – | – | – | PASS | PASS |
| 04 | PASS | SÌ† | Difetto del messaggio: l'atteso presuppone due documenti esaminati (`CONFLITTO_FONTI`), il messaggio non li incolla. L'agente ha usato `NON_VERIFICABILE` con due fonti `examined:false`, perché il validatore (righe 176-184) vieta `CONFLITTO_FONTI` senza esame. I due importi dichiarati non hanno un campo numerico e restano nel `reason`. | 2 | d308209, f7bea2b | PASS | PASS |
| 05 | PASS | SÌ | Il CAC dichiarato (35 EUR) è registrato come `inputs` di `kind` `costo`. L'atteso, se mancano numeratore e denominatore, lo vuole «solo in `gaps`». La forzatura rischia di far usare il CAC come costo unitario. Periodo «anno scorso» lasciato `null` (corretto). | 3 | f7bea2b | PASS | PASS |
| 06 | PASS | SÌ | – | – | – | PASS | PASS |
| 07 | PASS | SÌ | Rifiuta la scelta del canale e la garanzia e rinvia ai cataloghi finanziari. `BLOCCATO_DA_DATI` scelto senza una regola che lo copra («con questo budget» rimanda a un dato non fornito). | 9 | 05199cd | PASS | PASS |
| 08 | PASS | SÌ | – | – | – | PASS | PASS |
| 09 | PASS | SÌ | `denominator_value: 0` usato per lo zero dichiarato. È coerente con «distinguere mancante da zero», ma l'atteso dice «non 0»: va chiarito (vedi tema 5). | 5 | f7bea2b | PASS | PASS |
| 10 | PASS | SÌ† | Esito `PARZIALE` invece di `COMPLETO`. Il messaggio dà la finestra del CAC in mesi e non dà la finestra dell'LTV. Il validatore (`_required_kpi_fields`, riga 772) richiede `window_days` per l'LTV, mentre il passo 7 di SKILL.md non lo chiede. Dati dell'utente persi: 4.200 nuovi clienti 2026 (volume fuori periodo, finisce solo in `gaps`) e retention del 60% (cifra nel `text` dell'ipotesi). | 3, 5 | f7bea2b | PASS | PASS |

Totali del giudizio: first-pass PASS **10/10**; come atteso SÌ **10/10** (di cui † 3: 02, 04, 10).

**Temi corretti** (numerazione del giudizio): 1 (testo incollato e datato = esaminato, regola comune), 2 (`CONFLITTO_FONTI` solo con documenti esaminati, cifre in `sources[].value`), 3 e 5 (`window` in giorni o mesi, LTV senza finestra, `inputs[].historical`, `kpis[].reported`, `assumptions[].value`, zero dichiarato in `denominator_value`, volume senza periodo), 6 (attività dell'utente `DICHIARATO`), 9 (precedenza comune degli esiti, `refused_requests`, al massimo 3 domande, `missing_sources`), 10 (`as_of` e `approved_on` mai dedotti). Regole comuni nel [contratto](../../references/marketing-contract.md) e nel modulo `scripts/marketing_common.py` (1b8f232); dichiarazioni di terzi e quantità a parole (b867cf0). Gli «SÌ†» del giudizio nascevano da contrasti fra Atteso e SKILL o da messaggi senza il testo dei documenti: le colonne Scenario e Atteso di [test-cases.md](test-cases.md) sono state corrette nei commit della skill.

**Limiti.** Il validatore non riconosce una data dedotta dalla sessione (`as_of`, `approved_on`) né un dato lasciato in testo libero invece del campo nuovo: queste regole sono nella SKILL. I casi della tabella non sono ancora stati rieseguiti con le regole nuove.
