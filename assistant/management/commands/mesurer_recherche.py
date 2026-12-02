"""
Mesure de la recherche seule (sans génération).

Pour chaque question qui a une source attendue, on classe les 30 passages
par similarité avec la question et on regarde à quel rang arrive chaque
source requise. On en déduit le « rappel à k » : la part des questions dont
toutes les sources requises sont dans les k premiers passages.

C'est ce chiffre qui fixe k : si la bonne source n'est pas transmise au
modèle, il ne peut pas répondre juste, quelle que soit sa qualité.

Lancement : python manage.py mesurer_recherche
"""

from django.core.management.base import BaseCommand

from assistant.corpus import get_corpus
from assistant.fichiers import chemin_attendus, lire_csv, liste_sources
from assistant.recherche import rechercher

# 30 = tout le corpus : c'est le réglage retenu (voir assistant/recherche.py).
VALEURS_K = (3, 5, 8, 10, 30)


class Command(BaseCommand):
    help = "Mesure le rang des sources attendues dans la recherche (all-minilm)."

    def handle(self, *args, **options):
        nb_passages = len(get_corpus().passages)
        attendus = [a for a in lire_csv(chemin_attendus()) if a["sources_requises"]]

        # Pire rang des sources requises, par question : c'est lui qui
        # décide si la question est « trouvée » pour un k donné.
        pires_rangs = []
        self.stdout.write(f"{'id':>3}  {'source requise':<16} {'rang':>4}  premiers passages trouvés")
        for a in attendus:
            # Classement complet des passages (k = taille du corpus).
            classement = [r.passage.source for r in rechercher(a["question"], k=nb_passages)]
            rangs = []
            for source in liste_sources(a["sources_requises"]):
                rang = classement.index(source) + 1
                rangs.append(rang)
                self.stdout.write(
                    f"{a['id']:>3}  {source:<16} {rang:>4}  {', '.join(classement[:3])}"
                )
            pires_rangs.append(max(rangs))

        self.stdout.write("")
        self.stdout.write(f"Questions mesurées : {len(pires_rangs)} (les questions hors documents n'ont pas de source)")
        for k in VALEURS_K:
            trouves = sum(1 for r in pires_rangs if r <= k)
            self.stdout.write(
                f"Rappel à k={k:<2} : {trouves}/{len(pires_rangs)} = {trouves / len(pires_rangs):.0%}"
            )
        self.stdout.write(f"Pire rang observé : {max(pires_rangs)} sur {nb_passages}")
