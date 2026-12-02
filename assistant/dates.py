"""
Lecture de la date des soins dans une question, et texte applicable.

L'avenant n° 1 ne vaut que pour les soins réalisés à partir de sa date
d'application ; avant, les CG s'appliquent sans modification. La date des
soins décide donc du montant (ex. chambre particulière : 40 € ou 55 €).

Cette lecture est faite par du code (expressions régulières), pas par le
modèle de langage : c'est une règle fixe, qui doit donner toujours le même
résultat et pouvoir être testée.

Choix de prudence :
  - un mois sans année (« en septembre ») n'est pas complété par une année
    supposée : régime INCONNU, la réponse présente les deux cas ;
  - une durée (« il y a 2 mois », « depuis 18 mois ») n'est pas une date de
    soins et est ignorée ici.

Les dates de référence (entrée en vigueur des CG, application de l'avenant)
sont lues dans les documents par corpus.py, jamais écrites en dur.
"""

from __future__ import annotations

import calendar
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from enum import Enum

from .corpus import Corpus, get_corpus

# Mois sans accents : la question est normalisée avant la recherche
# (« août » et « aout », « décembre » et « decembre » sont reconnus).
MOIS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "decembre": 12,
}
NOMS_MOIS = ["", "janvier", "février", "mars", "avril", "mai", "juin", "juillet",
             "août", "septembre", "octobre", "novembre", "décembre"]

_M = "(" + "|".join(MOIS) + ")"          # un nom de mois
_J = r"(\d{1,2})(?:er)?"                  # un jour : « 15 », « 1er »
_A = r"(\d{4})"                           # une année

# Motifs, du plus précis au plus large. Chaque texte reconnu est ensuite
# masqué pour qu'un motif plus large ne le relise pas.
RE_ISO = re.compile(r"\b" + _A + r"-(\d{2})-(\d{2})\b")                 # 2026-09-15
RE_NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})/" + _A + r"\b")            # 15/09/2026
# « entre (le 3) mai (2026) et (le 10) septembre 2026 », « de mai à juillet 2026 »
RE_INTERVALLE = re.compile(
    r"\b(?:entre|de|du)\s+(?:le\s+)?(?:" + _J + r"\s+)?" + _M + r"(?:\s+" + _A + r")?"
    r"\s+(?:et|a|au)\s+(?:le\s+)?(?:" + _J + r"\s+)?" + _M + r"\s+" + _A + r"\b"
)
RE_JOUR = re.compile(r"\b" + _J + r"\s+" + _M + r"\s+" + _A + r"\b")    # 15 mars 2026
RE_MOIS_ANNEE = re.compile(r"\b" + _M + r"\s+" + _A + r"\b")           # mars 2026
RE_ANNEE = re.compile(r"\b(?:en|annee)\s+" + _A + r"\b")               # en 2026
RE_MOIS_SEUL = re.compile(r"\b" + _M + r"\b")                          # en septembre


class Regime(str, Enum):
    """Texte applicable aux soins de la question."""

    CG = "CG"                 # soins avant l'avenant : CG seules
    AVENANT = "AVENANT"       # soins à partir de l'avenant : CG modifiées
    MIXTE = "MIXTE"           # période à cheval sur la date de l'avenant
    INCONNU = "INCONNU"       # pas de date (ou mois sans année)
    ANTERIEUR = "ANTERIEUR"   # soins avant l'entrée en vigueur des CG


@dataclass(frozen=True)
class AnalyseDate:
    """Résultat de la lecture de date pour une question."""

    debut: date | None
    fin: date | None
    regime: Regime
    mois_sans_annee: bool     # un mois a été cité sans année
    explication: str          # phrase en français, pour le modèle et l'écran


# --------------------------------------------------------------------------
# Outils
# --------------------------------------------------------------------------

def _normaliser(texte: str) -> str:
    """Minuscules, sans accents, apostrophes unifiées."""
    texte = unicodedata.normalize("NFD", texte.lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return texte.replace("’", "'")


def _fin_du_mois(annee: int, mois: int) -> date:
    return date(annee, mois, calendar.monthrange(annee, mois)[1])


def _date_sure(annee: int, mois: int, jour: int) -> date | None:
    """Date valide et plausible, sinon None (ex. 31/02 ou 15/13)."""
    if not 1990 <= annee <= 2100:
        return None
    try:
        return date(annee, mois, jour)
    except ValueError:
        return None


def formater(d: date) -> str:
    """date(2026, 7, 1) -> « 1er juillet 2026 »."""
    jour = "1er" if d.day == 1 else str(d.day)
    return f"{jour} {NOMS_MOIS[d.month]} {d.year}"


# --------------------------------------------------------------------------
# Lecture de la période des soins
# --------------------------------------------------------------------------

def extraire_periode(question: str) -> tuple[list[tuple[date, date]], bool]:
    """Toutes les périodes (début, fin) citées dans la question, et un
    indicateur « mois cité sans année »."""
    texte = _normaliser(question)
    periodes: list[tuple[date, date]] = []

    def masquer(m: re.Match) -> None:
        # Remplace le texte reconnu par des espaces (mêmes positions).
        nonlocal texte
        texte = texte[: m.start()] + " " * (m.end() - m.start()) + texte[m.end():]

    for m in list(RE_ISO.finditer(texte)):
        a, mo, j = map(int, m.groups())
        if d := _date_sure(a, mo, j):
            periodes.append((d, d))
        masquer(m)

    for m in list(RE_NUM.finditer(texte)):
        j, mo, a = map(int, m.groups())
        if d := _date_sure(a, mo, j):
            periodes.append((d, d))
        masquer(m)

    for m in list(RE_INTERVALLE.finditer(texte)):
        j1, m1, a1, j2, m2, a2 = m.groups()
        a2 = int(a2)
        a1 = int(a1) if a1 else a2          # « entre septembre et novembre 2026 »
        debut = _date_sure(a1, MOIS[m1], int(j1) if j1 else 1)
        fin = (_date_sure(a2, MOIS[m2], int(j2)) if j2
               else _fin_du_mois(a2, MOIS[m2]) if 1990 <= a2 <= 2100 else None)
        if debut and fin and debut <= fin:
            periodes.append((debut, fin))
        masquer(m)

    for m in list(RE_JOUR.finditer(texte)):
        j, mo, a = m.groups()
        if d := _date_sure(int(a), MOIS[mo], int(j)):
            periodes.append((d, d))
        masquer(m)

    for m in list(RE_MOIS_ANNEE.finditer(texte)):
        mo, a = m.groups()
        if debut := _date_sure(int(a), MOIS[mo], 1):
            periodes.append((debut, _fin_du_mois(int(a), MOIS[mo])))
        masquer(m)

    for m in list(RE_ANNEE.finditer(texte)):
        if debut := _date_sure(int(m.group(1)), 1, 1):
            periodes.append((debut, date(debut.year, 12, 31)))
        masquer(m)

    # Ce qui reste : des mois sans année. On le signale, sans rien supposer.
    mois_sans_annee = bool(RE_MOIS_SEUL.search(texte))
    return periodes, mois_sans_annee


# --------------------------------------------------------------------------
# Texte applicable
# --------------------------------------------------------------------------

def analyser(question: str, corpus: Corpus | None = None) -> AnalyseDate:
    """Lit la période des soins et en déduit le régime applicable."""
    corpus = corpus or get_corpus()
    d_cg, d_av = corpus.date_cg, corpus.date_avenant
    periodes, mois_sans_annee = extraire_periode(question)

    if not periodes:
        if mois_sans_annee:
            explication = (
                "Mois des soins cité sans année : impossible de savoir si l'avenant "
                f"(soins à partir du {formater(d_av)}) s'applique. Présenter les deux cas "
                "et faire préciser l'année."
            )
        else:
            explication = (
                "Aucune date de soins dans la question. Si la réponse dépend de "
                f"l'avenant (soins à partir du {formater(d_av)}), présenter les deux cas."
            )
        return AnalyseDate(None, None, Regime.INCONNU, mois_sans_annee, explication)

    # Plusieurs dates citées : on considère la période qui les couvre toutes.
    debut = min(p[0] for p in periodes)
    fin = max(p[1] for p in periodes)
    periode = (f"le {formater(debut)}" if debut == fin
               else f"du {formater(debut)} au {formater(fin)}")

    if debut < d_cg:
        regime = Regime.ANTERIEUR
        explication = (
            f"Soins {periode} : au moins en partie antérieurs au {formater(d_cg)}, "
            "date d'entrée en vigueur des conditions générales. Les documents ne "
            "s'appliquent pas à des soins antérieurs."
        )
    elif fin < d_av:
        regime = Regime.CG
        explication = (
            f"Soins {periode} : antérieurs au {formater(d_av)}. Les conditions "
            "générales s'appliquent sans modification ; l'avenant ne s'applique pas."
        )
    elif debut >= d_av:
        regime = Regime.AVENANT
        explication = (
            f"Soins {periode} : à partir du {formater(d_av)}. L'avenant n° 1 "
            "s'applique (il remplace certains montants des conditions générales)."
        )
    else:
        regime = Regime.MIXTE
        explication = (
            f"Soins {periode} : la période commence avant le {formater(d_av)} et "
            "finit après. Les soins antérieurs relèvent des conditions générales "
            "seules, les soins postérieurs de l'avenant : distinguer les deux."
        )
    return AnalyseDate(debut, fin, regime, mois_sans_annee, explication)
