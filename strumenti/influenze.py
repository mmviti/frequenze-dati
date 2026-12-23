"""Il grafo delle influenze tra i generi: tabelle trasversali in influenze/ (radici, influenze, fonti).

Uso:  python3 strumenti/influenze.py    controlla le tre tabelle
controlla.py lo lancia insieme ai generi; pubblica.py scrive v1/influenze.json (radici, influenze, fonti).
Gli id di "da" e "a" sono generi di generi/, radici, o le storie fuori da questo repo (ESTERNI).
"""
import csv, json, pathlib, re, sys

R = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((R / 'schema.json').read_text())
ESTERNI = {'merseybeat'}  # «Quattro giri», repo quattrogiri
RX = {'id': r'[a-z0-9]+(-[a-z0-9]+)*', 'anno': r'\d{4}', 'data': r'\d{4}(-\d\d(-\d\d)?)?'}


def campi(tab):
    c = S['tabelle']['fonti']['campi'] if tab == 'fonti' else S['trasversali'][tab]['campi']
    return {k: {**S['campi_comuni'].get(k, {}), **v} for k, v in c.items()}


def controlla_influenze():
    err, T = [], {}
    for tab in ('radici', 'influenze', 'fonti'):
        with open(R / 'influenze' / f'{tab}.csv', newline='') as h:
            rd = csv.DictReader(h)
            C = campi(tab)
            if rd.fieldnames != list(C):
                err.append(f'{tab}: colonne {rd.fieldnames} invece di {list(C)}')
            T[tab] = list(rd)
        for n, r in enumerate(T[tab], 2):
            for k, c in C.items():
                v = r.get(k) or ''
                if not v:
                    if c.get('obbligatorio'):
                        err.append(f'{tab}.csv:{n}: {k} vuoto')
                elif c.get('tipo') in RX and not re.fullmatch(RX[c['tipo']], v):
                    err.append(f'{tab}.csv:{n}: {k}={v!r} non è {c["tipo"]}')
                elif c.get('tipo') == 'elenco' and v not in c['valori']:
                    err.append(f'{tab}.csv:{n}: {k}={v!r} non è tra {c["valori"]}')
    if err:
        return err, T
    for tab in ('radici', 'fonti'):
        ids = [r['id'] for r in T[tab]]
        err += [f'{tab}: id ripetuto {i}' for i in sorted({i for i in ids if ids.count(i) > 1})]
    fonti = {r['id'] for r in T['fonti']}
    generi = {p.name for p in (R / 'generi').iterdir() if p.is_dir()} | ESTERNI | {r['id'] for r in T['radici']}
    citate, coppie = set(), set()
    for n, r in enumerate(T['influenze'], 2):
        dove = f'influenze.csv:{n}'
        err += [f'{dove}: {k}={r[k]!r} non è un genere né una radice' for k in ('da', 'a') if r[k] not in generi]
        if r['da'] == r['a'] or (r['da'], r['a']) in coppie:
            err.append(f'{dove}: filo ripetuto o verso sé stesso')
        coppie.add((r['da'], r['a']))
        ff = r['fonti'].split(';')
        citate.update(ff)
        err += [f'{dove}: fonte {f!r} non esiste' for f in ff if f not in fonti]
        atteso = 'discordanza' if r['discordanza'] else 'da_verificare' if r['verifica'] else 'verificato'
        if r['stato'] != atteso:
            err.append(f'{dove}: stato {r["stato"]!r}, atteso {atteso!r}')
    err += [f'fonti: {f} non è citata da nessuna riga' for f in sorted(fonti - citate)]
    usate = {x for c in coppie for x in c}
    err += [f'radici: {r["id"]} non ha fili' for r in T['radici'] if r['id'] not in usate]
    return err, T


def pubblicabile(T):
    """La forma di v1/influenze.json: numeri per gli anni, liste per le fonti, null per i vuoti."""
    out = {t: [{k: v or None for k, v in r.items()} for r in rr] for t, rr in T.items()}
    for r in out['radici']:
        r['anno'] = int(r['anno'])
    for r in out['influenze']:
        r['fonti'] = r['fonti'].split(';')
    return out


if __name__ == '__main__':
    e, T = controlla_influenze()
    print('influenze:', 'OK' if not e else f'{len(e)} errori', '·', ', '.join(f'{len(v)} {k}' for k, v in T.items()))
    print(*('   ' + x for x in e), sep='\n')
    sys.exit(1 if e else 0)
