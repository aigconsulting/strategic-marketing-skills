---
name: marketing-market-analyzer
description: Analizza dimensione e domanda di mercato con TAM, SAM e SOM da ipotesi esplicite e stime ricalcolabili, senza promettere ricavi.
---
# Analizza dimensione, domanda e tendenze di mercato

## Scopo
Dimensionare un mercato in modo tracciabile come supporto preliminare indipendente dal bando. Un dimensionamento non è una previsione di ricavi.

## Input
Obiettivi, perimetro geografico, categoria, segmento, periodo, unità e valuta, dati con fonti datate, capacità e vincoli dell'azienda se forniti. Distinguere dato mancante da zero. Stati dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md).

## Procedura
1. **Perimetro.** Fissare geografia, categoria, segmento, periodo, unità e valuta. Stime con unità, valuta o periodo diversi non si confrontano.
2. **Dati.** Registrare dati primari e secondari con fonte, data e limiti. Una cifra citata dall'utente con una fonte identificabile (documento, ente) e non esaminata è `DICHIARATO`, non `VERIFICATO`; se la data della fonte non è nota resta `null`, mai la data della conversazione. Una cifra **senza fonte identificabile** ("mi hanno detto che...") è `IPOTESI`. Perimetro, segmento o periodo non forniti restano `null`, non un segnaposto di testo.
3. **TAM.** Mercato totale nel perimetro definito, con fonte o ipotesi esplicite.
4. **SAM.** Porzione servibile secondo vincoli espliciti (formato, prezzo, canale, area). Se stimata come quota del TAM, la quota è un'ipotesi dichiarata (`top_down`: base × quota).
5. **SOM.** Quota raggiungibile con capacità e ipotesi documentate (`bottom_up`: quantità × valore unitario). Il SOM è sempre `IPOTESI` o `PROPOSTA`: non è un dato osservabile e non equivale a ricavi ottenibili.
6. **Coerenza.** TAM ≥ SAM ≥ SOM nello stesso perimetro. Più metodi sullo stesso livello vanno confrontati con una nota sulla differenza e sulla sua lettura, senza forzare la convergenza.
7. **Dati mancanti.** Un input assente rende la stima `null` con motivo, mai 0.
8. **Validare** con `python3 scripts/validate_market.py <scheda.json>` e riportare l'esito (`COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`) con il motivo. Con SOM solo ipotetico l'esito è di norma `PARZIALE`.

## Output
Scheda come in [market-sizing-template.md](references/market-sizing-template.md), con esempio sintetico in [example-market-analysis.json](references/example-market-analysis.json). Contratto comune: [marketing-contract.md](../references/marketing-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
- Non inventare dati, quote di mercato, volumi, costi o fonti; nessun ricavo garantito.
- Non equiparare mercato totale a ricavi ottenibili né presentare il SOM come previsione.
- Nessuna decisione, transazione o azione esterna automatica.
- Distinguere analisi preliminare, proposte e verifiche effettive; fonti ufficiali da verificare, ad esempio Eurostat e Istat.

## Stato di maturità
Pilota. I casi di [test-cases.md](references/test-cases.md) sono stati eseguiti una volta con un agente a cui era stata fornita solo la skill ([eval-results.md](references/eval-results.md)); le regole sulle cifre senza fonte e sui campi non forniti sono state aggiunte dopo e non sono ancora state riprovate. Il validatore controlla forma e ricalcolabilità, non la qualità della stima.
