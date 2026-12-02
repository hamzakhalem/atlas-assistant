"""
Client minimal pour Ollama (modèles de langage servis en local).

C'est le seul point de contact entre le projet et les modèles :
  - embed()      : plongements (vecteurs de sens) avec all-minilm, pour la recherche ;
  - chat()       : génération avec qwen2.5, sortie JSON contrainte par un schéma ;
  - disponible() : vérifie qu'Ollama tourne, pour afficher une erreur claire.

On utilise urllib (bibliothèque standard) : aucune dépendance en plus.
L'adresse et les noms des modèles viennent de config/settings.py, eux-mêmes
surchargeables par variables d'environnement (OLLAMA_URL, LLM_MODEL, EMBED_MODEL).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from django.conf import settings

# Délais réseau (secondes). La génération sur CPU peut être lente :
# on laisse une marge large plutôt que de couper une réponse en cours.
TIMEOUT_PING = 3
TIMEOUT_EMBED = 60
TIMEOUT_CHAT = 300

# Paramètres de génération : déterministes pour que le banc soit reproductible
# (même question -> même réponse d'une exécution à l'autre).
#
# num_ctx : taille de la fenêtre de contexte. Par défaut Ollama la limite à
# quelques milliers de jetons et TRONQUE silencieusement le début du message
# au-delà. Consignes + 30 passages dépassent cette limite : on la fixe
# explicitement (qwen2.5 accepte jusqu'à 32 768).
OPTIONS_DETERMINISTES = {"temperature": 0, "seed": 42, "num_ctx": 8192}


class OllamaIndisponible(RuntimeError):
    """Ollama ne répond pas ou a renvoyé une erreur."""


def _post(chemin: str, donnees: dict, timeout: float) -> dict:
    """Envoie une requête POST JSON à Ollama et renvoie la réponse décodée."""
    url = settings.OLLAMA_URL.rstrip("/") + chemin
    corps = json.dumps(donnees).encode("utf-8")
    requete = urllib.request.Request(
        url, data=corps, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(requete, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        # Ollama renvoie le détail de l'erreur dans le corps (ex. modèle absent).
        detail = e.read().decode("utf-8", errors="replace")
        raise OllamaIndisponible(f"Ollama a répondu {e.code} sur {chemin} : {detail}") from e
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise OllamaIndisponible(
            f"Ollama injoignable à {settings.OLLAMA_URL} ({e}). "
            "Lancez Ollama, puis vérifiez les modèles avec « ollama ls »."
        ) from e


def disponible() -> bool:
    """Vrai si Ollama répond. Ne lève jamais d'exception."""
    try:
        with urllib.request.urlopen(
            settings.OLLAMA_URL.rstrip("/") + "/api/version", timeout=TIMEOUT_PING
        ) as r:
            return r.status == 200
    except Exception:
        return False


def embed(textes: list[str]) -> list[list[float]]:
    """Calcule un vecteur par texte avec le modèle de plongements.

    Un seul appel pour toute la liste : beaucoup plus rapide que texte par texte.
    """
    reponse = _post(
        "/api/embed",
        {"model": settings.EMBED_MODEL, "input": textes},
        TIMEOUT_EMBED,
    )
    vecteurs = reponse.get("embeddings")
    if not vecteurs or len(vecteurs) != len(textes):
        raise OllamaIndisponible("Réponse de plongements incomplète")
    return vecteurs


def chat(systeme: str, utilisateur: str, schema: dict | None = None) -> dict | str:
    """Interroge le modèle de langage.

    - systeme     : consignes permanentes (règles de l'assistant) ;
    - utilisateur : la question et les passages des documents ;
    - schema      : schéma JSON imposé à la sortie. Ollama contraint alors la
                    génération à produire un JSON conforme, que l'on décode.
                    Sans schéma, on renvoie le texte brut.
    """
    donnees = {
        "model": settings.LLM_MODEL,
        "messages": [
            {"role": "system", "content": systeme},
            {"role": "user", "content": utilisateur},
        ],
        "stream": False,
        "options": OPTIONS_DETERMINISTES,
    }
    if schema is not None:
        donnees["format"] = schema

    reponse = _post("/api/chat", donnees, TIMEOUT_CHAT)
    contenu = reponse.get("message", {}).get("content", "")
    if schema is None:
        return contenu
    try:
        return json.loads(contenu)
    except json.JSONDecodeError as e:
        # Ne devrait pas arriver avec un schéma, mais on ne devine jamais :
        # l'appelant décidera (en pratique : statut NON COUVERT, par prudence).
        raise OllamaIndisponible(f"Sortie JSON invalide du modèle : {contenu[:200]}") from e
