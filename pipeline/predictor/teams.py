"""Team names across sources. football-data.co.uk spelling is canonical.

Schedule feeds spell names differently ("Athletic Club" v "Ath Bilbao"). Known traps are listed in ALIASES; the rest
are matched automatically with an optimal one-to-one assignment on name similarity, and the caller verifies the
mapping against fixtures already played before trusting it.
"""
import re
import unicodedata
from difflib import SequenceMatcher

import numpy as np
from scipy.optimize import linear_sum_assignment

# Other sources' spellings -> football-data.co.uk spelling (only where automatic matching is unsafe).
ALIASES = {
    "Man Utd": "Man United", "Manchester United": "Man United", "Manchester City": "Man City",
    "Spurs": "Tottenham", "Tottenham Hotspur": "Tottenham", "Nottingham Forest": "Nott'm Forest",
    "Wolverhampton Wanderers": "Wolves", "Queens Park Rangers": "QPR", "Sheffield Utd": "Sheffield United",
    "Atlético de Madrid": "Ath Madrid", "Athletic Club": "Ath Bilbao", "RC Deportivo": "La Coruna",
    "R. Racing Club": "Santander", "RCD Espanyol de Barcelona": "Espanol",
    "FC Bayern München": "Bayern Munich", "Borussia Mönchengladbach": "M'gladbach",
    "Paris Saint-Germain": "Paris SG", "Havre Athletic Club": "Le Havre", "Stade Lavallois MFC": "Laval",
    "AS Saint-Étienne": "St Etienne", "Internazionale": "Inter", "Heart of Midlothian": "Hearts",
    "Sporting CP": "Sp Lisbon", "Vitória SC": "Guimaraes", "SC Braga": "Sp Braga",
    "Istanbul Basaksehir": "Buyuksehyr",
}

SHORT = {
    "Arsenal": "ARS", "Aston Villa": "AVL", "Bournemouth": "BOU", "Brentford": "BRE", "Brighton": "BHA",
    "Burnley": "BUR", "Chelsea": "CHE", "Coventry": "COV", "Crystal Palace": "CRY", "Everton": "EVE",
    "Fulham": "FUL", "Hull": "HUL", "Ipswich": "IPS", "Leeds": "LEE", "Leicester": "LEI", "Liverpool": "LIV",
    "Luton": "LUT", "Man City": "MCI", "Man United": "MUN", "Newcastle": "NEW", "Nott'm Forest": "NFO",
    "Sheffield United": "SHU", "Southampton": "SOU", "Sunderland": "SUN", "Tottenham": "TOT",
    "West Ham": "WHU", "Wolves": "WOL", "Watford": "WAT", "Norwich": "NOR", "West Brom": "WBA",
    "Stoke": "STK", "Swansea": "SWA", "Cardiff": "CAR", "Huddersfield": "HUD", "Middlesbrough": "MID",
    "QPR": "QPR", "Wigan": "WIG", "Bolton": "BOL", "Blackburn": "BLB", "Blackpool": "BLP",
    "Birmingham": "BIR", "Portsmouth": "POR", "Reading": "REA", "Derby": "DER", "Charlton": "CHA",
    "Ath Madrid": "ATM", "Ath Bilbao": "ATH", "Real Madrid": "RMA", "Barcelona": "BAR", "Bayern Munich": "BAY",
    "Dortmund": "BVB", "M'gladbach": "BMG", "Paris SG": "PSG", "Inter": "INT", "Milan": "MIL", "Juventus": "JUV",
    "Sp Lisbon": "SCP", "Sp Braga": "BRA", "PSV Eindhoven": "PSV", "Ajax": "AJA", "Hearts": "HEA",
}


def canonical(name: str) -> str:
    name = str(name).strip()
    return ALIASES.get(name, name)


def slug(name: str) -> str:
    folded = unicodedata.normalize("NFKD", canonical(name)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", folded.lower().replace("'", "")).strip("-")


def short(name: str) -> str:
    name = canonical(name)
    if name in SHORT:
        return SHORT[name]
    letters = re.sub(r"[^A-Za-z]", "", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode())
    return letters[:3].upper()


def team_row(name: str) -> dict:
    name = canonical(name)
    return {"team_id": slug(name), "name": name, "short": short(name), "understat_name": None, "api_football_id": None}


_STOP = {"fc", "cf", "sc", "ac", "as", "rc", "ud", "cd", "sl", "cp", "club", "de", "del", "la", "the", "afc", "sv",
         "vfb", "tsg", "fsv", "rcd", "ogc", "losc", "us", "usl", "fco", "mfc", "sco", "co", "foot", "football", "r"}


def _tokens(name: str) -> list[str]:
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().replace("'", "")
    toks = [t for t in re.split(r"[^a-z0-9]+", folded) if t and not t.isdigit()]
    return [t for t in toks if t not in _STOP] or toks


def _token_score(a: list[str], b: list[str]) -> float:
    def best(t, others):
        return max((1.0 if o.startswith(t) or t.startswith(o) else SequenceMatcher(None, t, o).ratio()) for o in others)
    return sum(best(t, b) for t in a) / len(a)


def similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    whole = SequenceMatcher(None, " ".join(ta), " ".join(tb)).ratio()
    return max(whole, _token_score(ta, tb), _token_score(tb, ta))


def map_names(source: set[str], target: set[str]) -> dict[str, str]:
    """One-to-one mapping source name -> target (football-data) name maximising total similarity."""
    mapping = {s: canonical(s) for s in source if canonical(s) in target}
    rest_s = sorted(s for s in source if s not in mapping)
    rest_t = sorted(target - set(mapping.values()))
    if rest_s and rest_t:
        score = np.array([[similarity(s, t) for t in rest_t] for s in rest_s])
        rows, cols = linear_sum_assignment(-score)
        mapping.update({rest_s[r]: rest_t[c] for r, c in zip(rows, cols)})
    return mapping
