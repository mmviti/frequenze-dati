"""Dalle tabelle di un genere al JSON che la storia incorpora nella pagina.

Uso:  python3 strumenti/a_json.py <genere> [uscita.json]
Ricostruisce la forma che usano gli script della storia (band, membri, singoli, album, eventi,
luoghi, morti…) a partire dalle tabelle dello schema comune. Le fonti tornano URL.
"""
import csv, json, pathlib, sys

R = pathlib.Path(__file__).resolve().parents[1]


def leggi(genere):
    c = R / 'generi' / genere
    T = {}
    for f in c.glob('*.csv'):
        with open(f, newline='') as h:
            T[f.stem] = list(csv.DictReader(h))
    return T, json.loads((c / 'genere.json').read_text())


def num(v):
    if v in ('', None):
        return None
    try:
        return int(v)
    except ValueError:
        return float(v)


def anno_o_data(v):
    return int(v) if v.isdigit() and len(v) == 4 and False else v


def esporta(genere):
    T, meta = leggi(genere)
    URL = {f['id']: f['url'] for f in T['fonti']}
    P = {p['id']: p for p in T['persone']}

    def fonti(r, *nomi):
        ids = [x for x in r.get('fonti', '').split(';') if x]
        out = {}
        for i, n in enumerate(nomi):
            if i < len(ids):
                out[n] = URL[ids[i]]
        return out

    def comuni(r):
        return {k: r[k] for k in ('nota', 'discordanza', 'verifica') if r.get(k)}

    def ex(r):
        return json.loads(r['extra']) if r.get('extra') else {}

    out = {'meta': {k: v for k, v in meta.items() if k not in ('id', 'luoghi_nota')}}
    out['band'] = []
    for g in T['gruppi']:
        if g['ruolo'] == 'contorno':
            continue
        b = {'id': g['id'], 'nome': g['nome'], 'citta': g['citta']}
        if g['serie']:
            b['serie'] = int(g['serie'])
        if g['ruolo'] == 'antenato':
            b['antenato'] = True
        if g['inizio']:
            b['nascita'] = g['inizio']
        if g['fine']:
            b['fine'] = g['fine']
        b.update(ex(g))
        b.update(comuni(g))
        b.update(fonti(g, 'fonte', 'fonte2'))
        out['band'].append(b)
    out['antenati_e_scena'] = []
    for p in T['persone']:
        e = ex(p)
        if 'id_storia' in e:
            x = {'id': e['id_storia'], 'nome': p['nome'], 'ruolo': p['ruolo_scena']}
            if p['nascita']:
                x['nato'] = p['nascita'] + (', ' + p['luogo_nascita'] if p['luogo_nascita'] else '')
            x.update(fonti(p, 'fonte', 'fonte2'))
            out['antenati_e_scena'].append(x)
    out['membri'] = []
    for m in T['membri']:
        p = P[m['persona']]
        x = {'persona': p['nome'], 'band': m['gruppo'], 'da': int(m['da']), 'a': num(m['a']), 'ruolo': m['ruolo']}
        if p['nascita']:
            x['nato'] = p['nascita'] + (', ' + p['luogo_nascita'] if p['luogo_nascita'] else '')
        x.update(ex(m))
        x.update(comuni(m))
        x.update(fonti(m, 'fonte'))
        out['membri'].append(x)
    CL = {}
    for c in T['classifiche']:
        CL.setdefault(c['uscita'], []).append(c)
    CE = {}
    for c in T['certificazioni']:
        CE.setdefault(c['uscita'], []).append(c)

    def cert(u, titoli):
        parti = []
        for c in CE.get(u['id'], []):
            if c['discordanza']:
                parti.append(c['discordanza'])
                continue
            liv = (f"{c['multiplo']}× " if c['multiplo'] else '') + c['livello'].capitalize()
            lato = f"{titoli[c['lato']]} " if any(x['lato'] == 'b' for x in CE[u['id']]) and any(x['lato'] == 'a' for x in CE[u['id']]) else ''
            coda = ' (lato B)' if c['lato'] == 'b' and not lato else (f" ({c['nota']})" if c['nota'] else '')
            parti.append(f"{lato}{c['ente']}: {liv}{coda}")
        return '; '.join(parti) or None

    out['singoli'], out['album'] = [], []
    for u in T['uscite']:
        cl = {(c['classifica'], c['lato']): c for c in CL.get(u['id'], [])}
        g = lambda k, l='a': num(cl[(k, l)]['picco']) if (k, l) in cl else None
        def fonte_di(k):
            return URL[cl[(k, 'a')]['fonti'].split(';')[0]] if (k, 'a') in cl else None
        if u['formato'] == 'singolo':
            s = {'band': u['gruppo'], 'a': u['titolo'], 'b': u['lato_b'] or None, 'uscita': u['data'], 'etichetta': u['etichetta'],
                 'picco_us': g('us_pop'), 'picco_us_b': g('us_pop', 'b'), 'picco_country': g('us_country'), 'picco_country_b': g('us_country', 'b'),
                 'picco_rnb': g('us_rnb'), 'picco_rnb_b': g('us_rnb', 'b'), 'picco_uk': g('uk_singoli'),
                 'sett_uk': num(cl[('uk_singoli', 'a')]['settimane']) if ('uk_singoli', 'a') in cl else None,
                 'cert': cert(u, {'a': u['titolo'], 'b': u['lato_b']})}
            for k, n in (('us_pop', 'sett_n1_us'), ('us_country', 'sett_n1_country'), ('uk_singoli', 'sett_n1_uk')):
                if (k, 'a') in cl and cl[(k, 'a')]['settimane_n1']:
                    s[n] = int(cl[(k, 'a')]['settimane_n1'])
            s.update(ex(u))
            for k, n in (('registrazione', 'registrata'), ('produttore', 'produttore'), ('studio', 'studio')):
                if u.get(k):
                    s[n] = u[k]
            s.update(comuni(u))
            s.update(fonti(u, 'fonte', 'fonte2', 'fonte3'))
            fu = fonte_di('uk_singoli')
            if fu and fu != s.get('fonte'):
                s['fonte_uk'] = fu
            fp = next((fonte_di(k) for k in ('us_pop', 'us_country', 'us_rnb') if fonte_di(k)), None)
            if fp and fp != s.get('fonte'):
                s['fonte_picchi'] = fp
            out['singoli'].append(s)
        else:
            a = {'band': u['gruppo'], 'titolo': u['titolo'], 'uscita': u['data'], 'etichetta': u['etichetta'], 'tipo': u['tipo'],
                 'picco_us': g('us_album'), 'picco_uk': g('uk_album')}
            if ('uk_album', 'a') in cl and cl[('uk_album', 'a')]['settimane']:
                a['sett_uk'] = int(cl[('uk_album', 'a')]['settimane'])
            for c in CE.get(u['id'], []):
                a[c['ente'].lower()] = (f"{c['multiplo']}× " if c['multiplo'] else '') + c['livello'].capitalize()
            a.update(ex(u))
            for k in ('registrazione', 'produttore', 'studio'):
                if u.get(k):
                    a[k] = u[k]
            a.update(comuni(u))
            a.update(fonti(u, 'fonte'))
            if ('uk_album', 'a') in cl:
                fu = URL[cl[('uk_album', 'a')]['fonti'].split(';')[0]]
                if fu != a.get('fonte'):
                    a['fonte_uk'] = fu
            out['album'].append(a)
    out['eventi'] = []
    for e in T['eventi']:
        x = {'data': e['data'], 'tipo': e['tipo'], 'evento': e['testo']}
        if e['gruppo']:
            x['band'] = e['gruppo']
        x.update(comuni(e))
        x.update(fonti(e, 'fonte', 'fonte2'))
        out['eventi'].append(x)
    out['luoghi'] = []
    for l in T['luoghi']:
        x = {'id': l['id'], 'nome': l['nome'], 'tipo': l['tipo'], 'lat': num(l['lat']), 'lon': num(l['lon'])}
        for k, n in (('indirizzo', 'indirizzo'), ('dal', 'dal'), ('gruppo', 'band')):
            if l[k]:
                x[n] = l[k]
        if l['fonte_coordinate']:
            x['fonte_coord'] = URL[l['fonte_coordinate']]
        x.update(comuni(l))
        x.update(fonti(l, 'fonte', 'fonte2'))
        out['luoghi'].append(x)
    if meta.get('luoghi_nota'):
        out['luoghi_nota'] = meta['luoghi_nota']
    out['morti'], out['morti_familiari'] = [], []
    for m in T['morti']:
        x = {'persona': P[m['persona']]['nome'], 'data': m['data'], 'luogo': m['luogo'], 'causa': m['causa']}
        if m['relazione'] == 'familiare':
            x['legame'] = m['legame']
            x.update(fonti(m, 'fonte'))
            out['morti_familiari'].append(x)
            continue
        if m['gruppo']:
            x['band'] = m['gruppo']
        x['categoria'] = m['categoria']
        x.update(comuni(m))
        x.update(fonti(m, 'fonte', 'fonte2'))
        out['morti'].append(x)
    out['discordanze'] = [r['testo'] for r in T['da_fare'] if r['tipo'] == 'discordanza' and r['stato'] == 'aperto']
    out['da_raccogliere'] = [r['testo'] for r in T['da_fare'] if r['tipo'] == 'da_raccogliere' and r['stato'] == 'aperto']
    return out


if __name__ == '__main__':
    o = esporta(sys.argv[1])
    t = json.dumps(o, ensure_ascii=False, indent=1)
    if len(sys.argv) > 2:
        pathlib.Path(sys.argv[2]).write_text(t + '\n')
    else:
        print(t)
