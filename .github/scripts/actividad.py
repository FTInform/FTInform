"""Dibuja la actividad anual de GitHub en ASCII, dentro de un SVG.

Uso: GITHUB_TOKEN=... python actividad.py <usuario> <salida.svg> [salida.json]
El JSON lo lee el portfolio (ftinform.vercel.app) para mostrar las mismas cifras.
Solo usa la biblioteca estandar.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape

CONSULTA = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
  }
}
"""
NIVELES = {
    "NONE": (".", "#3A3A44"),
    "FIRST_QUARTILE": ("-", "#8A5410"),
    "SECOND_QUARTILE": ("+", "#D98A0F"),
    "THIRD_QUARTILE": ("*", "#F59E0B"),
    "FOURTH_QUARTILE": ("#", "#FFC857"),
}
MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()
ANCHO, MARGEN = 1000, 40


def pedir(login):
    pedido = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": CONSULTA, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "actividad-ascii"},
    )
    with urllib.request.urlopen(pedido, timeout=30) as respuesta:
        datos = json.load(respuesta)
    if datos.get("errors"):
        raise SystemExit(f"GitHub respondio con error: {datos['errors']}")
    return datos["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def miles(n):
    return f"{n:,}".replace(",", ".")


def racha_mas_larga(dias):
    mejor = actual = 0
    for d in dias:
        actual = actual + 1 if d["contributionCount"] else 0
        mejor = max(mejor, actual)
    return mejor


def dibujar(login, cal):
    semanas = cal["weeks"]
    dias = [d for s in semanas for d in s["contributionDays"]]
    por_mes = {}
    for d in dias:
        por_mes[d["date"][:7]] = por_mes.get(d["date"][:7], 0) + d["contributionCount"]
    por_mes = dict(list(por_mes.items())[-12:])
    mejor = max(dias, key=lambda d: d["contributionCount"])
    activos = sum(1 for d in dias if d["contributionCount"])
    ahora = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))

    out = []

    def texto(x, y, s, color="#B4B4BE", tam=15, ancla="start", extra=""):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{tam}" text-anchor="{ancla}" {extra}>{escape(str(s))}</text>')

    def linea_ascii(y):
        texto(MARGEN, y, "-" * 102, "#3A3A44", 15, extra=f'textLength="{ANCHO - 2 * MARGEN}" lengthAdjust="spacing"')

    y = 44
    out.append(
        f'<text x="{MARGEN}" y="{y}" font-size="16"><tspan fill="#F59E0B">{escape(login.lower())}@github:~$</tspan>'
        '<tspan fill="#F4F1EA" dx="10">git log --since="1 year ago" --resumen</tspan></text>'
    )
    y = 96
    texto(MARGEN, y, miles(cal["totalContributions"]), "#FFC857", 44, extra='font-weight="700"')
    texto(MARGEN, y + 26, "contribuciones en los últimos 12 meses", "#F4F1EA", 16)
    fecha_mejor = dt.date.fromisoformat(mejor["date"])
    columnas = (
        (f"{activos}", "días con actividad"),
        (f"{racha_mas_larga(dias)} días", "racha más larga"),
        (f"{miles(mejor['contributionCount'])}", f"mejor día ({fecha_mejor.day} {MESES[fecha_mejor.month - 1]})"),
    )
    for i, (valor, rotulo) in enumerate(columnas):
        x = 470 + i * 167
        texto(x, y - 4, valor, "#F4F1EA", 24, extra='font-weight="700"')
        texto(x, y + 26, rotulo, "#8B8B96", 14)
    y = 150
    linea_ascii(y)

    # Calendario: una columna por semana, un caracter por dia
    x0, y0, paso, alto = MARGEN + 46, 200, (ANCHO - 2 * MARGEN - 46) / len(semanas), 20
    mes_previo, ultimo_x = None, -99
    for i, s in enumerate(semanas):
        mes = s["contributionDays"][0]["date"][5:7]
        x = x0 + i * paso
        if mes != mes_previo:
            sigue = i + 2 < len(semanas) and semanas[i + 2]["contributionDays"][0]["date"][5:7] == mes
            if x - ultimo_x > 34 and sigue:
                texto(f"{x:.1f}", y0 - 20, MESES[int(mes) - 1], "#8B8B96", 13)
                ultimo_x = x
            mes_previo = mes
        for d in s["contributionDays"]:
            signo, color = NIVELES[d["contributionLevel"]]
            texto(f"{x + paso / 2:.1f}", y0 + 6 + d["weekday"] * alto, signo, color, 18, "middle", 'font-weight="700"')
    for n, rotulo in ((1, "lun"), (3, "mié"), (5, "vie")):
        texto(MARGEN, y0 + 6 + n * alto, rotulo, "#8B8B96", 13)
    y = y0 + 7 * alto + 16
    x = ANCHO - MARGEN - 190
    texto(x, y, "menos", "#8B8B96", 13)
    for i, (signo, color) in enumerate(NIVELES.values()):
        texto(x + 58 + i * 16, y, signo, color, 16, "middle", 'font-weight="700"')
    texto(ANCHO - MARGEN, y, "más", "#8B8B96", 13, "end")
    y += 20
    linea_ascii(y)

    # Barras por mes
    tope = max(por_mes.values()) or 1
    largo = 60
    y += 32
    for clave, total in por_mes.items():
        anio, mes = clave.split("-")
        llenos = max(1, round(total / tope * largo)) if total else 0
        texto(MARGEN, y, f"{MESES[int(mes) - 1]} {anio}", "#B4B4BE", 15)
        texto(MARGEN + 92, y, "[", "#8B8B96", 15)
        ancho_barra = 700
        if llenos:
            texto(MARGEN + 106, y, "#" * llenos, "#F59E0B", 15, extra=f'textLength="{ancho_barra * llenos / largo:.1f}" lengthAdjust="spacing"')
        if llenos < largo:
            ini = MARGEN + 106 + ancho_barra * llenos / largo
            texto(f"{ini:.1f}", y, "." * (largo - llenos), "#3A3A44", 15, extra=f'textLength="{ancho_barra * (largo - llenos) / largo:.1f}" lengthAdjust="spacing"')
        texto(MARGEN + 812, y, "]", "#8B8B96", 15)
        texto(ANCHO - MARGEN, y, miles(total), "#F4F1EA", 15, "end", 'font-weight="700"')
        y += 24
    y += 16
    texto(MARGEN, y, f"> actualizado el {ahora:%d-%m-%Y} a las {ahora:%H:%M} (hora argentina), incluye repositorios privados", "#8B8B96", 13)
    alto_total = y + 26

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ANCHO} {alto_total}" width="{ANCHO}" height="{alto_total}" role="img" '
        f'aria-label="{miles(cal["totalContributions"])} contribuciones en los últimos 12 meses" '
        "font-family=\"'JetBrains Mono','Cascadia Code',Consolas,'SFMono-Regular',Menlo,'DejaVu Sans Mono',monospace\">"
        f'<rect x="1" y="1" width="{ANCHO - 2}" height="{alto_total - 2}" rx="12" fill="#0D0D10" stroke="#24242C" stroke-width="2"/>'
        + "".join(out)
        + "</svg>\n"
    )


def resumir(cal):
    dias = [d for s in cal["weeks"] for d in s["contributionDays"]]
    return {
        "total": cal["totalContributions"],
        "diasActivos": sum(1 for d in dias if d["contributionCount"]),
        "desde": dias[0]["date"],
        "hasta": dias[-1]["date"],
        "porDia": [d["contributionCount"] for d in dias],
        "actualizado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }


if __name__ == "__main__":
    usuario, salida = sys.argv[1:3]
    calendario = pedir(usuario)
    os.makedirs(os.path.dirname(salida) or ".", exist_ok=True)
    with open(salida, "w", encoding="utf-8") as archivo:
        archivo.write(dibujar(usuario, calendario))
    if len(sys.argv) > 3:
        with open(sys.argv[3], "w", encoding="utf-8") as archivo:
            json.dump(resumir(calendario), archivo, separators=(",", ":"))
