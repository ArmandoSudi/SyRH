# SyRH — Manuel de la Rémunération

Pour les agents du service et leur chef. Lisez d'abord la **Prise en main**. Le code du téléphone vous est demandé à chaque connexion.

## 1. Votre rôle dans SyRH

Vous préparez la paie : barèmes, éléments du mois, prêts, contrôle, clôture, virements, bulletins, déclarations. **Le calcul est fait par SyRH** à partir des dossiers validés. Pour changer un chiffre, on corrige sa source.

> Pendant la **double paie**, la paie officielle continue de payer. SyRH calcule les mêmes mois, et vous comparez (chapitre 9).

## 2. Le mois de paie, du début à la fin

| Étape | Où | Qui |
| --- | --- | --- |
| 1. **Ouvrir un mois**, puis **Démarrer le traitement** | Périodes | Rémunération |
| 2. Saisir les primes, retenues et prêts du mois | Éléments du mois, Prêts et avances | Rémunération |
| 3. Attendre le relevé des absences et des heures | Relevé pour la paie | Administration du personnel |
| 4. Compléter les agents **À compléter** | Calcul | Rémunération |
| 5. Lire les écarts, justifier les anomalies | État de contrôle | Rémunération |
| 6. **Soumettre la clôture** | Périodes | Rémunération |
| 7. Valider, puis approuver | Validations | Chef de service, puis Direction RH |
| 8. Créer l'ordre de virement | Virements | Rémunération |
| 9. Envoyer les bulletins | Périodes | Rémunération |
| 10. Reporter les déclarations | États et déclarations | Rémunération |

![Les périodes de paie](../screenshots/129-paie-periodes.png)

Un mois clôturé ne se rouvre jamais. Ce qui arrive en retard est payé ou retenu le mois suivant, en **rappel**.

**La prime de scolarité** se verse une fois par an : dans **Périodes**, **Verser la prime de scolarité** sur le mois choisi. Vérifiez d'abord que son barème est saisi.

## 3. Saisir les éléments du mois

**Éléments du mois › Ajouter** : la rubrique, un ou plusieurs agents, le montant, et le motif (la décision). Un agent n'a qu'une saisie par rubrique et par mois.

Ces saisies n'ont pas de validation à part : elles sont validées avec la clôture. Relisez les totaux avant de soumettre.

**Quotes-parts des soins** reprend la part des soins laissée à l'agent, quand un taux est fixé. Vous voyez un nom et un montant, jamais les soins.

![Les éléments du mois](../screenshots/139-paie-elements.png)

## 4. Prêts, avances et prêts bancaires

1. **Prêts et avances › Nouveau prêt ou avance**, puis l'agent. SyRH montre son dernier net et ses autres retenues.
2. Le type, le montant, le nombre de mois, le premier mois retenu, le motif.
3. **Soumettre**. Rien n'est retenu avant la validation.

**Prêt bancaire** : quand un agent change de banque ou décède en devant encore à sa banque. Joignez le courrier de la banque.

Un prêt validé ne se modifie pas : **Voir › Changer le prêt** le suspend, enregistre un remboursement anticipé ou l'arrête.

> Une avance saisie ici ne doit pas l'être aussi dans **Éléments du mois** : elle serait retenue deux fois. Comparez toujours l'échéance avec le dernier net : aucune limite ne protège encore l'agent.

## 5. Lire le calcul

**Calcul** donne le brut, les retenues et le net de chaque agent. **Voir** explique chaque montant.

- **Simulation** : les chiffres du jour, qui suivent les dossiers. **Chiffres enregistrés** : ceux de la clôture, qui ne changent plus.
- **À compléter** : il manque quelque chose à cet agent, par exemple un grade ou un barème. Le détail dit quoi. Le mois ne se clôture pas sans cela.
- **dont rappels** : ce qui corrige un mois déjà payé. Rien ne s'y tape.

![Le détail d'un agent](../screenshots/132-paie-calcul-agent.png)

Un mois complet vaut **26 jours**. L'IPR, la CNSS et la cotisation syndicale se calculent sur le salaire de base, moins les absences injustifiées.

**Les numéros CNSS** se saisissent dans l'administration, sous **Affiliations à la CNSS**. Les mois passés sans numéro sont retenus à la première paie qui suit.

## 6. Contrôler avant de clôturer

**État de contrôle** compare avec le mois précédent, et donne la cause de chaque écart.

1. Cliquez sur **Voir les anomalies** : ce sont les écarts sans événement enregistré ou sans cause trouvée.
2. Corrigez le dossier, ou **Justifier** en écrivant ce qui a été corrigé et sur quelle décision.
3. La clôture reste fermée tant qu'une anomalie n'est ni corrigée ni justifiée.

![L'état de contrôle](../screenshots/147-paie-controle.png)

Puis **Périodes › Soumettre la clôture** : relisez les quatre chiffres. Si elle est rejetée, le mois redevient modifiable.

## 7. Payer

**Les comptes bancaires.** Dans **Comptes bancaires**, **Enregistrer** ou **Changer**, puis **Soumettre** : une deuxième personne valide chaque compte. En attendant, l'agent est payé sur l'ancien.

**Les virements**, une fois le mois clôturé :

1. **Virements** : lisez **À virer maintenant** et **En attente**.
2. **Créer l'ordre de virement**, vérifiez le montant, confirmez.
3. Téléchargez le fichier Excel de chaque banque et remettez-le-lui. SyRH n'envoie rien aux banques.

Un agent en attente est payé plus tard par un **ordre complémentaire**. Quand une banque renvoie un virement, le chef de service le signale par **Signaler un retour** : l'agent attend alors un nouveau compte validé.

![Les virements](../screenshots/153-paie-virements.png)

**Les bulletins.** **Périodes › Bulletins de paie** les donne tous en un PDF. Tant que la clôture n'est pas approuvée, ils portent **PROVISOIRE** : ne les remettez pas. **Envoyer les bulletins par courriel** les envoie à chaque agent ; **Renvoyer ce qui reste** reprend les échecs.

## 8. Déclarer, archiver, régler un départ

**États et déclarations** donne le livre et le journal de paie, le récapitulatif, et les chiffres à recopier pour la CNSS, la DGI, l'INPP et l'ONEM. **Retenues pour prêts bancaires** se fait banque par banque : n'envoyez à chacune que le sien.

**Décomptes finals** règle le compte d'un agent qui part :

1. **Préparer** : SyRH propose les jours de congé restants.
2. Ajoutez les indemnités de la décision, et les retenues.
3. Lisez l'estimation, puis **Soumettre**, avant la clôture du mois.

Ce que l'agent doit encore est retenu en entier, sans que le net passe sous zéro. Après un décès, la paie n'est pas virée : SyRH nomme les ayants droit.

## 9. La double paie

1. Dans **Double paie**, choisissez le premier mois, puis **Démarrer la double paie**.
2. Chaque mois, **Importer** : téléchargez le modèle, copiez-y la paie officielle, importez-le.
3. **Comparer**, puis **Expliquer** chaque écart, même d'un centime.
4. Quand les deux derniers mois sont entièrement expliqués, **Soumettre la bascule**. Le chef de service valide, la Direction RH approuve.

![La comparaison des deux paies](../screenshots/176-paie-double-comparaison.png)

> La bascule ne s'annule pas. À partir du mois suivant, c'est SyRH qui paie.

## 10. Rubriques, barèmes, en-tête

- **Rubriques** : les lignes du bulletin. Une nouvelle prime demande une rubrique, et un barème si elle suit le grade.
- **Barèmes** : **Nouvelle version** avec sa date d'effet. Une version datée d'un mois déjà soumis est verrouillée.
- **En-tête du bulletin** : l'adresse et le logo. **Aperçu** montre un spécimen.

Les **Banques** sont dans **Référentiels** ; c'est votre service qui les tient.
