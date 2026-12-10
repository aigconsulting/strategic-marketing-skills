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
