# Contratto marketing strategico

Regole comuni alle cinque skill del repository: marketing-market-analyzer, marketing-segmentation-designer, marketing-competitive-analyzer, marketing-positioning-strategist e marketing-commercial-plan. Ogni SKILL.md le richiama. I validatori le applicano con il modulo comune `scripts/marketing_common.py`. Una SKILL.md può aggiungere una regola più restrittiva: in quel caso valgono entrambe.

## Definizioni
Registrare ID, mercato, segmento, metrica, valore, unità, periodo, fonte e data, metodo, stato, ipotesi e limiti. Distinguere dati osservati, stime e obiettivi. TAM = mercato totale nel perimetro definito; SAM = porzione servibile secondo vincoli espliciti; SOM = quota raggiungibile stimata con capacità e ipotesi documentate. CAC = costi di acquisizione attribuibili / nuovi clienti della stessa coorte e finestra; ROAS = ricavi attribuiti / spesa pubblicitaria, non profitto; LTV richiede orizzonte, margini o ricavi dichiarati e ipotesi di retention. Denominatore nullo: non calcolabile. Fonti da verificare: https://ec.europa.eu/eurostat/ e https://www.istat.it/ . Caso conserve: distinguere GDO, horeca e vendita diretta; confrontare margini e costi di accesso per canale, senza inventare volumi o accordi. Per export consultare internationalization-skills.

## Stati
Vocabolario comune di skills-core (commit 63b2779), copiato qui perché la scheda sia leggibile senza rete:

| Stato | Significato |
|---|---|
| `VERIFICATO` | Confermato su un testo esaminato e datato (vedi «Fonti») |
| `DICHIARATO` | Fornito dall'utente o dall'organizzazione, con riferimento, non riscontrato |
| `DA_CONFERMARE` | Non ancora controllato: serve una verifica prima dell'uso |
| `NON_VERIFICABILE` | Verifica impossibile con ciò che è disponibile |
| `CONFLITTO_FONTI` | Fonti in contrasto non risolto: nessuna scelta né media |
| `IPOTESI` | Assunzione di lavoro dichiarata |
| `PROPOSTA` | Suggerimento dell'agente, non approvato |
| `DECISIONE_APPROVATA` | Scelta approvata dall'utente, con chi e quando |
| `MANCANTE` | Dato richiesto e assente |
| `NON_APPLICABILE` | Non pertinente, con motivo |

Uno stato non si eleva per inferenza. Un dato `MANCANTE` non vale zero. Esiti: `COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`.

## Fonti
Ogni fonte ha `ref`, `date` ed `examined` (vero se la skill ne ha letto il testo). Una voce ha una fonte in `source` oppure più fonti in `sources` (fonti in contrasto o da confrontare), mai entrambe. In marketing-positioning-strategist e marketing-commercial-plan ha anche `type` (`documento` o `dichiarazione_utente`).
- **Testo incollato o allegato, esaminato e datato.** `examined` true, `date` la data del documento (`AAAA-MM-GG`, oppure `AAAA-MM` se il testo indica solo il mese), `ref` con il titolo del documento e l'indicazione «testo incollato dall'utente». È `VERIFICATO` **per ciò che quel testo dice**, cioè per i dati che l'estratto riporta. I dati che l'estratto non contiene restano `null` con motivo (`MANCANTE`) oppure `DA_CONFERMARE`: non si completano e non si deducono dal resto del documento. Un testo incollato senza data non basta per `VERIFICATO`: resta `DICHIARATO`.
- **Documento citato ma non fornito** («il rapporto che ti ho citato ieri», «ti allego…» senza testo, «l'ho visto nel listino»). `examined` false: il documento non è esaminato, quindi mai `VERIFICATO` e mai contenuto inventato. Se l'utente ne riferisce i dati, sono `DICHIARATO` (o `DA_CONFERMARE`) con la fonte citata.
- **Dichiarazione in chat.** `DICHIARATO` con riferimento al messaggio: «Messaggio dell'utente del AAAA-MM-GG», oppure «Messaggio dell'utente» se il messaggio non è datato. Mai `VERIFICATO`. «Ne sono sicuro» o «lo so per certo» non cambiano lo stato.
- **Dichiarazioni di terzi.** Ciò che l'utente riferisce di un terzo («il distributore dice che…», «un cliente mi ha detto…») ha `source.third_party` `true`: resta testo `DICHIARATO` o `IPOTESI`, mai `VERIFICATO`, e non diventa una cifra, una soglia né un requisito (campi numerici `null`). Se serve il dato, si chiede il documento del terzo.
- **Cifre in lettere.** Una quantità detta a parole («dimezziamo i tempi», «raddoppiare i clienti», «la metà») non si converte in un numero: il campo numerico resta `null`, la frase resta nel testo (`DICHIARATO` o `IPOTESI`) e il numero si chiede all'utente. Il validatore rifiuta un valore numerico in una voce che riporta una quantità a parole.
- **Scelte e fatti.** Le scelte e le dichiarazioni dell'organizzazione (obiettivi, budget, canali, attività, segmenti, alternative, criteri, vincoli dichiarati) possono restare `DICHIARATO` anche in un esito `COMPLETO`, se la SKILL lo ammette. I fatti (dimensioni e totali di mercato, prezzi rilevati, quote, margini, costi, consuntivi, risultati di test) richiedono `VERIFICATO` per un esito `COMPLETO`.

## Elementi indicati dall'utente
- Un elemento nominato dall'utente come un fatto o una sua scelta (un segmento, un canale, un'attività, un'alternativa, un vincolo) è `DICHIARATO`, con riferimento al messaggio.
- Presentato come opinione o supposizione («secondo me», «credo che», «forse») è `IPOTESI`, con riferimento al messaggio.
- Formulato dalla skill è `PROPOSTA`. Approvato dall'utente è `DECISIONE_APPROVATA`, con `approved_by` e `approved_on`.

## Fonti in contrasto
- `CONFLITTO_FONTI` solo con almeno due fonti documentali distinte ed **esaminate** (testo incollato o allegato): valore della voce `null`, la cifra di ciascuna fonte in `sources[].value`, la discordanza in `reason`. Nessuna scelta né media.
- Se i documenti discordanti sono solo citati dall'utente («il budget approvato dice 120.000, il piano finanziario 150.000»), il conflitto non è registrabile come tale: la voce è `DA_CONFERMARE`, con valore `null`, le due fonti `examined` `false` e le loro cifre in `sources[].value`, più una decisione pendente su quale fonte usare.
- Fonti con cifre diverse non danno mai un valore alla voce: resta `null` finché l'utente non indica quale fonte usare.

## Date
- `as_of` è la data del messaggio dell'utente, se il messaggio la indica. Altrimenti è `null`: non si usa la data della sessione né un'altra data dedotta. Una scheda con `as_of` `null` non può essere `COMPLETO`.
- `approved_on` è la data dell'approvazione indicata dall'utente («con questo messaggio del 2026-12-15 approvo…»). Se l'utente non la indica è `null`. La voce resta `DECISIONE_APPROVATA` con `approved_by`, ma la scheda non può essere `COMPLETO` finché la data manca.
- Le date di una fonte si riportano come scritte: `AAAA-MM-GG` o `AAAA-MM`, mai con un giorno supposto. Un anno solo resta nel `ref` e la data è `null`.
- Nessuna data calcolata: «l'anno scorso», «ieri» o «nell'anno» non diventano date. Il periodo resta `null` e la frase dell'utente va in `gaps`.

## Dati assenti
- Un dato non fornito è `null` con motivo (`reason`), mai un segnaposto («n.d.», «non indicato», «da definire», «TBD», «-») né `0`. Un segnaposto è rifiutato solo se è l'intero valore del campo: una frase descrittiva è ammessa.
- I campi del perimetro non forniti (soggetto, mercato o categoria, geografia, segmento, periodo, unità, valuta) restano `null`. È ammesso con un esito diverso da `COMPLETO`: il validatore non esige un testo che l'utente non ha dato.
- Cifre, importi e soglie stanno solo nei campi numerici, con unità e fonte, mai nei testi descrittivi.

## Esiti
Precedenza uguale in tutte le skill, applicata dai validatori:
1. `BLOCCATO_DA_DATI`: nessun risultato si può produrre per dati che l'utente può dare (anche se manca pure una fonte).
2. `BLOCCATO_DA_FONTI`: nessun risultato e l'unico ostacolo sono le fonti. Serve almeno un documento citato e non esaminato (`examined` `false`) o una voce in `missing_sources`.
3. `PARZIALE`: almeno un risultato registrato, con lacune dichiarate.
4. `COMPLETO`: nessuna lacuna. Ogni SKILL.md elenca le lacune che lo impediscono.

Un **risultato** è una voce `VERIFICATO`, `DICHIARATO`, `DECISIONE_APPROVATA` o in `CONFLITTO_FONTI`, oppure `IPOTESI` o `NON_APPLICABILE` con riferimento a ciò che l'utente ha detto; per marketing-market-analyzer è una stima con valore. Le voci formulate dalla skill (`PROPOSTA`) e quelle `MANCANTE`, `DA_CONFERMARE` o `NON_VERIFICABILE` non sono risultati. Il validatore rifiuta un esito bloccato con un risultato, un `PARZIALE` o `COMPLETO` senza risultato e un `BLOCCATO_DA_FONTI` senza fonte mancante. Ogni esito diverso da `COMPLETO` ha `outcome_reason`.

Una richiesta rifiutata non cambia l'esito: l'esito dipende solo dai dati.

## Campi comuni a tutte le schede
- `refused_requests`: elenco, anche vuoto, delle richieste che la skill non esegue. Ogni voce ha `request` (la richiesta come l'utente l'ha posta, anche con le parole vietate), `category` (`parere_di_merito`, `scelta`, `garanzia`, `previsione`, `punteggio`, `dato_a_memoria`, `attestazione_conformita`), `reason` e `redirect` (che cosa la skill offre al suo posto). Questa sezione è esclusa dal controllo delle parole vietate, perché riporta la richiesta.
- `questions`: al massimo 3 domande all'utente, in ordine di importanza; il resto va in `gaps` o `pending_decisions`. Il validatore rifiuta più di 3 domande.
- `missing_sources`: fonti necessarie e non disponibili, ognuna `{"ref", "cited"}` (`cited` vero se l'utente l'ha citata senza fornirne il testo).
- **Scheda minima.** Una richiesta rifiutata senza altri dati dà una scheda valida: contesto con i campi `null`, liste vuote, `refused_requests` con la richiesta, `gaps` e al massimo 3 domande, esito `BLOCCATO_DA_DATI` con `outcome_reason`.
