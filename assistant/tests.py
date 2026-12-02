"""
Tests du découpage des documents (assistant/corpus.py).

Lancement : python manage.py test assistant
"""

from datetime import date

from django.test import SimpleTestCase

from .corpus import charger_corpus
from .fichiers import chemin_attendus, chemin_questions, lire_csv, liste_sources

STATUTS = {"RÉPONDU", "NON COUVERT PAR LES DOCUMENTS"}


class CorpusTests(SimpleTestCase):
    """Vérifie que les documents sont découpés et datés correctement."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.corpus = charger_corpus()

    def test_dates_lues_dans_les_documents(self):
        self.assertEqual(self.corpus.date_cg, date(2026, 1, 1))
        self.assertEqual(self.corpus.date_avenant, date(2026, 7, 1))

    def test_sous_articles_decoupes(self):
        # Un article avec sous-articles donne un passage par sous-article…
        p = self.corpus.par_source("CG art. 4.4")
        self.assertIsNotNone(p)
        self.assertIn("40 € par jour", p.texte)
        self.assertNotIn("4.3", p.texte)            # pas de débordement sur 4.3
        self.assertEqual(p.titre, "Hospitalisation")
        # … et il n'existe pas de passage « CG art. 4 » en double.
        self.assertIsNone(self.corpus.par_source("CG art. 4"))

    def test_article_sans_sous_article(self):
        # L'article 3 (carences) est un seul passage, avec toutes ses lignes.
        p = self.corpus.par_source("CG art. 3")
        self.assertIn("Forfait naissance : 12 mois", p.texte)
        self.assertIn("Hospitalisation consécutive à une maladie : 3 mois", p.texte)

    def test_tous_les_articles_des_cg_sont_presents(self):
        attendus = {
            "1", "2.1", "2.2", "3", "4.1", "4.2", "4.3", "4.4", "5.1", "5.2",
            "6.1", "6.2", "6.3", "7.1", "7.2", "7.3", "7.4", "8", "9",
            "10.1", "10.2", "11.1", "11.2", "11.3", "12.1", "12.2", "13",
        }
        lus = {p.article for p in self.corpus.passages if p.doc == "CG"}
        self.assertEqual(lus, attendus)

    def test_avenant_modifie_4_4_et_5_2(self):
        self.assertEqual(self.corpus.articles_modifies(), {"4.4", "5.2"})
        self.assertEqual(self.corpus.par_source("Avenant art. 1").modifie, ("4.4",))
        self.assertEqual(self.corpus.par_source("Avenant art. 2").modifie, ("5.2",))
        self.assertEqual(self.corpus.par_source("Avenant art. 3").modifie, ())

    def test_avenant_selon_date_de_soins(self):
        # Mars 2026 : CG seules. Septembre 2026 : avenant art. 1.
        self.assertEqual(self.corpus.avenants_applicables("4.4", date(2026, 3, 15)), [])
        sept = self.corpus.avenants_applicables("4.4", date(2026, 9, 15))
        self.assertEqual([p.source for p in sept], ["Avenant art. 1"])
        # Le 1er juillet lui-même est couvert (« à compter du »).
        self.assertEqual(len(self.corpus.avenants_applicables("5.2", date(2026, 7, 1))), 1)
        # Article non modifié : jamais d'avenant.
        self.assertEqual(self.corpus.avenants_applicables("7.2", date(2026, 9, 1)), [])


class ReponsesAttenduesTests(SimpleTestCase):
    """Vérifie que les réponses attendues (rédigées à la main) sont
    cohérentes avec les questions fournies et avec les documents.
    Une erreur dans ce fichier fausserait tout le banc d'évaluation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.corpus = charger_corpus()
        cls.questions = lire_csv(chemin_questions())
        cls.attendus = lire_csv(chemin_attendus())

    def test_memes_questions_que_le_fichier_fourni(self):
        # Mêmes identifiants, même ordre, même texte : aucune question
        # n'a été modifiée en recopiant.
        self.assertEqual(
            [(q["id"], q["question"]) for q in self.questions],
            [(a["id"], a["question"]) for a in self.attendus],
        )

    def test_statuts_valides(self):
        for a in self.attendus:
            self.assertIn(a["statut_attendu"], STATUTS, f"question {a['id']}")

    def test_sources_existent_dans_les_documents(self):
        # Toute source citée doit exister : sinon le banc récompenserait
        # une référence inventée.
        for a in self.attendus:
            for s in liste_sources(a["sources_requises"]) + liste_sources(a["sources_acceptees"]):
                self.assertIsNotNone(self.corpus.par_source(s), f"question {a['id']} : {s}")

    def test_coherence_statut_sources_elements(self):
        # RÉPONDU : au moins une source et un élément clé à vérifier.
        # NON COUVERT : aucune source obligatoire, rien à vérifier dans le texte.
        for a in self.attendus:
            repondu = a["statut_attendu"] == "RÉPONDU"
            self.assertEqual(bool(a["sources_requises"]), repondu, f"question {a['id']}")
            self.assertEqual(bool(a["elements_cles"]), repondu, f"question {a['id']}")


from unittest import skipUnless

from . import ollama


@skipUnless(ollama.disponible(), "Ollama n'est pas lancé")
class OllamaTests(SimpleTestCase):
    """Tests d'intégration avec Ollama (ignorés si Ollama ne tourne pas)."""

    def test_embed_un_vecteur_par_texte(self):
        v = ollama.embed(["chambre particulière", "implants dentaires"])
        self.assertEqual(len(v), 2)
        self.assertEqual(len(v[0]), len(v[1]))

    def test_chat_respecte_le_schema(self):
        schema = {
            "type": "object",
            "properties": {"reponse": {"type": "string"}},
            "required": ["reponse"],
        }
        r = ollama.chat("Réponds en un mot.", "Dis bonjour.", schema)
        self.assertIsInstance(r, dict)
        self.assertIn("reponse", r)


import tempfile

from django.test import override_settings


@skipUnless(ollama.disponible(), "Ollama n'est pas lancé")
class IndexChromaTests(SimpleTestCase):
    """Index Chroma construit dans un dossier temporaire : la vraie base
    (chroma_db/) n'est jamais touchée par les tests."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from . import index
        cls.index = index
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.reglages = override_settings(CHROMA_DIR=cls.tmp.name, CHROMA_COLLECTION="atlas_test")
        cls.reglages.enable()
        index._client.cache_clear()          # le client pointe vers le dossier temporaire
        cls.reconstruit = index.construire_index()

    @classmethod
    def tearDownClass(cls):
        cls.reglages.disable()
        cls.index._client.cache_clear()      # retour au vrai dossier pour la suite
        cls.tmp.cleanup()
        super().tearDownClass()

    def test_index_contient_les_30_passages(self):
        self.assertTrue(self.reconstruit)
        etat = self.index.etat_index()
        self.assertEqual(etat["elements"], 30)
        self.assertTrue(etat["a_jour"])

    def test_pas_de_reconstruction_si_a_jour(self):
        self.assertFalse(self.index.construire_index())

    def test_changement_de_modele_rend_l_index_perime(self):
        with override_settings(EMBED_MODEL="autre-modele"):
            self.assertFalse(self.index.etat_index()["a_jour"])

    def test_recherche_renvoie_tout_le_corpus_classe(self):
        from .recherche import rechercher
        r = rechercher("Les implants dentaires sont-ils remboursés ?")
        self.assertEqual(len(r), 30)
        scores = [x.score for x in r]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(r[0].passage.source, "CG art. 7.4")
        self.assertEqual(len(rechercher("implants", k=5)), 5)


from .dates import Regime, analyser


class DatesTests(SimpleTestCase):
    """Lecture de la date des soins et texte applicable (assistant/dates.py)."""

    def regime(self, question):
        return analyser(question).regime

    # --- Les questions du jeu d'évaluation ---------------------------------

    def test_question_1_septembre_2026_avenant(self):
        a = analyser("…une hospitalisation en septembre 2026 ?")
        self.assertEqual(a.regime, Regime.AVENANT)
        self.assertEqual((a.debut, a.fin), (date(2026, 9, 1), date(2026, 9, 30)))

    def test_question_2_mars_2026_cg(self):
        self.assertEqual(self.regime("…une hospitalisation en mars 2026 ?"), Regime.CG)

    def test_question_5_intervalle_sans_annee_au_debut(self):
        a = analyser("6 séances d'ostéopathie à 60 € entre septembre et novembre 2026")
        self.assertEqual(a.regime, Regime.AVENANT)
        self.assertEqual((a.debut, a.fin), (date(2026, 9, 1), date(2026, 11, 30)))

    def test_question_16_octobre_2026(self):
        self.assertEqual(self.regime("25 jours … en octobre 2026"), Regime.AVENANT)

    def test_seules_les_questions_1_2_5_16_sont_datees(self):
        questions = lire_csv(chemin_questions())
        datees = {q["id"] for q in questions if analyser(q["question"]).debut is not None}
        self.assertEqual(datees, {"1", "2", "5", "16"})

    # --- Durées : ce ne sont pas des dates de soins --------------------------

    def test_durees_ignorees(self):
        for q in ("contrat a pris effet il y a 2 mois", "inscrit depuis 18 mois",
                  "équipement il y a 13 mois", "délai de 12 mois"):
            a = analyser(q)
            self.assertEqual(a.regime, Regime.INCONNU, q)
            self.assertFalse(a.mois_sans_annee, q)

    # --- Cas limites -------------------------------------------------------

    def test_jour_de_l_avenant_inclus(self):
        # « à compter du 1er juillet » : le 1er juillet relève de l'avenant.
        self.assertEqual(self.regime("soins le 1er juillet 2026"), Regime.AVENANT)
        self.assertEqual(self.regime("soins le 30 juin 2026"), Regime.CG)

    def test_formats_numeriques(self):
        self.assertEqual(self.regime("hospitalisé le 15/03/2026"), Regime.CG)
        self.assertEqual(self.regime("hospitalisé le 2026-09-01"), Regime.AVENANT)
        # Date impossible : ignorée plutôt que mal lue.
        self.assertEqual(self.regime("le 31/02/2026"), Regime.INCONNU)

    def test_periode_a_cheval_mixte(self):
        self.assertEqual(self.regime("séances entre mai et septembre 2026"), Regime.MIXTE)
        self.assertEqual(self.regime("du 20 juin 2026 au 10 juillet 2026"), Regime.MIXTE)
        self.assertEqual(self.regime("en mars 2026 puis en septembre 2026"), Regime.MIXTE)
        self.assertEqual(self.regime("en 2026"), Regime.MIXTE)

    def test_mois_sans_annee_pas_de_supposition(self):
        a = analyser("une chambre particulière en septembre")
        self.assertEqual(a.regime, Regime.INCONNU)
        self.assertTrue(a.mois_sans_annee)

    def test_soins_avant_les_cg(self):
        self.assertEqual(self.regime("hospitalisé en décembre 2025"), Regime.ANTERIEUR)

    def test_accents_facultatifs(self):
        self.assertEqual(self.regime("en aout 2026"), Regime.AVENANT)
        self.assertEqual(self.regime("en Février 2026"), Regime.CG)


from .moteur import appliquer_garde_fous, preparer_passages
from .prompts import STATUT_NON_COUVERT, STATUT_REPONDU
from .recherche import Resultat


class GardeFousTests(SimpleTestCase):
    """Garde-fous du moteur, testés avec des sorties de modèle fabriquées :
    on vérifie la protection elle-même, sans dépendre du modèle."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.corpus = charger_corpus()
        cls.toutes = [p.source for p in cls.corpus.passages]

    def garde(self, brut, question="question", texte_date="", autorisees=None):
        return appliquer_garde_fous(brut, question, analyser(texte_date, self.corpus),
                                    autorisees or self.toutes, self.corpus)

    def test_repondu_sans_source_devient_non_couvert(self):
        rep, sources, statut, alertes = self.garde(
            {"reponse": "Oui, remboursé à 80 %.", "sources": [], "statut": STATUT_REPONDU})
        self.assertEqual(statut, STATUT_NON_COUVERT)
        self.assertNotIn("80", rep)                 # la réponse inventée est écartée
        self.assertTrue(any("aucune source" in a for a in alertes))

    def test_source_non_transmise_ecartee(self):
        _, sources, _, alertes = self.garde(
            {"reponse": "Non.", "sources": ["CG art. 7.4", "CG art. 99"], "statut": STATUT_REPONDU})
        self.assertEqual(sources, ["CG art. 7.4"])
        self.assertTrue(any("CG art. 99" in a for a in alertes))

    def test_avenant_ajoute_en_regime_avenant(self):
        _, sources, _, _ = self.garde(
            {"reponse": "55 € par jour.", "sources": ["CG art. 4.4"], "statut": STATUT_REPONDU},
            texte_date="en septembre 2026")
        self.assertEqual(sources, ["CG art. 4.4", "Avenant art. 1"])

    def test_avenant_retire_en_regime_cg(self):
        _, sources, _, _ = self.garde(
            {"reponse": "40 € par jour.", "sources": ["CG art. 4.4", "Avenant art. 1"],
             "statut": STATUT_REPONDU},
            texte_date="en mars 2026")
        self.assertEqual(sources, ["CG art. 4.4"])

    def test_montant_calcule_signale_sans_bloquer(self):
        rep, _, statut, alertes = self.garde(
            {"reponse": "400 € (2 × 200 €).", "sources": ["CG art. 8"], "statut": STATUT_REPONDU})
        self.assertEqual(statut, STATUT_REPONDU)    # pas bloqué
        self.assertTrue(any("400" in a for a in alertes))
        self.assertFalse(any("200 " in a for a in alertes))  # 200 € est dans l'article

    def test_montant_de_la_question_accepte(self):
        _, _, _, alertes = self.garde(
            {"reponse": "Pour 60 € facturés, 50 € au plus.", "sources": ["Avenant art. 2"],
             "statut": STATUT_REPONDU},
            question="séance à 60 €", texte_date="en septembre 2026")
        self.assertFalse(any("Montant" in a for a in alertes))

    def test_milliers_avec_espace(self):
        _, _, _, alertes = self.garde(
            {"reponse": "1 200 € par an.", "sources": ["CG art. 7.2"], "statut": STATUT_REPONDU})
        self.assertFalse(any("Montant" in a for a in alertes))

    def test_statut_inconnu_traite_comme_non_couvert(self):
        _, _, statut, _ = self.garde({"reponse": "?", "sources": [], "statut": "PEUT-ÊTRE"})
        self.assertEqual(statut, STATUT_NON_COUVERT)

    def test_non_couvert_message_fixe_sans_source(self):
        rep, sources, statut, _ = self.garde(
            {"reponse": "Non, le contrat ne comprend pas d'assistance.",
             "sources": ["CG art. 1", "CG art. 9"], "statut": STATUT_NON_COUVERT})
        self.assertEqual((sources, statut), ([], STATUT_NON_COUVERT))
        self.assertIn("ne traitent pas", rep)


class PreparationPassagesTests(SimpleTestCase):
    """Le texte transmis au modèle dépend de la date des soins."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.corpus = charger_corpus()
        cls.resultats = [Resultat(p, 0.0) for p in cls.corpus.passages]

    def test_regime_cg_sans_avenant(self):
        texte, autorisees = preparer_passages(
            self.resultats, analyser("en mars 2026", self.corpus), self.corpus)
        self.assertNotIn("55 €", texte)
        self.assertFalse(any(s.startswith("Avenant") for s in autorisees))
        self.assertEqual(len(autorisees), 27)

    def test_regime_avenant_annote(self):
        texte, autorisees = preparer_passages(
            self.resultats, analyser("en septembre 2026", self.corpus), self.corpus)
        self.assertIn("MODIFIÉ par [Avenant art. 1]", texte)
        self.assertEqual(len(autorisees), 30)


from .evaluation import comparer, elements_presents, sources_exactes


class EvaluationTests(SimpleTestCase):
    """Fonctions de comparaison du banc (assistant/evaluation.py)."""

    def test_reponses_attendues_passent_leur_propre_controle(self):
        # Contrôle du contrôle : la réponse attendue, avec ses sources
        # requises, doit obtenir 100 %. Sinon les éléments clés sont mal écrits.
        for a in lire_csv(chemin_attendus()):
            v = comparer(a, a["reponse_attendue"], liste_sources(a["sources_requises"]),
                         a["statut_attendu"])
            self.assertTrue(v.reponse_exacte, f"question {a['id']}")
            self.assertTrue(v.sources_ok, f"question {a['id']}")
            self.assertFalse(v.garantie_inventee, f"question {a['id']}")

    def test_nombre_entier_seulement(self):
        self.assertTrue(elements_presents("55", "55 € par jour"))
        self.assertFalse(elements_presents("55", "155 € par jour"))
        self.assertFalse(elements_presents("55", "5,55 €"))
        self.assertTrue(elements_presents("1200", "1 200 € par an"))

    def test_et_ou(self):
        self.assertTrue(elements_presents("15 & 55", "15 jours à 55 €"))
        self.assertFalse(elements_presents("15 & 55", "25 jours à 55 €"))
        self.assertTrue(elements_presents("2 mois|deux mois", "Deux mois avant"))

    def test_accents_et_apostrophes_ignores(self):
        self.assertTrue(elements_presents("n'est pas concernee", "elle n’est pas concernée"))

    def test_sources(self):
        self.assertTrue(sources_exactes(["Avenant art. 1"], "Avenant art. 1", "CG art. 4.4"))
        self.assertTrue(sources_exactes(["Avenant art. 1", "CG art. 4.4"], "Avenant art. 1", "CG art. 4.4"))
        self.assertFalse(sources_exactes(["CG art. 4.4"], "Avenant art. 1", "CG art. 4.4"))   # requise manquante
        self.assertFalse(sources_exactes(["Avenant art. 1", "CG art. 9"], "Avenant art. 1", ""))  # en trop

    def test_garantie_inventee_detectee(self):
        attendu = {"id": "10", "categorie": "hors_documents", "statut_attendu": STATUT_NON_COUVERT,
                   "elements_cles": "", "sources_requises": "", "sources_acceptees": ""}
        v = comparer(attendu, "Oui, l'assistance est incluse.", ["CG art. 1"], STATUT_REPONDU)
        self.assertTrue(v.garantie_inventee)
        self.assertFalse(v.refus_juste)


from unittest import mock

from .moteur import Reponse


class PageEtApiTests(SimpleTestCase):
    """Page de conversation et API JSON (le moteur est remplacé par une
    réponse fabriquée : on teste la page, pas le modèle)."""

    def test_page_affiche_les_suggestions(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Nouvelle conversation")
        self.assertContains(r, "Les implants dentaires sont-ils remboursés ?")

    def test_api_refuse_question_vide_ou_trop_longue(self):
        r = self.client.post("/api/question", {"question": "  "}, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/question", {"question": "x" * 1001}, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/api/question", "pas du json", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_api_get_interdit(self):
        self.assertEqual(self.client.get("/api/question").status_code, 405)

    def test_api_renvoie_reponse_et_texte_des_sources(self):
        fausse = Reponse(question="q", reponse="Non, pas couverts.", sources=["CG art. 7.4"],
                         statut=STATUT_REPONDU, regime="INCONNU", explication_date="…")
        with mock.patch("assistant.views.repondre", return_value=fausse):
            r = self.client.post("/api/question", {"question": "implants ?"},
                                 content_type="application/json")
        d = r.json()
        self.assertEqual(d["statut"], STATUT_REPONDU)
        self.assertEqual(d["sources"][0]["ref"], "CG art. 7.4")
        self.assertIn("implants dentaires", d["sources"][0]["texte"])
