# SyRH — Manuel de l'Administration du personnel

Pour les agents du service et leur chef. Lisez d'abord la **Prise en main**.

## 1. Votre rôle dans SyRH

Vous tenez les absences, les congés, les heures supplémentaires, les dépendants, les stagiaires et les journaliers. Vos relevés du mois alimentent la paie.

| Quand | Quoi |
| --- | --- |
| Chaque jour | Enregistrer les absences et leurs pièces ; lire **Alertes** |
| À chaque acte d'état civil | Mettre les dépendants à jour |
| En fin de mois | Saisir les absences restantes et les jours des journaliers |
| En fin de mois | **Soumettre le relevé** pour la paie, et celui des journaliers |
| En janvier | Vérifier les reports de congé |

> La paie d'un mois ne peut pas être clôturée tant que votre relevé n'est pas validé.

## 2. Enregistrer une absence

Sur la fiche de l'agent, carte **Absences** :

1. **Ajouter une absence**, puis le type. SyRH rappelle son effet sur la paie et sa durée maximale.
2. Donnez le premier et le dernier jour, et le motif. **N'écrivez jamais un diagnostic** : tous ceux qui ouvrent la fiche lisent le motif.
3. Joignez la pièce si le type la demande, puis **Enregistrer** et **Soumettre**.

![Ajouter une absence](../screenshots/99-absence-ajouter.png)

Une absence validée ne se corrige plus. **Retour anticipé** l'arrête plus tôt ; **Annuler l'absence** la retire, avec un motif.

**Cas particuliers**

- **Congé annuel** : SyRH compte les jours ouvrés et le solde après le congé. Au-delà du solde, la Direction RH doit approuver.
- **Maladie** : SyRH additionne les congés de maladie sur douze mois. Au-delà de six mois, la Direction RH doit approuver.
- **Maternité** : donnez le premier jour, SyRH calcule le dernier, trois mois plus tard. **Date de naissance** se remplit ensuite.
- **Formation** : rien à saisir, le service Formation s'en charge.

**Pour tout un service** : **Relevé pour la paie › Saisie du mois**. Choisissez le service et le type, cliquez sur les jours, puis **Enregistrer et soumettre**.

![La saisie du mois](../screenshots/109-saisie-mois.png)

## 3. Suivre les congés

- La carte **Congé annuel** de la fiche donne le report, les jours acquis, pris et restants. Le report se perd au 31 décembre.
- **Solde initial** y inscrit le solde du registre papier, une seule fois, au démarrage de SyRH.
- **Planning des congés** montre le mois de tout un service : les congés validés en plein, ceux qui attendent en hachuré.

![Le planning des congés](../screenshots/104-planning-conges.png)

## 4. Les heures supplémentaires

**Heures supplémentaires › Ajouter des heures**, une fois le travail fait :

1. choisissez les agents, la date, le début et la fin ;
2. décrivez le travail ;
3. donnez l'**autorisation préalable** : sa date, son signataire et le document signé ;
4. **Enregistrer et soumettre**.

SyRH répartit les heures entre les majorations. Au-delà du plafond du mois, la Direction RH doit approuver. Pour changer une saisie validée, annulez-la et saisissez-la de nouveau.

## 5. Le relevé pour la paie

**Relevé pour la paie** rassemble les jours d'absence qui changent la paie, et les heures supplémentaires. Rien ne s'y tape.

1. En fin de mois, lisez la liste. SyRH nomme les absences qui ne sont pas encore validées : elles ne seraient pas comptées.
2. **Soumettre le relevé** : il couvre toute l'ARPTC, et ses chiffres sont figés.
3. Votre supérieur le valide. S'il le rejette, corrigez les absences et soumettez à nouveau.

![Soumettre le relevé](../screenshots/108-releve-soumettre.png)

Une absence saisie en retard ne change pas le relevé validé : la différence vient dans le suivant, sous **Corrections des mois précédents**.

**Présences** donne les jours attendus, présents et absents, et l'absentéisme, par agent et par service. Ses chiffres diffèrent du relevé : ils comptent du lundi au vendredi, et suivent les corrections.

## 6. Les dépendants

Sur la fiche, carte **Dépendants** :

| Événement | Bouton | Pièce |
| --- | --- | --- |
| Mariage d'un agent | **Ajouter l'épouse** | Acte de mariage |
| Naissance | **Ajouter un enfant** | Acte de naissance |
| Décès, divorce, mariage d'un enfant | **Fin de qualité** | L'acte ou le jugement |

Enregistrez, joignez la pièce dans **Pièces**, puis soumettez. Un enfant se déclare chez un seul de ses parents. Ses vingt-cinq ans ne se saisissent pas : SyRH arrête sa prise en charge ce jour-là, et vous prévient avant.

![Les dépendants d'un agent](../screenshots/50-fiche-dependants.png)

> Un dépendant compte pour les allocations et les soins une fois validé, pas avant.

## 7. Les stagiaires

1. **Stagiaires › Ajouter un stagiaire** : la personne, les dates, l'établissement, le service, l'encadreur, et la prime s'il y en a une. Soumettez.
2. **Prolonger ou terminer** change le dernier jour ; **Annuler le stage** s'il n'a pas eu lieu.
3. Au dernier jour, **Établir l'attestation**. Vérifiez d'abord le nom et les dates : elles ne changent plus ensuite.

**Primes du mois** donne ce qui est dû à chacun.

## 8. Les journaliers

1. **Journaliers › Ajouter un journalier** : la personne, les dates, la tâche, le service et le taux par jour. Soumettez.
2. **Jours prestés** : cochez les jours travaillés, puis **Enregistrer**.
3. En fin de mois, **Soumettre le relevé**, même sans aucun jour : les mois se suivent.

![Les jours prestés](../screenshots/125-jours-prestes.png)

Un nouveau taux demande un nouvel engagement.

## 9. Les attestations

Sur la fiche, **Attestations et décisions › Éditer un document**. SyRH remplit le modèle ; complétez, relisez, puis **Éditer**. Le document est numéroté et ne change plus. S'il est faux, annulez-le et éditez-en un autre.
