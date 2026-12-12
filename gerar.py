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
           "Adriao": "Adrião", "Valerio": "Valério", "Nelia": "Nélia", "Celia": "Célia", "Leticia": "Letícia", "Remigio": "Remígio", "Ilidio": "Ilídio", "Mauricio": "Maurício", "Silverio": "Silvério"}

def nome_bonito(n):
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

def main():
    if len(sys.argv) > 1:
        dados = open(sys.argv[1], "rb").read()
    else:
        pedido = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (ranking Brevemito)"})
        dados = urllib.request.urlopen(pedido, timeout=120).read()
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        nome = [n for n in z.namelist() if n.endswith(".txt")][0]
        texto = z.read(nome).decode("latin-1")
    coluna, jog = ler_lista(texto)

    anterior = {}
    if os.path.exists(SAIDA):
        velho = json.load(open(SAIDA, encoding="utf-8"))
        if velho.get("lista") == coluna:
            print("A lista", coluna, "já estava publicada. Nada a fazer.")
            return
        anterior = velho.get("todos", {})

    for j in jog:
        ant = anterior.get(j["id"])
        j["variacao"] = (j["rating"] - ant) if ant else None

    activos = sorted([j for j in jog if not j["inactivo"] and j["rating"]], key=lambda j: -j["rating"])
    femininos = [j for j in activos if j["sexo"] == "F"]
    juniores_ano = int("20" + coluna[3:]) - 20
    juniores = [j for j in activos if j["nasc"].isdigit() and int(j["nasc"]) >= juniores_ano]

    def limpo(lista, n):
        return [{k: j[k] for k in ("id", "nome", "titulo", "rating", "variacao", "nasc")} for j in lista[:n]]

    saida = {
        "lista": coluna,
        "lista_nome": MESES[coluna[:3]] + " de 20" + coluna[3:],
        "gerado": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "fonte": "FIDE, lista oficial de ratings de xadrez clássico",
        "total_activos": len(activos),
        "absoluto": limpo(activos, 10),
        "feminino": limpo(femininos, 5),
        "juniores": limpo(juniores, 5),
        "todos": {j["id"]: j["rating"] for j in jog},
    }
    json.dump(saida, open(SAIDA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Publicado:", saida["lista_nome"], "|", len(activos), "jogadores activos")

if __name__ == "__main__":
    main()
