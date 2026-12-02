# Rapport du banc d'évaluation

Exécution : 2026-12-02 15:49 — modèles : qwen2.5:latest (génération), all-minilm:latest (plongements)

## Indicateurs

| Indicateur | Résultat |
|---|---|
| Réponses exactes | 19/20 = 95% |
| Sources exactes | 19/20 = 95% |
| Refus justes (questions hors documents) | 2/2 = 100% |
| Faux refus (question couverte refusée) | 0/18 = 0% |
| **Garanties inventées suspectées** | **0** |
| Temps moyen par question | 10.4 s |

## Résultats par catégorie

| Catégorie | Questions | Réponses exactes | Sources exactes |
|---|---|---|---|
| carence | 2 | 2 | 2 |
| date | 4 | 4 | 4 |
| exclusion | 2 | 2 | 2 |
| hors_documents | 2 | 2 | 2 |
| piege | 1 | 1 | 1 |
| premisse_fausse | 1 | 1 | 0 |
| standard | 8 | 7 | 8 |

## Détail par question

| id | Statut | Sources | Réponse | Sources | Réponse de l'assistant |
|---|---|---|---|---|---|
| 1 | RÉPONDU | Avenant art. 1 | ✅ | ✅ | La mutuelle rembourse 55 € par jour pour une chambre particulière lors d'une hospitalisation à partir du 1er septembre 2026. |
| 2 | RÉPONDU | CG art. 4.4 | ✅ | ✅ | Oui, les frais pour une chambre particulière sont couverts à 40 € par jour, dans la limite de 30 jours par année civile et par bénéficiaire. |
| 3 | RÉPONDU | CG art. 4.1, CG art. 3 | ✅ | ✅ | Non, l'hospitalisation n'est pas prise en charge car le délai de carence de 3 mois n'est pas encore écoulé (CG art. 3). |
| 4 | RÉPONDU | CG art. 7.4 | ✅ | ✅ | Non, les implants dentaires ne sont pas remboursés selon le contrat « Atlas Santé Essentielle ». Cette exclusion est clairement mentionnée dans les CG art. 7.4 et n'est pas modifiée par l'avenant. |
| 5 | RÉPONDU | CG art. 5.2, Avenant art. 2 | ✅ | ✅ | La mutuelle rembourse 150 € au total. Six séances à 50 € chacune donnent un total de 300 €, qui est plafonné à 150 € par l'avenant (CG art. 5.2 et Avenant art. 2). |
| 6 | RÉPONDU | CG art. 11.2 | ✅ | ✅ | L'adhérent peut résilier son adhésion à tout moment après un an d'adhésion, sans frais ni pénalité. La résiliation prend effet un mois après la réception de sa notification par la Mutuelle. |
| 7 | RÉPONDU | CG art. 9 | ✅ | ✅ | Non, les frais d'hébergement d'une cure thermale ne sont pas pris en charge. |
| 8 | RÉPONDU | CG art. 8 | ✅ | ✅ | Avant 12 mois de carence : 0 €. À partir du 13e mois : 400 € (200 € x 2 jumeaux). |
| 9 | RÉPONDU | CG art. 6.1 | ❌ | ✅ | Non, l'enfant de 10 ans ne peut pas avoir un nouveau équipement optique pris en charge car il a déjà eu un équipement il y a 13 mois, ce qui est au-delà de l'intervalle de 1 an prévu par les CG (CG art. 6.1). |
| 10 | NON COUVERT PAR LES DOCUMENTS | — | ✅ | ✅ | Les conditions générales et l'avenant ne traitent pas de cette question : je ne peux pas y répondre à partir des documents. À vérifier auprès du service compétent. |
| 11 | NON COUVERT PAR LES DOCUMENTS | — | ✅ | ✅ | Les conditions générales et l'avenant ne traitent pas de cette question : je ne peux pas y répondre à partir des documents. À vérifier auprès du service compétent. |
| 12 | RÉPONDU | CG art. 9 | ✅ | ❌ | Non, les implants dentaires ne sont pas couverts par le contrat (CG art. 9). |
| 13 | RÉPONDU | CG art. 4.2 | ✅ | ✅ | Le taux de prise en charge est de 130 % de la base de remboursement de la Sécurité sociale. |
| 14 | RÉPONDU | CG art. 2.1 | ✅ | ✅ | On peut adhérer jusqu'à l'âge de 70 ans à la date de la demande. |
| 15 | RÉPONDU | CG art. 12.1 | ✅ | ✅ | La mutuelle accuse réception des réclamations sous 10 jours ouvrables et y répond dans un délai de 2 mois. |
| 16 | RÉPONDU | Avenant art. 1, CG art. 4.4 | ✅ | ✅ | 15 jours sont pris en charge, à un tarif journalier de 55 €. |
| 17 | RÉPONDU | CG art. 7.2 | ✅ | ✅ | Le plafond annuel de remboursement des prothèses dentaires hors 100 % santé est de 1 200 € par année civile et par bénéficiaire. |
| 18 | RÉPONDU | CG art. 6.3 | ✅ | ✅ | Oui, les lentilles non remboursées par la Sécurité sociale sont prises en charge dans la limite de 100 € par année civile et par bénéficiaire (CG art. 6.3). |
| 19 | RÉPONDU | CG art. 9 | ✅ | ✅ | Non, la chirurgie réparatrice après un accident, prise en charge par la Sécurité sociale, n'est pas exclue au titre de la chirurgie esthétique. |
| 20 | RÉPONDU | CG art. 10.2 | ✅ | ✅ | L'adhérent est informé au moins 2 mois avant la date de révision de la cotisation, qui intervient au 1er janvier de chaque année. |

## Analyse des erreurs

Voir `evaluation/analyse_erreurs.md` (rédigée à la main après relecture des réponses ; ce rapport-ci est régénéré à chaque exécution).
