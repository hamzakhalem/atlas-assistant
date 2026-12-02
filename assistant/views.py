"""
Interface du conseiller, façon messagerie (chatbot).

GET  /              : la page de conversation (+ les 20 questions en suggestions)
POST /api/question  : {"question": "..."} -> réponse sourcée en JSON

Chaque question est traitée SEULE, sans le contexte des messages précédents :
un montant d'une réponse antérieure ne peut pas contaminer la suivante.
Le texte d'origine de chaque article cité est renvoyé avec la réponse, pour
que le conseiller vérifie lui-même.
"""

import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from . import ollama
from .corpus import get_corpus
from .fichiers import chemin_questions, lire_csv
from .moteur import repondre

LONGUEUR_MAX = 1000   # une question de client, pas un document


def accueil(request):
    """Page de conversation."""
    return render(request, "assistant/chat.html", {
        "exemples": lire_csv(chemin_questions()),
        "ollama_ok": ollama.disponible(),
    })


@require_POST
def api_question(request):
    """Répond à une question ; renvoie tout ce que la page affiche."""
    try:
        question = str(json.loads(request.body or b"{}").get("question", "")).strip()
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({"erreur": "Requête invalide."}, status=400)
    if not question:
        return JsonResponse({"erreur": "Saisissez une question."}, status=400)
    if len(question) > LONGUEUR_MAX:
        return JsonResponse({"erreur": f"Question trop longue ({LONGUEUR_MAX} caractères au plus)."},
                            status=400)

    r = repondre(question)
    corpus = get_corpus()
    return JsonResponse({
        "reponse": r.reponse,
        "statut": r.statut,
        "sources": [
            {"ref": s, "titre": corpus.par_source(s).titre, "texte": corpus.par_source(s).texte}
            for s in r.sources
        ],
        "regime": r.regime,
        "explication_date": r.explication_date,
        "alertes": r.alertes,
        "raisonnement": r.raisonnement,
        "passages": [{"ref": p.passage.source, "score": round(p.score, 3)} for p in r.passages],
        "duree": round(r.duree, 1),
        "erreur_technique": r.erreur,
    })
