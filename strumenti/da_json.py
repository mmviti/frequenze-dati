"""Converte un dati.json della raccolta (formato libero, uno per genere) nelle tabelle dello schema comune.

Uso:  python3 strumenti/da_json.py <dati.json> <genere> [data_consultazione]
Scrive generi/<genere>/*.csv, genere.json e altre.json.

Ogni genere è stato raccolto con nomi un po' diversi (band/artisti/collettivi, singoli/album/uscite,
picco_us/picco_hot100, disaccordo/discordanza…): qui gli alias diventano le colonne dello schema.
Non inventa niente: un campo che non trova posto va in 'extra' della sua riga, una tabella che lo
schema non ha ancora va in altre.json così com'è. Alla fine stampa cosa non è riuscito a leggere.
"""
import csv, json, pathlib, re, sys, unicodedata
from urllib.parse import unquote, urlparse

R = pathlib.Path(__file__).resolve().parents[1]
TABELLE = ('gruppi', 'persone', 'membri', 'uscite', 'classifiche', 'certificazioni', 'eventi', 'luoghi', 'morti', 'etichette', 'da_fare')
AVVISI = []


def slug(t):
    t = unicodedata.normalize('NFKD', str(t)).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')


URL_RX = re.compile(r'https?://[^\s;\]]+')


class _Url:
    """Trova gli URL in un testo; tiene le parentesi dei titoli Wikipedia, toglie quelle del testo intorno."""
    @staticmethod
    def pulisci(u):
        u = u.rstrip('.,')
        while u.endswith(')') and u.count(')') > u.count('('):
            u = u[:-1].rstrip('.,')
        return u

    def findall(self, t):
        return [self.pulisci(m) for m in URL_RX.findall(t or '')]

    def search(self, t):
        f = self.findall(t)
        return f[0] if f else None

    def sub(self, rep, t):
        for u in self.findall(t):
            t = t.replace(u, rep)
        return t


URL = _Url()


class Fonti:
    def __init__(self, consultata):
        self.per_url, self.righe, self.consultata = {}, [], consultata

    def id(self, url):
        if not url or not isinstance(url, str):
            return None
        url = URL.search(url)
        if not url:
            return None
        if url in self.per_url:
            return self.per_url[url]
        u = urlparse(url)
        host = u.netloc.replace('www.', '')
        ultimo = unquote(u.path.rstrip('/').split('/')[-1]) or host
        if 'wikipedia.org' in host:
            pre, editore, tipo, titolo = 'wp', 'Wikipedia', 'enciclopedia', ultimo.replace('_', ' ')
            if not host.startswith('en.'):
                pre = 'wp' + host.split('.')[0]
        elif 'officialcharts.com' in host:
            pre, editore, tipo = 'occ', 'Official Charts Company', 'classifica'
            titolo = 'Official Charts: ' + ultimo.replace('-', ' ').replace('_', '').replace('+', ' ').strip()
        elif 'offiziellecharts.de' in host:
            pre, editore, tipo, titolo = 'gfk', 'GfK Entertainment · offiziellecharts.de', 'classifica', 'Offizielle Charts: ' + (u.query or ultimo)
        elif 'riaa.com' in host:
            pre, editore, tipo, titolo = 'riaa', 'RIAA', 'ente', 'RIAA Gold & Platinum: ' + unquote(u.query.split('se=')[-1].split('&')[0]).replace('+', ' ') if 'se=' in u.query else 'RIAA ' + ultimo
        elif 'bpi.co.uk' in host:
            pre, editore, tipo, titolo = 'bpi', 'BPI', 'ente', 'BPI ' + ultimo
        elif 'library.ucsb.edu' in host:
            pre, editore, tipo, titolo = 'dahr', 'UCSB · Discography of American Historical Recordings', 'archivio', 'DAHR ' + ultimo
        elif host.endswith('.gov') or '.gov.' in host or 'cdc.gov' in host:
            pre, editore, tipo, titolo = slug(host.split('.')[-2]), host, 'ente', ultimo.replace('-', ' ').replace('_', ' ')
        else:
            pre = slug(host.split('.')[-2] if host.count('.') else host)
            editore = host
            tipo = 'stampa' if any(k in host for k in ('history.com', 'pbs.org', 'americansongwriter', 'rollingstone', 'billboard', 'guardian', 'nytimes',
                                                       'bbc.', 'pitchfork', 'npr.org', 'latimes', 'theguardian', 'independent', 'vice.com', 'blabbermouth',
                                                       'redbullmusicacademy', 'residentadvisor', 'ra.co', 'spin.com', 'loudersound', 'metrotimes', 'chicagoreader')) else 'sito_dedicato'
            titolo = ultimo.replace('-', ' ').replace('+', ' ').replace('.html', '').replace('.php', '') or host
        base = f"{pre}-{slug(titolo.replace('Official Charts: ', '').replace('RIAA Gold & Platinum: ', ''))}"[:60].strip('-') or pre
        i, fid = 2, base
        while any(r['id'] == fid for r in self.righe):
            fid, i = f'{base}-{i}', i + 1
        self.per_url[url] = fid
        self.righe.append({'id': fid, 'url': url, 'titolo': titolo, 'editore': editore, 'tipo': tipo, 'consultata': self.consultata})
        return fid

    def lista(self, *valori):
        ids = []
        for v in valori:
            for u in (v if isinstance(v, list) else [v]):
                if isinstance(u, dict):
                    u = u.get('fonte')
                if isinstance(u, str):
                    ids += [self.id(x) for x in URL.findall(u)]
        return ';'.join(dict.fromkeys(i for i in ids if i))


# ---------- valori ----------

def testo(v):
    if v is None or v == '':
        return ''
    if isinstance(v, bool):
        return 'sì' if v else ''
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def primo(x, *nomi):
    for n in nomi:
        if x.get(n) not in (None, ''):
            return x[n]
    return None


def discordanza(x):
    return testo(primo(x, 'discordanza', 'disaccordo', 'disaccordi'))


def verifica(x):
    v = primo(x, 'verifica', 'da_verificare')
    if v is True:
        return 'da verificare'
    return testo(v)


def stato(r):
    return 'discordanza' if r.get('discordanza') else 'da_verificare' if r.get('verifica') else 'verificato'


RX_DATA = re.compile(r'^\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?)?$')


def data(v):
    """Una data nella precisione della fonte, o None se non si riconosce (il valore originale va allora in extra)."""
    if v is None or v == '':
        return ''
    if isinstance(v, int):
        return str(v) if 1000 <= v <= 2999 else None
    v = str(v).strip()
    if RX_DATA.match(v):
        return v
    m = re.match(r'^(\d{1,2})/(\d{1,2})/(\d{4})$', v)
    if m:
        return f'{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}'
    m = re.match(r'^(\d{4}-\d{2}(?:-\d{2})?)T', v)
    if m:
        return m.group(1)
    return None


def anno(v):
    d = data(v)
    return d[:4] if d else d


def intero(v):
    if v is None or v == '' or isinstance(v, bool):
        return ''
    if isinstance(v, (int, float)) and float(v).is_integer():
        return str(int(v))
    if isinstance(v, str) and re.fullmatch(r'\d+', v.strip()):
        return v.strip()
    return None


def lista_testo(v):
    return '; '.join(map(str, v)) if isinstance(v, list) else testo(v)


def nuovo_id(v):
    """Gli id della raccolta (nara_ap, Sound City) in forma di schema (nara-ap, sound-city)."""
    return slug(v)


def extra(x, usati, piu=None):
    e = {k: v for k, v in x.items() if k not in usati and v not in (None, '', [], {})}
    e.update(piu or {})
    return json.dumps(e, ensure_ascii=False) if e else ''


def data_nato(t):
    """'1935-01-08, Tupelo (Mississippi)' -> ('1935-01-08', 'Tupelo (Mississippi)')"""
    if not t:
        return '', ''
    m = re.match(r'(\d{4}(?:-\d{2}){0,2}),?\s*(.*)', str(t))
    return (m.group(1), m.group(2)) if m else ('', str(t))


# ---------- certificazioni ----------

LIVELLI = {'platino': 'platino', 'platinum': 'platino', 'oro': 'oro', 'gold': 'oro', 'argento': 'argento', 'silver': 'argento', 'diamante': 'diamante', 'diamond': 'diamante'}
LIV = re.compile(r'(?:(?P<n>\d+)\s*[×x]\s*)?(?P<liv>Platino|Platinum|Oro|Gold|Argento|Silver|Diamante|Diamond)\b(?:\s*\((?P<par>[^)]*)\))?', re.I)
ENTI = {'RIAA': 'RIAA', 'BPI': 'BPI', 'RMNZ': 'RMNZ', 'BVMI': 'BVMI', 'IFPI': 'IFPI', 'SNEP': 'SNEP', 'FIMI': 'FIMI', 'ARIA': 'ARIA',
        'MUSIC CANADA': 'MC', 'CRIA': 'MC', 'CANADA': 'MC', 'PRO-MÚSICA BRASIL': 'PMB', 'ABPD': 'PMB', 'CAPIF': 'CAPIF', 'GERMANIA': 'BVMI'}
RX_ENTE = re.compile(r'\b(' + '|'.join(re.escape(k) for k in ENTI) + r')\b:?', re.I)


def parti(t):
    """Divide sul ';' (e sulla virgola tra due enti) fuori dalle parentesi."""
    out, buf, lv = [], '', 0
    for ch in t or '':
        lv += ch == '('
        lv -= ch == ')'
        if ch == ';' and lv == 0:
            out.append(buf)
            buf = ''
        else:
            buf += ch
    res = []
    for p in out + [buf]:
        res += [y for y in re.split(r',\s*(?=(?:' + '|'.join(re.escape(k) for k in ENTI) + r')\b)', p, flags=re.I)]
    return [x.strip() for x in res if x.strip()]


def certificazioni(t, uscita, fonti_ids, b_titolo=None, ente_fisso=None, data_cert=''):
    """'RIAA: 2× Platino; BPI Argento' -> una riga per ente e livello. Ritorna (righe, parti non lette)."""
    out, resto = [], []
    if isinstance(t, dict):  # {'Italia (FIMI)': 'Oro'} oppure {'livello': 'Oro', 'data': …, 'fonte': …}
        if 'livello' in t:
            r, n = certificazioni(t['livello'], uscita, ';'.join(x for x in (fonti_ids, Fonti_attiva.lista(t.get('fonte'))) if x), b_titolo, ente_fisso, data(t.get('data')) or '')
            return r, n
        for k, v in t.items():
            r, n = certificazioni(f'{k}: {v}', uscita, fonti_ids, b_titolo, None, data_cert)
            out += r
            resto += n
        return out, resto
    for parte in parti(str(t)):
        m = RX_ENTE.search(parte)
        if ente_fisso and LIV.match(parte.strip()):
            m = None
        if m:
            ente, prima, dopo = ENTI[m.group(1).upper()], parte[:m.start()].strip(), parte[m.end():].strip()
            if not LIV.search(dopo) and LIV.search(prima):  # 'Platino (Germania)'
                dopo, prima = prima.rstrip(' ('), ''
        elif ente_fisso:
            ente, prima, dopo = ente_fisso, '', parte
        else:
            resto.append(parte)
            continue
        lato = 'b' if (b_titolo and b_titolo.lower() in prima.lower()) else 'a'
        if 'secondo' in dopo or re.search(r'\)\s*/\s*\w', dopo):  # fonti in disaccordo sul livello: tengo il primo, scrivo il disaccordo
            ls = [LIV.search(dopo)] if LIV.search(dopo) else []
            disc = f'{ente}: {dopo}'
        else:
            ls, disc = list(LIV.finditer(dopo)), ''
        if not ls:
            resto.append(parte)
            continue
        for l in ls:
            par = (l.group('par') or '').strip()
            d = data_cert
            if par == 'lato B':
                lato, par = 'b', ''
            elif data(par):
                d, par = data(par), ''
            elif re.search(r'\b\d{1,2}/\d{1,2}/\d{4}\b', par):
                dd = re.search(r'\b\d{1,2}/\d{1,2}/\d{4}\b', par).group(0)
                d, par = data(dd), par.replace(dd, '').strip(' ,')
            out.append({'uscita': uscita, 'ente': ente, 'livello': LIVELLI[l.group('liv').lower()], 'multiplo': l.group('n') or '',
                        'lato': lato, 'data': d, 'nota': '' if disc else par, 'discordanza': disc, 'verifica': '',
                        'stato': 'discordanza' if disc else 'verificato', 'fonti': fonti_ids})
    return out, resto


Fonti_attiva = None

# ---------- classifiche ----------

PAESI = {'uk': 'uk', 'de': 'de', 'ger': 'de', 'at': 'at', 'aut': 'at', 'ch': 'ch', 'sui': 'ch', 'nl': 'nl', 'ned': 'nl', 'fin': 'fi', 'fi': 'fi',
         'no': 'no', 'nor': 'no', 'se': 'se', 'swe': 'se', 'irl': 'irl', 'aus': 'aus', 'canada': 'ca', 'can': 'ca', 'jm': 'jm', 'br': 'br'}


def chart(chiave, album):
    """Nome di un campo picco_* (o di una chiave come 'US Dance Club') -> id della classifica, o None."""
    k = slug(chiave).replace('-', '_')
    k = re.sub(r'^picco_', '', k)
    if k in ('us', 'hot100', 'us_hot_100', 'us_hot100', 'us_billboard_200', 'billboard_200', 'us_pop'):
        return 'us_album' if album or k.endswith('200') else 'us_pop'
    if k in ('rnb', 'us_rnb', 'rnb_hh', 'us_rnb_hh', 'us_black_singles', 'r_b'):
        return 'us_rnb_album' if album else 'us_rnb'
    if k in ('country', 'us_country'):
        return 'us_country'
    if k in ('dance', 'us_dance', 'us_dance_club', 'us_club_play'):
        return 'us_dance'
    if k in ('rap', 'us_rap'):
        return 'us_rap'
    if k in ('us_mainstream_rock',):
        return 'us_rock'
    if k in ('us_jazz',):
        return 'us_jazz'
    if k in ('us_easy',):
        return 'us_easy'
    if k in ('billboard_world',):
        return 'us_world'
    if k in ('indipendenti',):
        return 'us_indie_album'
    if k in ('cashbox',):
        return 'us_cashbox'
    if k in ('uk_indie',):
        return 'uk_indie_album' if album else 'uk_indie_singoli'
    if k in PAESI:
        c = f"{PAESI[k]}_{'album' if album else 'singoli'}"
        return c
    return None


SETT = {'uk': ('sett_uk', 'settimane_uk', 'settimane'), 'de': ('settimane_de',), 'us_album': ('settimane_bb200', 'sett_us', 'settimane_us'),
        'us_pop': ('sett_us', 'settimane_us')}
N1 = {'uk': ('sett_n1_uk', 'settimane_n1_uk'), 'us': ('sett_n1_us', 'settimane_n1_us', 'settimane_n1'), 'us_country': ('sett_n1_country',)}
INGR = {'uk': ('ingresso_uk', 'entrata_uk', 'ingresso'), 'de': ('ingresso_de',), 'us': ('ingresso_us', 'debutto_us')}
FONTE_CL = {'uk': ('fonte_uk', 'verifica_uk', 'fonte_classifica_uk'), 'de': ('verifica_de',), 'us': ('fonte_us', 'fonte_picco', 'fonte_picchi')}


SPECIALI = {'fonte_uk', 'fonte_picchi', 'fonte_us', 'fonte_picco', 'fonte_riaa', 'fonte_bpi', 'fonte_classifica_uk', 'fonte_coord', 'fonte_grammy',
            'fonte_registrazione', 'fonte_settimane', 'fonte_copie', 'fonte_ingresso', 'fonte_riaa_db'}


def generiche(x):
    """Le fonti della riga: fonte, fonte2, fonte_2, fonti, fonte_album… ma non quelle dedicate a un campo (fonte_uk, fonte_riaa…)."""
    return [v for k, v in x.items() if (k.startswith('fonte') or k == 'fonti_extra') and k not in SPECIALI]


def famiglia(cl):
    return 'uk' if cl.startswith('uk_') and 'indie' not in cl else 'de' if cl.startswith('de_') else 'us' if cl in ('us_pop', 'us_album') else cl


# ---------- conversione ----------

def main(src, genere, consultata='2026-12-07'):
    global Fonti_attiva
    d = json.loads(pathlib.Path(src).read_text())
    F = Fonti_attiva = Fonti(consultata)
    T = {k: [] for k in TABELLE}
    persone, gruppi, per_nome, per_nome_g, altre, letti = {}, {}, {}, {}, {}, set()
    non_letti = []

    def persona(nome, pid=None, **kw):
        pid = pid or per_nome.get(slug(nome)) or slug(nome)
        p = persone.setdefault(pid, {'id': pid, 'nome': nome, 'nascita': '', 'luogo_nascita': '', 'ruolo_scena': '',
                                     'nota': '', 'discordanza': '', 'verifica': '', 'stato': 'verificato', 'fonti': '', 'extra': ''})
        per_nome.setdefault(slug(nome), pid)
        for k, v in kw.items():
            if k == 'fonti' and v:
                p[k] = ';'.join(dict.fromkeys(x for x in (p[k] + ';' + v).split(';') if x))
            elif k == '_extra' and v:
                e = json.loads(p['extra']) if p['extra'] else {}
                e.update({a: b for a, b in v.items() if a not in e})
                p['extra'] = json.dumps(e, ensure_ascii=False) if e else ''
            elif v and not p.get(k):
                p[k] = v
        return pid

    def gruppo(x, ruolo, tabella):
        gid = nuovo_id(x.get('id') or x['nome'])
        if gid in gruppi:
            return gid
        if x.get('id') and gid != x['id']:
            per_nome_g[str(x['id'])] = gid
        ini, fin = data(primo(x, 'nascita', 'da', 'anno', 'fondazione')), data(x.get('fine') or x.get('a'))
        r = {'id': gid, 'nome': x.get('nome') or x.get('persona'), 'ruolo': ruolo, 'citta': testo(x.get('citta')), 'inizio': ini or '', 'fine': fin or '',
             'serie': intero(x.get('serie')) or '', 'nota': testo(x.get('nota')), 'discordanza': discordanza(x), 'verifica': verifica(x), 'stato': '',
             'fonti': F.lista(*[v for k, v in x.items() if k.startswith('fonte')]), 'extra': ''}
        usati = {'id', 'nome', 'antenato', 'contorno', 'citta', 'nota', 'discordanza', 'disaccordo', 'disaccordi', 'verifica', 'da_verificare', 'membri' if tabella == 'band' else '', 'serie'}
        usati |= {k for k in x if k.startswith('fonte')}
        piu = {}
        for k in ('nascita', 'da', 'anno', 'fondazione'):
            if k in x:
                usati.add(k)
                if data(x[k]) is None or (ini and data(x[k]) != ini):
                    piu[k] = x[k]
                break
        for k in ('fine', 'a'):
            if k in x:
                usati.add(k)
                if data(x[k]) is None:
                    piu[k] = x[k]
                break
        if tabella != 'band':
            piu['tabella_origine'] = tabella
        if x.get('id') and gid != x['id']:
            piu['id_raccolta'] = x['id']
        r['extra'] = extra(x, usati, piu)
        r['stato'] = stato(r)
        gruppi[gid] = r
        per_nome_g.setdefault(slug(r['nome']), gid)
        T['gruppi'].append(r)
        return gid

    def atto(ref, fonti_riga, crea=True):
        """Chi firma un'uscita, un evento, una morte: id di un gruppo. Se non c'è, lo crea come contorno."""
        if not ref:
            return ''
        if isinstance(ref, list):
            ref = ref[0]
        ref = str(ref)
        if ref in gruppi:
            return ref
        s = slug(ref)
        if s in gruppi:
            return s
        if per_nome_g.get(ref) in gruppi:
            return per_nome_g[ref]
        if per_nome_g.get(s) in gruppi:
            return per_nome_g[s]
        if not fonti_riga or not crea:
            return None
        senza_schede = not any(d.get(k) for k in ('band', 'artisti', 'collettivi', 'gruppi', 'persone'))
        nome = {'contesto': 'Altri artisti (contesto)', 'scena': 'Altri artisti della scena'}.get(ref, ref)
        gruppi[s] = r = {'id': s, 'nome': nome, 'ruolo': 'centro' if senza_schede else 'contorno', 'citta': '', 'inizio': '', 'fine': '', 'serie': '', 'nota': '',
                         'discordanza': '', 'verifica': '', 'stato': 'verificato', 'fonti': fonti_riga,
                         'extra': json.dumps({'creato_da': 'firma di un\'uscita o di un evento, senza scheda nella raccolta'}, ensure_ascii=False)}
        T['gruppi'].append(r)
        return s

    # --- gruppi: band, artisti, collettivi, gruppi (e antenati con membri, a Memphis)
    for b in d.get('band', []) + [x for x in d.get('antenati_e_scena', []) if 'membri' in x]:
        ruolo = 'antenato' if b.get('antenato') else 'contorno' if (b.get('contorno') or b.get('esterno')) else 'centro'
        gruppo(b, ruolo, 'band')
    letti.update({'band'})
    for tab in ('artisti', 'collettivi', 'gruppi'):
        for x in d.get(tab, []):
            ruolo = 'contorno' if x.get('contorno') or x.get('contorno_fine') else 'centro'
            gruppo(x, ruolo, tab)
        letti.add(tab)
    # chi firma uscite o eventi senza essere tra i gruppi (Rufus Thomas, Bill Justis a Memphis): contorno
    firmatari = {x.get('band') for k in ('singoli', 'album', 'eventi', 'luoghi', 'morti') for x in (d.get(k) if isinstance(d.get(k), list) else []) if isinstance(x.get('band'), str)}
    for x in d.get('antenati_e_scena', []):
        if x['id'] in firmatari and x['id'] not in gruppi and 'membri' not in x:
            r = {'id': x['id'], 'nome': x['nome'], 'ruolo': 'contorno', 'citta': x.get('citta', ''), 'inizio': '', 'fine': '', 'serie': '',
                 'nota': x.get('ruolo', ''), 'discordanza': '', 'verifica': '', 'stato': 'verificato', 'fonti': F.lista(x.get('fonte'), x.get('fonte2')), 'extra': ''}
            gruppi[x['id']] = r
            T['gruppi'].append(r)
    # --- persone
    for x in d.get('antenati_e_scena', []):
        if 'membri' in x:
            continue
        n, l = data_nato(x.get('nato'))
        pid = persona(x['nome'], nascita=n, luogo_nascita=l, ruolo_scena=x.get('ruolo', ''), fonti=F.lista(x.get('fonte'), x.get('fonte2')))
        persone[pid].setdefault('_id_vecchio', []).append(x['id'])
    letti.add('antenati_e_scena')
    for x in d.get('persone', []):
        nome = x.get('nome') or x.get('persona')
        nasc = data(x.get('nascita'))
        usati = {'id', 'nome', 'persona', 'nascita', 'luogo_nascita', 'luogo', 'nota', 'discordanza', 'disaccordo', 'verifica', 'ruoli'} | {k for k in x if k.startswith('fonte')}
        pid = persona(nome, pid=x.get('id'), nascita=nasc or '', luogo_nascita=testo(primo(x, 'luogo_nascita', 'luogo')),
                      ruolo_scena=', '.join(x['ruoli']) if isinstance(x.get('ruoli'), list) else testo(x.get('ruoli')),
                      nota=testo(x.get('nota')), discordanza=discordanza(x), verifica=verifica(x),
                      fonti=F.lista(*[v for k, v in x.items() if k.startswith('fonte')]),
                      _extra=json.loads(extra(x, usati, {'nascita': x['nascita']} if nasc is None and x.get('nascita') else {}) or '{}'))
        if 'gruppi' not in d and not any(k in d for k in ('band', 'artisti')):
            pass
    letti.add('persone')
    # house-chicago: le persone sono anche chi firma i dischi
    if not any(k in d for k in ('band', 'artisti')) and d.get('persone'):
        for x in d['persone']:
            pid = x.get('id') or slug(x.get('nome') or x['persona'])
            if pid not in gruppi:
                gruppo({'id': pid, 'nome': x.get('nome') or x.get('persona'), 'fonte': x.get('fonte')}, 'centro', 'persone')
    # --- membri
    for m in d.get('membri', []):
        n, l = data_nato(m.get('nato'))
        f = F.lista(*[v for k, v in m.items() if k.startswith('fonte')])
        pid = persona(m['persona'], nascita=n, luogo_nascita=l, fonti=f, verifica='' if f else verifica(m),
                      _extra={'nome_reale': m['nome_reale']} if m.get('nome_reale') else None)
        g = m.get('band') or m.get('gruppo')
        da, a = anno(m.get('da')), anno(m.get('a'))
        piu = {}
        if da is None:
            piu['da'], da = m.get('da'), ''
        if a is None:
            piu['a'], a = m.get('a'), ''
        r = {'gruppo': atto(g, f) or g, 'persona': pid, 'da': da, 'a': a, 'ruolo': testo(m.get('ruolo')),
             'nota': testo(m.get('nota')), 'discordanza': discordanza(m), 'verifica': verifica(m), 'stato': '', 'fonti': f,
             'extra': extra(m, {'persona', 'band', 'gruppo', 'da', 'a', 'ruolo', 'nato', 'nome_reale', 'nota', 'discordanza', 'disaccordo', 'disaccordi', 'verifica', 'da_verificare'} | {k for k in m if k.startswith('fonte')}, piu)}
        r['stato'] = stato(r)
        T['membri'].append(r)
    letti.add('membri')
    for g in d.get('gruppi', []):  # house-chicago: membri dentro il gruppo
        for m in g.get('membri', []) if isinstance(g.get('membri'), list) else []:
            if not isinstance(m, dict):
                continue
            pid = persona(persone[m['persona']]['nome'] if m['persona'] in persone else m['persona'], pid=m['persona'] if m['persona'] in persone else None,
                          fonti=F.lista(g.get('fonte')))
            r = {'gruppo': g['id'], 'persona': pid, 'da': anno(m.get('da')) or '', 'a': anno(m.get('a')) or '', 'ruolo': testo(m.get('ruolo')),
                 'nota': testo(m.get('nota')), 'discordanza': '', 'verifica': '', 'stato': '', 'fonti': F.lista(g.get('fonte')), 'extra': ''}
            if not r['da']:
                r['verifica'] = 'anno di ingresso non indicato dalla fonte'
            r['stato'] = stato(r)
            T['membri'].append(r)
    # --- etichette
    for tab in ('etichette', 'etichette_e_negozi'):
        for x in d.get(tab, []):
            eid = nuovo_id(x.get('id') or x['nome'])
            fond = primo(x, 'fondazione', 'anno', 'nascita')
            fondatori = primo(x, 'fondatori', 'fondatore')
            r = {'id': eid, 'nome': x['nome'], 'citta': testo(primo(x, 'citta', 'sede')), 'fondazione': data(fond) or '', 'fine': data(primo(x, 'fine', 'chiusura')) or '',
                 'fondatori': '; '.join(fondatori) if isinstance(fondatori, list) else testo(fondatori), 'nota': testo(x.get('nota')),
                 'discordanza': discordanza(x), 'verifica': verifica(x), 'stato': '', 'fonti': F.lista(*[v for k, v in x.items() if k.startswith('fonte')]),
                 'extra': ''}
            usati = {'id', 'nome', 'citta', 'sede', 'fondazione', 'anno', 'nascita', 'fine', 'chiusura', 'fondatori', 'fondatore', 'nota', 'discordanza', 'disaccordo', 'verifica'} | {k for k in x if k.startswith('fonte')}
            piu = {'fondazione_testo': fond} if fond and not data(fond) else {}
            if tab != 'etichette':
                piu['tabella_origine'] = tab
            if x.get('id') and eid != x['id']:
                piu['id_raccolta'] = x['id']
            r['extra'] = extra(x, usati, piu)
            r['stato'] = stato(r)
            if eid not in {e['id'] for e in T['etichette']}:
                T['etichette'].append(r)
        letti.add(tab)
    # --- uscite, classifiche, certificazioni
    usati_id = {}

    def uid(g, titolo, dt):
        base = f"{g}-{slug(titolo)}-{str(dt)[:4]}".strip('-')
        i, u = 2, base
        while u in usati_id:
            u, i = f'{base}-{i}', i + 1
        usati_id[u] = 1
        return u

    FORMATI = {'singoli': 'singolo', 'album': 'album', 'raccolte': 'raccolta', 'raccolte_uk': 'raccolta', 'singoli_altri': 'singolo', 'uscite': None, 'compilation': 'raccolta'}
    TIPO_F = {'ep': 'ep', 'raccolta': 'raccolta', 'compilation': 'raccolta', 'live': 'live', 'dal vivo': 'live', 'live (bootleg)': 'live', 'demo': 'demo',
              'album': 'album', 'studio': 'album', 'singolo': 'singolo'}
    for tab, formato_tab in FORMATI.items():
        for s in d.get(tab, []):
            album = formato_tab in ('album', 'raccolta')
            formato = TIPO_F.get(str(s.get('tipo', '')).lower()) or formato_tab or 'non_indicato'
            if formato in ('album', 'raccolta', 'live', 'ep', 'demo'):
                album = True
            titolo = s.get('a') or s['titolo']
            dt_raw = primo(s, 'uscita', 'anno', 'data')
            dt = data(dt_raw)
            fonti_riga = F.lista(*generiche(s))
            g_ref = primo(s, 'band', 'artista', 'gruppo') or ('Artisti vari' if tab == 'compilation' else None)
            g = atto(g_ref, fonti_riga)
            u = uid(g or 'x', titolo, dt or '')
            consumati = {'band', 'artista', 'gruppo', 'a', 'titolo', 'b', 'uscita', 'anno', 'data', 'etichetta', 'tipo', 'nota', 'discordanza', 'disaccordo', 'disaccordi',
                         'verifica', 'da_verificare', 'riaa_db', 'fonti_extra'} | {k for k in s if k.startswith('fonte') and k not in SPECIALI}
            piu = {}
            if dt is None:
                piu['data_testo'], dt = dt_raw, ''
            if isinstance(g_ref, list):
                piu['firme'] = g_ref
            elif g_ref and g and slug(g_ref) != g and g_ref != g:
                piu['firma'] = g_ref
            if formato_tab and tab not in ('singoli', 'album'):
                piu['tabella_origine'] = tab
            righe_cl = []
            # picchi
            picchi = {k: v for k, v in s.items() if k.startswith('picco_')}
            if isinstance(s.get('picchi'), dict):
                consumati.add('picchi')
                for k, v in s['picchi'].items():
                    picchi['picco_' + k] = v
            non_in = s.get('non_in_classifica') or []
            consumati.add('non_in_classifica')
            for k, v in picchi.items():
                lato = 'a'
                kk = k
                if k.endswith('_b'):
                    lato, kk = 'b', k[:-2]
                cl = chart(kk, album)
                if not cl:
                    continue  # varianti (picco_uk_2014, picco_us_max…): restano in extra
                if k in s:
                    consumati.add(k)
                fam = famiglia(cl)
                fonte_cl = [s.get(n) for n in FONTE_CL.get(cl.split('_')[0], ()) if isinstance(s.get(n), str)]
                confermato_fuori = (fam in ('uk', 'us') and fam in [str(x).lower() for x in non_in]) or (fam == 'uk' and any(URL.search(x) for x in fonte_cl)) \
                    or (fam == 'us' and lato == 'a' and s.get('fonte_picchi'))
                pv = intero(v)
                if v is None or v == '':
                    if not confermato_fuori:
                        continue
                    pv = ''
                elif pv is None:
                    piu['picco_testo_' + k] = v
                    continue
                f = F.lista(*fonte_cl) or F.lista(s.get('fonte')) or fonti_riga
                righe_cl.append({'uscita': u, 'classifica': cl, 'lato': lato, 'picco': pv, 'settimane': '', 'settimane_n1': '', 'ingresso': '',
                                 'nota': ' '.join(URL.sub('', x).strip(' ()') for x in fonte_cl if URL.sub('', x).strip(' ()')),
                                 'discordanza': '', 'verifica': '' if (not fonte_cl or any(URL.search(x) for x in fonte_cl)) else ' '.join(fonte_cl),
                                 'stato': '', 'fonti': f})
            # classifiche confermate fuori senza un campo picco
            for x in non_in:
                fam = str(x).lower()
                cl = {'uk': 'uk_album' if album else 'uk_singoli', 'us': 'us_album' if album else 'us_pop'}.get(fam)
                if cl and not any(r['classifica'] == cl and r['lato'] == 'a' for r in righe_cl):
                    righe_cl.append({'uscita': u, 'classifica': cl, 'lato': 'a', 'picco': '', 'settimane': '', 'settimane_n1': '', 'ingresso': '', 'nota': '',
                                     'discordanza': '', 'verifica': '', 'stato': '', 'fonti': F.lista(*[s.get(n) for n in FONTE_CL[fam] if isinstance(s.get(n), str)]) or fonti_riga})
                elif not cl:
                    piu.setdefault('non_in_classifica', []).append(x)
            # settimane, numeri uno, ingresso: sulla riga della classifica principale di quella famiglia
            for r in righe_cl:
                r['stato'] = stato(r)
                if r['lato'] != 'a':
                    continue
                fam = famiglia(r['classifica'])
                for n in SETT.get(r['classifica'] if r['classifica'] in SETT else fam, ()):
                    if n in s and intero(s[n]) not in (None, ''):
                        r['settimane'] = intero(s[n])
                        consumati.add(n)
                        break
                for n in N1.get(fam, ()):
                    if n in s and intero(s[n]) not in (None, ''):
                        r['settimane_n1'] = intero(s[n])
                        consumati.add(n)
                        break
                for n in INGR.get(fam, ()):
                    if n in s and data(s[n]):
                        r['ingresso'] = data(s[n])
                        consumati.add(n)
                        break
                if fam in FONTE_CL:
                    consumati.update(n for n in FONTE_CL[fam] if n in s)
                r['stato'] = stato(r)
            T['classifiche'] += righe_cl
            # certificazioni
            certs = []
            for n, ente in (('cert', None), ('certificazioni', None), ('altre_cert', None), ('certificazioni_altre', None), ('riaa', 'RIAA'), ('bpi', 'BPI')):
                v = s.get(n)
                if v in (None, '', 'None'):
                    if n in s:
                        consumati.add(n)
                    continue
                dc = data(s.get(f'{n}_data')) or ''
                f = fonti_riga
                if ente == 'RIAA' and (s.get('fonte_riaa') or s.get('verifica_riaa')):
                    f = F.lista(s.get('fonte_riaa'), s.get('verifica_riaa')) or fonti_riga
                    consumati |= {'fonte_riaa'} | ({'verifica_riaa'} if F.lista(s.get('verifica_riaa')) else set())
                if ente == 'BPI' and (s.get('fonte_bpi') or s.get('fonte_uk')):
                    f = F.lista(s.get('fonte_bpi') or s.get('fonte_uk'))
                    consumati.add('fonte_bpi' if s.get('fonte_bpi') else 'fonte_uk')
                r, resto = certificazioni(v, u, f, s.get('b'), ente, dc)
                if r:
                    consumati.add(n)
                    if dc:
                        consumati.add(f'{n}_data')
                    certs += r
                if resto:
                    consumati.add(n)
                    piu[n + '_non_letto' if r else n] = '; '.join(resto) if r else v
                    non_letti.append(f'{tab} {titolo}: {n} = {resto}')
            if isinstance(s.get('riaa_db'), dict):  # trap: il database RIAA con data
                r, _ = certificazioni(s['riaa_db'], u, F.lista(s['riaa_db'].get('fonte')), None, 'RIAA')
                if r:
                    certs = [c for c in certs if c['ente'] != 'RIAA'] + r
            T['certificazioni'] += certs
            r = {'id': u, 'gruppo': g or '', 'formato': formato, 'titolo': titolo, 'lato_b': testo(s.get('b')), 'data': dt,
                 'etichetta': testo(s.get('etichetta')), 'tipo': testo(s.get('tipo')),
                 'produttore': lista_testo(primo(s, 'produttore', 'produttori')), 'studio': lista_testo(primo(s, 'studio', 'studi')),
                 'registrazione': testo(primo(s, 'registrazione', 'registrato', 'registrata')), 'nota': testo(s.get('nota')),
                 'discordanza': discordanza(s), 'verifica': verifica(s), 'stato': '', 'fonti': fonti_riga, 'extra': ''}
            consumati |= {'produttore', 'produttori', 'studio', 'studi', 'registrazione', 'registrato', 'registrata'}
            consumati |= {n for n in ('verifica_uk', 'verifica_riaa', 'verifica_de') if isinstance(s.get(n), str) and URL.search(s[n])}
            if not isinstance(s.get('riaa_db'), dict) and s.get('riaa_db'):
                piu['riaa_db'] = s['riaa_db']
            # le fonti dedicate a un campo non usate da classifiche e certificazioni restano in extra come id
            for k, v in s.items():
                if k in SPECIALI and k not in consumati and F.lista(v):
                    piu[k] = F.lista(v)
                    consumati.add(k)
            r['extra'] = extra(s, consumati, piu)
            r['stato'] = stato(r)
            T['uscite'].append(r)
        letti.add(tab)
    # --- luoghi (e club)
    id_luogo = {}
    for tab in ('luoghi', 'club'):
        for l in d.get(tab, []):
            lat, lon = l.get('lat'), l.get('lon')
            prec = str(l.get('precisione') or '') + ' ' + str(l.get('coord_note') or '')
            if lat is None or lon is None:
                coord = 'mancanti'
            elif l.get('fonte_coord') or 'esatta' in prec or (genere == 'west-coast' and not l.get('precisione')):
                coord = 'da_fonte'
            else:
                coord = 'approssimate'
            f = F.lista(*[v for k, v in l.items() if k.startswith('fonte') and k != 'fonte_coord'])
            g = l.get('band') if isinstance(l.get('band'), str) else None
            dal = data(primo(l, 'dal', 'apertura'))
            lid = nuovo_id(l['id'])
            id_luogo[str(l['id'])] = lid
            r = {'id': lid, 'nome': l['nome'], 'tipo': testo(l.get('tipo') or ('club' if tab == 'club' else '')), 'indirizzo': testo(l.get('indirizzo')),
                 'citta': testo(l.get('citta')), 'anni': testo(l.get('anni')), 'lat': '' if lat is None else lat, 'lon': '' if lon is None else lon, 'coordinate': coord,
                 'fonte_coordinate': F.id(l.get('fonte_coord')) or (f.split(';')[0] if coord == 'da_fonte' and f else ''),
                 'dal': dal or '', 'gruppo': (atto(g, f, crea=False) or '') if g else '', 'nota': testo(l.get('nota')), 'discordanza': discordanza(l),
                 'verifica': verifica(l), 'stato': '', 'fonti': f, 'extra': ''}
            usati = {'id', 'nome', 'tipo', 'indirizzo', 'citta', 'anni', 'lat', 'lon', 'fonte_coord', 'nota', 'discordanza', 'disaccordo', 'verifica', 'precisione' if coord != 'approssimate' else ''} | {k for k in l if k.startswith('fonte')}
            if g:
                usati.add('band')
            if dal:
                usati |= {'dal'} if 'dal' in l else {'apertura'}
            piu = {'tabella_origine': tab} if tab != 'luoghi' else {}
            if lid != l['id']:
                piu['id_raccolta'] = l['id']
            r['extra'] = extra(l, usati, piu)
            r['stato'] = stato(r)
            T['luoghi'].append(r)
        letti.add(tab)
    id_luoghi = id_luogo
    # --- eventi
    for i, e in enumerate(d.get('eventi', []), 1):
        f = F.lista(*[v for k, v in e.items() if k.startswith('fonte')])
        g_ref = primo(e, 'band', 'artista', 'gruppo')
        dt = data(e.get('data'))
        piu = {}
        if dt is None:
            piu['data_testo'], dt = e.get('data'), ''
        if isinstance(g_ref, list) and len(g_ref) > 1:
            piu['gruppi'] = g_ref
        g = atto(g_ref, f, crea=False) or ''
        if g_ref and not g:
            piu['gruppo_testo'] = g_ref
        luogo = id_luoghi.get(e.get('luogo'), '') if isinstance(e.get('luogo'), str) else ''
        r = {'id': f'e{i:03d}', 'data': dt, 'tipo': testo(e.get('tipo')), 'testo': e.get('evento') or e.get('fatto'), 'gruppo': g,
             'luogo': luogo, 'citta': testo(e.get('citta')), 'nota': testo(e.get('nota')), 'discordanza': discordanza(e), 'verifica': verifica(e), 'stato': '', 'fonti': f, 'extra': ''}
        r['extra'] = extra(e, {'citta', 'data', 'tipo', 'evento', 'fatto', 'band', 'artista', 'gruppo', 'nota', 'discordanza', 'disaccordo', 'verifica'} | ({'luogo'} if luogo else set()) | {k for k in e if k.startswith('fonte')}, piu)
        r['stato'] = stato(r)
        T['eventi'].append(r)
    letti.add('eventi')
    # --- morti
    CAT = {'cancro': 'tumore', 'non_pubblica': 'non resa pubblica', 'alcol/fegato': 'alcol', 'violenta': 'violenza', 'violenza politica': 'violenza'}
    for tab, rel in (('morti', None), ('morti_altri', 'scena'), ('morti_contorno', 'scena'), ('morti_familiari', 'familiare'), ('lutti_vicini', 'familiare')):
        for m in d.get(tab) if isinstance(d.get(tab), list) else []:
            f = F.lista(*[v for k, v in m.items() if k.startswith('fonte')])
            nasc = data(primo(m, 'nascita', 'nato'))
            pid = persona(m['persona'], pid=m.get('id') if m.get('id') in persone else None, nascita=nasc or '',
                          ruolo_scena=testo(m.get('ruolo')) if rel != 'familiare' else testo(m.get('legame')), fonti=f)
            g_ref = primo(m, 'band', 'artista', 'gruppo')
            g = atto(g_ref, f, crea=False) or '' if g_ref else ''
            relazione = rel or ('membro' if g else 'scena')
            cat_o = m.get('categoria') or ''
            cat = CAT.get(cat_o, cat_o)
            dt = data(m.get('data'))
            piu = {}
            if cat != cat_o:
                piu['categoria_originale'] = cat_o
            if dt is None:
                piu['data_testo'], dt = m.get('data'), ''
            if isinstance(g_ref, list) and len(g_ref) > 1:
                piu['gruppi'] = g_ref
            if tab != 'morti':
                piu['tabella_origine'] = tab
            if g_ref and not g:
                piu['gruppo_testo'] = g_ref
            r = {'persona': pid, 'relazione': relazione, 'legame': testo(m.get('legame')), 'gruppo': g, 'data': dt,
                 'luogo': testo(m.get('luogo')), 'eta': intero(m.get('eta')) or '', 'causa': testo(m.get('causa')) or ('causa non resa pubblica' if cat == 'non resa pubblica' else ''), 'categoria': cat, 'nota': testo(m.get('nota')),
                 'discordanza': discordanza(m), 'verifica': verifica(m), 'stato': '', 'fonti': f, 'extra': ''}
            if m.get('eta') is not None and not intero(m.get('eta')):
                piu['eta'] = m['eta']
            r['extra'] = extra(m, {'eta', 'persona', 'id', 'band', 'artista', 'gruppo', 'legame', 'data', 'luogo', 'causa', 'categoria', 'nota', 'discordanza', 'disaccordo', 'disaccordi',
                                   'verifica', 'nascita' if nasc else '', 'nato' if nasc else '', 'ruolo'} | {k for k in m if k.startswith('fonte')}, piu)
            r['stato'] = stato(r)
            T['morti'].append(r)
        letti.add(tab)
    # grunge: morti dentro un oggetto con 'elenco'
    if isinstance(d.get('morti'), dict):
        pass
    # --- da fare
    nd = 0
    for t in (d.get('discordanze') or []) + (d.get('disaccordi') or []):
        nd += 1
        if isinstance(t, dict):
            corpo = t.get('valori') or t.get('dettaglio') or ''
            if isinstance(corpo, list):
                corpo = '; '.join(map(str, corpo))
            T['da_fare'].append({'id': f'd{nd:02d}', 'tipo': 'discordanza', 'testo': f"{t.get('tema', '')}: {corpo}".strip(': '), 'stato': 'aperto', 'fonti': F.lista(t.get('fonti'))})
        else:
            T['da_fare'].append({'id': f'd{nd:02d}', 'tipo': 'discordanza', 'testo': t, 'stato': 'aperto', 'fonti': ''})
    for i, t in enumerate(d.get('da_raccogliere', []), 1):
        T['da_fare'].append({'id': f'r{i:02d}', 'tipo': 'da_raccogliere', 'testo': t, 'stato': 'aperto', 'fonti': ''})
    letti |= {'discordanze', 'disaccordi', 'da_raccogliere', 'fonti'}
    # --- persone: id vecchi della scena in extra, per l'esportazione; stato
    for p in persone.values():
        if '_id_vecchio' in p:
            e = json.loads(p['extra']) if p['extra'] else {}
            e['id_storia'] = p.pop('_id_vecchio')[0]
            p['extra'] = json.dumps(e, ensure_ascii=False)
        p['stato'] = stato(p)
        if not p['fonti']:
            AVVISI.append(f'persona senza fonti: {p["nome"]}')
    T['persone'] = list(persone.values())
    T['fonti'] = F.righe

    # --- scrittura
    schema = json.loads((R / 'schema.json').read_text())
    out = R / 'generi' / genere
    out.mkdir(parents=True, exist_ok=True)
    for nome in schema['tabelle']:
        sc = schema['tabelle'][nome]['campi']
        with open(out / f'{nome}.csv', 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(sc), lineterminator='\n')
            w.writeheader()
            for r in T.get(nome, []):
                w.writerow({k: ('' if r.get(k) is None else r.get(k, '')) for k in sc})
    # genere.json: perimetro, note e fonti generali; altre.json: tabelle e serie non ancora nello schema
    gen = {'id': genere, **d.get('meta', {})}
    for k, v in d.items():
        if k == 'fonti' and isinstance(v, list):
            gen['fonti_generali'] = v
            continue
        if k == 'meta' or (isinstance(v, list) and k in letti):
            continue
        if isinstance(v, str) or k.startswith('fonti_') or k == 'genere':
            gen[k] = v
        else:
            altre[k] = v
    (out / 'genere.json').write_text(json.dumps(gen, ensure_ascii=False, indent=1) + '\n')
    p = out / 'altre.json'
    if altre:
        p.write_text(json.dumps(altre, ensure_ascii=False, indent=1) + '\n')
    elif p.exists():
        p.unlink()
    print(genere, {k: len(v) for k, v in T.items() if v}, '· altre:', list(altre) or '—')
    for x in non_letti:
        print('   non letto:', x)


if __name__ == '__main__':
    main(*sys.argv[1:])
