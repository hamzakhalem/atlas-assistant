# Assistant contrat « Atlas Santé Essentielle »

Assistant qui répond en français aux questions des clients **à partir des seuls
documents contractuels** (conditions générales v2026-01 et avenant n° 1), cite
l'article utilisé (« CG art. 4.4 », « Avenant art. 1 ») et sait dire qu'il ne
sait pas (« NON COUVERT PAR LES DOCUMENTS »). Il applique le texte en vigueur à
la date des soins.

Tout tourne en local : modèles servis par Ollama, aucune clé d'API, aucune
donnée envoyée à l'extérieur.

![Interface : une réponse sourcée datée (avenant applicable en octobre 2026) et un refus « non couvert » pour une question hors documents](docs/images/reponses.jpg)

*Question 16 : soins en octobre 2026, donc l'avenant s'applique (55 € par jour) ;
la source est dépliée pour lire le texte de l'article. Question 10 : aucun
article ne traite du rapatriement, l'assistant le dit au lieu d'inventer.*

## En bref

- **Fiable avant d'être ambitieux.** Le modèle rédige ; tout ce qui peut être
  décidé par une règle l'est par le code : date des soins, texte en vigueur,
  références autorisées, refus. Résultat : **0 garantie inventée** sur le banc,
  2 refus justes sur 2, 4 questions datées justes sur 4.
- **Chaque choix est mesuré.** La recherche a été mesurée question par
  question avant de décider combien de passages transmettre ; le banc compte
  à part l'erreur la plus grave (garantie inventée) ; un test vérifie que les
  réponses attendues réussissent leur propre contrôle.
- **Des résultats lus honnêtement.** 95 % au contrôle automatique, mais la
  relecture manuelle trouve une réponse fausse et une incomplète : elles sont
  analysées, pas cachées (`evaluation/analyse_erreurs.md`).
- **Prêt pour la démonstration.** Interface de conversation, API JSON,
  commande en ligne, 49 tests, aucune dépendance à un service externe.

## Prérequis

- Python 3.12 ou plus récent (testé avec 3.14, Windows 11)
- [Ollama](https://ollama.com) lancé, avec les deux modèles :

```powershell
ollama pull qwen2.5
ollama pull all-minilm
```

## Installation

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python manage.py migrate
```

## Lancement (une commande)

Interface web, façon messagerie :

```powershell
.venv\Scripts\python manage.py runserver
```

puis ouvrir http://localhost:8000. Les 20 questions d'évaluation sont
proposées en suggestions ; chaque réponse affiche son statut, ses sources
(cliquer sur une source affiche le texte de l'article), la date des soins
retenue, les alertes et le raisonnement du modèle. L'interface appelle
l'API JSON `POST /api/question` (`{"question": "..."}`), celle que le
copilote de la partie B utiliserait.

![Page d'accueil de l'interface avec les questions d'évaluation proposées en suggestions](docs/images/accueil.jpg)

En ligne de commande :

```powershell
.venv\Scripts\python manage.py poser "Les implants dentaires sont-ils remboursés ?"
```

Au premier lancement, la base de vecteurs Chroma est construite
automatiquement (une dizaine de secondes). Option `--raisonnement` pour voir
le raisonnement du modèle.

Autres commandes :

| Commande | Rôle |
|---|---|
| `python manage.py evaluer` | Banc d'évaluation : 20 questions, écrit `resultats.csv` et `evaluation/rapport.md` (≈ 4 min) |
| `python manage.py evaluer --ids 1,2,12` | Banc sur une sélection de questions |
| `python manage.py indexer [--force]` | Construit (ou reconstruit) la base Chroma |
| `python manage.py mesurer_recherche` | Mesure la recherche seule : rang de la bonne source pour chaque question |
| `python manage.py test assistant` | Tests (49) ; ceux qui ont besoin d'Ollama sont ignorés s'il ne tourne pas |

Réglages facultatifs (variables d'environnement) : `OLLAMA_URL`
(`http://localhost:11434`), `LLM_MODEL` (`qwen2.5:latest`), `EMBED_MODEL`
(`all-minilm:latest`), `DJANGO_SECRET_KEY`.

## Livrables

| Fichier | Contenu |
|---|---|
| `resultats.csv` | id ; réponse ; sources ; statut, pour les 20 questions |
| `evaluation/reponses_attendues.csv` | Réponses attendues rédigées à la main : réponse, statut, sources requises et acceptées, éléments clés, catégorie |
| `evaluation/rapport.md` | Résultat du banc (taux, par catégorie, détail) |
| `evaluation/analyse_erreurs.md` | Analyse des erreurs et conclusions |
| `note_architecture.pdf` | Partie B : note d'architecture du copilote (source : `note_architecture/`) |

## Résultats du banc

![Résultats du banc : 19/20 réponses exactes, 19/20 sources exactes, 2/2 refus justes, 0 garantie inventée](docs/images/resultats.svg)

| Indicateur | Résultat |
|---|---|
| Réponses exactes | 19/20 (95 %) |
| Sources exactes | 19/20 (95 %) |
| Refus justes (questions hors documents) | 2/2 |
| Faux refus | 0/18 |
| Garanties inventées | 0 |
| Temps moyen | 10,4 s par question (poste sans GPU) |

La relecture manuelle est plus sévère que le contrôle automatique : la
question 9 (optique) est fausse et la question 12 (prémisse fausse) est
incomplète. Détail dans `evaluation/analyse_erreurs.md`.

## Fonctionnement

![Chaîne de traitement : date des soins, recherche, préparation, rédaction par le modèle, garde-fous, réponse sourcée](docs/images/fonctionnement.svg)

```
question
  ├─ 1. date des soins (dates.py, expressions régulières) -> texte applicable :
  │      CG, AVENANT, MIXTE, INCONNU ou ANTERIEUR
  ├─ 2. recherche (recherche.py) : vecteur de la question (all-minilm),
  │      classement des 30 passages dans Chroma
  ├─ 3. préparation (moteur.py) : en régime CG l'avenant est retiré ;
  │      en régime AVENANT les articles modifiés sont signalés
  ├─ 4. génération (qwen2.5) : JSON imposé {raisonnement, réponse, sources, statut},
  │      sources limitées à une liste fermée de références existantes
  └─ 5. garde-fous (code) : réponse sans source -> NON COUVERT ; NON COUVERT ->
         message fixe ; avenant ajouté/retiré selon la date ; montants absents
         des articles cités -> alerte « à vérifier »
```

Principe : **le modèle rédige, le code décide de tout ce qui peut l'être par
une règle** (date, texte en vigueur, sources autorisées, refus).

![La date des soins choisit le texte applicable : 40 € par jour avant le 1er juillet 2026, 55 € après](docs/images/dates.svg)

| Fichier | Rôle |
|---|---|
| `assistant/corpus.py` | Découpe les documents en 30 passages citables ; lit les dates d'effet et les articles modifiés par l'avenant dans les textes eux-mêmes |
| `assistant/index.py` | Base Chroma : construite une fois, reconstruite si un document ou le modèle change (empreinte) |
| `assistant/recherche.py` | Classement des passages par similarité cosinus |
| `assistant/dates.py` | Lecture de la date des soins et régime applicable |
| `assistant/prompts.py` | Consignes du modèle et schéma JSON de sortie |
| `assistant/moteur.py` | Enchaînement des étapes et garde-fous |
| `assistant/evaluation.py` | Comparaison aux réponses attendues |
| `assistant/ollama.py` | Client Ollama (bibliothèque standard) |
| `assistant/views.py`, `templates/assistant/chat.html` | Interface de conversation et API JSON |

### Choix et mesures

- **Tous les passages sont transmis au modèle, classés.** Mesure : all-minilm
  place la bonne source dans les 8 premiers pour 16 questions sur 18 ; le
  forfait naissance (question 8) n'arrive qu'au 16e rang. Avec 30 passages,
  tout transmettre garantit que la source est présente. Pour un corpus plus
  grand, `rechercher(question, k=...)` limite le nombre de passages.
- **Dates par le code, pas par le modèle** : règle fixe, testée (1er juillet
  inclus, mois sans année non deviné, durées « il y a 2 mois » ignorées).
- **Contexte du modèle fixé à 8 192 jetons** : la valeur par défaut d'Ollama
  tronquait silencieusement les passages.
- **Trois exemples dans les consignes**, choisis sur des sujets absents du jeu
  d'évaluation (orthodontie, obsèques), pour ne pas ajuster le prompt aux
  réponses attendues.
- **Chaque question est traitée seule**, sans mémoire de la précédente.

### Limites connues

- Le modèle 7B se trompe encore sur des raisonnements de durée (question 9) et
  sur les prémisses fausses (question 12, instable selon le prompt).
- Le contrôle automatique vérifie des éléments clés, pas le sens : la
  relecture humaine reste nécessaire.
- 20 questions est un petit échantillon.

## Outils d'IA utilisés

**Claude Code (Anthropic, modèle Claude Opus 5.5)**, utilisé comme assistant
de code pendant toute l'épreuve. Ce qu'il a fait :

- écrit le code (découpage, base Chroma, recherche, dates, moteur, banc,
  commandes) et les tests ;
- proposé une première version des réponses attendues et de la note
  d'architecture ;
- exécuté les mesures et le banc, relu les 20 réponses et rédigé une première
  analyse des erreurs.

Mon rôle : j'ai dirigé le travail, pris les décisions et contrôlé chaque
étape. L'assistant de code n'a rien construit sans que l'étape m'ait été
expliquée et que je l'aie acceptée.

- **Méthode.** Travail étape par étape, dans l'ordre du sujet : comprendre
  la solution avant de la construire, une étape à la fois, explication
  détaillée exigée avant chaque réalisation ; plusieurs exécutions
  interrompues pour la demander.
- **Architecture.** Django pour l'interface ; modèles locaux via Ollama, avec
  all-minilm pour les plongements et qwen2.5 pour la génération ; base de
  vecteurs Chroma, construite une fois et réutilisée (choisie plutôt que le
  stockage SQLite proposé).
- **Décision sur mesure.** Après lecture de la mesure de recherche (bonne
  source au 16e rang pour la question 8), choix de transmettre les 30
  passages plutôt que d'ajouter une recherche par mots-clés.
- **Exactitude.** Validation des 20 réponses attendues avant la construction
  de l'assistant, pour qu'elles ne soient pas influencées par ses réponses ;
  règles de prudence sur les dates (un mois sans année n'est pas deviné, des
  soins antérieurs à 2026 ne reçoivent pas de montant).
- **Priorités.** Respect strict du sujet : vérification de ce que demande
  chaque partie, livrables obligatoires (note PDF, README) faits avant
  l'interface, qui ne l'est pas ; choix d'une interface de conversation
  appuyée sur une API réutilisable par le copilote de la partie B.

Les modèles **qwen2.5** et **all-minilm** sont des composants de l'assistant,
pas des assistants de code.
