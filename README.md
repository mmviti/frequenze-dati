# frequenze-dati

I dati verificati delle storie di [Frequenze](https://mmviti.github.io/frequenze/): ogni genere con le stesse tabelle, ogni riga con le sue fonti. Il design sta in [frequenze-design-system](https://github.com/mmviti/frequenze-design-system), le pagine in [frequenze](https://github.com/mmviti/frequenze): dati e design si incontrano solo nella pagina, che legge i dati pubblicati qui.

```
schema.json                  tabelle, campi, tipi, valori ammessi, collegamenti
generi/<genere>/*.csv        una tabella per file, prima riga = nomi dei campi
generi/<genere>/genere.json  perimetro, data di raccolta, note generali
generi/<genere>/altre.json   tabelle di un solo genere non ancora nello schema (tour, processi, serie sanitarie…)
v1/                          i dati pubblicati che le pagine leggono (generati, non si toccano a mano)
influenze/*.csv              il grafo delle influenze tra i generi: fili, radici, fonti
strumenti/                   controllo, pubblicazione, Grist, conversione
```

## Dove si modificano i dati

**Per ora nei CSV su GitHub**: si apre il file in `generi/<genere>/`, si preme la matita, si salva come pull request. Il controllo gira da solo; poi `python3 strumenti/pubblica.py` aggiorna `v1/` (o lo chiede a Claude). Grist è pronto ma in pausa: il piano gratuito tiene 5.000 righe per documento e i dati ne hanno più di 9.000. Lo scaricamento notturno è spento.

**In Grist.** Il documento "Frequenze dati" ha una tabella per ogni tabella dello schema, con tutti i generi insieme: si filtra per la colonna `genere`. I campi a valori fissi sono menu a tendina; `stato` si calcola da solo. Ogni notte (o subito, da *Actions → Grist → Run workflow → scarica*) le modifiche arrivano qui come pull request: il controllo è già fatto e `v1/` già aggiornata, basta unire. Se il controllo trova errori la pull request è una bozza con l'elenco: si correggono in Grist e si rilancia.

**Oppure direttamente qui**, con la matita su un CSV di GitHub: il controllo gira sulla pull request. In questo caso lancia `python3 strumenti/pubblica.py` per aggiornare `v1/`, o chiedi a Claude. Attenzione: dopo il primo caricamento Grist è la copia di riferimento, e lo scaricamento successivo riscrive i CSV con quello che c'è in Grist.

## I dati pubblicati

Con GitHub Pages su `main`, le pagine leggono:

| Indirizzo | Contenuto |
| --- | --- |
| `https://mmviti.github.io/frequenze-dati/v1/indice.json` | i generi, con perimetro e conteggi |
| `…/v1/<genere>/tabelle.json` | tutte le tabelle del genere con i tipi dello schema (numeri, liste di fonti, `extra` come oggetto), più `genere` e `altre` |
| `…/v1/en/…` | le stesse tabelle in inglese, per i generi tradotti |
| `…/v1/influenze.json` | il grafo delle influenze: `radici`, `influenze`, `fonti` (lo legge `FQ.influenze` del design system) |
| `…/v1/<genere>/storia.json` | per le storie già collegate (oggi `rock-and-roll`): la forma che usano gli script della pagina |

`v1` non cambia forma: un cambio che rompe le pagine va in `v2/`, e `v1/` resta finché tutte le pagine non sono passate.

## Le tabelle

| Tabella | Una riga è… | Collegata a |
| --- | --- | --- |
| `fonti` | una fonte (URL, titolo, editore, tipo, data di consultazione) | citata da tutte le altre |
| `gruppi` | chi firma le uscite: band, solisti, collettivi, DJ (`ruolo`: centro, antenato, contorno) | |
| `persone` | un musicista, produttore, DJ, familiare | |
| `membri` | un periodo di una persona in un gruppo | gruppi, persone |
| `uscite` | un singolo, album, EP, raccolta, demo (`non_indicato` se la fonte non lo dice) | gruppi |
| `classifiche` | un picco: uscita × classifica × lato (picco vuoto = la fonte conferma che non entra) | uscite |
| `certificazioni` | un livello di un ente (RIAA, BPI, BVMI…), con data se c'è | uscite |
| `eventi` | un fatto datato | gruppi, luoghi |
| `luoghi` | un posto sulla mappa (`coordinate`: da_fonte, approssimate, mancanti) | gruppi |
| `morti` | una morte con causa ufficiale (`relazione`: membro, scena, familiare) | persone, gruppi |
| `etichette` | un'etichetta o un negozio-etichetta | |
| `da_fare` | una discordanza generale o un dato da raccogliere | fonti |

Ogni riga ha `fonti` (id della tabella fonti, separati da `;`) e i campi `nota`, `discordanza`, `verifica`, `stato`. Lo stato si calcola: `discordanza` se le fonti non concordano, `da_verificare` se manca o è dedotto qualcosa, altrimenti `verificato`. Una riga senza fonti è ammessa solo se `verifica` dice cosa manca. Quello che vale per un solo genere va in `extra` (JSON); se serve a più generi diventa una colonna.

Le date hanno la precisione della fonte (`1956`, `1956-03`, `1956-03-23`), mai di più. Una data vuota resta vuota: il testo della fonte (`1980/1981`, `circa 2006`) sta in `extra.data_testo`.

## Le traduzioni

L'italiano è l'originale. `generi/<genere>/en.json` (e `influenze/en.json`) è un dizionario `{"frase italiana": "frase inglese"}`: `pubblica.py` lo applica e scrive `v1/en/<genere>/tabelle.json`, con la stessa forma. `python3 strumenti/lingue.py` dice quante frasi mancano, `python3 strumenti/lingue.py en <genere>` le elenca pronte da riempire. Se una frase italiana cambia, in inglese torna in italiano finché non si traduce di nuovo. Le citazioni nate in inglese si riportano con le parole originali della fonte, non ritradotte.

## Le influenze tra i generi

Le tabelle in `influenze/` stanno fuori da `generi/` perché ogni riga lega due generi (campi in `schema.json`, sotto `trasversali`).

- `influenze.csv`: una riga per filo, `da` chi influenza `a` chi riceve; `tipo` è `influenza` o `reazione` (il genere nasce contro l'altro); `nota` è la riga che si legge nella pagina, `discordanza` dice se il legame è discusso. Mai senza fonte.
- `radici.csv`: i generi senza una storia (heavy metal, blues…), con il periodo da mostrare e un anno indicativo per l'asse.
- `fonti.csv`: come nei generi.

Per un genere nuovo si aggiungono i suoi fili in arrivo e, se servono, le radici che mancano; `controlla.py` e `pubblica.py` fanno il resto.

## Gli strumenti

```bash
python3 strumenti/controlla.py               # controlla tutti i generi (esce con errore se qualcosa non va)
python3 strumenti/pubblica.py                # controlla e riscrive v1/
python3 strumenti/grist.py scarica           # da Grist ai CSV (servono GRIST_API_KEY e GRIST_DOC_ID)
python3 strumenti/grist.py carica            # dai CSV a un documento Grist vuoto (solo la prima volta)
python3 strumenti/a_json.py rock-and-roll    # la vista "storia" di un genere, a schermo
python3 strumenti/da_json.py <dati.json> <genere>   # converte una raccolta in formato libero nelle tabelle
```

Il controllo guarda colonne, campi obbligatori, tipi, valori ammessi, chiavi ripetute, collegamenti tra tabelle, fonti mai citate e coerenza dello stato. Gira su GitHub a ogni pull request.

## Configurazione (una volta sola)

1. Segreto del repo (*Settings → Secrets and variables → Actions*): `GRIST_API_KEY` (dal profilo Grist, sezione API). L'id del documento è già in `.github/workflows/grist.yml`; un segreto `GRIST_DOC_ID` lo sostituisce. Per un sito di squadra Grist, la variabile `GRIST_URL` (es. `https://squadra.getgrist.com`).
2. *Settings → Actions → General → Workflow permissions*: "Allow GitHub Actions to create and approve pull requests", perché lo scaricamento possa aprire la pull request.
3. *Settings → Pages*: "Deploy from a branch", `main`, cartella `/ (root)`.
4. Primo caricamento: *Actions → Grist → Run workflow → carica*.
