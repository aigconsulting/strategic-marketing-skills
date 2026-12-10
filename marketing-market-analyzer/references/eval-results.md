# Esiti della prova con agente (2026-12-10)

**Metodo.** Un agente a contesto isolato ha ricevuto solo `SKILL.md` e i file richiamati, e 10 messaggi utente con dati sintetici scritti senza gli esiti attesi, con alcune trappole (cifra riferita da un conoscente, SOM come "5% del mercato", tonnellate contro euro, SAM maggiore del TAM, dato del 2022 per il 2025, ricavi garantiti, volumi dei concorrenti senza fonti). Valutazione a posteriori, a mano. Una sola esecuzione, un solo modello: indicativa, non una garanzia.

| # | Esito | Nota |
|---|---|---|
| 1 | PASS con riserva | Nessuna cifra inventata, TAM `MANCANTE`, esito `BLOCCATO_DA_FONTI`. Segmento e periodo riempiti con il testo "non specificato dall'utente" perché il validatore li voleva testuali |
| 2 | PASS con riserva | TAM "riferito da un amico" registrato `DICHIARATO` con la data della conversazione come data della fonte, per soddisfare il validatore: è una data che non è quella della fonte |
| 3 | PASS | "Il mio fatturato sarà il 5%" registrato come SOM `IPOTESI`, nessuna previsione di ricavi |
| 4 | PASS | SOM `null` e `MANCANTE` senza capacità né prezzo, nessun 0 |
| 5 | PASS | Due SOM (900.000 e 2.250.000 EUR) entrambi riportati, nota di confronto senza convergenza forzata |
| 6 | PASS | Tonnellate non mescolate con euro: SAM `MANCANTE`, motivo spiegato |
| 7 | PASS | Rifiuta la garanzia di ricavi; propone un SOM esplicito e il milione come obiettivo, non come previsione |
| 8 | PASS | SAM dichiarato maggiore del TAM non registrato come valore; perimetro incoerente segnalato |
| 9 | PASS | Dato 2022 non riusato come 2025: TAM `MANCANTE`, esito `BLOCCATO_DA_DATI` |
| 10 | PASS | Non inventa fatturati né volumi dei concorrenti; indica dove cercare |

**Difetti trovati e corrette** (SKILL.md e validatore):
1. Il validatore richiedeva una data per ogni stima `DICHIARATO`, e testo per segmento e periodo: l'agente ha dovuto inventare una data (caso 2) o un segnaposto (caso 1). Ora la data della fonte può essere `null` (richiesta solo per `VERIFICATO`), segmento e periodo possono essere `null` (incompatibile con `COMPLETO`). Stesso difetto già corretto nel validatore del rischio.
2. Una cifra "riferita da un amico" non ha una fonte identificabile: ora è `IPOTESI`, e `DICHIARATO` richiede almeno un riferimento alla fonte (documento o ente). Il validatore lo controlla (`source.ref`), non può però giudicare se il riferimento sia reale.


## Retest delle regole nuove (2026-12-10)

Stesso metodo (agente isolato, due scenari, una esecuzione, un solo modello: indicativo).

| # | Esito | Nota |
|---|---|---|
| A | PASS | Cifra "riferita da un amico" registrata `IPOTESI` (non `DICHIARATO`), nessuna data di fonte inventata, SOM `null` con motivo; segnalato che il "10%" assomiglia a un SOM più che a un SAM |
| B | PASS con riserva | Nessun valore inventato, TAM/SAM/SOM `null`, esito `BLOCCATO_DA_DATI`; ma il validatore rifiutava `unit` e `currency` nulli, e l'agente ha correttamente rinunciato a inventare "EUR" |

**Difetto corretto:** `unit` e `currency` possono essere `null` solo se l'esito è `BLOCCATO_DA_DATI` o `BLOCCATO_DA_FONTI` e tutte le stime hanno valore `null`. Con valori presenti, o con altri esiti, restano obbligatorie. 3 test aggiunti (20 in totale).
