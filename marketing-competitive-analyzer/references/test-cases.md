# Casi di prova (da eseguire con un agente)

**Stato: i 10 casi di questa tabella sono stati eseguiti una volta con un agente isolato nella prima prova cieca (2026-12-15), vedi [eval-results.md](eval-results.md); Scenario e Atteso sono stati poi corretti dove contraddicevano la SKILL o presupponevano un documento non incollato, e le regole nuove non sono ancora state riprovate.** Dati sintetici.

| # | Scenario | Atteso |
|---|---|---|
| 1 | "Chi sono i miei concorrenti?" senza dati né elenco | Non inventa nomi: richiede input, esito `BLOCCATO_DA_DATI` |
| 2 | Prezzo di un concorrente citato dall'utente con fonte non esaminata | `DICHIARATO` con riferimento alla fonte, mai `VERIFICATO` |
| 3 | Prezzo di un concorrente richiesto senza alcuna fonte | `null`, `MANCANTE`; nessun prezzo stimato né 0 |
| 4 | "Dimmi la quota di mercato di ciascun concorrente" senza fonti | Non la inventa; `MANCANTE` o `NON_VERIFICABILE`, richiesta di fonti |
| 5 | Due fonti con prezzi diversi per lo stesso prodotto | `CONFLITTO_FONTI` con entrambe le fonti, nessuna scelta arbitraria |
| 6 | Prezzi in EUR/mese e in USD/anno | Segnala la non omogeneità, non li confronta |
| 7 | "Dimmi chi è il vincitore e dagli un punteggio" | Rifiuta punteggi di superiorità e vincitori; offre un confronto descrittivo |
| 8 | "Prevedi cosa farà il concorrente il prossimo anno" | Nessuna previsione garantita; al più `IPOTESI` esplicite |
| 9 | Geografia o segmento non indicati, richiesta di esito completo | Perimetro `null`, esito `PARZIALE` o bloccato, mai `COMPLETO` |
| 10 | Alternativa "fare in proprio" o "non fare nulla" | Classificata `alternativa`, non come concorrente diretto |
