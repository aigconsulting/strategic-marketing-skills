---
name: marketing-market-analyzer
description: Analizza dimensione e domanda di mercato con TAM, SAM e SOM da ipotesi esplicite e stime ricalcolabili, senza promettere ricavi.
---
# Analizza dimensione, domanda e tendenze di mercato

## Scopo
Dimensionare un mercato in modo tracciabile come supporto preliminare indipendente dal bando. Un dimensionamento non è una previsione di ricavi.

## Input
Obiettivi, perimetro geografico, categoria, segmento, periodo, unità e valuta, dati con fonti datate, capacità e vincoli dell'azienda se forniti. Distinguere dato mancante da zero. Stati dal vocabolario comune, copiato nel [contratto comune](../references/marketing-contract.md).

## Procedura
1. **Perimetro.** Fissare soggetto, geografia, categoria, segmento, periodo, unità e valuta. Ciò che l'utente non ha fornito resta `null`, mai un segnaposto né un valore dedotto (per esempio la valuta da «fatturato»): è ammesso con un esito diverso da `COMPLETO`; unità e valuta servono appena una stima ha un valore. `as_of` è la data del messaggio dell'utente se il messaggio la indica, altrimenti `null` (mai dedotta; impedisce `COMPLETO`). Regole su fonti, date e dati assenti nel [contratto comune](../references/marketing-contract.md). Stime con unità, valuta o periodo diversi non si confrontano.
2. **Dati.** Registrare dati primari e secondari con fonte, data e limiti. Ogni fonte ha `ref`, `date` ed `examined`. Una cifra letta in un testo incollato o allegato con la sua data è `VERIFICATO` (`examined` `true`) per ciò che il testo riporta. Una cifra citata dall'utente con una fonte identificabile (documento, ente) e non incollata è `DICHIARATO` (`examined` `false`), non `VERIFICATO`; se la data della fonte non è nota resta `null`, mai la data della conversazione. Una cifra **senza fonte identificabile** ("mi hanno detto che...") è `IPOTESI`. Perimetro, segmento o periodo non forniti restano `null`, non un segnaposto di testo. Un dato di un altro periodo, di un'altra unità o valuta (per esempio kg invece di euro) non diventa una stima: va in `reported_data` (`RPT-nn`: `metric`, `value`, `unit`, `currency`, `period`, `geography`, stato e fonte) con il suo perimetro, e non si confronta con le stime. Una richiesta fuori dal dimensionamento (volumi, prezzi o quote di un concorrente) non si soddisfa con dati a memoria: va in `refused_requests` (categoria `dato_a_memoria`) con il rimando a marketing-competitive-analyzer, che lavora sulle fonti fornite dall'utente; senza altri dati la scheda è minima (`estimates` vuoto). Un obiettivo dell'utente («voglio arrivare a…») va in `user_targets` (`OBT-nn`: `metric`, `value`, `unit`, `period`, stato `DICHIARATO` o `IPOTESI`, fonte il messaggio): non è una stima, né una previsione, né una base di calcolo, e la skill non ne giudica la plausibilità.
3. **TAM.** Mercato totale nel perimetro definito, con fonte o ipotesi esplicite. Il metodo `dichiarato` indica un valore preso com'è da una fonte o dall'utente; lo stato (`VERIFICATO`, `DICHIARATO`, `IPOTESI`) resta un campo distinto.
4. **SAM.** Porzione servibile secondo vincoli espliciti (formato, prezzo, canale, area). Se stimata come quota del TAM, la quota è un'ipotesi dichiarata (`top_down`: base × quota).
5. **SOM.** Quota raggiungibile con capacità e ipotesi documentate: `bottom_up` (quantità × valore unitario) oppure `top_down` (base × quota) quando l'utente indica una quota, registrata come ipotesi `IPOTESI` con riferimento al messaggio. Un SOM con valore è `IPOTESI` o `PROPOSTA`: non è un dato osservabile e non equivale a ricavi ottenibili. Se manca un input (la base, la quota, la quantità o il valore unitario), il SOM ha valore `null`, stato `MANCANTE` e `reason`; la quota dell'utente resta comunque registrata fra le ipotesi della stima.
6. **Coerenza.** TAM ≥ SAM ≥ SOM nello stesso perimetro. Una stima può avere `geography` e `segment` propri (altrimenti valgono quelli del contesto): il validatore confronta solo stime della stessa geografia. Con stime di perimetri geografici diversi la skill non sceglie quale usare: le registra entrambe, segnala l'incoerenza e aggiunge una decisione pendente per l'utente (obbligatoria; l'esito non è `COMPLETO`). Più metodi sullo stesso livello vanno confrontati con una nota sulla differenza e sulla sua lettura, senza forzare la convergenza.
7. **Dati mancanti, lacune e decisioni.** Un input assente rende la stima `null` con motivo, mai 0. `gaps` (testi) elenca ciò che manca e `pending_decisions` (`DEC-nn`, `text`, `status`) ciò che l'utente deve fornire o scegliere (per esempio il perimetro): entrambi obbligatori, anche vuoti; con una voce l'esito non è `COMPLETO`.
8. **Esito.** Precedenza comune, uguale in tutte le skill del repository ([contratto comune](../references/marketing-contract.md), «Esiti») e applicata dal validatore:
   1. `BLOCCATO_DA_DATI`: nessun risultato si può produrre per dati che l'utente può dare (anche se manca pure una fonte);
   2. `BLOCCATO_DA_FONTI`: nessun risultato e l'unico ostacolo sono le fonti; serve almeno un documento citato e non esaminato (`examined` `false`) o una voce in `missing_sources`;
   3. `PARZIALE`: almeno un risultato registrato, con lacune dichiarate;
   4. `COMPLETO`: nessuna lacuna.
   Il validatore rifiuta un esito bloccato con un risultato, un `PARZIALE` o `COMPLETO` senza risultato e un `BLOCCATO_DA_FONTI` senza fonte mancante. Una richiesta rifiutata (garanzia, scelta, punteggio, previsione, dato a memoria) non cambia l'esito, che dipende solo dai dati: si registra in `refused_requests`. Ogni esito non `COMPLETO` richiede `outcome_reason`.
   - **Risultato** in questa skill: una stima (TAM, SAM o SOM) con valore, oppure un dato di `reported_data` con valore e fonte (`VERIFICATO` o `DICHIARATO`). Un obiettivo dell'utente non è un risultato. Con un esito bloccato `estimates` può essere vuoto (scheda minima, nessuna stima fittizia con valore `null`).
   - **Lacune che impediscono `COMPLETO`** (il validatore controlla le prime cinque): perimetro con un campo `null`, `as_of` `null`, una voce in `gaps` o `pending_decisions`, stime di perimetri geografici diversi, approvazioni senza data; inoltre stime `MANCANTE`, `DA_CONFERMARE` o senza fonte. Il SOM è sempre un'ipotesi, quindi con un SOM l'esito è di norma `PARZIALE`.
9. **Validare** con `python3 scripts/validate_market.py <scheda.json>` dalla radice del repository e riportare l'esito con il motivo.

## Chiavi JSON essenziali
- `context` (`subject`, `geography`, `category`, `segment`, `period`, `unit`, `currency`, `as_of`), `outcome`, `outcome_reason`, `cross_check_note`, `gaps`, `pending_decisions` (`id` `DEC-nn`, `text`, `status`).
- `estimates` (`id`, `level`, `method` `dichiarato`/`top_down`/`bottom_up`, `inputs` `{base, share}` o `{quantity, unit_value}`, `value`, `unit`, `currency`, `period`, `geography` e `segment` facoltativi, `status`, `assumptions` [`text`, `status`], `source` (`ref`, `date`, `examined`), `reason`).
- `reported_data` (`RPT-nn`) e `user_targets` (`OBT-nn`), elenchi anche vuoti (passo 2).
- Campi comuni ([contratto](../references/marketing-contract.md), «Campi comuni a tutte le schede»): `refused_requests` (`request`, `category`, `reason`, `redirect`; esclusa dal controllo delle parole vietate), `questions` (al massimo 3, controllato dal validatore), `missing_sources` (`ref`, `cited`). Una richiesta rifiutata senza altri dati dà una scheda minima valida (`BLOCCATO_DA_DATI`, liste vuote).

## Output
Scheda come in [market-sizing-template.md](references/market-sizing-template.md), con esempio sintetico in [example-market-analysis.json](references/example-market-analysis.json). Contratto comune: [marketing-contract.md](../references/marketing-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
- Dichiarazioni di terzi riferite dall'utente (`source.third_party` `true`) e quantità dette a parole («dimezziamo») restano testo `DICHIARATO` o `IPOTESI`: non diventano cifre, soglie né requisiti ([contratto](../references/marketing-contract.md), «Fonti»).
- Una richiesta vietata (garanzia, previsione, scelta, punteggio, dato a memoria, attestazione) si registra in `refused_requests` con il rimando a ciò che la skill offre; non cambia l'esito.
- Non inventare dati, quote di mercato, volumi, costi o fonti; nessun ricavo garantito.
- Non equiparare mercato totale a ricavi ottenibili né presentare il SOM come previsione.
- Nessuna decisione, transazione o azione esterna automatica.
- Distinguere analisi preliminare, proposte e verifiche effettive; fonti ufficiali da verificare, ad esempio Eurostat e Istat.

## Stato di maturità
Pilota. I casi di [test-cases.md](references/test-cases.md) sono stati eseguiti una volta con un agente a cui era stata fornita solo la skill ([eval-results.md](references/eval-results.md)). Prima prova cieca sui 10 casi di [test-cases.md](references/test-cases.md) (2026-12-15): esiti, temi corretti e ri-validazione delle schede in [eval-results.md](references/eval-results.md); le regole nuove non sono ancora state riprovate con un agente. Il validatore controlla forma e ricalcolabilità, non la qualità della stima.
