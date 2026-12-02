"""
Banc d'évaluation : pose les 20 questions, écrit resultats.csv et mesure.

Lancement :
    python manage.py evaluer               # les 20 questions
    python manage.py evaluer --ids 1,2,12  # une sélection (mise au point)

Fichiers produits :
    resultats.csv                            livrable : id ; réponse ; sources ; statut
    evaluation/resultats_evaluation.csv      détail par question (verdicts, alertes, durée)
    evaluation/rapport.md                    taux, résultats par catégorie, tableau
"""

import csv
import time
from collections import defaultdict
from datetime import datetime

from django.conf import settings
from django.core.management.base import BaseCommand

from assistant.evaluation import comparer
from assistant.fichiers import chemin_attendus, chemin_questions, lire_csv
from assistant.moteur import repondre


def _taux(n: int, total: int) -> str:
    return f"{n}/{total} = {n / total:.0%}" if total else "n/a"


class Command(BaseCommand):
    help = "Évalue l'assistant sur les questions et écrit resultats.csv et le rapport."

    def add_arguments(self, parser):
        parser.add_argument("--ids", help="identifiants à évaluer, séparés par des virgules")

    def handle(self, *args, **options):
        questions = lire_csv(chemin_questions())
        attendus = {a["id"]: a for a in lire_csv(chemin_attendus())}
        if options["ids"]:
            choisis = {i.strip() for i in options["ids"].split(",")}
            questions = [q for q in questions if q["id"] in choisis]

        lignes, verdicts = [], []
        debut = time.perf_counter()
        for q in questions:
            r = repondre(q["question"])
            v = comparer(attendus[q["id"]], r.reponse, r.sources, r.statut)
            verdicts.append(v)
            lignes.append((q, r, v))
            marque = "OK " if v.reponse_exacte and v.sources_ok else "ERR"
            self.stdout.write(
                f"{marque} {q['id']:>2}  {r.statut:<30} réponse {'ok' if v.reponse_exacte else 'KO'}"
                f"  sources {'ok' if v.sources_ok else 'KO'}  ({r.duree:.1f} s)"
                + ("  ⚠ GARANTIE INVENTÉE ?" if v.garantie_inventee else "")
            )
        duree_totale = time.perf_counter() - debut

        if options["ids"]:
            # Sélection partielle : on affiche, mais on n'écrase pas les
            # livrables (resultats.csv doit contenir les 20 questions).
            self.stdout.write("Sélection partielle : resultats.csv et le rapport ne sont pas modifiés.")
            return

        self._ecrire_resultats(lignes)
        self._ecrire_detail(lignes)
        rapport = self._rapport(lignes, verdicts, duree_totale)
        (settings.BASE_DIR / "evaluation" / "rapport.md").write_text(rapport, encoding="utf-8")
        self.stdout.write("")
        self.stdout.write(rapport.split("## Résultats par catégorie")[0].strip())

    # ------------------------------------------------------------------

    def _ecrire_resultats(self, lignes):
        """Livrable demandé par le sujet : id, réponse, sources, statut."""
        with open(settings.BASE_DIR / "resultats.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["id", "reponse", "sources", "statut"])
            for q, r, _ in lignes:
                w.writerow([q["id"], r.reponse, ", ".join(r.sources), r.statut])

    def _ecrire_detail(self, lignes):
        with open(settings.BASE_DIR / "evaluation" / "resultats_evaluation.csv", "w",
                  encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["id", "categorie", "statut", "reponse", "sources", "reponse_exacte",
                        "sources_exactes", "refus_juste", "faux_refus", "garantie_inventee",
                        "regime_date", "alertes", "duree_s"])
            for q, r, v in lignes:
                w.writerow([q["id"], v.categorie, r.statut, r.reponse, ", ".join(r.sources),
                            int(v.reponse_exacte), int(v.sources_ok), int(v.refus_juste),
                            int(v.faux_refus), int(v.garantie_inventee), r.regime,
                            " | ".join(r.alertes), f"{r.duree:.1f}"])

    def _rapport(self, lignes, verdicts, duree_totale) -> str:
        n = len(verdicts)
        refus_attendus = [v for v in verdicts if v.refus_attendu]
        repondre_attendus = [v for v in verdicts if not v.refus_attendu]
        exactes = sum(v.reponse_exacte for v in verdicts)
        sources = sum(v.sources_ok for v in verdicts)
        refus_justes = sum(v.refus_juste for v in refus_attendus)
        faux_refus = sum(v.faux_refus for v in repondre_attendus)
        inventees = [v.id for v in verdicts if v.garantie_inventee]

        r = [
            "# Rapport du banc d'évaluation",
            "",
            f"Exécution : {datetime.now():%Y-%m-%d %H:%M} — modèles : "
            f"{settings.LLM_MODEL} (génération), {settings.EMBED_MODEL} (plongements)",
            "",
            "## Indicateurs",
            "",
            "| Indicateur | Résultat |",
            "|---|---|",
            f"| Réponses exactes | {_taux(exactes, n)} |",
            f"| Sources exactes | {_taux(sources, n)} |",
            f"| Refus justes (questions hors documents) | {_taux(refus_justes, len(refus_attendus))} |",
            f"| Faux refus (question couverte refusée) | {_taux(faux_refus, len(repondre_attendus))} |",
            f"| **Garanties inventées suspectées** | **{len(inventees)}**"
            + (f" (questions {', '.join(inventees)})" if inventees else "") + " |",
            f"| Temps moyen par question | {duree_totale / n:.1f} s |",
            "",
            "## Résultats par catégorie",
            "",
            "| Catégorie | Questions | Réponses exactes | Sources exactes |",
            "|---|---|---|---|",
        ]
        par_cat = defaultdict(list)
        for v in verdicts:
            par_cat[v.categorie].append(v)
        for cat, vs in sorted(par_cat.items()):
            r.append(f"| {cat} | {len(vs)} | {sum(v.reponse_exacte for v in vs)} "
                     f"| {sum(v.sources_ok for v in vs)} |")
        r += [
            "",
            "## Détail par question",
            "",
            "| id | Statut | Sources | Réponse | Sources | Réponse de l'assistant |",
            "|---|---|---|---|---|---|",
        ]
        for q, rep, v in lignes:
            texte = rep.reponse.replace("|", "/").replace("\n", " ")
            r.append(f"| {q['id']} | {rep.statut} | {', '.join(rep.sources) or '—'} "
                     f"| {'✅' if v.reponse_exacte else '❌'} | {'✅' if v.sources_ok else '❌'} "
                     f"| {texte} |")
        r += ["", "## Analyse des erreurs", "",
              "Voir `evaluation/analyse_erreurs.md` (rédigée à la main après relecture "
              "des réponses ; ce rapport-ci est régénéré à chaque exécution).", ""]
        return "\n".join(r)
