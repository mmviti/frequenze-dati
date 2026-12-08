"""Sincronizza le tabelle con un documento Grist.

Uso:  python3 strumenti/grist.py carica     tutte le tabelle dal repo a Grist (solo la prima volta: il documento deve essere vuoto)
      python3 strumenti/grist.py scarica    tutte le tabelle da Grist al repo (riscrive generi/<genere>/*.csv)

Servono le variabili d'ambiente GRIST_API_KEY e GRIST_DOC_ID (su GitHub sono segreti del repo) e, per un
sito di squadra, GRIST_URL (predefinito https://docs.getgrist.com).

In Grist c'è una tabella per ogni tabella dello schema, con tutti i generi insieme e la colonna 'genere'
per filtrarli. La colonna 'id' dello schema in Grist si chiama 'chiave' ('id' è riservato da Grist).
I campi a valori fissi diventano menu a tendina. Dopo il primo caricamento i dati si modificano in Grist:
lo scaricamento passa dal controllo e arriva nel repo come pull request (.github/workflows/grist.yml).
"""
import csv, json, os, pathlib, sys, urllib.error, urllib.request

R = pathlib.Path(__file__).resolve().parents[1]
S = json.loads((R / 'schema.json').read_text())
COMUNI = S['campi_comuni']


def nome_grist(tab):
    return tab[0].upper() + tab[1:]


def col_grist(c):
    return 'chiave' if c == 'id' else c


def campo(tab, nome):
    c = dict(COMUNI.get(nome, {}))
    c.update(S['tabelle'][tab]['campi'][nome] or {})
    return c


FORMULA_STATO = '"discordanza" if $discordanza else "da_verificare" if $verifica else "verificato"'


def formula(tab, nome):
    """Lo stato si calcola da solo anche in Grist: chi scrive una discordanza vede la riga cambiare stato."""
    return nome == 'stato' and tab != 'da_fare'


def generi():
    return sorted(p.name for p in (R / 'generi').iterdir() if p.is_dir())


class Grist:
    def __init__(self):
        self.base = os.environ.get('GRIST_URL', 'https://docs.getgrist.com').rstrip('/')
        self.doc = os.environ['GRIST_DOC_ID']
        self.chiave = os.environ['GRIST_API_KEY']

    def chiama(self, metodo, percorso, corpo=None):
        req = urllib.request.Request(f'{self.base}/api/docs/{self.doc}{percorso}', method=metodo,
                                     data=json.dumps(corpo).encode() if corpo is not None else None,
                                     headers={'Authorization': f'Bearer {self.chiave}', 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read() or b'{}')
        except urllib.error.HTTPError as e:
            sys.exit(f'Grist {metodo} {percorso}: {e.code} {e.read().decode()[:300]}')

    def tabelle(self):
        return [t['id'] for t in self.chiama('GET', '/tables')['tables']]


def carica(forza=False):
    g = Grist()
    esistenti = [t for t in g.tabelle() if t != 'Table1']
    if esistenti and not forza:
        sys.exit(f'Il documento ha già delle tabelle ({", ".join(esistenti)}): il caricamento iniziale si fa su un documento vuoto. '
                 'Per ricaricare tutto da capo usa --forza su un documento nuovo.')
    elenco_generi = generi()
    nuove = []
    for tab, d in S['tabelle'].items():
        cols = [{'id': 'genere', 'fields': {'label': 'genere', 'type': 'Choice', 'widgetOptions': json.dumps({'choices': elenco_generi})}}]
        for nome in d['campi']:
            c = campo(tab, nome)
            f = {'label': col_grist(nome), 'type': 'Text'}
            if c.get('tipo') == 'elenco':
                f = {'label': col_grist(nome), 'type': 'Choice', 'widgetOptions': json.dumps({'choices': c['valori']})}
            if formula(tab, nome):
                f.update({'isFormula': True, 'formula': FORMULA_STATO})
            cols.append({'id': col_grist(nome), 'fields': f})
        nuove.append({'id': nome_grist(tab), 'columns': cols})
    g.chiama('POST', '/tables', {'tables': nuove})
    for tab in S['tabelle']:
        righe = []
        for gen in elenco_generi:
            f = R / 'generi' / gen / f'{tab}.csv'
            if f.exists():
                with open(f, newline='') as h:
                    righe += [{'genere': gen, **{col_grist(k): v for k, v in r.items() if not formula(tab, k)}} for r in csv.DictReader(h)]
        for i in range(0, len(righe), 400):
            g.chiama('POST', f'/tables/{nome_grist(tab)}/records?noparse=true', {'records': [{'fields': r} for r in righe[i:i + 400]]})
        print(f'{nome_grist(tab)}: {len(righe)} righe')


def scarica():
    g = Grist()
    presenti = g.tabelle()
    per_genere = {}
    for tab, d in S['tabelle'].items():
        if nome_grist(tab) not in presenti:
            sys.exit(f'In Grist manca la tabella {nome_grist(tab)}: niente è stato scritto.')
        recs = g.chiama('GET', f'/tables/{nome_grist(tab)}/records')['records']
        recs.sort(key=lambda r: r.get('fields', {}).get('manualSort', r['id']))
        for r in recs:
            f = r['fields']
            gen = f.get('genere') or ''
            if not gen:
                continue
            riga = {}
            for nome in d['campi']:
                v = f.get(col_grist(nome))
                riga[nome] = '' if v is None else str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)
            per_genere.setdefault(gen, {}).setdefault(tab, []).append(riga)
        print(f'{nome_grist(tab)}: {len(recs)} righe')
    for gen, tabs in per_genere.items():
        cart = R / 'generi' / gen
        cart.mkdir(parents=True, exist_ok=True)
        for tab, d in S['tabelle'].items():
            with open(cart / f'{tab}.csv', 'w', newline='') as h:
                w = csv.DictWriter(h, fieldnames=list(d['campi']), lineterminator='\n')
                w.writeheader()
                w.writerows(tabs.get(tab, []))


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in ('carica', 'scarica'):
        sys.exit(__doc__)
    carica('--forza' in sys.argv) if sys.argv[1] == 'carica' else scarica()
