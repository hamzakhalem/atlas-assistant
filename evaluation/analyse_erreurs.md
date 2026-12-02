# Analyse des erreurs

Exécution du 2 décembre 2026, 15 h 49 (qwen2.5 7B + all-minilm, en local).
Résultats bruts : `rapport.md` et `resultats_evaluation.csv`.

## Ce que dit le banc

| Indicateur | Automatique | Après relecture manuelle |
|---|---|---|
| Réponses exactes | 19/20 | 17/20 pleinement justes, 2 justes mais incomplètes, 1 fausse |
| Sources exactes | 19/20 | 19/20 |
| Refus justes | 2/2 | 2/2 |
| Faux refus | 0/18 | 0/18 |
| Garanties inventées | 0 | 0 |

## Les erreurs

**Question 9 (optique, enfant de 10 ans) : réponse fausse.** L'assistant
répond « Non » alors que l'équipement date de 13 mois et que la règle est
d'un équipement par an pour un moins de 16 ans. Il cite le bon article
(CG art. 6.1) mais inverse la comparaison (« 13 mois, au-delà de l'intervalle
d'un an » donc refus). C'est une erreur de raisonnement du modèle 7B, pas de
recherche. Gravité : elle prive le client d'un droit, sans inventer de
garantie, mais reste un mauvais conseil.

**Question 12 (prémisse fausse sur les implants) : sources incomplètes,
réponse incomplète.** La réponse est juste sur le fond (« les implants ne
sont pas couverts ») et ne reprend pas la prémisse. Mais elle cite seulement
CG art. 9 (exclusions) au lieu de CG art. 7.4, n'indique pas « 0 € » et
n'explique pas d'où vient le 250 % BR (prothèses, art. 7.2). Le banc la
compte fausse sur les sources. CG art. 9 cite aussi les implants : on aurait
pu accepter l'un ou l'autre, mais on ne modifie pas les attendus après avoir
vu les résultats. Cette question était aussi la plus instable pendant la mise
au point : selon la version du prompt, elle a donné « Non. » seul, puis un
refus « NON COUVERT ».

**Question 8 (jumeaux) : juste mais formulée avec une hésitation inutile.**
« Avant 12 mois de carence : 0 €. À partir du 13e mois : 400 € ». Le contrat
a 14 mois : la réponse devait être 400 € sans condition. Le montant est juste
et l'alerte « 400 € calculé, à vérifier » s'affiche bien.

## Ce que le banc ne voit pas

Les réponses 1, 2 et 16 sont justes mais minimales (la limite de 30 jours
n'est pas rappelée en 1, « Oui » superflu en 2). Le contrôle par éléments
clés vérifie la présence des chiffres, pas la qualité de la rédaction : la
relecture humaine reste nécessaire.

## Ce qui a marché et pourquoi

- **Dates et avenant : 4/4** (questions 1, 2, 5, 16). Ce n'est pas le modèle
  qui choisit le texte en vigueur : le code lit la date et retire l'avenant
  ou annote les articles modifiés avant la génération.
- **Refus : 2/2, aucune garantie inventée.** Le statut NON COUVERT renvoie un
  message fixe écrit par le code ; une réponse sans source est rétrogradée.
- **Recherche : 18/18 sources transmises.** all-minilm seul ne place la
  bonne source dans les 8 premiers que pour 16 questions sur 18 (le forfait
  naissance arrive 16e) ; on transmet donc les 30 passages, classés.

## Conclusions

1. Les erreurs restantes viennent du **raisonnement du modèle 7B**
   (comparaison de durées, prémisse fausse), pas de la recherche ni des dates.
2. Pistes, par ordre de priorité : (a) calcul des délais par le code, comme
   pour les dates (« 13 mois » contre « 1 an », carences) ; (b) un modèle plus
   grand pour la génération ; (c) une seconde passe de vérification qui
   contrôle que la conclusion découle de l'article cité.
3. 20 questions, c'est peu : un taux de 95 % a une marge d'erreur large. Les
   prochaines questions à ajouter sont des variantes des erreurs observées
   (délais, prémisses fausses) et des questions sans date sur les articles
   modifiés par l'avenant.
