# Matrice des rôles et des fonctionnalités — SyRH

État au 28/12/2026 (après la phase 9.5, sauvegardes). Source : `backend/apps/accounts/roles.py`,
qui crée les profils et leurs droits à chaque `migrate`, et les contrôles d'accès des vues de l'API.

**Légende** : ✏️ saisit / modifie · 👁 consulte · — aucun accès

Les chefs de service ont les mêmes droits que leur service. Ils valident en plus les saisies de
leurs subordonnés (circuit de validation). Seul le chef de l'Administration du personnel a des
droits en plus, d'où sa colonne à part.

Abréviations des colonnes : **GC** Gestion de carrière (et son chef) · **AP** Administration du
personnel · **Chef AP** son chef de service · **Rém.** Rémunération (et son chef) · **Soc.** Social
(et son chef) · **Form.** Formation (et son chef) · **DRH** Direction RH · **Aud.** Auditeur ·
**Admin** Administrateur système.

## 1. Modules ouverts

| Module | GC | AP | Chef AP | Rém. | Soc. | Form. | DRH | Aud. | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Agents | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | — |
| Carrière | ✅ | — | — | — | — | — | ✅ | ✅ | — |
| Présences (personnel) | — | ✅ | ✅ | — | — | — | ✅ | ✅ | — |
| Paie | — | — | — | ✅ | — | — | ✅ | — | — |
| Social | — | — | — | — | ✅ | — | ✅ | — | — |
| Formation | — | — | — | — | — | ✅ | ✅ | ✅ | — |
| Référentiels | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Système (état, Messagerie) | — | — | — | — | — | — | — | — | ✅ |
| Journal d'audit | — | — | — | — | — | — | ✅ | ✅ | ✅ |

## 2. Fonctionnalités

### Dossier agent

| Fonctionnalité | GC | AP | Chef AP | Rém. | Soc. | Form. | DRH | Aud. | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Liste, recherche et fiche des agents | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Engager un agent (identité, contrat, affectation, classement) | ✏️ | — | — | — | — | — | — | — | — |
| Coordonnées (téléphone, adresse…) | ✏️ ¹ | — | — | — | — | — | ✏️ | — | — |
| Contrats, affectations, classements | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Promotions, mutations, intérims | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Suspensions, reprises, sorties | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Sanctions | ✏️ | — | — | — | — | — | 👁 | 👁 | — |
| Distinctions | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Documents scannés et pièces jointes aux événements | ✏️ | ✏️ | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Conjoint, enfants, fin de prise en charge | 👁 | ✏️ | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Attestations, décisions et courriers édités pour un agent | ✏️ | ✏️ | ✏️ | — | — | — | 👁 | 👁 | — |
| Modèles de documents (Référentiels) | ✏️ | ✏️ | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | ✏️ |
| Listes : composer, enregistrer, partager, PDF et Excel (coordonnées : pour ceux qui les lisent) | ✏️ | ✏️ | ✏️ | ✏️ | ✏️ | ✏️ | ✏️ | ✏️ | — |
| Double authentification à la connexion (et tout compte qui ouvre l'administration Django) | — | — | — | ✔ | ✔ | — | ✔ | — | ✔ |
| Système : état des sauvegardes, et courriel quand il en manque une | — | — | — | — | — | — | — | — | 👁 |
| Réinitialiser un téléphone perdu, déverrouiller un compte | — | — | — | — | — | — | — | — | ✏️ |
| Tableau de bord : effectif, répartitions, départs prévus | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Tableau de bord : absentéisme | — | 👁 | 👁 | — | — | — | 👁 | 👁 | — |
| Tableau de bord : masse salariale | — | — | — | 👁 | — | — | 👁 | — | — |
| Tableau de bord : dépenses médicales | — | — | — | — | 👁 | — | 👁 | — | — |
| Comptes bancaires des agents (validés par le supérieur) | — | — | — | ✏️ | — | — | 👁 | — | — |
| Reprise des dossiers existants (import) | — | — | — | — | — | — | ✏️ | — | — |

### Présences et congés

| Fonctionnalité | GC | AP | Chef AP | Rém. | Soc. | Form. | DRH | Aud. | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Absences | 👁 | ✏️ | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Agents en formation, sur la page Absences | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Date de naissance des congés de maternité | — | ✏️ | ✏️ | — | 👁 | — | 👁 | — | — |
| Soldes de congé annuel (soldes d'ouverture) | 👁 | ✏️ | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Heures supplémentaires | 👁 | ✏️ | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Grille des présences du mois | — | 👁 | 👁 | — | — | — | 👁 | 👁 | — |
| Relevé des jours d'absence pour la paie | — | ✏️ soumet | ✏️ soumet | 👁 | — | — | 👁 | — | — |

### Stagiaires et journaliers

| Fonctionnalité | GC | AP | Chef AP | Rém. | Soc. | Form. | DRH | Aud. | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Registre des stagiaires (identité, stages) | 👁 | ✏️ | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Primes de stage | — | 👁 | 👁 | 👁 | — | — | 👁 | — | — |
| Contacts et documents des stagiaires | — | ✏️ | ✏️ | — | — | — | 👁 | — | — |
| Corriger l'identité d'un stagiaire validé | — | — | ✏️ | — | — | — | ✏️ | — | — |
| Registre des journaliers (identité, engagements, jours prestés) | 👁 | ✏️ | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | — |
| Taux, jours prestés et relevé des journaliers | — | ✏️ soumet | ✏️ soumet | 👁 | — | — | 👁 | — | — |
| Contacts et documents des journaliers | — | ✏️ | ✏️ | — | — | — | 👁 | — | — |
| Corriger l'identité d'un journalier validé | — | — | ✏️ | — | — | — | ✏️ | — | — |

### Paie

| Fonctionnalité | GC | AP | Chef AP | Rém. | Soc. | Form. | DRH | Aud. | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Éléments du mois (primes, avances et autres saisies) | — | — | — | ✏️ | — | — | 👁 | — | — |
| Quotes-parts des soins : nom et montant, sans le détail des soins | — | — | — | ✏️ reprend | — | — | — | — | — |
| Prêts et avances, prêts bancaires compris (saisie, courrier de la banque, suspension, remboursement, arrêt) | — | — | — | ✏️ soumet | — | — | 👁 | — | — |
| Décomptes finals (préparation, annulation) | — | — | — | ✏️ soumet | — | — | 👁 | — | — |
| États et déclarations de la paie (registres, CNSS, DGI, INPP, ONEM, retenues pour chaque banque ; PDF, Excel) | — | — | — | 👁 | — | — | 👁 | — | — |
| Bulletins de paie en PDF (un agent ou tout le personnel) | — | — | — | 👁 | — | — | 👁 | — | — |
| Bulletins par courriel d'un mois approuvé (envoi, renvoi ; le compte rendu, jamais les adresses) | — | — | — | ✏️ | — | — | 👁 | — | — |
| Double paie : comparaison avec la paie officielle (PDF, Excel) ; démarrage, import, explications | — | — | — | ✏️ | — | — | 👁 | — | — |
| Bascule vers la paie de SyRH (soumise par la Rémunération, approuvée par la DRH) | — | — | — | ✏️ soumet | — | — | 👁 approuve | — | — |
| Rappels de paie (calculés, jamais saisis) | — | — | — | 👁 | — | — | 👁 | — | — |
| État de contrôle de la paie (écarts, PDF, Excel) | — | — | — | 👁 | — | — | 👁 | — | — |
| Justification des écarts sans cause enregistrée | — | — | — | ✏️ | — | — | 👁 | — | — |
| Ordres de virement et fichiers Excel des banques | — | — | — | ✏️ | — | — | 👁 | — | — |
| Virement retourné par la banque | — | — | — | ✏️ chef | — | — | 👁 | — | — |
| En-tête du bulletin (adresse, logo) | — | — | — | ✏️ | — | — | 👁 | — | — |

### Social

| Fonctionnalité | GC | AP | Chef AP | Rém. | Soc. | Form. | DRH | Aud. | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Hôpitaux et prestataires, et leurs conventions | — | — | — | — | ✏️ | — | 👁 | — | — |
| Tarifs des prestataires (versions, actes, import) | — | — | — | — | ✏️ | — | 👁 | — | — |
| Bons de soins (émission) et types de soin | — | — | — | — | ✏️ | — | 👁 | — | — |
| Bons d'urgence, après les soins (validés par le supérieur de l'auteur) | — | — | — | — | ✏️ soumet | — | 👁 | — | — |
| Impression d'un bon, duplicatas compris | — | — | — | — | ✏️ | — | 👁 qui et quand | — | — |
| Bon utilisé (et retrait), annulation d'un bon | — | — | — | — | ✏️ | — | 👁 | — | — |
| Annulation d'un bon d'urgence validé | — | — | — | — | ✏️ chef | — | 👁 | — | — |
| Vérification du code d'un bon | — | — | — | — | 👁 | — | 👁 | — | — |
| Factures des prestataires (saisie, import, annulation) | — | — | — | — | ✏️ | — | 👁 | — | — |
| Contrôle d'une facture et état des écarts | — | — | — | — | 👁 | — | 👁 | — | — |
| Décision sur une ligne, soumission d'une facture (validée par le supérieur de l'auteur) | — | — | — | — | ✏️ soumet | — | 👁 approuve | — | — |
| Relevé des contestations (PDF), une fois la facture validée | — | — | — | — | 👁 | — | 👁 | — | — |
| Consommation médicale (par agent, bénéficiaire, prestataire, mois) et Excel | — | — | — | — | 👁 | — | 👁 | — | — |
| Exclusions de la prise en charge (validées par le supérieur de l'auteur) | — | — | — | — | ✏️ soumet, met fin | — | 👁 approuve | — | — |

### Formation

| Fonctionnalité | GC | AP | Chef AP | Rém. | Soc. | Form. | DRH | Aud. | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Catalogue des formations et organismes formateurs | — | — | — | — | — | ✏️ | 👁 | 👁 | — |
| Sessions de formation et participants (inscriptions validées par le chef) | — | — | — | — | — | ✏️ | 👁 | 👁 | — |
| Besoins de formation des services | — | — | — | — | — | ✏️ | 👁 | 👁 | — |
| Plan annuel de formation (validé par le chef, approuvé par la Direction RH) et suivi du budget | — | — | — | — | — | ✏️ soumet | 👁 approuve | 👁 | — |
| Inscription hors du plan approuvé | — | — | — | — | — | ✏️ soumet | 👁 approuve | 👁 | — |
| Statistiques de formation et Excel | — | — | — | — | — | 👁 | 👁 | 👁 | — |
| Présences, résultats et certificats | — | — | — | — | — | ✏️ | 👁 | 👁 | — |
| Formations et compétences sur la fiche de l'agent | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | — |

### Validation, alertes, administration

| Fonctionnalité | GC | AP | Chef AP | Rém. | Soc. | Form. | DRH | Aud. | Admin |
|---|---|---|---|---|---|---|---|---|---|
| Boîte de validation (ses saisies, celles à valider) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | — |
| Suivi de toutes les opérations en attente | — | — | — | — | — | — | ✅ | — | — |
| Règles d'approbation par la DRH | — | — | — | — | — | — | ✏️ | — | — |
| Erreur du dernier calcul des alertes | — | — | — | — | — | — | — | — | 👁 |
| Référentiels : organisation, grades, fonctions, contrats, documents, motifs, absences, jours fériés, majorations, stages, paramètres, types d'alerte | ✏️ | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | 👁 | ✏️ |
| Référentiel des banques | 👁 | 👁 | 👁 | ✏️ | 👁 | 👁 | 👁 | 👁 | ✏️ |
| Comptes utilisateurs et profils | — | — | — | — | — | — | — | — | ✏️ |
| Messagerie : compte d'envoi des courriels (mot de passe chiffré, jamais affiché), message d'essai | — | — | — | — | — | — | — | — | ✏️ |
| Journal d'audit | — | — | — | — | — | — | 👁 ² | 👁 ² | 👁 ² |

## Remarques

1. Gestion de carrière saisit les coordonnées à l'engagement, mais ne peut pas les relire ni les
   corriger. Seule la Direction RH les lit et les corrige.
2. Le journal d'audit ne montre à chacun que les modules qu'il ouvre. La DRH voit tous les
   modules, l'Auditeur tous sauf la paie et le social. L'Administrateur voit les comptes et les
   référentiels.

Autres points :

- **Alertes de carrière et de retraite** : chaque type d'alerte a ses profils destinataires,
  réglés dans les référentiels. La matrice ne peut donc pas les fixer.
- **Rien ne se supprime** : aucun profil n'a le droit de suppression. Un compte qui part est
  désactivé, un agent sorti garde son matricule.
- **Validation** : qui valide une saisie ne dépend pas du profil mais de la hiérarchie. Ce sont
  les supérieurs de l'auteur, d'après l'affectation de l'agent lié à son compte. Un compte sans
  agent lié ne peut pas faire valider ses saisies.
- **Données sensibles** : les salaires et comptes bancaires sont lus par Rémunération et la DRH.
  Les coordonnées sont lues par la DRH seule. L'Auditeur ne lit ni la paie ni les données de
  santé.
- **Superutilisateur** : il a tous les droits. Il est réservé à l'exploitation, ce n'est pas un
  profil métier.
- Les droits ajoutés à la main dans l'admin Django sont conservés au déploiement. Cette matrice
  décrit les droits par défaut.
