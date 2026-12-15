# Modello di output: analisi competitiva

JSON validabile, dalla radice del repository, con `python3 scripts/validate_competitive.py <file>` (vedi `example-competitive-analysis.json`). Da affiancare in prosa:

1. **Perimetro**: soggetto, categoria, geografia, segmento, periodo (`null` se non noti, mai un segnaposto; `subject` e `category` `null` solo alle condizioni del punto 8 di SKILL.md), data di riferimento (la data del messaggio; `null` se il messaggio non è datato, mai dedotta).
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI` secondo la precedenza comune ([contratto comune](../../references/marketing-contract.md), «Esiti»), con il motivo in una riga.
3. **Concorrenti**: ID `CMP-nn`, nome, tipo (`diretto`, `indiretto`, `alternativa`; `null` se l'utente non lo dice). Un concorrente nominato dall'utente è sempre registrato, anche senza dati (evidenze `MANCANTE`). Offerta e prezzo dell'utente in `own_offer`.
4. **Evidenze** per concorrente: ID `EVD-nn`, dimensione, valore, unità/valuta/periodo per i prezzi, fonte con data, stato (sigle del vocabolario comune, nel [contratto comune](../../references/marketing-contract.md)); con `CONFLITTO_FONTI` l'elenco `sources` con almeno due fonti esaminate e le loro cifre in `sources[].value` (fonti solo citate: `DA_CONFERMARE`).
5. **Lacune e decisioni pendenti**: dati che le chiuderebbero, chi deve decidere.

Regole di forma: dato mancante `null` (mai 0, mai segnaposto); prezzi e quote solo con fonte; prezzi con unità, valuta o periodo diversi restano separati, senza confronto né conversione (salvo `conversion` con fonte datata del cambio); nessun punteggio di superiorità, vincitore o previsione garantita.

Campi comuni ([contratto comune](../../references/marketing-contract.md), «Campi comuni a tutte le schede»): richieste rifiutate (`refused_requests`: richiesta, categoria, motivo, che cosa si offre al suo posto; non cambiano l'esito), al massimo 3 domande all'utente (`questions`), fonti necessarie e non disponibili (`missing_sources`). Una richiesta rifiutata senza altri dati dà una scheda minima: perimetro `null`, liste vuote, esito `BLOCCATO_DA_DATI`.

Dichiarazioni di terzi riferite dall'utente (`source.third_party` `true`) e quantità dette a parole («dimezziamo», «raddoppiare») restano testo `DICHIARATO` o `IPOTESI`: nessuna cifra, soglia o requisito ricavato da esse.
