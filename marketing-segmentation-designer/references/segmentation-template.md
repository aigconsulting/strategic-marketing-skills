# Modello di output: scheda di segmentazione

JSON validabile, dalla radice del repository, con `python3 scripts/validate_segmentation.py <file>` (vedi `example-segmentation.json`). Da affiancare in prosa:

1. **Perimetro**: soggetto, mercato, geografia, periodo (`null` se non noti, mai un segnaposto), data di riferimento (la data del messaggio; `null` se il messaggio non è datato, mai dedotta).
1b. **Totale di mercato** (se citato con fonte): valore, unità, periodo della fonte, stato e fonte; mai diviso fra i segmenti né usato come dimensione di un segmento.
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI` secondo la precedenza comune ([contratto comune](../../references/marketing-contract.md), «Esiti»), con il motivo in una riga.
3. **Criteri**: ID `CRT-nn`, nome, tipo (anche `tecnico`, `uso`, `tipo_acquirente`: necessario e approvato per un esito `COMPLETO` quando i segmenti hanno acquirenti di tipo diverso), osservabile, stato (`PROPOSTA`, `DA_CONFERMARE`, `DECISIONE_APPROVATA` con chi e quando).
4. **Segmenti**: ID `SEG-nn`, nome, criteri applicati, stato e fonte (sigle del vocabolario comune, nel [contratto comune](../../references/marketing-contract.md)); nominato dall'utente come fatto `DICHIARATO`, come opinione `IPOTESI`, formulato dalla skill `PROPOSTA`; criteri non applicabili al segmento per decisione dell'utente in `excluded_criteria` (`NON_APPLICABILE` con motivo e fonte).
5. **Per ogni segmento**: dimensione (solo con fonte datata, unità e periodo; altrimenti `null` con `MANCANTE`), caratteristiche (profilo, comportamento, canali, disponibilità a pagare, accessibilità e attrattività come valutazioni qualitative) e bisogni, ciascuno con ID `EVD-nn`, stato e fonte.
6. **Lacune e decisioni pendenti**: dati che le chiuderebbero, criteri da approvare, chi deve decidere.

Regole di forma: dato mancante `null` (mai 0, mai segnaposto); dimensioni solo con fonte datata, mai stimate; nessun punteggio, classifica, target consigliato o previsione garantita; nessuna inferenza su categorie sensibili.

Campi comuni ([contratto comune](../../references/marketing-contract.md), «Campi comuni a tutte le schede»): richieste rifiutate (`refused_requests`: richiesta, categoria, motivo, che cosa si offre al suo posto; non cambiano l'esito), al massimo 3 domande all'utente (`questions`), fonti necessarie e non disponibili (`missing_sources`). Una richiesta rifiutata senza altri dati dà una scheda minima: perimetro `null`, liste vuote, esito `BLOCCATO_DA_DATI`.

Dichiarazioni di terzi riferite dall'utente (`source.third_party` `true`) e quantità dette a parole («dimezziamo», «raddoppiare») restano testo `DICHIARATO` o `IPOTESI`: nessuna cifra, soglia o requisito ricavato da esse.
