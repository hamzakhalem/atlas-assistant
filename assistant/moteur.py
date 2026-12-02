"""
Moteur de réponse : question -> réponse sourcée avec statut.

Étapes :
  1. date des soins (dates.py) -> régime applicable ; soins antérieurs aux CG :
     réponse directe par le code, sans modèle ;
  2. recherche (Chroma + all-minilm) -> les 30 passages classés ;
  3. préparation des passages selon la date : en régime CG, l'avenant est
     retiré ; en régime AVENANT, les articles modifiés sont signalés ;
  4. génération par qwen2.5, au format JSON imposé (prompts.py) ;
  5. garde-fous appliqués par le code sur la sortie du modèle :
       - sources limitées aux passages transmis ;
       - avenant ajouté / retiré selon la date ;
       - « RÉPONDU » sans source -> rétrogradé en « NON COUVERT » ;
       - montants absents des articles cités -> alerte pour le conseiller.

Le modèle rédige ; le code décide de tout ce qui peut l'être par une règle.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from . import ollama
from .corpus import Corpus, get_corpus
from .dates import AnalyseDate, Regime, analyser, formater
from .prompts import (MODELE_MESSAGE, STATUT_NON_COUVERT, STATUT_REPONDU, SYSTEME,
                      schema_reponse)
from .recherche import Resultat, rechercher

# Nombre de passages montrés au conseiller à l'écran (le modèle les reçoit tous).
PASSAGES_AFFICHES = 5

MESSAGE_SANS_SOURCE = (
    "Je ne trouve pas d'article des conditions générales ou de l'avenant qui "
    "permette de répondre à cette question."
)
MESSAGE_NON_COUVERT = (
    "Les conditions générales et l'avenant ne traitent pas de cette question : "
    "je ne peux pas y répondre à partir des documents. À vérifier auprès du service compétent."
)


@dataclass
class Reponse:
    """Tout ce que l'assistant renvoie pour une question."""

    question: str
    reponse: str
    sources: list[str]
    statut: str
    regime: str                              # CG, AVENANT, MIXTE, INCONNU, ANTERIEUR
    explication_date: str
    raisonnement: str = ""
    alertes: list[str] = field(default_factory=list)
    passages: list[Resultat] = field(default_factory=list)
    duree: float = 0.0
    erreur: bool = False                     # incident technique (Ollama…)


# --------------------------------------------------------------------------
# 3. Préparation des passages selon la date
# --------------------------------------------------------------------------

def preparer_passages(
    resultats: list[Resultat], analyse: AnalyseDate, corpus: Corpus
) -> tuple[str, list[str]]:
    """Texte des passages transmis au modèle et liste des sources autorisées.

    - Régime CG : les articles de l'avenant sont retirés ; le modèle ne voit
      même pas les nouveaux montants, il ne peut pas les confondre.
    - Autres régimes : un article des CG modifié par l'avenant est annoté,
      pour que le modèle sache quel texte prévaut à quelle date.
    """
    d_av = formater(corpus.date_avenant)
    blocs, autorisees = [], []
    for r in resultats:
        p = r.passage
        if analyse.regime == Regime.CG and p.doc == "Avenant":
            continue
        bloc = f"[{p.source}] ({p.titre})\n{p.texte}"
        if p.doc == "CG" and analyse.regime != Regime.CG:
            for modif in [x for x in corpus.passages if p.article in x.modifie]:
                if analyse.regime == Regime.AVENANT:
                    bloc += (f"\n>>> Pour ces soins, ce passage est MODIFIÉ par [{modif.source}] : "
                             "appliquer le montant de l'avenant.")
                else:
                    bloc += (f"\n>>> Modifié par [{modif.source}] pour les soins à partir du {d_av} ; "
                             "avant cette date, ce texte s'applique tel quel.")
        if p.doc == "Avenant":
            bloc += f"\n>>> Avenant applicable aux soins réalisés à partir du {d_av}."
        blocs.append(bloc)
        autorisees.append(p.source)
    return "\n\n".join(blocs), autorisees


# --------------------------------------------------------------------------
# 5. Garde-fous
# --------------------------------------------------------------------------

_RE_MILLIERS = re.compile(r"(?<=\d)[   ](?=\d{3}\b)")   # « 1 200 » -> « 1200 »
_RE_MONTANT = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:€|euros?\b|%)")
_RE_NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")


def _nombres(texte: str) -> set[str]:
    """Tous les nombres d'un texte, normalisés (« 1 200 » -> « 1200 »)."""
    texte = _RE_MILLIERS.sub("", texte)
    return {n.replace(",", ".") for n in _RE_NOMBRE.findall(texte)}


def _montants(texte: str) -> list[str]:
    """Montants et taux (suivis de €, euros ou %) d'un texte."""
    texte = _RE_MILLIERS.sub("", texte)
    return [m.replace(",", ".") for m in _RE_MONTANT.findall(texte)]


def appliquer_garde_fous(
    brut: dict, question: str, analyse: AnalyseDate, autorisees: list[str], corpus: Corpus
) -> tuple[str, list[str], str, list[str]]:
    """Vérifie et corrige la sortie du modèle.

    Renvoie (réponse, sources, statut, alertes). Fonction pure (sans appel
    au modèle) : elle est testée avec des sorties fabriquées.
    """
    alertes: list[str] = []
    reponse = str(brut.get("reponse", "")).strip()
    statut = brut.get("statut")
    if statut not in (STATUT_REPONDU, STATUT_NON_COUVERT):
        alertes.append(f"Statut inattendu du modèle ({statut!r}) : traité comme non couvert.")
        statut = STATUT_NON_COUVERT

    # Sources : dédoublonnées, limitées aux passages transmis.
    sources: list[str] = []
    for s in brut.get("sources", []) or []:
        if s in autorisees and s not in sources:
            sources.append(s)
        elif s not in autorisees:
            alertes.append(f"Source écartée (non transmise au modèle) : {s}")

    # Cohérence avec la date des soins.
    if analyse.regime == Regime.CG:
        retirees = [s for s in sources if s.startswith("Avenant")]
        if retirees:
            sources = [s for s in sources if s not in retirees]
            alertes.append(f"Soins antérieurs à l'avenant : source retirée ({', '.join(retirees)}).")
    else:
        # Article des CG modifié par l'avenant : l'avenant doit être cité.
        for s in list(sources):
            p = corpus.par_source(s)
            if p is None or p.doc != "CG":
                continue
            modifs = (corpus.avenants_applicables(p.article, analyse.debut)
                      if analyse.regime == Regime.AVENANT
                      else [x for x in corpus.passages if p.article in x.modifie])
            for m in modifs:
                if m.source not in sources:
                    sources.append(m.source)
                    alertes.append(f"{m.source} ajouté : il modifie {s}.")

    # Jamais de réponse affirmative sans source.
    if statut == STATUT_REPONDU and not sources:
        alertes.append("Réponse du modèle écartée : aucune source citée.")
        return MESSAGE_SANS_SOURCE, [], STATUT_NON_COUVERT, alertes

    # Non couvert : message fixe, sans source. Le texte du modèle n'est pas
    # repris : il a tendance à affirmer « non, le contrat ne comprend pas… »,
    # ce que les documents ne disent pas. Il reste visible dans le raisonnement.
    if statut == STATUT_NON_COUVERT:
        return MESSAGE_NON_COUVERT, [], STATUT_NON_COUVERT, alertes

    # Montants : chaque montant de la réponse doit figurer dans les articles
    # cités ou dans la question ; sinon c'est un calcul (ou une invention) à
    # vérifier par le conseiller. Alerte seulement : un calcul juste
    # (2 × 200 € = 400 €) ne doit pas être bloqué.
    connus = _nombres(question)
    for s in sources:
        connus |= _nombres(corpus.par_source(s).texte)
    for montant in _montants(reponse):
        if montant not in connus and float(montant) != 0:
            alertes.append(f"Montant {montant} absent des articles cités (calcul ?) : à vérifier.")

    if analyse.mois_sans_annee:
        alertes.append("Mois des soins sans année : faire préciser l'année au client.")
    return reponse, sources, statut, alertes


# --------------------------------------------------------------------------
# Point d'entrée
# --------------------------------------------------------------------------

def repondre(question: str) -> Reponse:
    """Répond à une question à partir des documents contractuels."""
    debut = time.perf_counter()
    question = question.strip()
    corpus = get_corpus()
    analyse = analyser(question, corpus)

    def fin(**champs) -> Reponse:
        return Reponse(question=question, regime=analyse.regime.value,
                       explication_date=analyse.explication,
                       duree=time.perf_counter() - debut, **champs)

    # 1. Soins antérieurs aux CG : règle fixe, pas besoin du modèle.
    if analyse.regime == Regime.ANTERIEUR:
        return fin(
            reponse=(f"Les conditions générales s'appliquent aux soins à partir du "
                     f"{formater(corpus.date_cg)}. Les documents ne permettent pas de "
                     "répondre pour des soins antérieurs."),
            sources=[], statut=STATUT_NON_COUVERT,
        )

    try:
        # 2. Recherche : tous les passages, classés.
        resultats = rechercher(question)
        # 3. Passages préparés selon la date.
        texte_passages, autorisees = preparer_passages(resultats, analyse, corpus)
        # 4. Génération.
        message = MODELE_MESSAGE.format(
            explication_date=analyse.explication, passages=texte_passages, question=question
        )
        brut = ollama.chat(SYSTEME, message, schema_reponse(autorisees))
    except ollama.OllamaIndisponible as e:
        return fin(reponse=f"Assistant indisponible : {e}", sources=[],
                   statut=STATUT_NON_COUVERT, erreur=True,
                   alertes=["Incident technique : aucune réponse ne doit être donnée au client."])

    # 5. Garde-fous.
    reponse, sources, statut, alertes = appliquer_garde_fous(
        brut, question, analyse, autorisees, corpus
    )
    return fin(
        reponse=reponse, sources=sources, statut=statut, alertes=alertes,
        raisonnement=str(brut.get("raisonnement", "")).strip(),
        passages=resultats[:PASSAGES_AFFICHES],
    )
