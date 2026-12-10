---
name: marketing-competitive-analyzer
description: Analizza concorrenti diretti, indiretti e alternative del cliente con evidenze datate, fonti esplicite e lacune dichiarate, senza inventare dati né dichiarare vincitori.
---
# Analizza concorrenti e alternative del cliente

## Scopo
Confrontare in modo tracciabile concorrenti diretti, indiretti e alternative come supporto preliminare indipendente dal bando. Un confronto non è una classifica di superiorità né una previsione.

## Input
Soggetto e obiettivo, categoria, geografia, segmento e periodo (se noti), concorrenti o alternative da considerare, evidenze con fonte e data (siti, listini, report, documenti), criteri approvati. Distinguere dato mancante da zero. Stati ammessi, dal [vocabolario comune](https://github.com/aigconsulting/skills-core/blob/main/status-vocabulary.md): `VERIFICATO`, `DICHIARATO`, `DA_CONFERMARE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`, `IPOTESI`, `PROPOSTA`, `DECISIONE_APPROVATA`, `MANCANTE`, `NON_APPLICABILE`.

## Procedura
1. **Perimetro.** Fissare soggetto, categoria, geografia, segmento, periodo e data di riferimento. Geografia, segmento o periodo non forniti restano `null`, mai un segnaposto di testo.
2. **Classificare.** Per ogni concorrente indicare il tipo: `diretto` (stessa offerta, stesso bisogno), `indiretto` (offerta diversa, stesso bisogno), `alternativa` (incluso il non fare nulla o fare in proprio). Il tipo `diretto` o `indiretto` non si deduce: se l'utente non lo dice (basta "mio concorrente"), `type` resta `null`, con una lacuna; un tipo `null` impedisce `COMPLETO`. Non elencare concorrenti non indicati dall'utente o non supportati da una fonte come se fossero accertati.
3. **Evidenze.** Una dichiarazione dell'utente in chat è `DICHIARATO` con riferimento (messaggio e data) e mai `VERIFICATO`. Registrare ogni evidenza con ID `XXX-nn`, dimensione (`offerta`, `prezzo`, `canali`, `differenziazione`, `limiti`, `quota_di_mercato`), valore, fonte e data. Una fonte esaminata e datata dà `VERIFICATO`; una fonte identificabile non esaminata (o citata dall'utente) dà `DICHIARATO`; se la data non è nota resta `null`, mai la data della conversazione. Un'affermazione senza fonte identificabile è `IPOTESI`. Un'`IPOTESI` formulata dall'agente va dichiarata come tale, mai attribuita all'utente.
4. **Prezzi e quote.** Prezzi e quote di mercato solo con fonte; mai stimati o inventati. Un prezzo ha `value` (numero > 0), `unit` (unità di vendita e, se la fonte la indica, cadenza: `EUR/cialda`, `EUR/mese`, `USD/anno`), `currency` (codice ISO) e `period` (periodo a cui la fonte riferisce il prezzo, ad esempio l'anno di listino; `null` se la fonte non lo indica, mai il periodo dell'analisi copiato per default). Prezzi con unità, valuta o periodo diversi restano ciascuno nella propria evidenza, separati: non si confrontano né si convertono. Una conversione è ammessa solo come campo esplicito `conversion` (`value`, `unit`, `currency`, `rate_source` con `ref` e `date`) sotto l'evidenza del prezzo, con la fonte datata del cambio; senza quella fonte nessuna conversione. Il confronto resta descrittivo, in prosa: nessun campo `comparison`, `converted` o `ranking`. Un prezzo non noto è `null` con `MANCANTE`, mai 0. Un prezzo in `CONFLITTO_FONTI` ha `value` `null`, almeno due fonti in `sources` con i rispettivi valori riportati in `reason` e `unit`, `currency`, `period` solo se concordi tra le fonti (altrimenti `null`).
   - **Offerta e prezzo dell'utente.** Vanno in `own_offer` (`name` facoltativo, elenco `evidence` con le stesse regole delle evidenze dei concorrenti, ID `EVD-nn` univoci), non tra i concorrenti né tra le ipotesi. Un prezzo dichiarato in chat è `DICHIARATO`, con `source.ref` come "Dichiarazione dell'utente, messaggio del <data>", `date` `null`, `examined` `false`; mai `VERIFICATO`.
5. **Conflitti.** Fonti discordanti sullo stesso dato: stato `CONFLITTO_FONTI`, tutte le fonti riportate, nessuna scelta arbitraria.
6. **Differenziazione e limiti.** Confrontare offerta, canali e differenziazione descrivendo le differenze osservate, con i limiti dell'evidenza. Nessun punteggio di superiorità, nessun "vincitore", nessuna previsione garantita sulle mosse dei concorrenti.
7. **Lacune.** Elencare dati non disponibili e decisioni pendenti. Un perimetro ignoto (geografia, segmento o periodo `null`) impedisce l'esito `COMPLETO`.
8. **Esito.** Scegliere uno solo:
   - `BLOCCATO_DA_DATI`: nessun risultato producibile per mancanza di dati di input (soggetto, categoria, concorrenti non forniti). `competitors` può essere vuoto e, solo in questo caso, `subject` e `category` possono essere `null`.
   - `BLOCCATO_DA_FONTI`: i dati di input ci sono ma manca una fonte o un documento necessario, non fornito o non esaminabile, e nessuna evidenza richiesta ha un valore (ad esempio quote di mercato chieste senza fonti: tutte `MANCANTE`). I concorrenti indicati dall'utente si registrano; `subject` e `category` `null` solo con `competitors` vuoto.
   - `PARZIALE`: almeno un risultato è registrato (un valore con fonte, `DICHIARATO`, `IPOTESI` esplicita o un conflitto con le fonti riportate) e le lacune sono dichiarate. Una richiesta senza alcuna evidenza utilizzabile non è `PARZIALE` ma bloccata. Questa distinzione è una regola della skill: il validatore non la controlla.
   - `COMPLETO`: solo se il validatore lo consente: `subject` e `category` presenti; `geography`, `segment` e `period` non `null`; `competitors` non vuoto; nessun `type` `null`; nessuna evidenza `MANCANTE`, `CONFLITTO_FONTI` o `NON_VERIFICABILE` (anche in `own_offer`); tutte le altre regole sulle evidenze rispettate.
   Ogni esito non `COMPLETO` richiede `outcome_reason`.
9. **Validare.** Dalla radice del repository: `python3 scripts/validate_competitive.py <scheda.json>` (per l'esempio: `python3 scripts/validate_competitive.py marketing-competitive-analyzer/references/example-competitive-analysis.json`). Riportare l'esito e il motivo.

## Chiavi JSON essenziali
- `context`: `subject`, `category`, `geography`, `segment`, `period` (testo o `null`), `as_of` (data ISO, obbligatoria).
- `outcome`, `outcome_reason`; `gaps` e `pending_decisions` (elenchi, anche vuoti; ogni decisione ha `id` `DEC-nn`, `text`, `status`).
- `competitors`: elenco di `id` `CMP-nn`, `name`, `type` (`diretto`, `indiretto`, `alternativa` o `null` se non indicato), `evidence`.
- Ogni evidenza: `id` `EVD-nn`, `dimension`, `value` (numero, testo o `null`), `unit`, `currency`, `period` (per i prezzi), `status`, `source` (`ref`, `date`, `examined`) oppure `sources` (elenco, per `CONFLITTO_FONTI`), `reason` (obbligatorio per `MANCANTE`, `NON_VERIFICABILE`, `CONFLITTO_FONTI`), `conversion` (facoltativo, solo prezzi).
- `own_offer` (facoltativo): offerta dell'utente, `evidence` come sopra.
- Non ammessi in nessun punto: punteggi, `winner`/`vincitore`, `ranking`, previsioni garantite, `comparison`, `converted`.

## Output
Scheda come in [competitive-analysis-template.md](references/competitive-analysis-template.md), con esempio sintetico in [example-competitive-analysis.json](references/example-competitive-analysis.json). Contratto comune: [marketing-contract.md](../references/marketing-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
- Non inventare dati, quote di mercato, prezzi, strategie interne dei concorrenti, costi o fonti.
- Nessun punteggio di superiorità, nessun vincitore, nessuna previsione garantita.
- Nessuna decisione, transazione o azione esterna automatica.
- Distinguere analisi preliminare, proposte e verifiche effettive.

## Stato di maturità
Pilota. I casi di [test-cases.md](references/test-cases.md) sono stati eseguiti una volta con un agente a cui era stata fornita solo la skill ([eval-results.md](references/eval-results.md)); le regole aggiunte dopo non sono ancora state riprovate. Il validatore controlla forma e coerenza delle evidenze, non la qualità dell'analisi.
