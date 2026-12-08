"""Controlla le tabelle di uno o più generi contro schema.json.

Uso:  python3 strumenti/controlla.py            (tutti i generi in generi/)
      python3 strumenti/controlla.py rock-and-roll
Esce con codice 1 se trova errori. Controlla: colonne, campi obbligatori, tipi, valori ammessi,
chiavi uniche, riferimenti tra tabelle, una fonte per ogni riga, stato coerente con discordanza e verifica.
"""
import csv, json, pathlib, re, sys

R = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((R / 'schema.json').read_text())
COMUNI = S['campi_comuni']
RX = {'id': re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$'), 'data': re.compile(r'^\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?$'),
      'anno': re.compile(r'^\d{4}$'), 'intero': re.compile(r'^-?\d+$'), 'decimale': re.compile(r'^-?\d+(\.\d+)?$')}


def campo(tab, nome):
    c = dict(COMUNI.get(nome, {}))
    c.update(S['tabelle'][tab]['campi'][nome] or {})
    return c


def controlla(genere):
    cart = R / 'generi' / genere
    err, T = [], {}
    for tab in S['tabelle']:
        f = cart / f'{tab}.csv'
        if not f.exists():
            err.append(f'{tab}: manca il file')
            continue
        with open(f, newline='') as h:
            rd = csv.DictReader(h)
            attese = list(S['tabelle'][tab]['campi'])
            if rd.fieldnames != attese:
                err.append(f'{tab}: colonne {rd.fieldnames} invece di {attese}')
            T[tab] = list(rd)
    chiavi = {t: {r[S['tabelle'][t]['chiave']] for r in T.get(t, [])} for t in S['tabelle'] if 'chiave' in S['tabelle'][t]}
    for tab, righe in T.items():
        k = S['tabelle'][tab].get('chiave')
        if k:
            visti = set()
            for r in righe:
                if r[k] in visti:
                    err.append(f'{tab}: {k} ripetuto {r[k]}')
                visti.add(r[k])
        for n, r in enumerate(righe, 2):
            dove = f'{tab}.csv:{n}'
            for nome in S['tabelle'][tab]['campi']:
                c, v = campo(tab, nome), r.get(nome, '')
                if not v:
                    scusato = (nome == 'fonti' and r.get('verifica')) or (nome == 'data' and '"data_testo"' in r.get('extra', '')) \
                        or (nome == 'data' and tab == 'morti' and r.get('nota'))
                    if c.get('obbligatorio') and not scusato:
                        err.append(f'{dove}: {nome} vuoto')
                    continue
                t = c.get('tipo')
                if t in RX and not RX[t].match(v):
                    err.append(f'{dove}: {nome}={v!r} non è {t}')
                elif t == 'booleano' and v not in ('vero', 'falso'):
                    err.append(f'{dove}: {nome}={v!r} non è vero/falso')
                elif t == 'elenco' and v not in c['valori']:
                    err.append(f'{dove}: {nome}={v!r} non è tra {c["valori"]}')
                elif t == 'json':
                    try:
                        json.loads(v)
                    except ValueError:
                        err.append(f'{dove}: {nome} non è JSON valido')
                elif t in ('rif', 'rif_multi'):
                    for x in v.split(';') if t == 'rif_multi' else [v]:
                        if x not in chiavi.get(c['tabella'], ()):
                            err.append(f'{dove}: {nome}={x!r} non esiste in {c["tabella"]}')
            if tab == 'luoghi' and r.get('coordinate') != 'mancanti' and not (r.get('lat') and r.get('lon')):
                err.append(f'{dove}: lat e lon servono se coordinate = {r.get("coordinate")!r}')
            if 'stato' in r and tab != 'da_fare':
                atteso = 'discordanza' if r.get('discordanza') else 'da_verificare' if r.get('verifica') else 'verificato'
                if r['stato'] != atteso:
                    err.append(f'{dove}: stato {r["stato"]!r}, atteso {atteso!r}')
    # ogni fonte citata almeno una volta
    citate = set()
    for tab, righe in T.items():
        for r in righe:
            for nome in ('fonti', 'fonte_coordinate'):
                citate.update(x for x in r.get(nome, '').split(';') if x)
            if r.get('extra'):  # fonti dedicate a un campo che lo schema non ha (fonte_grammy…): id in extra
                try:
                    e = json.loads(r['extra'])
                except ValueError:
                    e = {}
                for k, v in e.items():
                    if k.startswith('fonte') and isinstance(v, str):
                        citate.update(x for x in v.split(';') if x in chiavi.get('fonti', ()))
    for f in chiavi.get('fonti', ()):
        if f not in citate:
            err.append(f'fonti: {f} non è citata da nessuna riga')
    return err, T


def riassunto(T):
    stati = {}
    for tab, righe in T.items():
        for r in righe:
            if tab != 'da_fare' and 'stato' in r:
                stati[r['stato']] = stati.get(r['stato'], 0) + 1
    aperti = sum(1 for r in T.get('da_fare', []) if r['stato'] == 'aperto')
    return ', '.join(f'{len(v)} {k}' for k, v in T.items()) + f' · righe: {stati} · da fare aperti: {aperti}'


if __name__ == '__main__':
    generi = sys.argv[1:] or sorted(p.name for p in (R / 'generi').iterdir() if p.is_dir())
    tot = 0
    for g in generi:
        e, T = controlla(g)
        tot += len(e)
        print(f'{g}: {"OK" if not e else str(len(e)) + " errori"} · {riassunto(T)}')
        for x in e[:50]:
            print('  ', x)
    sys.exit(1 if tot else 0)
