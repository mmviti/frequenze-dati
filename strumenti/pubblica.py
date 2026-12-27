"""Scrive i dati pubblicati che le pagine leggono, nella cartella della versione (v1/).

Uso:  python3 strumenti/pubblica.py             controlla e riscrive v1/
      python3 strumenti/pubblica.py --verifica  esce con errore se v1/ non corrisponde alle tabelle (lo usa GitHub)

v1/indice.json              l'elenco dei generi con i conteggi
v1/<genere>/tabelle.json    tutte le tabelle del genere, con i tipi dello schema (numeri, liste di fonti, extra come oggetto)
v1/influenze.json           il grafo delle influenze tra i generi (influenze.py)
v1/<lingua>/…               le stesse tabelle tradotte, per i generi che hanno il dizionario (lingue.py)
v1/<genere>/storia.json     per le storie già collegate: la forma che usano gli script della pagina (a_json.py)

Una versione pubblicata non cambia forma: un cambio che rompe le pagine va in v2/, e v1/ resta finché serve.
"""
import csv, json, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from a_json import esporta
from controlla import controlla
from influenze import controlla_influenze, pubblicabile
from lingue import LINGUE, dizionario, tabelle, traduci

R = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((R / 'schema.json').read_text())
V = 'v1'
STORIE = ['rock-and-roll']  # generi la cui pagina legge storia.json


def tipizza(tab, r):
    out = {}
    for nome, v in r.items():
        c = dict(S['campi_comuni'].get(nome, {}))
        c.update(S['tabelle'][tab]['campi'][nome] or {})
        t = c.get('tipo')
        if v == '':
            out[nome] = [] if t == 'rif_multi' else {} if t == 'json' else None
        elif t == 'intero':
            out[nome] = int(v)
        elif t == 'decimale':
            out[nome] = float(v)
        elif t == 'rif_multi':
            out[nome] = v.split(';')
        elif t == 'json':
            out[nome] = json.loads(v)
        else:
            out[nome] = v
    return out


def scrivi(p, dati):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dati, ensure_ascii=False, separators=(',', ':')) + '\n')


def costruisci(dest):
    generi = sorted(p.name for p in (R / 'generi').iterdir() if p.is_dir())
    indice = {'versione': V, 'schema': 'https://github.com/mmviti/frequenze-dati/blob/main/schema.json', 'generi': []}
    for g in generi:
        err, T = controlla(g)
        if err:
            sys.exit(f'{g}: {len(err)} errori nel controllo, niente pubblicato\n' + '\n'.join(err[:20]))
        cart = R / 'generi' / g
        dati = {'genere': json.loads((cart / 'genere.json').read_text()),
                'tabelle': {t: [tipizza(t, r) for r in T[t]] for t in S['tabelle']}}
        if (cart / 'altre.json').exists():
            dati['altre'] = json.loads((cart / 'altre.json').read_text())
        scrivi(dest / g / 'tabelle.json', dati)
        for lingua in LINGUE:
            diz = dizionario(cart, lingua)
            if diz is not None:
                scrivi(dest / lingua / g / 'tabelle.json', traduci(dati, diz))
        if g in STORIE:
            scrivi(dest / g / 'storia.json', esporta(g))
        indice['generi'].append({'id': g, 'perimetro': dati['genere'].get('perimetro'), 'storia': g in STORIE,
                                 'righe': {t: len(v) for t, v in dati['tabelle'].items() if v}})
    err, T = controlla_influenze()
    if err:
        sys.exit(f'influenze: {len(err)} errori nel controllo, niente pubblicato\n' + '\n'.join(err[:20]))
    grafo = pubblicabile(T)
    scrivi(dest / 'influenze.json', grafo)
    for lingua in LINGUE:
        diz = dizionario(R / 'influenze', lingua)
        if diz is not None:
            scrivi(dest / lingua / 'influenze.json', tabelle(grafo, diz))
    scrivi(dest / 'indice.json', indice)


if __name__ == '__main__':
    if '--verifica' in sys.argv:
        tmp = R / '.verifica-tmp'
        shutil.rmtree(tmp, ignore_errors=True)
        costruisci(tmp)
        diversi = [str(p.relative_to(tmp)) for p in tmp.rglob('*.json') if not (R / V / p.relative_to(tmp)).exists()
                   or (R / V / p.relative_to(tmp)).read_bytes() != p.read_bytes()]
        diversi += [str(p.relative_to(R / V)) for p in (R / V).rglob('*.json') if not (tmp / p.relative_to(R / V)).exists()] if (R / V).exists() else ['v1/ mancante']
        shutil.rmtree(tmp)
        if diversi:
            sys.exit(f'{V}/ non è aggiornata: lancia python3 strumenti/pubblica.py ({", ".join(diversi[:5])})')
        print(f'{V}/ aggiornata')
    else:
        shutil.rmtree(R / V, ignore_errors=True)
        costruisci(R / V)
        print(f'{V}/ scritta')
