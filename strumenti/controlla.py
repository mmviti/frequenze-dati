"""Controlla le tabelle di uno o più generi contro schema.json.

Uso:  python3 strumenti/controlla.py            (tutti i generi in generi/)
      python3 strumenti/controlla.py rock-and-roll
Esce con codice 1 se trova errori. Controlla: colonne, campi obbligatori, tipi, valori ammessi,
chiavi uniche, riferimenti tra tabelle, una fonte per ogni riga, stato coerente con discordanza e verifica.
Un focus su una band (genere.json con "riusa": [{"genere": "post-britpop", "gruppo": "radiohead"}]) ha nei suoi CSV solo
le righe nuove: quelle della band nel genere indicato si aggiungono qui (riusate), così si controlla e si pubblica il tutto
senza copiare righe da un genere all'altro.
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


def leggi(cart):
    T = {}
    for tab in S['tabelle']:
        f = cart / f'{tab}.csv'
        if f.exists():
            with open(f, newline='') as h:
                T[tab] = list(csv.DictReader(h))
    return T


def riusate(genere):
    """Le righe di una band prese da un altro genere (campo "riusa" di genere.json), tabella per tabella.
    "salta": ["canone"] nella voce di riusa lascia fuori quelle tabelle (es. il canone del genere, quando il focus ha il suo).
    Chi ha avuto più formazioni (Fela Kuti) mette una voce per gruppo. "righe": {"eventi": [id…], "morti": [persona…]} aggiunge righe scelte
    che nel genere non hanno un gruppo o ne hanno un altro (in quel caso qui il gruppo resta vuoto)."""
    g = R / 'generi' / genere / 'genere.json'
    out, suoi = {}, set()
    if g.exists():
        suoi = {ru['gruppo'] for ru in json.loads(g.read_text()).get('riusa', [])}
    for ru in (json.loads(g.read_text()).get('riusa', []) if g.exists() else []):
        Q, b = leggi(R / 'generi' / ru['genere']), ru['gruppo']
        sel = {'gruppi': [r for r in Q.get('gruppi', []) if r['id'] == b]}
        for t in ('membri', 'uscite', 'eventi', 'morti', 'canone'):
            sel[t] = [] if t in ru.get('salta', []) else [r for r in Q.get(t, []) if r.get('gruppo') == b]
        for t, k in (('eventi', 'id'), ('morti', 'persona')):
            scelte = ru.get('righe', {}).get(t, [])
            sel[t] += [dict(r, gruppo=r['gruppo'] if r['gruppo'] in suoi else '') for r in Q.get(t, []) if r[k] in scelte and r.get('gruppo') not in suoi]
        us = {r['id'] for r in sel['uscite']}
        for t in ('classifiche', 'certificazioni'):
            sel[t] = [r for r in Q.get(t, []) if r['uscita'] in us]
        pe = {r['persona'] for r in sel['membri'] + sel['morti']} | {p for r in sel['uscite'] for p in r.get('produttore', '').split(';')}
        nomi = {r['produttore'].strip() for r in sel['uscite'] if r.get('produttore')}
        sel['persone'] = [r for r in Q.get('persone', []) if r['id'] in pe or r['nome'] in nomi]
        lu = {r['luogo'] for r in sel['eventi'] if r.get('luogo')}
        sel['luoghi'] = [r for r in Q.get('luoghi', []) if r.get('gruppo') == b or r['id'] in lu]
        fo = {x for rr in sel.values() for r in rr for k in ('fonti', 'fonte_coordinate', 'lista') for x in r.get(k, '').split(';') if x}
        sel['fonti'] = [r for r in Q.get('fonti', []) if r['id'] in fo]
        for t, rr in sel.items():
            gia = out.setdefault(t, [])
            gia.extend(r for r in rr if r not in gia)
    return out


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
    for tab, rr in riusate(genere).items():  # prima le righe riusate, poi quelle del focus
        T[tab] = rr + T.get(tab, [])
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
    if not sys.argv[1:]:  # le tabelle trasversali, solo nel controllo completo
        from influenze import controlla_influenze
        e, T = controlla_influenze()
        tot += len(e)
        print(f'influenze: {"OK" if not e else str(len(e)) + " errori"} · ' + ', '.join(f'{len(v)} {k}' for k, v in T.items()))
        for x in e[:50]:
            print('  ', x)
    sys.exit(1 if tot else 0)
