"""
Construit la base de vecteurs Chroma (une fois) à partir des documents.

Lancement :
    python manage.py indexer           # ne fait rien si l'index est à jour
    python manage.py indexer --force   # reconstruit dans tous les cas
"""

import time

from django.conf import settings
from django.core.management.base import BaseCommand

from assistant.index import construire_index, etat_index


class Command(BaseCommand):
    help = "Construit l'index Chroma des passages (plongements all-minilm)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="reconstruire même si l'index est à jour")

    def handle(self, *args, **options):
        debut = time.perf_counter()
        reconstruit = construire_index(force=options["force"])
        duree = time.perf_counter() - debut
        etat = etat_index()
        if reconstruit:
            self.stdout.write(self.style.SUCCESS(
                f"Index construit : {etat['elements']} passages, modèle {etat['modele']}, en {duree:.1f} s"
            ))
        else:
            self.stdout.write(f"Index déjà à jour : {etat['elements']} passages, modèle {etat['modele']}")
        self.stdout.write(f"Dossier : {settings.CHROMA_DIR}")
