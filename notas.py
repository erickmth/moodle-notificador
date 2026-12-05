"""
Busca a nota final de cada disciplina no Moodle (AVA) e salva em notas.json,
agrupada por período (o período vem do nome da disciplina no Moodle,
ex.: "Química dos Materiais | 2026/2 | Gerencial | GRB.00007").
"""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from moodle import MoodleClient

BASE_DIR = Path(__file__).resolve().parent
NOTAS_FILE = BASE_DIR / "notas.json"

FUSO = timezone(timedelta(hours=-3))  # America/Sao_Paulo
SEM_PERIODO = "Outros"
PADRAO_PERIODO = re.compile(r"^\d{4}/\d+$")


def separar_nome(fullname):
    """'Química | 2026/2 | Gerencial | GRB.00007' -> ('Química', '2026/2')."""
    partes = [p.strip() for p in str(fullname or "").split("|")]
    nome = partes[0] or "Disciplina sem nome"
    periodo = next((p for p in partes[1:] if PADRAO_PERIODO.match(p)), None)
    return nome, periodo or SEM_PERIODO


def escolher_periodo_atual(periodos):
    """Semestre de hoje, se existir; senão o mais recente que já passou."""
    hoje = datetime.now(FUSO)
    atual = f"{hoje.year}/{1 if hoje.month <= 6 else 2}"
    validos = sorted(p for p in periodos if PADRAO_PERIODO.match(p))
    if atual in validos:
        return atual
    anteriores = [p for p in validos if p <= atual]
    if anteriores:
        return anteriores[-1]
    return validos[-1] if validos else (SEM_PERIODO if periodos else None)


def main():
    print()
    print("=" * 50)
    print(" NOTAS - MOODLE")
    print("=" * 50)

    usuario = os.getenv("MOODLE_USER")
    senha = os.getenv("MOODLE_PASSWORD")
    if not usuario or not senha:
        print("❌ MOODLE_USER / MOODLE_PASSWORD não configurados.")
        raise SystemExit(1)

    client = MoodleClient(username=usuario, password=senha)
    client.login()

    cursos = client.get_courses()
    print(f"📚 Disciplinas encontradas: {len(cursos)}")

    # Se não conseguir ler as notas, o erro interrompe aqui e o notas.json
    # anterior fica como está (em vez de virar uma lista só de "-").
    notas = client.get_course_grades()

    periodos = {}
    for curso in cursos:
        curso_id = curso.get("id")
        nome, periodo = separar_nome(curso.get("fullname") or curso.get("shortname"))
        periodos.setdefault(periodo, []).append({
            "curso_id": curso_id,
            "disciplina": nome,
            "nota": notas.get(int(curso_id)) if curso_id else None,
            "url": f"{MoodleClient.BASE_URL}/grade/report/user/index.php?id={curso_id}",
        })

    for lista in periodos.values():
        lista.sort(key=lambda d: d["disciplina"].lower())

    dados = {
        "atualizado_em": datetime.now(FUSO).isoformat(timespec="seconds"),
        "periodo_atual": escolher_periodo_atual(periodos),
        "periodos": dict(sorted(periodos.items(), reverse=True)),
    }

    with open(NOTAS_FILE, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)
        arquivo.write("\n")

    print()
    print(f"💾 {NOTAS_FILE.name} salvo. Período atual: {dados['periodo_atual']}")
    for periodo, lista in dados["periodos"].items():
        print(f"\n📚 {periodo}")
        for d in lista:
            print(f"   {d['nota'] or '-':>8}  {d['disciplina']}")


if __name__ == "__main__":
    main()
