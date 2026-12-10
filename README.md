# Strategic Marketing Skills

Analisi di mercato, segmentazione, posizionamento e piano commerciale.

- [marketing-market-analyzer](marketing-market-analyzer/SKILL.md): Analizza dimensione, domanda e tendenze di mercato
- [marketing-segmentation-designer](marketing-segmentation-designer/SKILL.md): Definisce segmenti e profili di clientela
- [marketing-competitive-analyzer](marketing-competitive-analyzer/SKILL.md): Analizza concorrenti e alternative del cliente
- [marketing-positioning-strategist](marketing-positioning-strategist/SKILL.md): Definisce proposta di valore e posizionamento
- [marketing-commercial-plan](marketing-commercial-plan/SKILL.md): Elabora piano commerciale e indicatori di performance

Consultare il [contratto metodologico](references/marketing-contract.md). Test strutturali: `python3 -m unittest discover -s tests -v`. Validazione agentica e integrazione applicativa separate.

## Pilota: marketing-market-analyzer
`marketing-market-analyzer` è la prima skill rafforzata: procedura in 8 passi, [modello di output](marketing-market-analyzer/references/market-sizing-template.md), [esempio sintetico](marketing-market-analyzer/references/example-market-analysis.json) e [casi di prova](marketing-market-analyzer/references/test-cases.md) (eseguiti una volta con un agente, vedi eval-results.md). `scripts/validate_market.py` ricalcola le stime dagli input e controlla: perimetro, unità e periodo omogenei, TAM ≥ SAM ≥ SOM, SOM mai `VERIFICATO`, ipotesi esplicite, dato mancante `null` (mai 0), nota di confronto fra metodi, nessuna promessa di ricavi. Non valuta la qualità della stima. Le altre quattro skill restano invariate.

