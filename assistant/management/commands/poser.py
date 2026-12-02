"""
Pose une question à l'assistant depuis le terminal.

Lancement :
    python manage.py poser "Les implants dentaires sont-ils remboursés ?"
    python manage.py poser "…" --raisonnement   # affiche aussi le raisonnement du modèle
"""

from django.core.management.base import BaseCommand

from assistant.moteur import repondre


class Command(BaseCommand):
    help = "Pose une question à l'assistant et affiche la réponse sourcée."

    def add_arguments(self, parser):
        parser.add_argument("question")
        parser.add_argument("--raisonnement", action="store_true", help="afficher le raisonnement du modèle")

    def handle(self, *args, **options):
        r = repondre(options["question"])
        style = self.style.SUCCESS if r.statut == "RÉPONDU" else self.style.WARNING
        self.stdout.write(style(f"[{r.statut}]"))
        self.stdout.write(r.reponse)
        self.stdout.write(f"Sources : {', '.join(r.sources) or '(aucune)'}")
        self.stdout.write(f"Date    : {r.regime} - {r.explication_date}")
        for a in r.alertes:
            self.stdout.write(self.style.WARNING(f"Alerte  : {a}"))
        if options["raisonnement"] and r.raisonnement:
            self.stdout.write(f"Raisonnement : {r.raisonnement}")
        self.stdout.write(f"({r.duree:.1f} s)")
