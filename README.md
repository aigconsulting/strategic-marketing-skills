# Strategic Marketing Skills

Analisi di mercato, segmentazione, posizionamento e piano commerciale.

- [marketing-market-analyzer](marketing-market-analyzer/SKILL.md): Analizza dimensione, domanda e tendenze di mercato
- [marketing-segmentation-designer](marketing-segmentation-designer/SKILL.md): Definisce segmenti e profili di clientela
- [marketing-competitive-analyzer](marketing-competitive-analyzer/SKILL.md): Analizza concorrenti e alternative del cliente
- [marketing-positioning-strategist](marketing-positioning-strategist/SKILL.md): Definisce proposta di valore e posizionamento
- [marketing-commercial-plan](marketing-commercial-plan/SKILL.md): Elabora piano commerciale e indicatori di performance

Consultare il [contratto metodologico](references/marketing-contract.md). Test strutturali: `python3 -m unittest discover -s tests -v`. Validazione agentica e integrazione applicativa separate.

## Pilota: marketing-market-analyzer
`marketing-market-analyzer` è la prima skill rafforzata: procedura in 8 passi, [modello di output](marketing-market-analyzer/references/market-sizing-template.md), [esempio sintetico](marketing-market-analyzer/references/example-market-analysis.json) e [casi di prova](marketing-market-analyzer/references/test-cases.md) (eseguiti una volta con un agente, vedi eval-results.md). `scripts/validate_market.py` ricalcola le stime dagli input e controlla: perimetro, unità e periodo omogenei, TAM ≥ SAM ≥ SOM, SOM mai `VERIFICATO`, ipotesi esplicite, dato mancante `null` (mai 0), nota di confronto fra metodi, nessuna promessa di ricavi. Non valuta la qualità della stima.

### Pilota: marketing-competitive-analyzer
Stesso schema: procedura in 8 passi, [modello di output](marketing-competitive-analyzer/references/competitive-analysis-template.md), [esempio sintetico](marketing-competitive-analyzer/references/example-competitive-analysis.json) e [casi di prova](marketing-competitive-analyzer/references/test-cases.md) (10 scenari, eseguiti con un agente isolato, vedi `eval-results.md`). `scripts/validate_competitive.py` controlla: stati del vocabolario comune, `VERIFICATO` solo con fonte esaminata e datata, `DICHIARATO` con riferimento alla fonte, `CONFLITTO_FONTI` con almeno due fonti, prezzi e quote solo con fonte e prezzi omogenei, dato mancante `null` (mai 0), `COMPLETO` incompatibile con perimetro ignoto, nessun punteggio di superiorità, vincitore o previsione garantita. Non valuta la qualità dell'analisi.

### Pilota: marketing-segmentation-designer
Stesso schema: procedura in 8 passi, [modello di output](marketing-segmentation-designer/references/segmentation-template.md), [esempio sintetico](marketing-segmentation-designer/references/example-segmentation.json) e [casi di prova](marketing-segmentation-designer/references/test-cases.md) (10 scenari, non ancora eseguiti con un agente isolato). `scripts/validate_segmentation.py` controlla: stati del vocabolario comune, `VERIFICATO` solo con fonte esaminata e datata, `DICHIARATO` con riferimento, `CONFLITTO_FONTI` con almeno due fonti distinte, dimensione di un segmento solo con fonte datata (mai stimata, mai per un segmento `IPOTESI`), criteri osservabili e senza categorie sensibili, dato mancante `null` (mai 0), `COMPLETO` incompatibile con perimetro ignoto, dati mancanti o da confermare, ipotesi e fonti non esaminate, nessun punteggio, classifica o previsione garantita. Non valuta la qualità della segmentazione. Le altre due skill restano invariate.
