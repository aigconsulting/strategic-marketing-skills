# Modello di output: scheda di piano commerciale

JSON validabile, dalla radice del repository, con `python3 scripts/validate_commercial_plan.py <file>` (vedi `example-commercial-plan.json`). Da affiancare in prosa:

1. **Perimetro**: soggetto, mercato, geografia, periodo del piano (inizio e fine, `null` se non noti), valuta, data di riferimento (la data del messaggio; `null` se il messaggio non è datato, mai dedotta).
2. **Esito**: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI` secondo la precedenza comune ([contratto comune](../../references/marketing-contract.md), «Esiti»), con il motivo in una riga.
3. **Obiettivi e canali**: ID `OBJ-nn`, `CHN-nn`, valore, unità, periodo, stato e fonte (sigle del vocabolario comune, nel [contratto comune](../../references/marketing-contract.md)); obiettivi e budget sono dichiarati dall'utente.
4. **Budget**: totale e voci (`BUD-nn`) con importo, valuta, periodo, canale; importo non indicato `null` con `MANCANTE`.
5. **Ingressi, funnel e scenario di ricavi**: volumi, conversioni, prezzi, margini, costi (`MTR-nn`) con unità e fonte, dati storici con `historical` `true`; stadi (`FNL-nn`); scenario (`RIC-nn`) con ipotesi esplicite (`IPO-nn`): è un calcolo da ipotesi, non una previsione.
6. **Attività e indicatori**: attività (`ACT-nn`) con canale, obiettivi, voce di budget; CAC, LTV, ROAS e altri indicatori (`KPI-nn`) con definizione, finestra (`window_days` o `window` in giorni o mesi), coorte, modello di attribuzione (mai causale), orizzonte e retention per l'LTV (senza finestra); consuntivi riferiti dall'utente in `reported`, distinti dal valore calcolato.
7. **Lacune e decisioni pendenti**: dati che le chiuderebbero, cosa deve approvare o fornire l'utente; per la sostenibilità finanziaria rimando ai cataloghi finanziari.

Regole di forma: dato mancante `null` (mai 0, mai segnaposto); cifre solo nei campi numerici con unità e fonte, mai nei testi descrittivi; nessun punteggio, classifica, previsione o ricavo garantito, valutazione di sostenibilità o avvio automatico di campagne.

Campi comuni ([contratto comune](../../references/marketing-contract.md), «Campi comuni a tutte le schede»): richieste rifiutate (`refused_requests`: richiesta, categoria, motivo, che cosa si offre al suo posto; non cambiano l'esito), al massimo 3 domande all'utente (`questions`), fonti necessarie e non disponibili (`missing_sources`). Una richiesta rifiutata senza altri dati dà una scheda minima: perimetro `null`, liste vuote, esito `BLOCCATO_DA_DATI`.

Dichiarazioni di terzi riferite dall'utente (`source.third_party` `true`) e quantità dette a parole («dimezziamo», «raddoppiare») restano testo `DICHIARATO` o `IPOTESI`: nessuna cifra, soglia o requisito ricavato da esse.
