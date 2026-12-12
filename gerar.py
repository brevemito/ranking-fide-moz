# Ranking FIDE de Moçambique: descarrega a lista oficial da FIDE e gera ranking.json
import io, json, os, re, sys, urllib.request, zipfile
from datetime import datetime, timezone

URL = "https://ratings.fide.com/download/standard_rating_list.zip"
FED = "MOZ"
SAIDA = "ranking.json"
MESES = {"JAN": "Janeiro", "FEB": "Fevereiro", "MAR": "Março", "APR": "Abril", "MAY": "Maio", "JUN": "Junho",
         "JUL": "Julho", "AUG": "Agosto", "SEP": "Setembro", "OCT": "Outubro", "NOV": "Novembro", "DEC": "Dezembro"}
ACENTOS = {"Joao": "João", "Lourenco": "Lourenço", "Inacio": "Inácio", "Napoleao": "Napoleão", "Andre": "André",
           "Vania": "Vânia", "Antonio": "António", "Jose": "José", "Simao": "Simão", "Sebastiao": "Sebastião",
           "Conceicao": "Conceição", "Goncalves": "Gonçalves", "Ines": "Inês", "Lucia": "Lúcia", "Julio": "Júlio",
           "Cesar": "César", "Helio": "Hélio", "Fabio": "Fábio", "Claudio": "Cláudio", "Sergio": "Sérgio",
           "Mario": "Mário", "Marcio": "Márcio", "Vitor": "Vítor", "Ludovico": "Ludovico", "Estevao": "Estêvão",
           "Adriao": "Adrião", "Valerio": "Valério", "Nelia": "Nélia", "Celia": "Célia", "Leticia": "Letícia", "Remigio": "Remígio", "Ilidio": "Ilídio", "Mauricio": "Maurício", "Silverio": "Silvério", "Lidia": "Lídia", "Elidio": "Elídio", "Claudia": "Cláudia", "Flavio": "Flávio", "Placido": "Plácido", "Patricio": "Patrício", "Anibal": "Aníbal", "Esperanca": "Esperança", "Judencio": "Judêncio", "Moiseis": "Moiseis", "Ludmila": "Ludmila", "Ernesto": "Ernesto", "Lazaro": "Lázaro", "Anselmo": "Anselmo", "Tome": "Tomé", "Agostinho": "Agostinho"}

def nome_bonito(n):
    if "," not in n and re.match(r"^[A-Za-z'-]+\. ", n):
        n = n.replace(". ", ", ", 1)
    if "," in n:
        apelido, nomes = [p.strip() for p in n.split(",", 1)]
        n = (nomes + " " + apelido).strip()
    return " ".join(ACENTOS.get(p, p) for p in n.split())

def ler_lista(texto):
    linhas = texto.splitlines()
    cab = linhas[0]
    coluna = re.search(r"\b([A-Z]{3}\d\d)\b", cab).group(1)
    nomes = ["ID Number", "Name", "Fed", "Sex", "Tit", "WTit", "OTit", "FOA", coluna, "Gms", "K", "B-day", "Flag"]
    pos = [cab.index(c) for c in nomes] + [None]
    jog = []
    for l in linhas[1:]:
        if l[pos[2]:pos[3]].strip() != FED:
            continue
        r = {c: l[pos[i]:pos[i + 1]].strip() for i, c in enumerate(nomes)}
        jog.append({
            "id": r["ID Number"], "nome": nome_bonito(r["Name"]), "titulo": r["Tit"] or r["WTit"],
            "rating": int(r[coluna] or 0), "nasc": r["B-day"], "sexo": r["Sex"],
            "inactivo": "i" in r["Flag"], "jogos": int(r["Gms"] or 0)})
    return coluna, jog

MESES_EN = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
VERSAO = 2

def descarregar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ranking Brevemito)"})
    dados = urllib.request.urlopen(pedido, timeout=180).read()
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        nome = [n for n in z.namelist() if n.endswith(".txt")][0]
        return z.read(nome).decode("latin-1")

def lista_anterior(coluna):
    # ex.: DEC26 -> nov26 ; JAN27 -> dec26
    m = MESES_EN.index(coluna[:3].lower())
    ano = int(coluna[3:])
    if m == 0:
        m, ano = 12, ano - 1
    return "https://ratings.fide.com/download/standard_%s%02dfrl.zip" % (MESES_EN[m - 1], ano)

def main():
    if len(sys.argv) > 1:
        texto = descarregar_local(sys.argv[1])
    else:
        texto = descarregar(URL)
    coluna, jog = ler_lista(texto)

    velho = {}
    if os.path.exists(SAIDA):
        velho = json.load(open(SAIDA, encoding="utf-8"))
        if velho.get("lista") == coluna and velho.get("versao") == VERSAO:
            print("A lista", coluna, "já estava publicada. Nada a fazer.")
            return

    # ratings do mês anterior, para calcular a variação
    anterior = {}
    try:
        if len(sys.argv) > 2:
            _, jog_ant = ler_lista(descarregar_local(sys.argv[2]))
        else:
            _, jog_ant = ler_lista(descarregar(lista_anterior(coluna)))
        anterior = {j["id"]: j["rating"] for j in jog_ant}
    except Exception as erro:
        print("Aviso: não foi possível ler a lista anterior:", erro)
        if velho.get("lista") != coluna:
            anterior = velho.get("todos", {})

    for j in jog:
        ant = anterior.get(j["id"])
        j["variacao"] = (j["rating"] - ant) if ant else None

    activos = sorted([j for j in jog if not j["inactivo"] and j["rating"]], key=lambda j: -j["rating"])
    femininos = [j for j in activos if j["sexo"] == "F"]
    juniores_ano = int("20" + coluna[3:]) - 20
    juniores = [j for j in activos if j["nasc"].isdigit() and int(j["nasc"]) >= juniores_ano]
    subidas = sorted([j for j in activos if (j["variacao"] or 0) > 0], key=lambda j: -j["variacao"])

    campos = ("id", "nome", "titulo", "rating", "variacao", "nasc")
    def limpo(lista, n=None):
        return [{k: j[k] for k in campos} for j in (lista if n is None else lista[:n])]

    top10 = activos[:10]
    saida = {
        "versao": VERSAO,
        "lista": coluna,
        "lista_nome": MESES[coluna[:3]] + " de 20" + coluna[3:],
        "gerado": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "fonte": "FIDE, lista oficial de ratings de xadrez clássico",
        "total_activos": len(activos),
        "total_femininos": len(femininos),
        "total_titulados": len([j for j in activos if j["titulo"]]),
        "media_top10": round(sum(j["rating"] for j in top10) / max(len(top10), 1)),
        "juniores_desde": juniores_ano,
        "absoluto": limpo(activos, 10),
        "feminino": limpo(femininos, 5),
        "juniores": limpo(juniores, 5),
        "subidas": limpo(subidas, 5),
        "completo": [dict({k: j[k] for k in campos}, sexo=j["sexo"]) for j in activos],
        "todos": {j["id"]: j["rating"] for j in jog},
    }
    json.dump(saida, open(SAIDA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Publicado:", saida["lista_nome"], "|", len(activos), "jogadores activos")

def descarregar_local(caminho):
    with zipfile.ZipFile(caminho) as z:
        nome = [n for n in z.namelist() if n.endswith(".txt")][0]
        return z.read(nome).decode("latin-1")

if __name__ == "__main__":
    main()
