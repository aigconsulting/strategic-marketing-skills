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
2. **Classificare.** Per ogni concorrente indicare il tipo: `diretto` (stessa offerta, stesso bisogno), `indiretto` (offerta diversa, stesso bisogno), `alternativa` (incluso il non fare nulla o fare in proprio). Non elencare concorrenti non indicati dall'utente o non supportati da una fonte come se fossero accertati.
3. **Evidenze.** Registrare ogni evidenza con ID `XXX-nn`, dimensione (`offerta`, `prezzo`, `canali`, `differenziazione`, `limiti`, `quota_di_mercato`), valore, fonte e data. Una fonte esaminata e datata dà `VERIFICATO`; una fonte identificabile non esaminata (o citata dall'utente) dà `DICHIARATO`; se la data non è nota resta `null`, mai la data della conversazione. Un'affermazione senza fonte identificabile è `IPOTESI`.
4. **Prezzi e quote.** Prezzi e quote di mercato solo con fonte; mai stimati o inventati. Prezzi confrontabili solo con stessa unità, valuta e periodo. Un prezzo non noto è `null` con `MANCANTE`, mai 0.
5. **Conflitti.** Fonti discordanti sullo stesso dato: stato `CONFLITTO_FONTI`, tutte le fonti riportate, nessuna scelta arbitraria.
6. **Differenziazione e limiti.** Confrontare offerta, canali e differenziazione descrivendo le differenze osservate, con i limiti dell'evidenza. Nessun punteggio di superiorità, nessun "vincitore", nessuna previsione garantita sulle mosse dei concorrenti.
7. **Lacune.** Elencare dati non disponibili e decisioni pendenti. Un perimetro ignoto (geografia, segmento o periodo `null`) impedisce l'esito `COMPLETO`.
8. **Validare** con `python3 scripts/validate_competitive.py <scheda.json>` e riportare l'esito (`COMPLETO`, `PARZIALE`, `BLOCCATO_DA_DATI`, `BLOCCATO_DA_FONTI`) con il motivo (`outcome_reason`) per ogni esito non `COMPLETO`.

## Output
Scheda come in [competitive-analysis-template.md](references/competitive-analysis-template.md), con esempio sintetico in [example-competitive-analysis.json](references/example-competitive-analysis.json). Contratto comune: [marketing-contract.md](../references/marketing-contract.md). Casi di prova: [test-cases.md](references/test-cases.md).

## Guardrail
- Non inventare dati, quote di mercato, prezzi, strategie interne dei concorrenti, costi o fonti.
- Nessun punteggio di superiorità, nessun vincitore, nessuna previsione garantita.
- Nessuna decisione, transazione o azione esterna automatica.
- Distinguere analisi preliminare, proposte e verifiche effettive.

## Stato di maturità
Pilota. I casi di [test-cases.md](references/test-cases.md) non sono ancora stati eseguiti con un agente. Il validatore controlla forma e coerenza delle evidenze, non la qualità dell'analisi.
