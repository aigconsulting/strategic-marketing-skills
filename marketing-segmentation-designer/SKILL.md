---
name: marketing-segmentation-designer
description: Costruisce una scheda di segmentazione (criteri, segmenti con dimensione, caratteristiche e bisogni) con stato e fonte per ogni dato, ipotesi esplicite e nessuna stima inventata.
---
# Definisce segmenti e profili di clientela

## Scopo
Produrre una scheda di lavoro di segmentazione, tracciabile e preliminare, indipendente dal bando: criteri osservabili, segmenti con dimensione, caratteristiche e bisogni, ciascuno con stato e fonte. Non è una valutazione, una garanzia di risultati né una consulenza legale o finanziaria; non indica quale segmento "scegliere".

## Input
Soggetto (offerta o attività) e mercato, geografia, periodo (se noti), data del messaggio, criteri proposti o approvati, segmenti già noti, dati con fonte e data (report, indagini, statistiche, documenti dell'utente). Distinguere dato mancante da zero. Stati ammessi, dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md): `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`. Esiti: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`.

## Procedura
1. **Perimetro.** Fissare soggetto, mercato, geografia, periodo e data di riferimento. Ciò che l'utente non ha fornito resta `null`, mai un segnaposto di testo («n.d.», «non indicato», «da definire», «-», «TBD», «ignoto», «unknown») né 0. `as_of` è la data del messaggio dell'utente (mai la data di una fonte). Geografia o periodo `null` = perimetro ignoto. Soggetto e mercato `null` solo se l'esito non è `COMPLETO` e nessun dato è `VERIFICATO` o tratto da fonte esaminata.
2. **Criteri.** Definire criteri osservabili (`observable` `true`) di tipo `geografico`, `demografico`, `firmografico`, `comportamentale`, `bisogni`, `canale` o `valore`, ciascuno con ID `CRT-nn`. Stato `PROPOSTA` (formulato dall'agente), `DA_CONFERMARE` o `DECISIONE_APPROVATA` (approvato dall'utente: servono `approved_by` e `approved_on`, la data del messaggio di approvazione). Mai criteri su origine etnica, religione, salute, orientamento sessuale, opinioni politiche, appartenenza sindacale, dati biometrici o genetici, né inferenze su di essi.
3. **Segmenti.** Ogni segmento ha ID `SEG-nn`, `name`, `criteria_ids` (criteri dichiarati in `criteria` che lo definiscono), stato e fonte. Un segmento supportato da una fonte esaminata e datata è `VERIFICATO`; da una fonte identificabile non esaminata o citata dall'utente è `DICHIARATO` (riferimento al messaggio o al documento); un segmento formulato dall'agente o dall'utente senza fonte è `IPOTESI` e va dichiarato come tale, mai attribuito a un'altra parte. Non elencare segmenti accertati senza fonte.
4. **Dimensione.** Ogni segmento ha `size` (oggetto, ID `EVD-nn`, dimensione `dimensione`). Il `value` (numero > 0) è ammesso solo con `unit` (es. `famiglie`, `imprese`), `period` (periodo a cui la fonte riferisce il dato), stato `VERIFICATO` o `DICHIARATO` e fonte con `ref` e **data della fonte** non `null` (non la data del messaggio). Una cifra detta in chat senza fonte datata non diventa `value`: `size.value` `null`, stato `MANCANTE` con `reason`, e la cifra riferita compare solo in `gaps`. Un segmento `IPOTESI` non ha mai una dimensione stimata. Mai stime, proiezioni o percentuali inventate. Fonti discordanti: `CONFLITTO_FONTI`, `value` `null`, almeno due fonti documentali distinte in `sources`, valori riportati in `reason`.
5. **Caratteristiche e bisogni.** `characteristics` (dimensioni `profilo`, `comportamento`, `canali`, `disponibilita_a_pagare`, `accessibilita`, `attrattivita`) e `needs` (dimensione `bisogno`): ciascuna voce con ID `EVD-nn`, `value` (testo; numerico solo per dimensione e disponibilità a pagare, con `unit` e per quest'ultima `currency`, fonte identificabile, mai `IPOTESI`), stato, fonte. `accessibilita` e `attrattivita` sono valutazioni qualitative secondo criteri approvati: testo, stato `IPOTESI`, `PROPOSTA`, `DA_CONFERMARE` o `DECISIONE_APPROVATA`, mai `VERIFICATO`/`DICHIARATO`, nessun punteggio né classifica. Un'informazione «sentita» senza fonte identificabile è `MANCANTE` (la voce riportata compare solo in `gaps`). Una dichiarazione dell'utente in chat è `DICHIARATO` con riferimento (messaggio e data), mai `VERIFICATO`.
6. **Lacune e decisioni.** Elencare in `gaps` i dati non disponibili e in `pending_decisions` (ID `DEC-nn`, `text`, `status`) cosa deve decidere l'utente (criteri da approvare, fonte da preferire).
7. **Esito.** Scegliere uno solo:
   - `BLOCCATO_DA_DATI`: nessun dato su cui lavorare (nessun soggetto, mercato, criterio o segmento indicato). `segments` può essere vuoto; ciò che serve va in `gaps`.
   - `BLOCCATO_DA_FONTI`: segmenti o criteri nominati dall'utente, ma manca un documento o una fonte necessaria, non fornito o non esaminabile, e nessun dato ha un valore con fonte (tutto `MANCANTE`, `IPOTESI` o assente). Vanno comunque registrati i segmenti nominati.
   - `PARZIALE`: almeno un risultato registrato (un dato `VERIFICATO` o `DICHIARATO`, un'`IPOTESI` esplicita, un conflitto con le fonti riportate) con lacune dichiarate. Questa distinzione fra esiti non è controllata dal validatore.
   - `COMPLETO`: solo se il validatore lo consente: soggetto, mercato, geografia e periodo non `null`; almeno un criterio e almeno un segmento; tutti i criteri `DECISIONE_APPROVATA`; ogni segmento con `criteria_ids`, almeno un bisogno e `size`; ogni criterio, segmento e dato in stato `VERIFICATO`, `NON_APPLICABILE` o `DECISIONE_APPROVATA` (quindi nessun `MANCANTE`, `DA_CONFERMARE`, `CONFLITTO_FONTI`, `NON_VERIFICABILE`, `IPOTESI`, `PROPOSTA` e nessun `DICHIARATO`/fonte non esaminata); tutte le altre regole rispettate.
   Ogni esito non `COMPLETO` richiede `outcome_reason`.
8. **Validare.** Dalla radice del repository: `python3 scripts/validate_segmentation.py <scheda.json>` (per l'esempio: `python3 scripts/validate_segmentation.py marketing-segmentation-designer/references/example-segmentation.json`). Riportare l'esito e il motivo.

## Chiavi JSON essenziali
- `context`: `subject`, `market`, `geography`, `period` (testo o `null`, mai un segnaposto), `as_of` (data ISO obbligatoria).
- `outcome`, `outcome_reason`; `gaps` (elenco di testi) e `pending_decisions` (elenco, anche vuoti; ogni decisione ha `id` `DEC-nn`, `text`, `status`).
- `criteria`: elenco di `id` `CRT-nn`, `name`, `type`, `observable` (`true`), `status` (`PROPOSTA`, `DA_CONFERMARE`, `DECISIONE_APPROVATA` con `approved_by` e `approved_on`).
- `segments`: elenco di `id` `SEG-nn`, `name`, `criteria_ids`, `status`, `source` (`ref`, `date`, `examined`) oppure `sources` (per `CONFLITTO_FONTI`), `reason`, `size`, `characteristics`, `needs` (questi due sono elenchi, anche vuoti).
- Ogni voce di `size`, `characteristics` e `needs`: `id` `EVD-nn`, `dimension`, `value` (numero, testo o `null`), `unit`, `currency`, `period`, `status`, `source`/`sources`, `reason` (obbligatorio per `MANCANTE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`).
- Non ammessi in nessun punto: punteggi (`punteggio`, `score`), `ranking`, `winner`, `target_consigliato`, previsioni o ricavi garantiti, chiavi su categorie sensibili.

## Output
Scheda come in [segmentation-template.md](references/segmentation-template.md), con esempio sintetico in [example-segmentation.json](references/example-segmentation.json). Contratto comune: [marketing-contract.md](../references/marketing-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
- Non inventare dati, dimensioni di mercato, percentuali, obblighi, risultati, costi o fonti. Per dati ufficiali indicare la categoria di fonte da consultare (statistiche ufficiali, camere di commercio, rapporti di settore datati), non numeri.
- Nessun parere, valutazione, garanzia di risultato né consulenza legale o finanziaria; nessun segmento "migliore" né target consigliato.
- Nessuna inferenza su categorie sensibili né stereotipi.
- Nessuna decisione, transazione o azione esterna automatica.
- Distinguere analisi preliminare, proposte e verifiche effettive.

## Stato di maturità
Pilota. I casi di [test-cases.md](references/test-cases.md) non sono ancora stati eseguiti con un agente isolato. Il validatore controlla forma e coerenza di stati, fonti e dati, non la qualità della segmentazione.
