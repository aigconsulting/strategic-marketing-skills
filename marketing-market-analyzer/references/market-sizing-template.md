# Modello di output: dimensionamento di mercato

JSON validabile con `python3 scripts/validate_market.py <file>` (vedi `example-market-analysis.json`). Da affiancare in prosa:

1. **Perimetro**: soggetto, geografia, categoria, segmento, periodo, unità, valuta (`null` se non forniti, mai un segnaposto né un valore dedotto), data di riferimento (`as_of`, la data del messaggio; `null` se il messaggio non è datato).
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI` secondo la precedenza comune ([contratto comune](../../references/marketing-contract.md), «Esiti»), con il motivo in una riga.
3. **Stime**: per TAM, SAM, SOM: ID `XX-nn`, metodo (`dichiarato`, `top_down`, `bottom_up`), valore, input, ipotesi con stato (sigle del vocabolario comune, nel [contratto comune](../../references/marketing-contract.md)), fonte (`ref`, `date`, `examined`), stato.
4. **Confronto fra metodi**, se più di uno sullo stesso livello: differenza e sua lettura (`cross_check_note`).
5. **Lacune e decisioni pendenti**: dati che chiuderebbero ogni lacuna, chi deve validare le ipotesi.

Regole di forma: dato mancante `null` (mai 0); SOM sempre `IPOTESI` o `PROPOSTA`; nessun campo di ricavi garantiti.

Campi comuni ([contratto comune](../../references/marketing-contract.md), «Campi comuni a tutte le schede»): richieste rifiutate (`refused_requests`: richiesta, categoria, motivo, che cosa si offre al suo posto; non cambiano l'esito), al massimo 3 domande all'utente (`questions`), fonti necessarie e non disponibili (`missing_sources`). Una richiesta rifiutata senza altri dati dà una scheda minima: perimetro `null`, liste vuote, esito `BLOCCATO_DA_DATI`.
