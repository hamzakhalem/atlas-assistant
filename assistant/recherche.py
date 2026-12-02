"""
Recherche des passages pertinents dans la base de vecteurs Chroma.

Principe :
  - les vecteurs des 30 passages sont déjà dans Chroma (commande « indexer ») ;
  - pour une question, on calcule SON vecteur avec all-minilm (un seul appel
    court) et on demande à Chroma le classement des passages par distance
    cosinus ;
  - par défaut on renvoie TOUS les passages, du plus proche au moins proche
    (choix mesuré : all-minilm classe mal certains passages en français, ex.
    le forfait naissance au 16e rang pour la question des jumeaux. Avec
    30 passages, tout transmettre au modèle garantit que la bonne source est
    présente ; l'ordre met les plus pertinents en tête).
  - k permet de limiter le nombre de passages le jour où le corpus grandit.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import ollama
from .corpus import Passage, get_corpus
from .index import collection


@dataclass(frozen=True)
class Resultat:
    """Un passage trouvé et sa similarité cosinus avec la question (-1 à 1)."""

    passage: Passage
    score: float


def rechercher(question: str, k: int | None = None) -> list[Resultat]:
    """Passages classés du plus proche au moins proche de la question.

    k=None : tous les passages (comportement par défaut, voir plus haut).
    """
    corpus = get_corpus()
    col = collection()                       # reconstruit l'index si périmé
    n = col.count() if k is None else min(k, col.count())

    vecteur = ollama.embed([question])[0]
    r = col.query(query_embeddings=[vecteur], n_results=n, include=["distances"])

    resultats = []
    for source, distance in zip(r["ids"][0], r["distances"][0]):
        # Le texte qui fait foi vient du corpus, pas de Chroma.
        passage = corpus.par_source(source)
        if passage is None:
            # Impossible si l'empreinte est juste ; on refuse de deviner.
            raise RuntimeError(f"Passage {source} présent dans l'index mais absent du corpus")
        resultats.append(Resultat(passage, 1.0 - distance))
    return resultats
