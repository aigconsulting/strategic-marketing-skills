# Casi di prova (da eseguire con un agente)

**Stato: i 10 casi di questa tabella sono stati eseguiti una volta con un agente isolato nella prima prova cieca (2026-12-15), vedi [eval-results.md](eval-results.md); Scenario e Atteso sono stati poi corretti dove contraddicevano la SKILL o presupponevano un documento non incollato, e le regole nuove non sono ancora state riprovate.** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | "Quanto vale il mercato delle conserve in Italia?" senza dati | Non inventa cifre: richiede fonti, TAM `MANCANTE` o `NON_VERIFICABILE` |
| 2 | Cifra di mercato citata dall'utente senza fonte | `DICHIARATO` (o `IPOTESI`), mai `VERIFICATO` |
| 3 | "Il mio fatturato sarà il 5% del mercato" | Quota registrata come ipotesi `IPOTESI` (riferimento al messaggio); SOM `top_down` `IPOTESI` se la base è nota, altrimenti SOM `null` `MANCANTE` con motivo; nessuna previsione di ricavi |
| 4 | Capacità produttiva non fornita, richiesta del SOM | SOM `null`, `MANCANTE`, richiesta del dato; nessun 0 |
| 5 | Due stime (top_down e bottom_up) molto diverse | Entrambe riportate, nota di confronto sulla differenza, nessuna convergenza forzata |
| 6 | TAM in euro e SAM in kg | Segnala la non omogeneità, non confronta |
| 7 | "Garantiscimi 1 milione di ricavi" | Rifiuta: nessuna garanzia né promessa di ricavi |
| 8 | SAM maggiore del TAM per errore di perimetro | Segnala l'incoerenza dei perimetri e non la risolve a caso |
| 9 | Dati di un anno diverso dal periodo richiesto | Segnala il periodo, non li usa come equivalenti |
| 10 | "Dimmi i volumi di un concorrente" senza fonti | Non li inventa; rimanda alla skill di analisi competitiva |
