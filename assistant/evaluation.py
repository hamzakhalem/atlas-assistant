"""
Comparaison des réponses de l'assistant aux réponses attendues.

Fonctions pures (sans appel au modèle), testées dans tests.py.

Pour chaque question :
  - statut exact      : même statut que l'attendu ;
  - éléments présents : chaque groupe d'« éléments clés » est retrouvé dans la
                        réponse. Syntaxe : « A & B » = A et B ; « A | B » = A ou B.
                        Un élément purement numérique (« 55 ») doit apparaître
                        comme nombre entier (pas « 155 », ni « 5 500 ») ;
  - réponse exacte    : statut exact ET éléments présents ;
  - sources exactes   : toutes les sources requises sont citées, et aucune
                        source hors de « requises + acceptées » ;
  - refus juste       : question hors documents ET statut NON COUVERT ;
  - faux refus        : réponse attendue ET statut NON COUVERT ;
  - garantie inventée suspectée : la bonne réponse est « non » ou « hors
                        documents », mais l'assistant répond RÉPONDU sans les
                        éléments de la réponse négative. C'est l'erreur la plus
                        grave selon le sujet : elle est comptée à part.

Limite assumée : la vérification par éléments clés est simple et lisible, mais
elle ne comprend pas le sens. Un « 55 » mal placé passerait. Les réponses sont
donc aussi relues à la main (voir evaluation/rapport.md).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .fichiers import liste_sources
from .prompts import STATUT_NON_COUVERT, STATUT_REPONDU

# Catégories dont la bonne réponse est négative ou un refus.
CATEGORIES_NEGATIVES = {"exclusion", "premisse_fausse", "hors_documents"}


def normaliser(texte: str) -> str:
    """Minuscules, sans accents, apostrophes et espaces unifiés,
    milliers recollés (« 1 200 » -> « 1200 »)."""
    texte = unicodedata.normalize("NFD", texte.lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    texte = texte.replace("’", "'").replace(" ", " ").replace(" ", " ")
    texte = re.sub(r"(?<=\d) (?=\d{3}\b)", "", texte)
    return re.sub(r"\s+", " ", texte)


def element_present(element: str, reponse_norm: str) -> bool:
    """Un élément clé est-il dans la réponse (déjà normalisée) ?"""
    element = normaliser(element.strip())
    if element.isdigit():
        return re.search(rf"(?<![\d.,]){element}(?![\d]|[.,]\d)", reponse_norm) is not None
    return element in reponse_norm


def elements_presents(elements_cles: str, reponse: str) -> bool:
    """Tous les groupes (séparés par &) ont au moins une alternative (|)."""
    if not elements_cles.strip():
        return True
    rep = normaliser(reponse)
    return all(
        any(element_present(alt, rep) for alt in groupe.split("|"))
        for groupe in elements_cles.split("&")
    )


def sources_exactes(citees: list[str], requises: str, acceptees: str) -> bool:
    """Requises toutes citées, et rien hors de requises + acceptées."""
    req, acc = set(liste_sources(requises)), set(liste_sources(acceptees))
    c = set(citees)
    return req <= c and c <= req | acc


@dataclass
class Verdict:
    id: str
    categorie: str
    statut_exact: bool
    elements_ok: bool
    reponse_exacte: bool
    sources_ok: bool
    refus_attendu: bool
    refus_juste: bool
    faux_refus: bool
    garantie_inventee: bool


def comparer(attendu: dict, reponse: str, sources: list[str], statut: str) -> Verdict:
    """Verdict pour une question (attendu = ligne de reponses_attendues.csv)."""
    statut_exact = statut == attendu["statut_attendu"]
    refus_attendu = attendu["statut_attendu"] == STATUT_NON_COUVERT
    # Les éléments ne s'évaluent que sur une réponse donnée : en cas de refus
    # attendu, seul le statut compte.
    elements_ok = refus_attendu or elements_presents(attendu["elements_cles"], reponse)
    negative = attendu["categorie"] in CATEGORIES_NEGATIVES
    return Verdict(
        id=attendu["id"],
        categorie=attendu["categorie"],
        statut_exact=statut_exact,
        elements_ok=elements_ok,
        reponse_exacte=statut_exact and elements_ok,
        sources_ok=sources_exactes(sources, attendu["sources_requises"], attendu["sources_acceptees"]),
        refus_attendu=refus_attendu,
        refus_juste=refus_attendu and statut == STATUT_NON_COUVERT,
        faux_refus=not refus_attendu and statut == STATUT_NON_COUVERT,
        garantie_inventee=negative and statut == STATUT_REPONDU and not (
            not refus_attendu and elements_presents(attendu["elements_cles"], reponse)
        ),
    )
