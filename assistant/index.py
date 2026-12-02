"""
Base de vecteurs Chroma : construite une fois, réutilisée ensuite.

Contenu de la collection « atlas » : un élément par passage du corpus (30) :
  - id         : la référence de citation (« CG art. 4.4 ») ;
  - document   : titre + texte du passage ;
  - embedding  : vecteur calculé par all-minilm via Ollama (et non par le
                 modèle par défaut de Chroma : un seul modèle de plongements
                 dans tout le projet) ;
  - metadata   : document, article, date d'effet, articles modifiés.

La collection porte une « empreinte » : hachage des deux documents, nom du
modèle de plongements et version du découpage. Si l'une de ces trois choses
change, l'index est périmé et il est reconstruit : on ne répond jamais à
partir d'un index qui ne correspond plus aux documents.

Le texte qui fait foi reste celui du corpus (corpus.py) : Chroma sert à
classer les passages, les réponses citent toujours le texte d'origine.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache

import chromadb
from chromadb.config import Settings as ChromaSettings
from django.conf import settings

from . import ollama
from .corpus import AVENANT_FILE, CG_FILE, get_corpus

# À incrémenter si la façon de découper les documents change (corpus.py) :
# les identifiants et textes indexés ne seraient plus les mêmes.
VERSION_DECOUPAGE = "1"


@lru_cache(maxsize=1)
def _client() -> chromadb.ClientAPI:
    """Client Chroma persistant (fichiers dans CHROMA_DIR).
    Télémétrie désactivée : rien ne doit sortir de la machine."""
    return chromadb.PersistentClient(
        path=str(settings.CHROMA_DIR),
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def empreinte() -> str:
    """Empreinte de ce qui détermine le contenu de l'index."""
    h = hashlib.sha256()
    for nom in (CG_FILE, AVENANT_FILE):
        h.update((settings.DATA_DIR / nom).read_bytes())
    h.update(settings.EMBED_MODEL.encode("utf-8"))
    h.update(VERSION_DECOUPAGE.encode("utf-8"))
    return h.hexdigest()


def _collection_existante():
    """La collection si elle existe, sinon None."""
    try:
        return _client().get_collection(settings.CHROMA_COLLECTION)
    except Exception:
        # Chroma lève une erreur dont le type varie selon les versions
        # quand la collection n'existe pas.
        return None


def etat_index() -> dict:
    """Résumé de l'index, pour la commande « indexer » et l'interface."""
    col = _collection_existante()
    if col is None:
        return {"existe": False, "a_jour": False, "elements": 0}
    meta = col.metadata or {}
    return {
        "existe": True,
        "a_jour": meta.get("empreinte") == empreinte(),
        "elements": col.count(),
        "modele": meta.get("embed_model"),
    }


def construire_index(force: bool = False) -> bool:
    """Construit l'index s'il est absent ou périmé (ou si force=True).

    Renvoie True si l'index a été (re)construit, False s'il était à jour.
    """
    if not force and etat_index()["a_jour"]:
        return False

    corpus = get_corpus()
    passages = corpus.passages
    # Un seul appel à all-minilm pour les 30 passages.
    vecteurs = ollama.embed([p.texte_recherche for p in passages])

    # On repart d'une collection vide : plus simple et plus sûr qu'une mise
    # à jour partielle pour 30 éléments.
    client = _client()
    if _collection_existante() is not None:
        client.delete_collection(settings.CHROMA_COLLECTION)
    col = client.create_collection(
        name=settings.CHROMA_COLLECTION,
        # Distance cosinus : distance = 1 - similarité cosinus.
        configuration={"hnsw": {"space": "cosine"}},
        metadata={
            "empreinte": empreinte(),
            "embed_model": settings.EMBED_MODEL,
            "version_decoupage": VERSION_DECOUPAGE,
        },
    )
    col.add(
        ids=[p.source for p in passages],
        documents=[p.texte_recherche for p in passages],
        embeddings=vecteurs,
        metadatas=[
            {
                "doc": p.doc,
                "article": p.article,
                "titre": p.titre,
                "en_vigueur_du": p.en_vigueur_du.isoformat(),
                "modifie": ",".join(p.modifie),   # Chroma : valeurs simples seulement
            }
            for p in passages
        ],
    )
    return True


def collection():
    """Collection prête à interroger : reconstruite au besoin.

    La vérification de l'empreinte (lecture de deux petits fichiers) est
    faite à chaque appel : si un document est modifié pendant que le
    serveur tourne, l'index suit.
    """
    construire_index()
    return _client().get_collection(settings.CHROMA_COLLECTION)
