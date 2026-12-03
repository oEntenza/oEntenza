"""Atualiza a cena "Registro da jornada" (assets/jornada.svg) com as contribuições reais do GitHub.

Roda na automação .github/workflows/jornada.yml. Só usa a biblioteca padrão do Python.
O desenho fixo (mapa, janela, fontes) fica no modelo assets/jornada.svg; este script troca apenas
o trecho entre <!--DADOS--> e <!--/DADOS--> e grava o resultado no caminho passado como argumento
(a automação publica esse arquivo na branch "jornada", para não encher a main de commits diários).
"""
import json, os, sys, urllib.request
from datetime import date, datetime, timedelta, timezone

USUARIO = "oEntenza"
ARQUIVO = os.path.join(os.path.dirname(__file__), "..", "assets", "jornada.svg")
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
NIVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
CHAR = ["·", "+", "x", "#", "@"]
COR = ["#2e7a52", "#3a9a63", "#5fd08a", "#9ff5bd", "#eafff1"]
BR, CLARO, SOMBRA, SUAVE = "#f2fff6", "#9ff5bd", "#03180c", "#c9e8d4"

# ---------------------------------------------------------------- dados
def graphql(token, query, variaveis):
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": query, "variables": variaveis}).encode(),
                                 headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        resp = json.load(r)
    if "errors" in resp:
        raise RuntimeError(resp["errors"])
    return resp["data"]

def buscar_dias(token, usuario=USUARIO):
    """Devolve {data: (contribuições, nível 0-4)} desde a criação da conta."""
    criado = graphql(token, "query($l:String!){user(login:$l){createdAt}}", {"l": usuario})["user"]["createdAt"]
    ano0 = int(criado[:4]); hoje = datetime.now(timezone.utc)
    q = ("query($l:String!,$de:DateTime!,$ate:DateTime!){user(login:$l){contributionsCollection(from:$de,to:$ate)"
         "{contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}")
    dias = {}
    for ano in range(ano0, hoje.year + 1):
        de = f"{ano}-01-01T00:00:00Z"
        ate = hoje.strftime("%Y-%m-%dT%H:%M:%SZ") if ano == hoje.year else f"{ano}-12-31T23:59:59Z"
        cal = graphql(token, q, {"l": usuario, "de": de, "ate": ate})["user"]["contributionsCollection"]["contributionCalendar"]
        for semana in cal["weeks"]:
            for d in semana["contributionDays"]:
                dias[date.fromisoformat(d["date"])] = (d["contributionCount"], NIVEL.get(d["contributionLevel"], 0))
    return dias

def calcular(dias, hoje):
    ativos = sorted(d for d, (n, _) in dias.items() if n > 0 and d <= hoje)
    total = sum(n for d, (n, _) in dias.items() if d <= hoje)
    primeiro = ativos[0] if ativos else hoje
    maior, ini_maior, fim_maior = 0, None, None
    seq, ini = 0, None
    d = primeiro
    while d <= hoje:
        if dias.get(d, (0, 0))[0] > 0:
            seq += 1; ini = ini or d
            if seq > maior: maior, ini_maior, fim_maior = seq, ini, d
        else:
            seq, ini = 0, None
        d += timedelta(days=1)
    # sequência atual: conta até hoje; se hoje ainda não teve contribuição, conta até ontem
    atual, d = 0, hoje if dias.get(hoje, (0, 0))[0] > 0 else hoje - timedelta(days=1)
    while dias.get(d, (0, 0))[0] > 0:
        atual += 1; d -= timedelta(days=1)
    return {"total": total, "primeiro": primeiro, "atual": atual, "maior": maior,
            "ini_maior": ini_maior, "fim_maior": fim_maior}

# ---------------------------------------------------------------- desenho
def fmt(d):
    return f"{d.day} {MESES[d.month-1]}. {d.year}"

def periodo(a, b):
    if a == b: return fmt(a)
    if (a.year, a.month) == (b.year, b.month): return f"{a.day} a {fmt(b)}"
    if a.year == b.year: return f"{a.day} {MESES[a.month-1]}. a {fmt(b)}"
    return f"{fmt(a)} a {fmt(b)}"

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def texto(x, y, s, txt, fonte, cor=BR, anc="start", sombra=True):
    t = (f'<text x="{x}" y="{y}" font-size="{s}" class="ff-{fonte}" fill="{cor}" text-anchor="{anc}">{esc(txt)}</text>')
    if sombra:
        t = f'<text x="{x+2}" y="{y+2}" font-size="{s}" class="ff-{fonte}" fill="{SOMBRA}" text-anchor="{anc}">{esc(txt)}</text>' + t
    return t

def desenhar(dias, hoje, est):
    out = []
    caixas = [(202, "Contribuições", f"{est['total']}", f"desde {fmt(est['primeiro'])}"),
              (500, "Sequência atual", f"{est['atual']}", "dia seguido" if est["atual"] == 1 else "dias seguidos"),
              (798, "Maior sequência", f"{est['maior']}",
               periodo(est["ini_maior"], est["fim_maior"]) if est["ini_maior"] else "ainda por vir")]
    for cx, rot, num, sub in caixas:
        out.append(texto(cx, 100, 21, rot, "VT", CLARO, "middle"))
        out.append(texto(cx, 142, 26, num, "P2P", BR, "middle"))
        out.append(texto(cx, 166, 18, sub, "VT", SUAVE, "middle"))
    # mapa de exploração: 53 semanas, de domingo a sábado
    inicio = hoje - timedelta(days=(hoje.weekday() + 1) % 7) - timedelta(weeks=52)
    x0, passo, y0, linha = 74, 16.2, 262, 19
    mes_ant, ano_total, ultimo_rotulo = None, 0, -9
    for w in range(53):
        dom = inicio + timedelta(weeks=w)
        if dom.month != mes_ant:
            if w - ultimo_rotulo >= 3 and w < 51:
                out.append(texto(round(x0 + w * passo - 4), 238, 17, MESES[dom.month - 1], "VT", SUAVE, "start", sombra=False))
                ultimo_rotulo = w
            mes_ant = dom.month
        for d in range(7):
            dia = dom + timedelta(days=d)
            if dia > hoje:
                continue
            n, nv = dias.get(dia, (0, 0))
            ano_total += n
            cls = "ff-Mono hoje" if dia == hoje else "ff-Mono"
            out.append(f'<text x="{x0 + w*passo:.1f}" y="{y0 + d*linha}" font-size="15" class="{cls}" fill="{COR[nv]}" text-anchor="middle">{esc(CHAR[nv])}</text>')
    out.append(cobrinha(dias, hoje, inicio, x0, passo, y0, linha))
    legenda_x = 930
    out.append(texto(legenda_x - 158, 212, 17, "menos", "VT", SUAVE, "end", sombra=False))
    for i, ch in enumerate(CHAR):
        out.append(f'<text x="{legenda_x - 140 + i*24}" y="212" font-size="15" class="ff-Mono" fill="{COR[i]}" text-anchor="middle">{esc(ch)}</text>')
    out.append(texto(legenda_x, 212, 17, "mais", "VT", SUAVE, "end", sombra=False))
    out.append(texto(70, 410, 19, f"{ano_total} contribuições no último ano", "VT", BR))
    out.append(texto(930, 410, 17, f"atualizado em {fmt(hoje)}", "VT", SUAVE, "end", sombra=False))
    return "".join(out)

def cobrinha(dias, hoje, inicio, x0, passo, y0, linha, segundos_por_casa=0.11, tamanho=6):
    """Cobrinha em ASCII que entra pela esquerda, vai de commit em commit pelo mapa e come cada um."""
    alvos = []
    for w in range(53):
        for d in range(7):
            dia = inicio + timedelta(weeks=w, days=d)
            if dia <= hoje and dias.get(dia, (0, 0))[1] > 0:
                alvos.append((w, d, dia))
    # caminho em passos de uma casa: anda na linha até a coluna do alvo e depois sobe/desce até ele
    col, lin = -tamanho - 1, 3
    pontos, comidos = [(col, lin)], []
    for w, d, dia in alvos:
        while col != w:
            col += 1 if w > col else -1; pontos.append((col, lin))
        while lin != d:
            lin += 1 if d > lin else -1; pontos.append((col, lin))
        comidos.append((len(pontos) - 1, w, d, dia))
    for _ in range(53 - col + tamanho + 1):                   # sai pela direita
        col += 1; pontos.append((col, lin))
    xy = [(x0 + c * passo, y0 + l * linha - 5) for c, l in pontos]
    # tempo proporcional à distância, para a velocidade ficar constante
    dist = [0.0]
    for (a, b), (c, d_) in zip(xy, xy[1:]):
        dist.append(dist[-1] + abs(c - a) + abs(d_ - b))
    total = dist[-1] or 1
    T = (len(pontos) - 1) * segundos_por_casa
    caminho = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    out, css = [], []
    for i, (idx, w, d, dia) in enumerate(comidos):
        n, nv = dias[dia]
        p = 100 * dist[idx] / total
        x, y = xy[idx]
        # depois que a cabeça passa, uma "tampa" com o ponto vazio cobre a casa até o fim da volta
        css.append(f"@keyframes cm{i}{{0%,{p:.2f}%{{opacity:0}}{min(p + .05, 99.7):.2f}%,99.8%{{opacity:1}}100%{{opacity:0}}}}"
                   f".cm{i}{{opacity:0;animation:cm{i} {T:.2f}s linear infinite}}")
        out.append(f'<g class="cm{i}"><rect x="{x-7:.1f}" y="{y-9:.1f}" width="14" height="17" fill="#052a1b"/>'
                   f'<text x="{x:.1f}" y="{y+5:.1f}" font-size="15" class="ff-Mono" fill="{COR[0]}" text-anchor="middle">{esc(CHAR[0])}</text></g>')
    gomos = [("O", "#eafff1")] + [("o", "#9ff5bd")] * (tamanho - 2) + [(".", "#3ccf7a")]
    dt = T / (len(pontos) - 1)
    clip = '<clipPath id="trilha"><rect x="60" y="246" width="880" height="134"/></clipPath>'
    corpo = []
    for k in reversed(range(len(gomos))):
        ch, cor = gomos[k]
        corpo.append(f'<g><rect x="-7" y="-9" width="14" height="17" rx="3" fill="#031c11"/>'
                     f'<text x="0" y="6" font-size="21" class="ff-VT" fill="{cor}" text-anchor="middle">{ch}</text>'
                     f'<animateMotion dur="{T:.2f}s" begin="{-(T - k * dt) if k else 0:.2f}s" repeatCount="indefinite" path="{caminho}"/></g>')
    return f'<style>{"".join(css)}</style>{clip}' + "".join(out) + f'<g clip-path="url(#trilha)">{"".join(corpo)}</g>'

def aplicar(svg, dados_svg):
    a, b = svg.index("<!--DADOS-->") + len("<!--DADOS-->"), svg.index("<!--/DADOS-->")
    return svg[:a] + dados_svg + svg[b:]

def main():
    # JORNADA_TOKEN (token pessoal) inclui as contribuições privadas; sem ele, usa o token padrão da automação
    token = os.environ.get("JORNADA_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("Defina JORNADA_TOKEN ou GITHUB_TOKEN.")
    hoje = datetime.now(timezone(timedelta(hours=-3))).date()        # horário de Brasília
    dias = buscar_dias(token)
    est = calcular(dias, hoje)
    svg = open(os.path.abspath(ARQUIVO), encoding="utf-8").read()
    saida = sys.argv[1] if len(sys.argv) > 1 else "dist/jornada.svg"
    os.makedirs(os.path.dirname(os.path.abspath(saida)), exist_ok=True)
    open(saida, "w", encoding="utf-8").write(aplicar(svg, desenhar(dias, hoje, est)))
    print(f"total={est['total']} atual={est['atual']} maior={est['maior']}")

if __name__ == "__main__":
    main()
