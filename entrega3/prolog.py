import re
import os
from pathlib import Path
from typing import List, Tuple, Optional

import pandas as pd


REQUIRED_COLUMNS = [
    "game_id", "game_date", "away_team", "home_team",
    "total_away_score", "total_home_score",
    "posteam", "play_type", "qtr", "touchdown",
    "field_goal_result", "extra_point_result",
]


def load_dataset(file_path: str = "NFL Play by Play 2009-2018 (v5).csv") -> pd.DataFrame:
    """
    Carga el CSV, valida columnas, normaliza campos clave y deriva 'season'.
    Mantiene el mismo significado de datos que tu versión original.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo: {file_path}")

    try:
        df = pd.read_csv(path, low_memory=False)
        print("Dataset cargado. Verificando columnas...")

        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            raise ValueError(f"Faltan columnas en el dataset: {missing}")

        # Fechas y temporada
        df["game_date"] = pd.to_datetime(df["game_date"], errors="coerce")
        df["season"] = df["game_date"].dt.year

        # Quarter a num (maneja 'OT' o strings raros -> NaN -> 0)
        df["qtr"] = pd.to_numeric(df["qtr"], errors="coerce").fillna(0).astype(int)

        # Normalizaciones suaves para evitar sorpresas
        for col in ["play_type", "field_goal_result", "extra_point_result", "posteam"]:
            if col in df.columns:
                df[col] = df[col].astype(str).str.strip().str.lower()

        return df
    except Exception as e:
        raise Exception(f"Error al cargar dataset: {e}")


def get_season_interactive() -> int:
    season = input("Ingrese la temporada a analizar (2009-2018): ").strip()
    valid = {str(y) for y in range(2009, 2019)}
    while season not in valid:
        print("Temporada inválida. Debe estar entre 2009 y 2018.")
        season = input("Ingrese la temporada a analizar (2009-2018): ").strip()
    return int(season)


def clean_atom(s: Optional[str]) -> str:
    """
    Limpia a un átomo de Prolog válido:
    - minúsculas
    - espacios/puntuación -> '_'
    - si es nulo -> 'unknown'
    """
    if s is None or pd.isna(s) or str(s).strip() == "" or str(s).lower() == "nan":
        return "unknown"
    s = str(s).lower()
    s = re.sub(r"[^\w]+", "_", s)          # no alfanum -> _
    s = re.sub(r"_+", "_", s).strip("_")   # colapsa múltiples _
    return s if s else "unknown"


def season_slice(df: pd.DataFrame, season: int) -> pd.DataFrame:
    """Filtra una vez por temporada y ordena para resultados deterministas."""
    sdf = df[df["season"] == season].copy()
    # Orden consistente: fecha, game_id
    sdf.sort_values(["game_date", "game_id"], inplace=True, kind="stable")
    return sdf


def extract_games(sdf: pd.DataFrame) -> List[str]:
    """
    Genera hechos game/4 sin bucles fila a fila.
    Formato: game('ID', 'YYYY-MM-DD', visitante, local).
    """
    game_cols = ["game_id", "game_date", "away_team", "home_team"]
    g = sdf[game_cols].drop_duplicates(subset=["game_id"], keep="first").copy()

    # Limpieza vectorizada
    g["away_atom"] = g["away_team"].map(clean_atom)
    g["home_atom"] = g["home_team"].map(clean_atom)
    g["date_str"] = g["game_date"].dt.strftime("%Y-%m-%d").fillna("unknown")

    facts = [
        f"game('{gid}', '{d}', {away}, {home})."
        for gid, d, away, home in zip(g["game_id"], g["date_str"], g["away_atom"], g["home_atom"])
    ]
    return facts


def extract_scoring_plays(sdf: pd.DataFrame) -> List[str]:
    """
    Jugadas de anotación:
      - run/pass con touchdown == 1
      - field_goal con result == made
      - extra_point con result == good
      - safety
    Formato: scoring_play('ID', Quarter, Equipo, Tipo).
    """
    # Máscara de anotación vectorizada
    touchdown_run   = (sdf["play_type"] == "run")  & (sdf["touchdown"] == 1)
    touchdown_pass  = (sdf["play_type"] == "pass") & (sdf["touchdown"] == 1)
    made_fg         = (sdf["play_type"] == "field_goal")  & (sdf["field_goal_result"] == "made")
    good_xp         = (sdf["play_type"] == "extra_point") & (sdf["extra_point_result"] == "good")
    safety_play     = (sdf["play_type"] == "safety")

    mask = touchdown_run | touchdown_pass | made_fg | good_xp | safety_play
    sp = sdf.loc[mask, ["game_id", "qtr", "posteam", "play_type"]].copy()

    sp["team_atom"] = sp["posteam"].map(clean_atom)
    sp["ptype_atom"] = sp["play_type"].str.replace(" ", "_")

    facts = [
        f"scoring_play('{gid}', {int(q)}, {team}, {ptype})."
        for gid, q, team, ptype in zip(sp["game_id"], sp["qtr"], sp["team_atom"], sp["ptype_atom"])
    ]
    return facts


def generate_score_facts(sdf: pd.DataFrame) -> List[str]:
    """
    Hechos game_score/3 agregados por partido.
    Formato: game_score('ID', PuntosVisitante, PuntosLocal).
    """
    cols = ["game_id", "total_away_score", "total_home_score"]
    sc = sdf[cols].drop_duplicates(subset=["game_id"], keep="first").copy()

    sc["away"] = pd.to_numeric(sc["total_away_score"], errors="coerce").fillna(0).astype(int)
    sc["home"] = pd.to_numeric(sc["total_home_score"], errors="coerce").fillna(0).astype(int)

    facts = [
        f"game_score('{gid}', {away}, {home})."
        for gid, away, home in zip(sc["game_id"], sc["away"], sc["home"])
    ]
    return facts


def generate_prolog_file(
    game_facts: List[str],
    scoring_facts: List[str],
    score_facts: List[str],
    filename: str = "nfl_facts.pl",
) -> str:
    """
    Escribe los tres bloques en orden, mismo contenido final que tu script.
    """
    path = Path(filename)
    with path.open("w", encoding="utf-8") as f:
        f.write("% Hechos generados automáticamente\n\n")

        f.write("% Partidos (game(ID, Fecha, Visitante, Local))\n")
        f.write("\n".join(game_facts))
        f.write("\n\n")

        f.write("% Jugadas de anotación (scoring_play(ID, Cuarto, Equipo, Tipo))\n")
        f.write("\n".join(scoring_facts))
        f.write("\n\n")

        f.write("% Puntuaciones (game_score(ID, PuntosVisitante, PuntosLocal))\n")
        f.write("\n".join(score_facts))
        f.write("\n")

    print(f"Archivo Prolog generado: {path.resolve()}")
    return str(path.resolve())


def generate_prolog_queries(queries_file: str = "nfl_queries.pl") -> str:
    """
    Mantiene tus mismas consultas, sólo con formato consistente.
    """
    queries = """% Consulta 1: Todos los equipos locales o visitantes que ganaron
equipos_ganadores :-
    findall(Team, (
        game(GameID, _, AwayTeam, HomeTeam),
        game_score(GameID, AwayScore, HomeScore),
        (AwayScore > HomeScore, Team = AwayTeam ;
         HomeScore > AwayScore, Team = HomeTeam)
    ), Winners),
    write('Equipos ganadores: '), write(Winners), nl.

% Consulta 2: Equipos que ganaron por más de X puntos
ganaron_por_mas_de(X) :-
    findall(Team, (
        game(GameID, _, AwayTeam, HomeTeam),
        game_score(GameID, AwayScore, HomeScore),
        (AwayScore > HomeScore, Diff is AwayScore - HomeScore, Diff > X, Team = AwayTeam ;
         HomeScore > AwayScore, Diff is HomeScore - AwayScore, Diff > X, Team = HomeTeam)
    ), Winners),
    write('Equipos que ganaron por más de '), write(X), write(' puntos: '), write(Winners), nl.

% Consulta 3: Partidos con anotaciones de tipo específico
partidos_con_anotacion(Tipo) :-
    findall(GameID, scoring_play(GameID, _, _, Tipo), Games),
    sort(Games, UniqueGames),
    write('Partidos con anotaciones tipo '), write(Tipo), write(': '), write(UniqueGames), nl.

% Consulta 4: Partidos con más de 1 field goal por equipo
partidos_con_multiples_field_goals :-
    findall(GameID, (
        game(GameID, _, AwayTeam, HomeTeam),
        findall(_, scoring_play(GameID, _, AwayTeam, field_goal), FGsAway),
        length(FGsAway, CountAway), CountAway > 1,
        findall(_, scoring_play(GameID, _, HomeTeam, field_goal), FGsHome),
        length(FGsHome, CountHome), CountHome > 1
    ), Games),
    write('Partidos con más de 1 field goal por equipo: '), write(Games), nl.

% Consulta 5: Partidos con safety
partidos_con_safety :-
    findall(GameID, scoring_play(GameID, _, _, safety), Games),
    write('Partidos con safety: '), write(Games), nl.

% Consulta 6: Ganadores en fecha específica
ganadores_en_fecha(Fecha) :-
    findall(Team, (
        game(GameID, Fecha, AwayTeam, HomeTeam),
        game_score(GameID, AwayScore, HomeScore),
        (AwayScore > HomeScore, Team = AwayTeam ;
         HomeScore > AwayScore, Team = HomeTeam)
    ), Winners),
    write('Ganadores en fecha '), write(Fecha), write(': '), write(Winners), nl.
"""
    path = Path(queries_file)
    with path.open("w", encoding="utf-8") as f:
        f.write(queries)

    print(f"Archivo de consultas Prolog generado: {path.resolve()}")
    return str(path.resolve())


def main(season_arg: Optional[int] = None, file_arg: Optional[str] = None) -> None:
    # Permite CLI opcional sin romper modo interactivo
    file_path = file_arg or "NFL Play by Play 2009-2018 (v5).csv"
    print(f"Cargando dataset: {file_path}")
    df = load_dataset(file_path)

    season = season_arg if season_arg is not None else get_season_interactive()
    if not (2009 <= int(season) <= 2018):
        raise ValueError("La temporada debe estar entre 2009 y 2018.")

    print(f"\nProcesando temporada {season}...")

    sdf = season_slice(df, int(season))

    # Generación de hechos (misma semántica, lógica interna optimizada)
    game_facts   = extract_games(sdf)
    scoring_facts = extract_scoring_plays(sdf)
    score_facts  = generate_score_facts(sdf)

    # Escritura de archivos
    generate_prolog_file(game_facts, scoring_facts, score_facts)
    generate_prolog_queries()

    # Instrucciones (idénticas)
    print("\n" + "=" * 50)
    print("INSTRUCCIONES PARA EJECUTAR CONSULTAS")
    print("=" * 50)
    print("\nPara ejecutar las consultas, siga estos pasos:")
    print("1. Instale SWI-Prolog: http://www.swi-prolog.org/Download.html")
    print("2. Abra una terminal en el directorio actual")
    print("3. Inicie SWI-Prolog: swipl")
    print("4. Cargue los hechos y consultas: ['nfl_facts.pl', 'nfl_queries.pl'].")
    print("\nEjemplos de consultas:")
    print("  ?- equipos_ganadores.")
    print("  ?- ganaron_por_mas_de(10).")
    print("  ?- partidos_con_anotacion(pass).")
    print("  ?- partidos_con_multiples_field_goals.")
    print("  ?- partidos_con_safety.")
    print("  ?- ganadores_en_fecha('2015-09-13').")


if __name__ == "__main__":
    # Soporta CLI opcional: python script.py --season 2015 --file "ruta.csv"
    import argparse

    parser = argparse.ArgumentParser(description="Genera hechos y consultas Prolog de la NFL (2009-2018).")
    parser.add_argument("--season", type=int, help="Temporada a analizar (2009-2018). Si no se indica, se pedirá por input.")
    parser.add_argument("--file", type=str, default=None, help="Ruta al CSV (por defecto: NFL Play by Play 2009-2018 (v5).csv)")

    args = parser.parse_args()
    main(season_arg=args.season, file_arg=args.file)
