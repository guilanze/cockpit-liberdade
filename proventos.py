# Gera proventos.json para o Cockpit Liberdade: histórico de proventos por ação (dividendos,
# JCP e rendimentos) de cada empresa com liquidez, lido da página pública de proventos do
# Fundamentus. Usado no preço teto médio (média de 6 anos ÷ 6%) e no preço teto projetivo.
# Executado pela rotina .github/workflows/fundamentos.yml, depois de fundamentos.py.
import json, re, sys, time, datetime, urllib.request
from html.parser import HTMLParser

LIQ_MIN = 100_000          # liquidez média diária mínima (R$) para buscar o histórico
TIPOS = ("DIVIDENDO", "JRS CAP PROPRIO", "JUROS", "RENDIMENTO")   # entram na soma
HDR = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
       "Accept": "text/html,application/xhtml+xml", "Accept-Language": "pt-BR,pt;q=0.9"}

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

def num(v):
    v=(v or "").strip().replace(".","").replace(",",".")
    try: return float(v)
    except ValueError: return None

def baixar(tk):
    url=f"https://www.fundamentus.com.br/proventos.php?papel={tk}&tipo=2"
    for tent in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=30).read().decode("iso-8859-1", errors="replace")
        except Exception as e:
            time.sleep(2+3*tent); err=e
    raise err

def historico(tk, hoje):
    p=T(); p.feed(baixar(tk))
    if len(p.rows)<2: return None                       # sem proventos registrados
    head=[h.lower() for h in p.rows[0]]
    iD=next((i for i,h in enumerate(head) if h.startswith("data") and "pag" not in h), 0)
    iV=next((i for i,h in enumerate(head) if "valor" in h), 1)
    iT=next((i for i,h in enumerate(head) if "tipo" in h), 2)
    iQ=next((i for i,h in enumerate(head) if "quantas" in h), None)
    anos, u12, ini = {}, 0.0, None
    lim12=hoje-datetime.timedelta(days=365)
    for r in p.rows[1:]:
        if len(r)<=max(iD,iV,iT): continue
        if not any(t in r[iT].upper() for t in TIPOS): continue
        m=re.match(r"(\d{2})/(\d{2})/(\d{4})", r[iD])
        v=num(r[iV])
        if not m or v is None or v<=0: continue
        q=num(r[iQ]) if iQ is not None else 1
        v=v/(q if q and q>0 else 1)                        # valor por 1 ação
        d=datetime.date(int(m[3]),int(m[2]),int(m[1]))      # data-com
        anos[str(d.year)]=anos.get(str(d.year),0)+v
        if d>lim12: u12+=v
        ini=d.year if ini is None else min(ini,d.year)
    corte=hoje.year-7
    return {"a":{k:round(v,6) for k,v in sorted(anos.items()) if int(k)>=corte},"u12":round(u12,6),"ini":ini}

fund=json.load(open("fundamentos.json",encoding="utf-8"))["d"]
tks=sorted(t for t,v in fund.items() if v.get("liq",0)>=LIQ_MIN)
hoje=datetime.date.today()
out, falhas = {}, []
for i,tk in enumerate(tks):
    try:
        h=historico(tk, hoje)
        if h: out[tk]=h
    except Exception as e:
        falhas.append(f"{tk}: {e}")
    time.sleep(0.35)
print(f"{len(out)} empresas com proventos · {len(falhas)} falhas de {len(tks)}")
if falhas: print("\n".join(falhas[:15]))
if len(out)<len(tks)*0.5: sys.exit("Poucas empresas lidas — proventos.json mantido como estava.")
json.dump({"atualizado":datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "fonte":"Fundamentus (proventos.php) · por data-com","n":len(out),"d":out},
          open("proventos.json","w",encoding="utf-8"),ensure_ascii=False,separators=(",",":"))
