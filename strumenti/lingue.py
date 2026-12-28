"""Le traduzioni dei dati.

L'italiano sta nelle tabelle. Per ogni lingua un genere può avere un dizionario, generi/<genere>/<lingua>.json:
{"testo italiano": "testo tradotto"}. Lo stesso per il grafo: influenze/<lingua>.json. Numeri, date, nomi e fonti
restano unici, nelle tabelle. pubblica.py scrive v1/<lingua>/<genere>/tabelle.json, con la stessa forma dell'italiano.

Uso:  python3 strumenti/lingue.py            quante frasi mancano, per lingua e genere
      python3 strumenti/lingue.py en trap    le frasi da tradurre, come dizionario da riempire

La chiave è la frase stessa: se l'italiano cambia, la frase torna fra quelle da tradurre e intanto resta in italiano.
"""
import json, pathlib, sys, re

R = pathlib.Path(__file__).resolve().parents[1]
LINGUE = ('en', 'es', 'pt')
NOTE = ('nota', 'discordanza')
# i campi che si leggono nelle pagine; gli altri sono codici, nomi propri o servono solo a chi raccoglie i dati
CAMPI = {
    'fonti': ('titolo', 'editore'), 'gruppi': ('nome', 'citta') + NOTE, 'persone': ('ruolo_scena',) + NOTE, 'membri': ('ruolo',) + NOTE,
    'uscite': ('titolo', 'tipo', 'etichetta', 'studio') + NOTE, 'eventi': ('testo',) + NOTE, 'luoghi': ('nome', 'citta', 'anni') + NOTE,
    'morti': ('causa',) + NOTE, 'etichette': NOTE, 'canone': NOTE, 'da_fare': ('testo',),
    'influenze': NOTE, 'radici': ('nome', 'quando', 'nota'),
}
# nei nomi e nei titoli la maggior parte delle voci resta uguale: si segnalano solo se il dizionario non copre nient'altro
NOMI = {('fonti', 'titolo'), ('fonti', 'editore'), ('gruppi', 'nome'), ('gruppi', 'citta'), ('uscite', 'etichetta'), ('uscite', 'studio'), ('uscite', 'tipo'), ('luoghi', 'nome'),
        ('luoghi', 'citta'), ('radici', 'nome')}
# i titoli dei dischi non si traducono, tranne le parole nostre: «Split con…», «(dal vivo)», «(con…)»
TITOLO = re.compile(r'\((dal vivo|raccolta|colonna sonora|split|con )|\bcon |, con ')


# lo stesso per i nomi dei gruppi: «Elvis Presley (con Scotty Moore…)»
NOME = re.compile(r'\((con|dal|poi) |, poi | di |^Altri |\be\b')


def si_traduce(tabella, campo, v):
    if tabella == 'uscite' and campo == 'titolo':
        return isinstance(v, str) and bool(TITOLO.search(v))
    if tabella == 'gruppi' and campo == 'nome':
        return isinstance(v, str) and bool(NOME.search(v))
    return isinstance(v, str)


def dizionario(cartella, lingua):
    f = cartella / f'{lingua}.json'
    return json.loads(f.read_text()) if f.exists() else None


def traduci(dati, diz):
    """Copia di {tabelle, altre} con le frasi del dizionario. «altre» non ha uno schema: si traduce ogni testo che ha una voce."""
    def ovunque(v):
        if isinstance(v, dict):
            return {k: ovunque(x) for k, x in v.items()}
        if isinstance(v, list):
            return [ovunque(x) for x in v]
        return diz.get(v, v) if isinstance(v, str) else v
    out = dict(dati, tabelle=tabelle(dati['tabelle'], diz))
    if 'altre' in dati:
        out['altre'] = ovunque(dati['altre'])
    return out


def estra(v, diz):
    """In «extra» si traducono solo le frasi che hanno una voce: le parole singole possono essere codici usati dai grafici."""
    if isinstance(v, dict):
        return {k: estra(x, diz) for k, x in v.items()}
    if isinstance(v, list):
        return [estra(x, diz) for x in v]
    return diz.get(v, v) if isinstance(v, str) and ' ' in v else v


def tabelle(T, diz):
    return {t: [{k: estra(v, diz) if k == 'extra' else diz.get(v, v) if k == 'verifica' or k in CAMPI.get(t, ()) and si_traduce(t, k, v) else v
                 for k, v in r.items()} for r in rs]
            if isinstance(rs, list) else rs for t, rs in T.items()}


def mancano(T, diz, nomi=False):
    viste = {}
    for t, rs in T.items():
        for k in CAMPI.get(t, ()):
            if (t, k) not in NOMI or nomi:
                viste.update({r[k]: '' for r in rs if si_traduce(t, k, r.get(k)) and r[k] and r[k] not in diz})
    return viste


def fonti_dei_testi():
    yield 'influenze', R / 'influenze', json.loads((R / 'v1/influenze.json').read_text())
    for p in sorted((R / 'generi').iterdir()):
        yield p.name, p, json.loads((R / 'v1' / p.name / 'tabelle.json').read_text())['tabelle']


if __name__ == '__main__':
    if len(sys.argv) == 3:
        for nome, cart, T in fonti_dei_testi():
            if nome == sys.argv[2]:
                print(json.dumps(mancano(T, dizionario(cart, sys.argv[1]) or {}, nomi=True), ensure_ascii=False, indent=1))
    else:
        for lingua in LINGUE:
            stato = {n: len(mancano(T, dizionario(c, lingua) or {})) for n, c, T in fonti_dei_testi() if dizionario(c, lingua) is not None}
            if stato:
                print(f'{lingua}:', ', '.join(f'{n} {"completo" if not q else f"mancano {q} frasi"}' for n, q in stato.items()))
