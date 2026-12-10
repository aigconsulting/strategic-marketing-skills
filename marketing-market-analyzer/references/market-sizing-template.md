# Modello di output: dimensionamento di mercato

JSON validabile con `python3 scripts/validate_market.py <file>` (vedi `example-market-analysis.json`). Da affiancare in prosa:

1. **Perimetro**: soggetto, geografia, categoria, segmento, periodo, unità, valuta, data.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI`, con il motivo in una riga.
3. **Stime**: per TAM, SAM, SOM: ID `XX-nn`, metodo (`dichiarato`, `top_down`, `bottom_up`), valore, input, ipotesi con stato (sigle del [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md)), fonte con data, stato.
4. **Confronto fra metodi**, se più di uno sullo stesso livello: differenza e sua lettura (`cross_check_note`).
5. **Lacune e decisioni pendenti**: dati che chiuderebbero ogni lacuna, chi deve validare le ipotesi.

Regole di forma: dato mancante `null` (mai 0); SOM sempre `IPOTESI` o `PROPOSTA`; nessun campo di ricavi garantiti.
