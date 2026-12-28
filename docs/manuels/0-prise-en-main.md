# SyRH — Prise en main

Ce manuel s'adresse à tous les utilisateurs. Celui de votre profil le complète.

## 1. Se connecter

1. Ouvrez SyRH dans votre navigateur, à l'adresse donnée par l'administrateur du système.
2. Tapez votre **Identifiant** et votre **Mot de passe**, puis cliquez sur **Se connecter**.

![La page de connexion](../screenshots/01-login.png)

**Le code du téléphone.** Il est demandé à la Rémunération, au Social, à la Direction RH, aux administrateurs du système, et à tous ceux qui ouvrent l'administration (**/admin/**). La première fois :

1. installez sur votre téléphone une application d'authentification, comme Google Authenticator ou Microsoft Authenticator ;
2. après votre mot de passe, scannez avec elle le code affiché à l'écran ;
3. tapez les six chiffres qu'elle donne, puis cliquez sur **Vérifier**.

Les fois suivantes, seuls les six chiffres sont demandés. Ils changent toutes les trente secondes. Téléphone changé ou perdu : l'administrateur du système réinitialise le code.

![La première connexion avec le téléphone](../screenshots/221-activation.png)

**Bon à savoir**

- Après cinq échecs de suite, le compte est bloqué quinze minutes. L'administrateur du système peut le débloquer plus tôt.
- Après trente minutes sans activité, SyRH vous déconnecte. Il prévient une minute avant : cliquez sur **Rester connecté**. Ce qui n'est pas enregistré est perdu.
- Mot de passe oublié : l'administrateur du système vous en donne un nouveau.

## 2. Votre compte

Cliquez sur votre nom, en haut à droite.

- **Changer le mot de passe** : douze caractères au moins, pas seulement des chiffres, ni un mot de passe courant ou proche de votre nom. Changez-le dès la première connexion.
- **Mes préférences** : recevoir ou non, chaque matin, le courriel de vos nouvelles alertes.
- **Se déconnecter** : à faire chaque fois que vous quittez votre poste.

> Votre compte est personnel. Tout ce qui est saisi porte votre nom dans le journal d'audit : ne le prêtez à personne.

## 3. S'orienter

![Le tableau de bord et le menu](../screenshots/03-dashboard.png)

- Le **menu**, à gauche, ne montre que ce que votre profil ouvre.
- Le **Tableau de bord** donne vos alertes et les chiffres du moment.
- **Rechercher un agent…**, en haut de chaque page, trouve un agent par son nom ou son matricule. Tapez, puis Entrée.
- La **cloche** compte vos nouvelles alertes.
- Les icônes du soleil et de la lune changent le thème, clair ou sombre.

## 4. Trouver un agent

**Agents** liste les agents. Combinez les filtres : nom ou matricule, service, grade, fonction, statut. **Situation au** montre où chacun était à une autre date.

Cliquez sur un nom pour ouvrir sa **fiche** : poste actuel, identité, dépendants, carrière, absences, congés, formations, et la **chronologie** de tout ce qui lui est arrivé. **Imprimer** en donne une copie.

![La fiche d'un agent](../screenshots/40-fiche.png)

## 5. Saisir, soumettre, valider

**Celui qui saisit ne valide pas.** Une saisie suit ces étapes :

| État | Ce que cela veut dire |
| --- | --- |
| **Brouillon** | Enregistrée par son auteur. Elle ne compte pas encore |
| **Soumise** | Elle attend le supérieur hiérarchique de l'auteur |
| **À approuver** | Elle attend en plus la Direction RH, pour les saisies qui le demandent |
| **Validée** | Elle compte partout |
| **Rejetée** | Elle revient à son auteur, avec le motif. Il la corrige et la soumet à nouveau |

**Si vous saisissez**

1. Enregistrez, puis joignez les pièces demandées.
2. Cliquez sur **Soumettre**. SyRH refuse si une pièce obligatoire manque, et la nomme.
3. Suivez vos saisies dans **Validations**, onglet **Mes saisies**. Une saisie rejetée y montre son motif.

**Si vous validez** (attaché, chef de bureau, chef de service, directeur : selon votre poste)

1. Ouvrez **Validations** : le menu en donne le nombre, et **À valider** la liste.
2. Ouvrez la fiche et les pièces. Comparez la saisie avec la décision signée.
3. **Valider**, ou **Rejeter** en écrivant ce qu'il faut corriger.

![Les saisies à valider](../screenshots/45-validations-a-valider.png)

> Personne ne valide sa propre saisie. Pendant un intérim validé, l'intérimaire valide à la place du titulaire.

## 6. Les pièces des agents

**Pièces des agents** garde les documents scannés : PDF, JPEG ou PNG. Choisissez l'agent : la flèche ouvre ou télécharge un document. Un cadenas signale une pièce confidentielle, que seuls certains profils voient.

## 7. Les alertes

Chaque matin, SyRH cherche les échéances proches : fin de contrat, retraite, vingt-cinq ans d'un enfant… **Alertes** liste celles qui concernent votre profil. Cliquez sur une alerte pour la marquer vue. Elle se ferme seule quand l'échéance passe, ou quand la situation est réglée.

![Les alertes](../screenshots/89-alertes.png)

## 8. Les listes

**Listes** compose n'importe quelle liste du personnel, pour les profils qui ouvrent les agents.

1. Choisissez une liste de départ, ou **Ce que la liste montre** pour partir de rien.
2. Donnez le jour ou la période, puis les colonnes, les filtres et les tris.
3. Téléchargez en **Excel** ou en **PDF**. **Enregistrer** garde la liste pour la prochaine fois.

![Composer une liste](../screenshots/219-listes.png)

## 9. Rien ne se supprime

SyRH garde l'historique. Une saisie validée ne se corrige pas : on l'annule avec un motif, ou l'on enregistre la suite. Chaque changement est dans le journal d'audit, avec son auteur.

## 10. En cas de difficulté

| Ce que vous voyez | Que faire |
| --- | --- |
| **Aucun profil ne vous est attribué** | Demandez un profil à l'administrateur du système |
| **Accès refusé**, ou une page absente du menu | Votre profil ne l'ouvre pas |
| « Aucun supérieur hiérarchique ne peut valider cette saisie » | Faites vérifier votre poste par la Gestion de carrière |
| Votre compte n'est pas lié à un agent | Demandez-le à l'administrateur du système |
| Une page n'a pas pu être chargée | Attendez un instant et réessayez. Si cela dure, prévenez l'administrateur du système |

> **Protégez les fichiers téléchargés.** Une fois sur votre ordinateur, un fichier Excel ou PDF n'est plus protégé par SyRH. Ne le gardez que le temps nécessaire, et ne l'envoyez qu'à ceux qui ont le droit de le lire.
