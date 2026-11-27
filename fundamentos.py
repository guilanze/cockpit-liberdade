# Gera fundamentos.json para o Cockpit Liberdade a partir da tabela pública do Fundamentus.
# Executado pela rotina .github/workflows/fundamentos.yml (GitHub Actions).
import json, re, sys, unicodedata, urllib.request, datetime
from html.parser import HTMLParser

URL = "https://www.fundamentus.com.br/resultado.php"
req = urllib.request.Request(URL, headers={
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml", "Accept-Language": "pt-BR,pt;q=0.9"})
raw = urllib.request.urlopen(req, timeout=60).read()
html = raw.decode("iso-8859-1", errors="replace")

class T(HTMLParser):
    def __init__(s):
        super().__init__(); s.rows=[]; s.cur=None; s.cell=None; s.inT=False
    def handle_starttag(s, tag, a):
        a=dict(a)
        if tag=="table" and a.get("id")=="resultado": s.inT=True
        if not s.inT: return
        if tag=="tr": s.cur=[]
        if tag in ("td","th") and s.cur is not None: s.cell=""
    def handle_endtag(s, tag):
        if not s.inT: return
        if tag in ("td","th") and s.cell is not None: s.cur.append(s.cell.strip()); s.cell=None
        if tag=="tr" and s.cur: s.rows.append(s.cur); s.cur=None
        if tag=="table": s.inT=False
    def handle_data(s, d):
        if s.cell is not None: s.cell+=d

p=T(); p.feed(html)
if len(p.rows)<2: sys.exit("Tabela não encontrada — a página do Fundamentus pode ter mudado.")
norm=lambda h: re.sub(r"[^a-z0-9]","",unicodedata.normalize("NFD",h).encode("ascii","ignore").decode().lower())
head=[norm(h) for h in p.rows[0]]
col={h:i for i,h in enumerate(head)}

def num(v):
    v=(v or "").strip().replace("%","").replace(".","").replace(",",".")
    try: return float(v)
    except ValueError: return None

CAMPOS={"cotacao":"px","pl":"pl","pvp":"pvp","psr":"psr","divyield":"dy","evebit":"evEbit","evebitda":"evEbitda",
        "mrgebit":"mrgEbit","mrgliq":"margLiq","liqcorr":"liqCorr","roic":"roic","roe":"roe",
        "liq2meses":"liq","patrimliq":"patrimLiq","divliqpatrim":"divPl","divbrutpatrim":"divPl","crescrec5a":"cagrReceita"}
faltam=[k for k in ("papel","pl","pvp","divyield","roe") if k not in col]
if faltam: sys.exit("Colunas não encontradas: "+", ".join(faltam)+" — cabeçalho: "+" | ".join(p.rows[0]))

dados={}
for r in p.rows[1:]:
    if len(r)<len(head): continue
    tk=r[col["papel"]].strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{4,6}\d{1,2}",tk): continue
    d={}
    for k,dst in CAMPOS.items():
        if k in col:
            v=num(r[col[k]])
            if v is not None and (v!=0 or dst=="dy"): d[dst]=round(v,4)   # 0 no Fundamentus = sem dado (ex.: bancos)
    if d.get("liq",0)<=0: continue          # sem negociação nos últimos 2 meses
    dados[tk]=d
if len(dados)<100: sys.exit(f"Só {len(dados)} empresas lidas — arquivo mantido como estava.")
out={"atualizado":datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
     "fonte":"Fundamentus (resultado.php)","n":len(dados),"d":dados}
json.dump(out,open("fundamentos.json","w",encoding="utf-8"),ensure_ascii=False,separators=(",",":"))
print(f"{len(dados)} empresas gravadas em fundamentos.json")
