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
            if nv > 0:
                continue                      # os bloquinhos com commit são desenhados pela cobrinha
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

def _caminho(inicio, destinos, corpo, cmin, cmax):
    """Busca em largura do bloquinho `inicio` até qualquer um de `destinos`, sem passar pelo corpo."""
    from collections import deque
    bloqueado = set(corpo)
    fila, veio = deque([inicio]), {inicio: None}
    while fila:
        atual = fila.popleft()
        if atual in destinos:
            passos = []
            while atual != inicio:
                passos.append(atual); atual = veio[atual]
            return passos[::-1]
        c, l = atual
        for dc, dl in ((1, 0), (0, 1), (0, -1), (-1, 0)):
            prox = (c + dc, l + dl)
            if cmin <= prox[0] <= cmax and 0 <= prox[1] <= 6 and prox not in veio and prox not in bloqueado:
                veio[prox] = atual; fila.append(prox)
    return None

def cobrinha(dias, hoje, inicio, x0, passo, y0, linha, segundos_por_casa=0.11, tamanho=6):
    """Cobrinha em ASCII: entra pela esquerda, vai de commit em commit sem nunca passar
    por cima do próprio corpo (como no jogo), come cada um e sai pela direita."""
    alvos = {}
    for w in range(53):
        for d in range(7):
            dia = inicio + timedelta(weeks=w, days=d)
            if dia <= hoje and dias.get(dia, (0, 0))[1] > 0:
                alvos[(w, d)] = dia
    cmin, cmax = -tamanho - 2, 53 + tamanho + 1
    corpo = [(-1 - k, 3) for k in range(tamanho)]                 # cabeça primeiro, fora do mapa
    pontos = list(reversed(corpo))                                # o caminho começa pela cauda
    comidos, faltam = [], dict(alvos)

    def andar(passos):
        for p in passos:
            corpo.insert(0, p); corpo.pop(); pontos.append(p)

    while faltam:
        # o corpo (menos a ponta da cauda, que sai do lugar no próximo passo) é obstáculo
        trecho = _caminho(corpo[0], set(faltam), corpo[:-1], cmin, cmax)
        if trecho is None:                                        # encurralada: segue o mais perto possível
            trecho = _caminho(corpo[0], set(faltam), corpo[1:2], cmin, cmax)
        andar(trecho)
        alvo = corpo[0]
        comidos.append((len(pontos) - 1, alvo, faltam.pop(alvo)))
    saida = {(cmax, l) for l in range(7)}
    andar(_caminho(corpo[0], saida, corpo[:-1], cmin, cmax) or [])
    andar([(corpo[0][0] + 1 + k, corpo[0][1]) for k in range(tamanho)])   # some de vez pela direita

    xy = [(x0 + c * passo, y0 + l * linha - 5) for c, l in pontos]
    N = len(xy) - 1
    T = N * segundos_por_casa
    # comprimento acumulado do caminho em cada bloquinho, para cada passo durar o mesmo tempo
    acum = [0.0]
    for (a, b), (c, d_) in zip(xy, xy[1:]):
        acum.append(acum[-1] + abs(c - a) + abs(d_ - b))
    total = acum[-1] or 1
    key_points = ";".join(f"{v/total:.5f}" for v in acum)
    key_times = ";".join(f"{i/N:.5f}" for i in range(N + 1))
    caminho = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    out, css = [], []
    for i, (idx, (w, d), dia) in enumerate(comidos):
        p = 100 * idx / N
        x, y = xy[idx]
        nv = dias[dia][1]
        # o commit aparece até a cabeça passar; depois fica só o ponto vazio até o fim da volta
        a1, a2 = f"{p:.2f}", f"{min(p + .05, 99.7):.2f}"
        css.append(f"@keyframes cv{i}{{0%,{a1}%{{opacity:1}}{a2}%,99.8%{{opacity:0}}100%{{opacity:1}}}}"
                   f"@keyframes cp{i}{{0%,{a1}%{{opacity:0}}{a2}%,99.8%{{opacity:1}}100%{{opacity:0}}}}"
                   f".cv{i}{{animation:cv{i} {T:.2f}s linear infinite}}.cp{i}{{opacity:0;animation:cp{i} {T:.2f}s linear infinite}}")
        hoje_cls = " hoje" if dia == hoje else ""
        out.append(f'<text x="{x:.1f}" y="{y+5:.1f}" font-size="15" class="ff-Mono cv{i}{hoje_cls}" fill="{COR[nv]}" text-anchor="middle">{esc(CHAR[nv])}</text>'
                   f'<text x="{x:.1f}" y="{y+5:.1f}" font-size="15" class="ff-Mono cp{i}" fill="{COR[0]}" text-anchor="middle">{esc(CHAR[0])}</text>')
    gomos = [("O", "#eafff1")] + [("o", "#9ff5bd")] * (tamanho - 2) + [(".", "#3ccf7a")]
    dt = T / N
    clip = '<clipPath id="trilha"><rect x="60" y="246" width="880" height="134"/></clipPath>'
    corpo_svg = []
    for k in reversed(range(len(gomos))):
        ch, cor = gomos[k]
        # o gomo k fica exatamente k bloquinhos atrás da cabeça
        corpo_svg.append(f'<g><rect x="-7" y="-9" width="14" height="17" rx="3" fill="#031c11"/>'
                         f'<text x="0" y="6" font-size="21" class="ff-VT" fill="{cor}" text-anchor="middle">{ch}</text>'
                         f'<animateMotion dur="{T:.2f}s" begin="{-(T - k * dt) if k else 0:.3f}s" repeatCount="indefinite" '
                         f'calcMode="linear" keyPoints="{key_points}" keyTimes="{key_times}" path="{caminho}"/></g>')
    return f'<style>{"".join(css)}</style>{clip}' + "".join(out) + f'<g clip-path="url(#trilha)">{"".join(corpo_svg)}</g>'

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
