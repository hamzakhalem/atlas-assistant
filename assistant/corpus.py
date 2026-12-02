"""
Découpage des documents contractuels en passages citables.

Les conditions générales (CG) et l'avenant sont des fichiers Markdown. On les
découpe en « passages » : un passage par sous-article (4.4, 5.2…) ou, quand
l'article n'a pas de sous-articles, un passage pour l'article entier (art. 3,
art. 9…). Chaque passage porte sa référence de citation, au format exigé par
le sujet : « CG art. 4.4 » ou « Avenant art. 1 ».

On lit aussi dans les textes eux-mêmes (et non en dur dans le code) :
  - la date d'entrée en vigueur des CG (1er janvier 2026) ;
  - la date d'application de l'avenant (soins à partir du 1er juillet 2026) ;
  - les articles des CG que chaque article de l'avenant modifie (4.4, 5.2).

Ce module ne dépend d'aucun modèle de langage : c'est la base fiable sur
laquelle s'appuient la recherche, la génération et le banc d'évaluation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

CG_FILE = "CG_Atlas_Sante_Essentielle_v2026-01.md"
AVENANT_FILE = "Avenant_1_Atlas_Sante_Essentielle_2026-07.md"

# Mois en français, pour lire les dates écrites en toutes lettres.
MOIS = {
    "janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "août": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "décembre": 12,
}

# « ### Article 4 — Hospitalisation »
RE_ARTICLE = re.compile(r"^### Article (\d+) — (.+)$")
# « 4.4 Chambre particulière : … » (sous-article en début de ligne)
RE_SOUS_ARTICLE = re.compile(r"^(\d+\.\d+)\s+(.*)$")
# « 1er janvier 2026 », « 1er juillet 2026 », « 15 mars 2026 »
RE_DATE = re.compile(r"(\d{1,2})(?:er)? (" + "|".join(MOIS) + r") (\d{4})")
# Références à un sous-article des CG dans l'avenant : « l'article 4.4 »
RE_REF_ARTICLE = re.compile(r"article (\d+\.\d+)")


@dataclass(frozen=True)
class Passage:
    """Plus petite unité citable d'un document contractuel."""

    doc: str                    # "CG" ou "Avenant"
    article: str                # "4.4", "3", "1"…
    titre: str                  # titre de l'article parent (« Hospitalisation »)
    texte: str                  # texte exact du passage, sans reformulation
    en_vigueur_du: date         # date à partir de laquelle le passage s'applique
    modifie: tuple[str, ...] = ()  # avenant seulement : articles CG modifiés

    @property
    def source(self) -> str:
        """Référence au format demandé par le sujet."""
        return f"{self.doc} art. {self.article}"

    @property
    def texte_recherche(self) -> str:
        """Texte utilisé pour la recherche : le titre aide à retrouver
        un passage court (ex. « 7.4 Les implants… » sous « Dentaire »)."""
        return f"{self.titre}. {self.texte}"


@dataclass(frozen=True)
class Corpus:
    """Ensemble des passages des deux documents, avec les règles de date."""

    passages: tuple[Passage, ...]
    date_cg: date               # entrée en vigueur des CG
    date_avenant: date          # date d'application de l'avenant

    def par_source(self, source: str) -> Passage | None:
        """Retrouve un passage par sa référence (« CG art. 4.4 »)."""
        return next((p for p in self.passages if p.source == source), None)

    def articles_modifies(self) -> set[str]:
        """Articles des CG modifiés par l'avenant (ici 4.4 et 5.2)."""
        return {a for p in self.passages for a in p.modifie}

    def avenants_applicables(self, article_cg: str, date_soins: date | None) -> list[Passage]:
        """Articles de l'avenant qui modifient `article_cg` pour des soins
        réalisés à `date_soins`.

        Règle de l'avenant : seuls les soins réalisés à partir de sa date
        d'application sont concernés ; avant, les CG s'appliquent sans
        modification. Sans date de soins, on ne tranche pas ici : on renvoie
        les modifications pour que la réponse puisse présenter les deux cas.
        """
        modifs = [p for p in self.passages if article_cg in p.modifie]
        if date_soins is None:
            return modifs
        return [p for p in modifs if date_soins >= p.en_vigueur_du]


# --------------------------------------------------------------------------
# Lecture des fichiers
# --------------------------------------------------------------------------

def _lire_date(texte: str, contexte: str) -> date:
    """Première date écrite en toutes lettres trouvée dans `texte`.
    Lève une erreur explicite plutôt que de deviner une date."""
    m = RE_DATE.search(texte)
    if not m:
        raise ValueError(f"Date introuvable dans {contexte}")
    jour, mois, annee = m.groups()
    return date(int(annee), MOIS[mois], int(jour))


def _decouper(texte_md: str) -> list[tuple[str, str, str]]:
    """Découpe un document Markdown en (numéro, titre, texte).

    Un article avec sous-articles (4.1, 4.2…) donne un élément par
    sous-article ; un article sans sous-article donne un seul élément.
    Le texte placé avant le premier « ### Article » (titre, préambule)
    est ignoré ici : il est lu séparément pour les dates.
    """
    elements: list[tuple[str, str, str]] = []
    numero = titre = None
    intro: list[str] = []                        # lignes hors sous-article
    sous: list[tuple[str, list[str]]] = []      # [(« 4.4 », [lignes])]

    def cloturer() -> None:
        """Enregistre l'article en cours de lecture."""
        if numero is None:
            return
        if sous:
            # Un éventuel texte d'introduction est rattaché à l'article lui-même.
            if any(l.strip() for l in intro):
                elements.append((numero, titre, "\n".join(intro).strip()))
            for num, lignes in sous:
                elements.append((num, titre, "\n".join(lignes).strip()))
        else:
            elements.append((numero, titre, "\n".join(intro).strip()))

    for ligne in texte_md.splitlines():
        m_art = RE_ARTICLE.match(ligne)
        if m_art:
            cloturer()
            numero, titre = m_art.groups()
            intro, sous = [], []
            continue
        if numero is None:
            continue                             # préambule du document
        m_sous = RE_SOUS_ARTICLE.match(ligne)
        if m_sous:
            sous.append((m_sous.group(1), [ligne]))
        elif sous:
            sous[-1][1].append(ligne)            # suite du sous-article courant
        else:
            intro.append(ligne)
    cloturer()
    return elements


def charger_corpus(data_dir: Path | str | None = None) -> Corpus:
    """Lit les deux documents et construit le corpus.

    `data_dir` vaut par défaut `settings.DATA_DIR` ; il peut être passé
    explicitement pour les tests ou un usage hors Django.
    """
    if data_dir is None:
        from django.conf import settings
        data_dir = settings.DATA_DIR
    data_dir = Path(data_dir)

    cg_md = (data_dir / CG_FILE).read_text(encoding="utf-8")
    av_md = (data_dir / AVENANT_FILE).read_text(encoding="utf-8")

    # Les dates sont lues dans le préambule de chaque document.
    date_cg = _lire_date(cg_md.split("### Article")[0], "le préambule des CG")
    date_av = _lire_date(av_md.split("### Article")[0], "le préambule de l'avenant")

    passages = [
        Passage("CG", num, titre, texte, date_cg)
        for num, titre, texte in _decouper(cg_md)
    ]
    for num, titre, texte in _decouper(av_md):
        # dict.fromkeys : dédoublonne en gardant l'ordre (5.2 est cité 2 fois).
        modifie = tuple(dict.fromkeys(RE_REF_ARTICLE.findall(texte)))
        passages.append(Passage("Avenant", num, titre, texte, date_av, modifie))

    corpus = Corpus(tuple(passages), date_cg, date_av)
    _verifier(corpus)
    return corpus


def _verifier(corpus: Corpus) -> None:
    """Contrôles de cohérence : on préfère échouer au démarrage plutôt
    que répondre à un client à partir d'un document mal lu."""
    if not any(p.doc == "CG" for p in corpus.passages):
        raise ValueError("Aucun article lu dans les CG")
    if not any(p.doc == "Avenant" for p in corpus.passages):
        raise ValueError("Aucun article lu dans l'avenant")
    sources = [p.source for p in corpus.passages]
    if len(sources) != len(set(sources)):
        raise ValueError("Deux passages portent la même référence")
    for article in corpus.articles_modifies():
        if corpus.par_source(f"CG art. {article}") is None:
            raise ValueError(f"L'avenant modifie l'article {article}, absent des CG")


@lru_cache(maxsize=1)
def get_corpus() -> Corpus:
    """Corpus chargé une seule fois par processus (serveur ou commande)."""
    return charger_corpus()
