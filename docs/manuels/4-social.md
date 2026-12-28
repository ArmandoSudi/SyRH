# SyRH — Manuel du Social

Pour les agents du service et leur chef. Lisez d'abord la **Prise en main**. Le code du téléphone vous est demandé à chaque connexion.

## 1. Votre rôle dans SyRH

Vous tenez la prise en charge des soins : prestataires et tarifs, bons de soins, factures, exclusions.

| Quand | Quoi |
| --- | --- |
| Chaque jour | Émettre les bons ; lire **À revoir** et les alertes |
| À chaque facture reçue | La saisir comme elle est écrite, la contrôler, la soumettre |
| À chaque nouvelle convention | Renouveler la convention, importer les tarifs |
| Chaque mois | Lire **Consommation** |

> **Les données de santé sont confidentielles.** Seuls votre service et la Direction RH les lisent. Ne laissez pas un bon ou une facture à la vue d'autrui.

## 2. Les prestataires et leurs tarifs

- **Prestataires › Ajouter un prestataire** : le type, le code, le nom, la ville, et sa convention. Pour la renouveler, **Ajouter** à côté de **Conventions**.
- **Tarifs › Nouvelle version** : donnez le premier jour des nouveaux prix, téléchargez le **Modèle rempli**, corrigez-le, puis choisissez-le. **Voir les changements** montre tout avant d'enregistrer.

![Les tarifs d'un prestataire](../screenshots/182-social-tarifs.png)

Gardez tous les actes dans le fichier : un acte absent n'a plus de prix, et le contrôle des factures le conteste.

## 3. Émettre un bon de soins

1. **Bons de soins › Nouveau bon**, puis l'agent.
2. Le **Bénéficiaire** : l'agent, son épouse ou un enfant. SyRH dit pourquoi une personne n'est pas couverte.
3. Le prestataire et le type de soin.
4. Lisez le dernier jour de validité, puis **Émettre le bon**. Il compte aussitôt, et ne se corrige pas.
5. **Imprimer**, et remettez la page au bénéficiaire.

![Un nouveau bon](../screenshots/187-social-bon-nouveau.png)

**Urgence** : quand les soins ont eu lieu avant le bon, cliquez sur **Bon d'urgence**, avec le jour des soins et la raison. Votre supérieur le valide.

**Ensuite**, sur la carte du bon :

- **Marquer utilisé**, avec le jour des soins ;
- **Annuler le bon**, avec un motif. C'est définitif ;
- **Réimprimer** : la copie porte « Duplicata ».

**À revoir** compte les bons dont la situation a changé depuis : un départ, une exclusion, une convention finie. Annulez-les, ou laissez les soins se faire.

**Un prestataire doute d'un bon ?** **Vérifier un bon**, tapez le code du papier, et comparez les noms et les dates.

![Vérifier un bon](../screenshots/191-social-bon-verifier.png)

## 4. Traiter une facture

1. **Factures › Nouvelle facture** : le prestataire, le numéro, la date, le mois, le total et la monnaie.
2. Saisissez les lignes, ou importez-les depuis Excel. **Copiez ce qui est écrit, même si c'est faux** : c'est SyRH qui conteste.
3. **Contrôle** compare chaque ligne avec son bon et avec le tarif du jour des soins.
4. Une ligne mérite un autre montant ? Cliquez sur son icône de décision, donnez le montant admis et la raison.
5. **Soumettre**. Votre supérieur valide ; la Direction RH approuve aussi quand un montant est contesté, élevé, ou en francs.
6. Facture validée : **Montant à payer** est ce que l'ARPTC doit. **Relevé des contestations** donne la lettre pour le prestataire.

![Le contrôle d'une facture](../screenshots/197-social-controle.png)

| Anomalie | Contesté |
| --- | --- |
| **Sans bon**, **Bon déjà facturé**, **Bon annulé**, **Hors validité** | Toute la ligne |
| **Autre patient**, **Autre prestataire** | Toute la ligne |
| **Acte hors grille**, **Autre devise** | Toute la ligne |
| **Prix trop élevé**, **Erreur de calcul** | Ce qui dépasse |

SyRH ne paie pas les factures : il dit combien payer.

## 5. Exclure une personne de la prise en charge

**Exclusions › Nouvelle exclusion** : l'agent, la personne ou toute la famille, le premier jour, le dernier s'il existe, la raison. Votre chef de service valide, la Direction RH approuve. Rien ne change avant.

**Mettre fin** arrête l'exclusion : la personne est couverte dès le lendemain.

## 6. Suivre la dépense

**Consommation** additionne les factures validées, par agent, bénéficiaire, prestataire ou mois. Les dollars et les francs ne sont jamais additionnés. **Excel** donne le tableau et chaque acte.

![La consommation](../screenshots/200-social-consommation.png)
