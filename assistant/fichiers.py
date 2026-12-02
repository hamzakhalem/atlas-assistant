"""
Lecture des fichiers CSV du projet (questions, réponses attendues).

Convention des fichiers fournis : séparateur « ; », encodage UTF-8.
Les sources sont écrites « CG art. 4.4, Avenant art. 1 » (séparées par des virgules).
"""

from __future__ import annotations

import csv
from pathlib import Path

from django.conf import settings


def chemin_questions() -> Path:
    return settings.DATA_DIR / "questions_evaluation.csv"


def chemin_attendus() -> Path:
    return settings.BASE_DIR / "evaluation" / "reponses_attendues.csv"


def lire_csv(chemin: Path) -> list[dict[str, str]]:
    """Lit un CSV séparé par « ; ». `utf-8-sig` accepte aussi un fichier
    réenregistré par Excel (qui ajoute un BOM en tête)."""
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def liste_sources(champ: str) -> list[str]:
    """« CG art. 4.4, Avenant art. 1 » -> ["CG art. 4.4", "Avenant art. 1"]"""
    return [s.strip() for s in champ.split(",") if s.strip()]
