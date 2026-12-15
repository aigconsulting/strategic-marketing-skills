# Modello di output: scheda di posizionamento

JSON validabile, dalla radice del repository, con `python3 scripts/validate_positioning.py <file>` (vedi `example-positioning.json`). Da affiancare in prosa:

1. **Perimetro**: soggetto, mercato, geografia, periodo (`null` se non noti, mai un segnaposto), data di riferimento (la data del messaggio; `null` se il messaggio non è datato, mai dedotta).
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI` secondo la precedenza comune ([contratto comune](../../references/marketing-contract.md), «Esiti»), con il motivo in una riga.
3. **Segmenti, bisogni e alternative del cliente**: ID `SEG-nn`, `NEC-nn`, `ALT-nn`, stato e fonte (sigle del vocabolario comune, nel [contratto comune](../../references/marketing-contract.md)): nominati dall'utente `DICHIARATO`, sue opinioni `IPOTESI`, formulati dalla skill `PROPOSTA`. Dati di prodotto numerici (`FAT-nn`) con valore, unità, stato e fonte.
4. **Catena beneficio, differenziatore, prova** per ogni affermazione `CLM-nn`: segmento, bisogno, beneficio, differenziatore rispetto a quali alternative, prova (`EVD-nn`, tipo, stato, fonte). Senza prova: messaggio da testare (`IPOTESI` o `PROPOSTA`), anche senza segmento se l'utente non l'ha ancora indicato.
5. **Opzioni di posizionamento a confronto** (`POS-nn`): enunciato, affermazioni usate, compromessi, vincoli, messaggi da testare (`TST-nn`); nessuna opzione raccomandata, la scelta è dell'utente (`DECISIONE_APPROVATA` con chi e quando); enunciato approvato coperto da prove `VERIFICATO`, altrimenti la parte non provata è un messaggio da testare.
6. **Vincoli e coerenza**: vincoli (`VIN-nn`), anche quelli individuati dalla skill (`DA_CONFERMARE` finché non verificati), con la categoria di fonte ufficiale da consultare, senza attestare conformità; controlli di coerenza (`COE-nn`) su prodotto, prezzo, canali, vincoli.
7. **Lacune e decisioni pendenti**: dati che le chiuderebbero, cosa deve decidere o fornire l'utente.

Regole di forma: dato mancante `null` (mai 0, mai segnaposto); affermazioni solo con prova, altrimenti messaggi da testare; nessun punteggio, classifica, opzione raccomandata, previsione garantita o attestazione di conformità.

Campi comuni ([contratto comune](../../references/marketing-contract.md), «Campi comuni a tutte le schede»): richieste rifiutate (`refused_requests`: richiesta, categoria, motivo, che cosa si offre al suo posto; non cambiano l'esito), al massimo 3 domande all'utente (`questions`), fonti necessarie e non disponibili (`missing_sources`). Una richiesta rifiutata senza altri dati dà una scheda minima: perimetro `null`, liste vuote, esito `BLOCCATO_DA_DATI`.

Dichiarazioni di terzi riferite dall'utente (`source.third_party` `true`) e quantità dette a parole («dimezziamo», «raddoppiare») restano testo `DICHIARATO` o `IPOTESI`: nessuna cifra, soglia o requisito ricavato da esse.
