# SyRH user guide

SyRH is the human resources management system of the ARPTC. This guide explains how to sign in,
find your way around, and use the screens that are available today.

> **Where the application stands (December 2026).** Every module of the first version is there: agents and their careers, attendance,
> pay, medical care, training, the lists and the dashboard. Only the **Carrière** page of the menu is not built: careers are kept in the
> agent's record.

This guide is the full reference, screen by screen. For the users, there is a short manual per profile, in French, in
[`docs/manuels`](./manuels/), with the plan of their training.

The application's screens are in French. This guide quotes their labels as they appear on screen,
in **bold**.

## Contents

1. [Signing in](#1-signing-in)
2. [The dashboard](#2-the-dashboard)
3. [Finding your way around](#3-finding-your-way-around)
4. [Your account: password and signing out](#4-your-account-password-and-signing-out)
5. [Reference data (Référentiels)](#5-reference-data-référentiels)
6. [Agents](#6-agents)
7. [Agents' supporting documents (Pièces des agents)](#7-agents-supporting-documents-pièces-des-agents)
8. [Validations](#8-validations)
9. [Alerts (Alertes)](#9-alerts-alertes)
10. [Pay (Paie)](#10-pay-paie)
11. [Social](#11-social)
12. [Training (Formation)](#12-training-formation)
13. [The audit log (Journal d'audit)](#13-the-audit-log-journal-daudit)
14. [System status and mail (Système, Messagerie)](#14-system-status-and-mail-système-messagerie)
15. [Using SyRH on a smaller screen](#15-using-syrh-on-a-smaller-screen)
16. [Common questions](#16-common-questions)

---

## 1. Signing in

1. Open SyRH in your browser. If you are not signed in, you land on the **Connexion** page.
2. Type your **Identifiant** (user name) and your **Mot de passe** (password). The eye icon in the
   password field shows what you typed.
3. Click **Se connecter**.

![The Connexion page, with the Identifiant and Mot de passe fields](./screenshots/01-login.png)

**The code of your phone.** If you open the pay, the medical care or the administration of the system, SyRH also asks for a code
of six digits. The first time:

1. Install an authentication application on your phone, such as Google Authenticator or Microsoft Authenticator. It
   needs no network afterwards.
2. After your password, scan the code on the screen with it.
3. Type the six digits it shows, then click **Vérifier**.

![The first sign-in: scan the code, then type the six digits](./screenshots/221-activation.png)

The next times, only the six digits are asked. A code changes every thirty seconds and serves once. New phone, or a phone lost?
The system administrator resets it, and you scan a new code.

If the user name or password is wrong, a red message says so and the password field is cleared.
Type it again.

![Sign-in refused: "Identifiant ou mot de passe incorrect."](./screenshots/02-login-error.png)

After five failures in a row, the account is locked for fifteen minutes. The system administrator can unlock it sooner.

**Signed out after a pause.** After thirty minutes without touching the page, SyRH signs you out. It warns you one minute
before: click **Rester connecté** to go on. What was not saved is lost. In any case a sign-in lasts twelve hours at most.

![The warning before the sign-out](./screenshots/222-inactivite.png)

**Tips**

- If you opened a link to a specific page before signing in, SyRH takes you to that page once you
  are signed in.
- Forgotten password? SyRH has no reset link: ask the system administrator
  (**Administrateur système**) to set a new one.

## 2. The dashboard

After signing in you arrive on the **Tableau de bord** (dashboard). Every signed-in user can see
it, whatever their profile.

![The dashboard, with the side menu on the left and the top bar](./screenshots/03-dashboard.png)

At the top, for every profile that receives alerts, **Mes alertes** shows how many of your
open alerts are new (not seen yet) and the five soonest, each with its type, the agent (a link
to their file), what it is about, the due date and how far off it is. **Voir toutes les
alertes** opens the [Alertes](#9-alerts-alertes) page. These are real data; a child reaching 25
is one of these alerts.

![The « Mes alertes » card for Gestion de carrière](./screenshots/93-mes-alertes.png)

Below it come the figures of the moment. You see those of the modules you open:

| Figures | For |
| --- | --- |
| Staff: headcount, splits, planned departures | everyone who opens **Agents** |
| **Masse salariale** | Rémunération and the Direction RH |
| **Absentéisme** | those who open **Présences** |
| **Dépenses médicales** | Social and the Direction RH |

- **Effectif** counts the agents « En activité » today, as the list of agents does. Those detached or on leave of absence are
  given apart.
- **Répartition de l'effectif** shows them by service, category, grade, sex or age: click the one you want.
- **Départs prévus** covers the next twelve months: retirement, end of a contract, or an exit already decided. **En retard**
  means the date has passed and the agent is still there.
- **Masse salariale** is what the pay costs the ARPTC: gross pay, legal benefits and employer's contributions. Only the closed
  months appear.
- **Absentéisme** is the rate of the attendance report. The current month stops today.
- **Dépenses médicales** adds up the validated invoices. Dollars and francs are never added together.

In a chart, point at a month (or touch it) to read its figure.

![The whole dashboard of the Direction RH](./screenshots/03b-dashboard-full.png)

If the dashboard shows **Aucun profil ne vous est attribué**, your account has no profile yet and
you can open nothing else. Ask the system administrator to give you a profile.

## 3. Finding your way around

### The side menu

The menu on the left lists the modules you may open. It depends on your **profile** (your role
in the HR department). Modules you have no access to are simply not shown.

The menu has two parts:

- the business modules: **Tableau de bord**, **Agents**, **Pièces des agents**, **Validations**,
  **Stagiaires**, **Journaliers**, **Carrière**, **Présences**, **Paie**, **Social**, **Formation**;
- under **Administration**: **Référentiels**, **Journal d'audit**, **Système**, **Design**.

The module you are in is highlighted in black. Click the **SyRH** logo to go back to the
dashboard.

For example, a user with the **Social** profile only sees Agents, Social and Référentiels:

![The side menu of a Social user: Tableau de bord, Agents, Social, Référentiels](./screenshots/15-menu-social.png)

Which profile sees which module (everyone who opens Agents also sees **Pièces des agents**,
**Stagiaires**, **Journaliers** and **Validations**):

| Profile | Modules in the menu (besides Tableau de bord) |
| --- | --- |
| Gestion de carrière (and its Chef de service) | Agents, Carrière, Référentiels |
| Administration du personnel (and its Chef de service) | Agents, Présences, Référentiels |
| Rémunération (and its Chef de service) | Agents, Paie, Référentiels |
| Social (and its Chef de service) | Agents, Social, Référentiels |
| Formation (and its Chef de service) | Agents, Formation, Référentiels |
| Direction RH | Agents, Carrière, Présences, Paie, Social, Formation, Référentiels, Journal d'audit |
| Auditeur | Agents, Carrière, Présences, Formation, Référentiels, Journal d'audit |
| Administrateur système | Référentiels, Journal d'audit, Système, Design |

Salaries are visible to Rémunération and Direction RH only, and medical care details to Social
and Direction RH only.

### Modules that are not built yet

Carrière opens a page that says
**Ce module n'est pas encore développé** (this module is not built yet). **Paie** opens the
[pay items](#10-pay-paie), **Social** the [providers](#11-social), **Agents** the [agent list](#6-agents), **Pièces des agents** the
agents' documents and **Présences** the [monthly attendance report](#the-monthly-attendance-report-présences).

![The Carrière module: not built yet](./screenshots/06-module-upcoming.png)

### "Accès refusé"

If you type the address of a module that your profile does not include (or follow a link to
one), SyRH shows **Accès refusé** instead of the page. Click **Retour au tableau de bord** to go
back. If you need the module for your work, ask the system administrator.

![Accès refusé: a Social user opening the Paie module](./screenshots/16-access-denied.png)

### The top bar

From left to right, the top bar shows:

- the **title** of the page you are on;
- **Rechercher un agent…**, the agent search field. It is not active yet: it will work once the
  Agents module is built;
- the **theme** switch (see below);
- the **notifications** bell, for the profiles that receive alerts, with the number of new
  alerts (see [What is new](#what-is-new-the-bell-and-vue));
- your **name and profile**, which opens your account menu (see
  [section 4](#4-your-account-password-and-signing-out)).

### Light and dark theme

Use the three round buttons in the top bar to choose how SyRH looks:

- the sun: **Thème clair** (light);
- the moon: **Thème sombre** (dark);
- the screen: **Thème du système**, which follows your computer's setting. This is the default.

SyRH remembers your choice in this browser. The same switch is at the top right of the sign-in
page.

![The dashboard in the dark theme](./screenshots/07-dark-theme.png)

## 4. Your account: password and signing out

Click your name at the top right to open the account menu. It has three entries:
**Mes préférences**, **Changer le mot de passe** and **Se déconnecter**.

![The account menu, open](./screenshots/04-user-menu.png)

### Change your password

1. Click your name, then **Changer le mot de passe**.
2. Type your **Mot de passe actuel** (current password).
3. Type the **Nouveau mot de passe** (new password), then type it again in
   **Confirmer le nouveau mot de passe**.
4. Click **Enregistrer**.

![The Changer le mot de passe form](./screenshots/05-password.png)

A green message, **Mot de passe modifié**, confirms the change. You stay signed in here, but
SyRH signs you out everywhere else, for example on another computer.

The new password must:

- be at least 12 characters long;
- not be made of digits only;
- not be a common password;
- not look too much like your user name or your name.

If it does not meet these rules, or the two new passwords differ, a message under the field says
why.

### Your preferences (Mes préférences)

Click your name, then **Mes préférences**. One setting for now:
**Recevoir le résumé quotidien par courriel**, on by default. Turn it off to stop the morning
email listing your new alerts (see [The daily email](#the-daily-email)); it is saved at once.

![The Mes préférences page](./screenshots/95-preferences.png)

The page shows the address the email goes to. Without one, ask the system administrator to add
it to your account.

### Sign out

Click your name, then **Se déconnecter**. You are back on the **Connexion** page. Sign out when
you leave a shared computer.

## 5. Reference data (Référentiels)

**Référentiels** holds the reference data the other modules rely on: the organisation chart, the
sites, the job classification, the job functions, the contract types, the supporting documents
each event requires, the reasons a career stops or is suspended, the sanction, distinction and
absence types, the banks agents are paid through, and the general parameters (age limits, career
length). Every profile can open it.

Most people only read this screen. The editors of a list (see
[Who changes the reference data](#who-changes-the-reference-data)) also change it here, on every
tab (see [Change the reference data](#change-the-reference-data)).

The screen has seventeen tabs: **Organisation**, **Sites**, **Classification**, **Fonctions**,
**Types de contrat**, **Pièces justificatives**, **Sorties et suspensions**, **Sanctions et
distinctions**, **Absences**, **Jours fériés**, **Heures supplémentaires**, **Types de stage**, **Banques**,
**Paramètres**, **Modèles de documents**, **Circuits de validation** and **Alertes**. On a narrow window, use the arrows at
either end of the tab bar to reach the last ones.

### Organisation

The **Organisation** tab shows the ARPTC's structure as a tree: directions, then départements,
services and bureaux. Each row shows the unit's **Code**, its **Type**, its **Site** and the
dates it was opened (**Ouverture**) and, if it no longer exists, closed (**Fermeture**).

1. Click the arrow in front of a unit to show or hide the units under it.
2. Click **Tout déplier** to open the whole tree, or **Tout replier** to close it.

![The Organisation tab, fully expanded](./screenshots/08-organisation.png)

**Search for a unit.** Type part of a code or name in the **Code ou nom** field. The tree keeps
only the matching units, with the units above them so you can see where they sit.

![Searching for "formation": the matching units and their parents](./screenshots/09-organisation-search.png)

**See the organisation at another date.** The organisation changes over time: a reorganisation
closes some units and opens new ones. By default the tree shows the organisation as it is today.

1. Click the date in the **Organisation au** field.
2. Pick a date in the calendar. Click the month or year at the top of the calendar to jump
   further back.

![The calendar of the Organisation au field](./screenshots/10-organisation-date-picker.png)

The tree now shows the units that existed on that date. For example, in June 2024 the Direction
technique still had a **Service Contrôle** (closed on 1 July 2025), and not the
**Département Contrôle et inspection** that replaced it.

![The organisation on 1 June 2024](./screenshots/11-organisation-2024.png)

### Sites

The **Sites** tab lists the ARPTC's sites: the head office (**Siège**) in Kinshasa and the
provincial representations, with their **Code**, **Nom**, **Ville** and **Statut**.

Turn on **Afficher les sites fermés** to also list sites that have been closed.

![The Sites tab, with closed sites shown](./screenshots/12-sites.png)

### Classification

The **Classification** tab shows the job classification grid as a tree:

- **Catégorie** (category), for example Cadres de direction or Cadres de collaboration;
- **Grade**, inside a category;
- **Échelon** (step), inside a grade.

The **Rang** column gives the order within the level above: the higher the rank, the higher the
position.

![The Classification tab, with the Attaché de 2e classe grade open](./screenshots/13-classification.png)

The search field, **Tout déplier** and **Tout replier** work as in the Organisation tab.

**See the grid at another date.** When the grid is reformed, the old grade is closed and a new
one takes over from the reform date. Change the **Classification au** date to see the grid as it
was. In the demonstration data, **Attaché de 2e classe** had 3 échelons until 1 January 2025.
Since then **Attaché de 2e classe (grille 2025)** has 5.

![The classification on 1 June 2024, before the 2025 reform](./screenshots/14-classification-2024.png)

Every tab with a date keeps its own date and search, so changing one does not move the others.

### Fonctions

The **Fonctions** tab lists the job functions an agent can hold, with their **Code**, **Nom**,
**Nature**, and opening and closing dates. The nature is one of two:

- **Responsabilité**: the holder heads a unit or a team (Directeur, Chef de service, ...);
- **Exécution**: every other post (Juriste, Comptable, Chauffeur, ...).

Posts of responsibility come first, then the others, each in alphabetical order.

The **Niveau hiérarchique** column places a function in the [validation circuit](#8-validations):
**Directeur**, **Chef de service**, **Chef de bureau** or **Attaché de bureau**, from the highest.
A function without a level counts as attaché de bureau: its holder validates nothing.

![The Fonctions tab](./screenshots/14b-fonctions.png)

![The hierarchical level of each function](./screenshots/42-fonctions-niveaux.png)

**Search for a fonction.** Type part of a code or name in the **Code ou nom** field. Capitals and
accents do not matter: "ingenieur" finds "Ingénieur télécoms".

![Searching for "chef": the posts of Chef](./screenshots/14c-fonctions-search.png)

**See the fonctions at another date.** When a fonction is renamed, the old name is closed and the
new one opens on the same day, often with the same code. Change the **Fonctions au** date to see
the list as it was. In the demonstration data, **Chargé d'études** became
**Analyste régulation** on 1 January 2024.

![The fonctions on 31 December 2023, before the rename](./screenshots/14d-fonctions-2023.png)

### Types de contrat

The **Types de contrat** tab lists the kinds of contract an agent can be hired on, such as
CDI, CDD, Stage and Journalier, in alphabetical order. Besides the code, name and dates, two
columns give each type's rules, as **Oui** or **Non**:

- **Durée déterminée**: a contract of this type must have an end date (a CDD or an internship,
  for example);
- **Période d'essai**: a contract of this type may start with a probation period.

These rules will apply when contracts are recorded for each agent, in a later version.

![The Types de contrat tab](./screenshots/14e-types-contrat.png)

Search by code or name works as in the other tabs.

**See the types at another date.** A type that is no longer used is closed and disappears from the
list after its closing date. Change the **Types au** date to see the list as it was: in the
demonstration data, the **Contrat d'apprentissage** was used until 1 January 2023.

![The contract types on 1 June 2022, when the apprenticeship contract was still used](./screenshots/14f-types-contrat-2022.png)

### Pièces justificatives

The **Pièces justificatives** tab answers the question "which documents must I collect for this
event?". It lists every event in an agent's career, from **Engagement** (hiring) to **Formation**
(training), with how many documents each requires.

1. Click the arrow in front of an event to see its documents, or **Tout déplier** to open them
   all.
2. Each document shows its code and an **Exigence** tag:
   - **Obligatoire**: without it, the event cannot be validated;
   - **Facultative**: it can be attached but is not required. For example, ending a dependant's
     status needs a death certificate *or* a divorce judgment, depending on the cause.

An event marked **Aucune pièce exigée** requires no document of its own. **Sortie** (exit) is
one: the document depends on the reason for leaving (a resignation letter, a death certificate),
and each reason will name its own.

![The Pièces justificatives tab, with Engagement opened](./screenshots/14g-pieces.png)

**Search.** Type the name of an event to see it with all its documents, or the name of a document
to see every event that requires it. Here, the decision is required by every career event:

![Searching for "décision"](./screenshots/14h-pieces-decision.png)

**See the documents required at another date.** Change the **Pièces au** date. In the
demonstration data, hiring required the criminal record extract until 1 January 2024:

![The documents required for hiring on 1 June 2023](./screenshots/14i-pieces-2023.png)

### Sorties et suspensions

The **Sorties et suspensions** tab shows two lists, one above the other.

**Motifs de sortie** are the reasons someone leaves for good: retirement, resignation, death,
licenciement, révocation, inaptitude, the end of a CDD or of a contract during probation, the end
of an internship or of a consultancy. Each one names the **Pièce exigée**, the document the exit
rests on (a retirement decision, a resignation letter, a death certificate). Two tags mark the
reasons later steps treat apart:

- **Retraite**: the reason is a retirement; it will count in the retirement forecast and alerts;
- **Décès**: the reason is a death; the [final settlement](#final-settlement-décomptes-finals) goes to the agent's heirs.

The **S'applique à** column says who may leave for the reason: **Agents**, **Stagiaires**,
**Consultants**, or several of them. An agent's exit only offers the reasons that apply to agents;
« Fin de stage » and « Fin de consultance » apply to interns and consultants alone. In the edit
form, the three switches **S'applique aux agents**, **aux stagiaires** and **aux consultants**
set it; a new reason applies to agents, and at least one switch must stay on. Unlike the required
document, they are corrected in place: an exit already recorded keeps its reason.

**Positions de suspension** are the positions that pause a career without ending it, such as a
**Mise en disponibilité** or a **Détachement**. For each one:

- **Pièce exigée**: the document the suspension rests on, usually a decision;
- **Compte dans l'ancienneté**: **Oui** if the time spent in this position counts toward
  seniority and the 30 years of career;
- **Durée maximale**: the longest single period, or **Fixée par la décision** when the decision
  sets it;
- **Renouvellements**: how many times a period may be renewed, or **Sans limite**.

These rules will apply when exits and suspensions are recorded for each agent, in a later
version.

![The Sorties et suspensions tab](./screenshots/14j-sorties.png)

**Search and date.** One search box and one **Au** date serve both lists. The search matches a
code, a name or the required document. Here, "décision" keeps the reasons and the suspension
positions that rest on a decision:

![Searching for "décision"](./screenshots/14k-sorties-decision.png)

### Sanctions et distinctions

The **Sanctions et distinctions** tab shows two lists, one above the other: the **types de
sanction** (avertissement, blâme, retenue sur traitement, mise à pied…) and the **types de
distinction** (lettre de félicitations, prime exceptionnelle, médaille…). Each one names the
**Pièce exigée**, usually the decision. Tags mark what a type asks for when it is recorded:

- **Retenue**: the sanction withholds part of the salary, so it is recorded with a percentage
  (1 to 100 %) and a number of months (1 to 12);
- **Avec période**: the sanction runs to a last day, such as a mise à pied;
- **Avec montant**: the distinction comes with a sum paid once, in Congolese francs.

Once a type has been used for an agent, these tags can no longer change: close the type and open
a new one instead. One search box and one **Au** date serve both lists.

![The Sanctions et distinctions tab](./screenshots/88-referentiels-sanctions.png)

### Absences

The **Absences** tab lists the **types d'absence**: the kinds of leave and absence an agent can
take, and what each one does to pay. SyRH starts with seven: congé annuel, congé de circonstance,
maladie, maternité, mission, absence autorisée and absence injustifiée. For each type:

- **Effet sur la paie**: **Rémunérée** (paid in full), **Transport non versé** (the transport
  allowance is withheld for the days of absence), **Retenue sur salaire** (for now, the
  transport allowance is withheld as well, until the ARPTC says what sick leave deducts) or **Non
  rémunérée** (the days are not paid). [Calcul](#the-months-calculation-calcul) applies it;
- **Pièce exigée**: the document an absence of this type must carry, such as the certificat
  médical for maladie and maternité, or the ordre de mission for a mission. A dash means none;
- **Durée maximale**: the longest absence of this type, in days or months (6 months for maladie,
  3 for maternité). A dash means no limit;
- the tag **Nature : maladie** or **Nature : maternité**: absences of this type follow the rules
  of [sick and maternity leave](#sick-and-maternity-leave-maladie-et-maternité). Such a type needs a
  **Durée maximale** and never counts against annual leave;
- the tag **Compte sur le congé**: the days come off the agent's annual leave balance (the congé
  annuel only);
- the tag **Absentéisme**: the days count in the absenteeism rate of the
  [Présences](#the-monthly-attendance-report-présences) page (at first maladie, absence autorisée
  and absence injustifiée);
- the tag **Sans validation**: absences of this type are recorded without going through the
  validation circuit. By default, every type is validated.

![The Absences tab](./screenshots/96-referentiels-absences.png)

Search by code, name or piece. Change the **Types d'absence au** date to see the list as it was on
that day. Once [absences](#record-an-absence-ajouter-une-absence) of a type have been recorded,
its effect on pay and its rules can no longer change: close the type and open a new one instead.
**Compte dans l'absentéisme** can always change: use **Corriger**. The rate of past months follows.

### Jours fériés

The **Jours fériés** tab lists the public holidays, in calendar order. They are not counted in
[annual leave](#annual-leave-congé-annuel): a congé annuel counts working days, Monday to Friday,
holidays left out. SyRH starts with the eleven holidays of the Democratic Republic of the Congo,
from 1 January (Nouvel an) to 25 December (Noël).

- A holiday without a **year** comes back every year on the same day and month;
- a holiday with a year falls on that date only: a moveable holiday, or one declared for a single
  occasion.

![The Jours fériés tab](./screenshots/100-referentiels-feries.png)

A holiday created by law is added with the day it starts; one that is abolished is closed, so
the leave already counted keeps its days. Change the **Jours fériés au** date to see the list as
it was. In the demonstration data, 6 April and 2 August are holidays from 2023.

### Heures supplémentaires

The **Heures supplémentaires** tab holds the **majoration** of each overtime band (tranche): the
percentage added to the hourly rate.

| Tranche | Hours |
| --- | --- |
| **Jour ouvrable** | Monday to Saturday, outside the night |
| **Nuit** | The night, Monday to Saturday |
| **Repos hebdomadaire** | Sunday, day and night |
| **Jour férié** | A public holiday, day and night, even on a Sunday |

![The Heures supplémentaires tab](./screenshots/110-referentiels-heures.png)

SyRH starts without any rate: enter those of the ARPTC. The hours are sorted by band even before
that. [Calcul](#the-months-calculation-calcul) applies them. Those in the demonstration data are
invented.

When a rate changes, use **Remplacer à une date**. The hours of the night and the monthly ceiling
are on the **Paramètres** tab.

### Types de stage

The **Types de stage** tab lists the kinds of internship offered when an [intern](#interns-stagiaires)
is entered. SyRH starts with two: stage académique and stage professionnel.

![The Types de stage tab](./screenshots/116-types-stage.png)

### Banques

The **Banques** tab lists the banks agents can be paid through, in alphabetical order, with their
code, name and **SWIFT/BIC** code, the international identifier used in bank transfers. A dash
means the SWIFT/BIC has not been recorded. Each agent's bank and account number are in
[Paie → Comptes bancaires](#bank-accounts-comptes-bancaires).

![The Banques tab](./screenshots/14l-banques.png)

Search by code, name or SWIFT/BIC.

**See the banks at another date.** A bank that is renamed or merged is closed and a new one
opened in its place. Change the **Banques au** date to see the list as it was: in the
demonstration data, the **Union des Banques du Kasaï** became the **Union Bank Kivu-Kasaï** on
1 January 2022, keeping its code.

![The banks on 31 December 2021, before the merger](./screenshots/14m-banques-2021.png)

### Paramètres

The **Paramètres** tab shows the numbers SyRH's rules rely on, with their unit:

- **Âge limite des enfants à charge**: the age at which a child stops being a dependant;
- **Nombre maximal d'enfants pris en charge**: how many children at most the school bonus is paid for;
- **Âge de la retraite**: the age at which an agent retires;
- **Durée de carrière avant la retraite**: the years of career, from the hiring date, after which
  an agent retires (whichever of the two comes first);
- **Jours de congé acquis par mois de service**: the days of annual leave an agent earns for
  each month of service (1 by default);
- **Années d'ancienneté pour un jour de congé en plus**: one more day of leave a year for
  each such number of years of seniority (5 by default);
- **Congés de maladie en 12 mois avant une alerte**: the number of separate sick leaves in 12
  months that opens the « Congés de maladie répétés » alert (3 by default);
- **Jours de paie d'un mois complet**: the days counted for an agent absent a whole month (26 by
  default, as on the payslip);
- **Heures de travail d'un jour de paie**: the hours that turn a day's pay into the hourly rate of
  overtime (8 by default);
- **Début de la nuit** and **Fin de la nuit, pour les heures supplémentaires**: the hours counted
  as night work (19 h to 5 h by default);
- **Plafond mensuel d'heures supplémentaires**, per agent: past it, overtime needs the Direction
  RH's approval. Without a value, there is no ceiling.

These values will be used by the dependants, retirement and payroll features of later versions.
A parameter shown as **Non renseigné** has no value at that date.

![The Paramètres tab](./screenshots/14n-parametres.png)

**See the values at another date.** When a value changes, the old one is closed on the day the
new one starts. Change the **Paramètres au** date to see the values as they were: in the
demonstration data, the maximum number of children was 4 until 1 January 2020.

![The parameters on 1 June 2019](./screenshots/14o-parametres-2019.png)

### Change the reference data

If you may change a list, its tab shows an **Ajouter** button and, at the end of each row, a
**⋮** menu. Other users see neither.

![The row menu](./screenshots/14r-edition-menu.png)

Choose the action that matches what happened:

- **Ajouter**: a new row, for example a new fonction. Fill in the form and click
  **Enregistrer**.
- **Corriger**: fix a typing error in a row. The row is changed in place, as if it had always
  been right.
- **Remplacer à une date**: something really changed, for example a fonction renamed or a new
  retirement age. Give the **Date d'effet** and the new values: the current row closes on that
  day and the new one applies from it, so the old values stay visible at earlier dates.
- **Fermer**: the row no longer applies from a date, with nothing to replace it.

![Adding a fonction](./screenshots/14p-edition-ajouter.png)

![Replacing a fonction from a date](./screenshots/14s-edition-remplacer.png)

**When SyRH refuses.** The form says what is wrong next to the field concerned, or at the top
when it is about the whole row, for example a code already used by another open row. Nothing is
saved until every message is resolved.

![A code already used](./screenshots/14q-edition-erreur.png)

Nothing is ever deleted: a row that no longer applies is closed. Every change is recorded in the
audit log, with your name.

#### In the trees: organisation, classification, documents

The **Organisation**, **Classification** and **Pièces justificatives** tabs work the same way,
with a **+** at the end of a row to add something under it:

- in **Organisation**, **Ajouter une direction** above the tree, and **+** on a unit to add a
  sub-unit: its parent, site and type (the level below) are filled in for you;
- in **Classification**, **Ajouter une catégorie**, then **+** on a catégorie to add a grade, and
  on a grade to add an échelon with the next number;
- in **Pièces justificatives**, **+** on an event to add a document it requires; the document
  types themselves are listed and changed in the **Types de pièce** table under the tree.

![Adding a département under a direction](./screenshots/14t-organisation-sous-unite.png)

**Replacing a row that has rows under it.** When you replace a direction, a catégorie, a grade or
a document type at a date, everything still open under it follows: the départements, services
and bureaux of the direction, the grades and échelons of the catégorie, the documents required,
exit reasons and suspension positions that use the document type. They close on the same date
and reopen, unchanged, under the new row. Before you save, the form says how many rows will
follow and asks you to confirm:

![Replacing a direction: six rows will follow](./screenshots/14u-organisation-apercu.png)

If a row under it only opens on or after that date, the replacement is refused and the form
names it: correct or close that row first.

**Closing is stricter.** **Fermer** on a unit, catégorie, grade or document type that still has
open rows under it is refused, and the message names them: close those first, or replace the row
instead. In the same way, a site cannot close while units on it stay open. A site has no
**Remplacer à une date**: correct it, or close it and add a new one.

![The Types de pièce table](./screenshots/14v-types-piece.png)

### Who changes the reference data

The **Gestion de carrière** profiles (its agents and its Chef de service) and the
**Administrateur système** change all the reference data in SyRH, as described above. The
**banks** are changed by the **Rémunération** profiles and the **Administrateur système**, not by
Gestion de carrière.

A reorganisation, a reform, a rename or a merger is recorded by closing the old row on a date and
opening the new one, never by deleting it, so the history stays readable. The administration site
(`/admin/`) still offers the same lists to the administrator, as a fallback. Every change is recorded in the
[audit log](#13-the-audit-log-journal-daudit).

## 6. Agents

**Agents** lists the agents on file and finds any of them by matricule, name, service, grade,
function or status. Every profile that opens Agents can use it.

![The agent list](./screenshots/31-agents.png)

Each row shows the matricule, the name, the service (code and name), the function, the grade and
échelon, and the status. Click a matricule or a name to open the
[agent's summary](#the-agents-summary-fiche-de-lagent). The list shows 25 agents a page; use the
page numbers below it. **Trier par** sorts by name or by matricule.

### Search and filter

- **Matricule ou nom**: type part of a matricule or of a name. Case and accents do not matter,
  and every word must match: `kalonji patrick` finds Mukendi Kalonji Patrick.
- **Service**: choose a unit in the tree. Choosing a direction lists everyone in it, including
  its départements, services and bureaux.
- **Grade** and **Fonction**: the grade and function the agent holds.
- **Statut**: one or several statuses (see below). The list opens on **En activité**; remove it
  to see everyone.
- **Situation au**: the date the list describes. By default, today. Choose another date to see
  where everyone was then: their service, function, grade and status on that day.

The filters combine. The number of matching agents shows above the table; **Effacer les
filtres** goes back to the start. Your search stays when you visit another page and come back,
and the page address carries it, so you can bookmark it or send it to a colleague.

![The staff of the Direction technique, with its services](./screenshots/32-agents-service.png)

### Statuses

Until careers are recorded in SyRH (exits, suspensions), the status comes from the contracts:

| Status | Meaning |
| --- | --- |
| **En activité** | A contract is in force on the date |
| **À venir** | The first contract starts after the date |
| **Sans contrat en cours** | Contracts before the date, none in force on it |
| **Engagement à valider** | Hired in SyRH, but the hiring is not [validated](#8-validations) yet |
| **Sans contrat** | No contract recorded |

Only validated entries count: until its hiring is validated, a new agent has no service,
function, grade or seniority, and a mutation or promotion waiting for validation leaves the
previous post in force.

![Every status, on 1 January 2018](./screenshots/33-agents-statuts.png)

### From any page

The **Rechercher un agent…** box at the top of every page opens this list: type a name or a
matricule and press Entrée.

### The agent's summary (Fiche de l'agent)

Click an agent in the list to open their summary: the whole file on one page, read-only. Every
profile that opens Agents can read it.

![The summary of an agent](./screenshots/40-fiche.png)

- **The header**: the name, the matricule, the status, the **age**, the **seniority** and the
  hiring date. SyRH computes the age and the seniority on today's date: the age in completed
  years, the seniority from the first day of the first contract (shown in years and months, or
  "moins d'un mois"). Breaks between two contracts count; after the last contract has ended, the
  seniority stops at its last day. A validated suspension whose type does not count toward
  seniority (the mise en disponibilité; see **Compte dans l'ancienneté** in Référentiels) stops it
  from its first day until the day before the reprise de service, even past its planned end; a
  détachement keeps it running. Underneath, **dont N jours non comptés** gives the days taken
  out, then **Prochaine annuité le …**, the next anniversary of the seniority (the annual bonus
  will follow it), or **Annuité suspendue** while the suspension lasts. The same count gives the
  30 years of career.
- **Poste actuel**: the service with the units above it (for example `DT › DT-CTL`), the
  function, the grade and échelon with the catégorie, and the contract in force with its end and
  the end of the probation period.
- **Identité**: what was entered at hiring.
- **Coordonnées**: address, phones, email and the person to contact in an emergency; "Non
  renseignées" when they are still missing. Only the **Direction RH** sees this card.
- **Compte bancaire**: the account pay goes to. Only **Rémunération** and **Direction RH** see
  this card.
- **Dépendants**: the agent's wife, then the children from the eldest, each with their date and
  place of birth, the children's age, and their status while they are not validated; or "Aucun
  dépendant enregistré" (see [Record an agent's wife](#record-an-agents-wife-enregistrer-lépouse)
  and [Record a child](#record-a-child-enregistrer-un-enfant)). A dependant whose status has
  ended is shown in grey with the cause and the date, or « 25 ans révolus le … » for a child
  past the age limit (see [End a dependant's status](#end-a-dependants-status-mettre-fin-à-la-qualité-de-dépendant)).
- **Chronologie**: every event of the file, newest first, each with what it changed and whether
  its supporting pieces are all attached (**Complet**) or how many are missing. The contract,
  assignment and classification entered at hiring sit together under **Engagement**. An event
  not validated yet also shows its status (**Brouillon**, **Soumise**, **À approuver**,
  **Rejetée**) and, when it was rejected, the reason. The author of a draft or a rejected event
  sees **Soumettre** next to it (see [Validations](#8-validations)).

![The timeline of an agent](./screenshots/41-fiche-chronologie.png)

While the hiring is not validated, a banner above the cards says so, and the age is the only
figure in the header.

![A new agent whose hiring is still a draft](./screenshots/44-fiche-brouillon.png)

**Pièces** opens the agent's [documents and events](#7-agents-supporting-documents-pièces-des-agents),
where the missing pieces are attached; **Fiche de l'agent** there brings you back.

**Imprimer** opens your browser's print window. The printout keeps the cards only, in the light
theme, on A4, with the print date and your name at the bottom. Choose **Enregistrer au format
PDF** as the printer to keep a PDF copy.

### Hire an agent (Engager un agent)

For **Gestion de carrière** and its head of service. On the Agents list, click **Nouvel agent**.
The form has five steps; **Suivant** moves on once the step's required fields are filled, and
**Précédent** goes back without losing anything.

1. **Identité**: nom, postnom, prénom, sexe, date and place of birth, nationality.

   ![Step 1, Identité](./screenshots/34-engager-identite.png)

2. **Coordonnées**: address, phones, email, the person to contact in an emergency. Optional:
   leave it empty to enter it later. Once the agent is saved, only the **Direction RH** sees
   and corrects them.
3. **Contrat**: the first day of the contract and its type. A fixed-term contract asks for its
   last day; a type with probation offers the end of the probation period. Once the start date
   is set, SyRH proposes the **matricule** on step 1, in the form `AR/0013/26`: the next number,
   then the last two digits of the hiring year. You may change it.

   ![Step 3, Contrat](./screenshots/35-engager-contrat.png)

4. **Poste**: the service (in the organisation tree), the function, the grade and the échelon.
   Only what is open on the contract's first day is offered; changing that date clears a choice no
   longer open. The assignment and the classification start on the contract's first day.

   ![Step 4, Poste](./screenshots/36-engager-poste.png)

5. **Récapitulatif**: everything entered, and the hiring pieces to attach next. If an agent
   already has the same name and date of birth, SyRH shows them with a link: check it is not the
   same person, then tick **Il s'agit bien d'un autre agent**.

   ![The summary, with a possible duplicate](./screenshots/37-engager-recap.png)

Click **Engager l'agent**. SyRH saves everything at once, or nothing: if something is refused (a
matricule already taken, a contract date that does not fit its type…), the form goes back to the
step concerned and shows the reason under the field.

![A matricule already taken](./screenshots/38-engager-erreur.png)

Once saved, the agent's documents page opens: its **Engagement** card lists the hiring pieces
still missing. Attach them with **Joindre** (see [Events and their required pieces](#events-and-their-required-pieces-événements-et-pièces-exigées)).

![The new agent, with the hiring pieces to attach](./screenshots/39-engager-pieces.png)

The hiring is saved as a **Brouillon** (draft): the agent shows as **Engagement à valider** and
is not in force yet. Once every mandatory piece is attached, open the agent's summary and click
**Soumettre** on the Engagement: it goes to your superior for [validation](#8-validations).

Corrections to an agent, later contracts and new posts are still made in the administration site
(`/admin/`) for now. A contract, assignment or classification added there is also a draft, to
submit from the agent's summary; one already submitted cannot be changed until it is validated or
rejected. The **Direction RH** corrects contact details there, on the **Coordonnées**
page, and enters those missing.

### Record a transfer or a function change (Nouvelle affectation)

For **Gestion de carrière** and its head of service, on receipt of the signed decision. The
**Carrière** card of the agent's summary lists the agent's posts under **Postes**, newest first:
the previous unit and function, the new ones, what changed (**Mutation** for the unit,
**Changement de fonction** for the function, or both), the effective date, the decision and the
status.

![The Postes list: a transfer to the treasury bureau as its head](./screenshots/69-fiche-postes.png)

Click **Nouvelle affectation**. The form starts from the current post: enter the effective date,
change the unit, the function or both (only those open on that date are offered), enter the
reference and date of the decision, and click **Enregistrer**.

![Recording a transfer with its decision](./screenshots/70-affectation-ajouter.png)

- The decision reference and date are always required.
- The same unit with the same function is refused: change at least one.
- A post of responsibility (chef de bureau, chef de service, directeur) has one holder per unit.
  When the post is taken on that date, SyRH names its holder: record the holder's own transfer
  first, then the newcomer's. Attachés de bureau and functions such as juriste or chauffeur are
  never limited. The same check applies when hiring an agent.
- The effective date may be in the past or in the future; the decision date cannot be in the
  future. A transfer comes after the agent's latest post, one at a time: while one is a draft or
  awaiting validation, **Nouvelle affectation** is greyed out with the reason.

The transfer is saved as a **Brouillon** and appears on the timeline as **Mutation ou changement
de fonction**, with its decision. Attach the **Décision** on the agent's
[documents page](#events-and-their-required-pieces-événements-et-pièces-exigées), then click
**Soumettre** on the timeline: your superior validates it, with no approval by the Direction RH
unless it switches that on. The agent keeps the previous post until the transfer is validated and
its effective date reached. From then on, the validation circuit follows the new post: entries
waiting for a chef de bureau who has left go to the new one.

![The transfer saved as a draft](./screenshots/71-affectation-brouillon.png)

### Record an interim (Nouvel intérim)

For **Gestion de carrière** and its head of service, on receipt of the signed decision. An
interim (intérim) is an agent holding a post of chef de bureau, chef de service or directeur for a
period, while keeping their own post. The **Carrière** card lists, under **Intérims**, the
interims the agent holds and those in which the agent is replaced (**Remplacé par …**), newest
first: the post, the period, the replaced holder, the decision and the status. An interim in force
today is tagged **En cours**, and the **Poste actuel** card shows it under the function.

![The Intérims list: Mbuyi holds the Direction technique by interim](./screenshots/72-fiche-interims.png)

Open the summary of the agent who will hold the interim and click **Nouvel intérim**. Enter the
first and last days written on the decision, the unit and the function (only posts of
responsibility open on the first day are offered), then the reference and date of the decision,
and click **Enregistrer**. Once the post and the first day are chosen, the form shows the holder
the agent replaces, or says the post is vacant.

![Recording an interim: the replaced holder is shown](./screenshots/73-interim-ajouter.png)

- The decision reference and date are always required; the decision date cannot be in the
  future. The period may be in the past or in the future, and must fall within the agent's
  contract.
- An agent cannot hold their own post by interim.
- A post has one interim at a time, and an agent holds one interim at a time: an overlapping
  period is refused, naming the other interim. A rejected interim still holds its period until
  you correct it.
- A vacant post can be held by interim: no holder is replaced.

The interim is saved as a **Brouillon** and appears on the timeline as **Intérim**. Attach the
**Décision** on the agent's
[documents page](#events-and-their-required-pieces-événements-et-pièces-exigées), then click
**Soumettre** on the timeline: your superior validates it, with no approval by the Direction RH
unless it switches that on. A draft or rejected interim is corrected with **Corriger**; a
validated one is changed by an administrator.

![The interim saved as a draft](./screenshots/74-interim-brouillon.png)

#### Who validates during an interim

From the first day to the last day of a validated interim, the agent holding it validates the
entries that would go to the replaced holder, and the replaced holder no longer sees them in
**Validations**. Entries already submitted move to the interim holder on the first day and back to
the replaced holder the day after the last day. An interim directeur also approves for the
Direction RH. An agent never validates their own entries: when the interim holder entered
something themselves, it goes to the next superior up.

### Record a suspension, a renewal and the return to service

For **Gestion de carrière** and its head of service, on receipt of the signed decision. A
suspension is a **mise en disponibilité** or a **détachement**: while it lasts, the agent and
their dependants receive nothing from ARPTC (no pay, no allowance, no medical care). The
**Carrière** card lists the agent's suspensions under **Positions**, newest first: each period
and its renewals, the decision, the status, **En cours** while it applies today, the **reprise
de service** once recorded, and **Reprise attendue** when the planned end has passed without one.

![The Positions list: a mise en disponibilité and its renewal](./screenshots/75-fiche-positions.png)

Click **Nouvelle suspension**, choose the type (the form shows its longest period and how many
renewals it allows), enter the first and last days written on the decision, then the reference
and date of the decision, and click **Enregistrer**.

![Recording a mise en disponibilité](./screenshots/77-suspension-ajouter.png)

- A period cannot be longer than its type allows: 24 months for a mise en disponibilité; a
  détachement's length is set by its decision. The first day must fall within the agent's
  contract; the decision date cannot be in the future.
- An agent's periods never overlap, and a new suspension waits for the previous one's reprise.
- **Renouveler** appears on the latest validated period: it keeps the type and starts the day
  after. A mise en disponibilité is renewed once; one more renewal is refused with the limit.

![A second renewal is refused](./screenshots/76-renouvellement-refuse.png)

The suspension is saved as a **Brouillon** and appears on the timeline. Attach the **Décision**
on the agent's [documents page](#events-and-their-required-pieces-événements-et-pièces-exigées)
and click **Soumettre**: your superior validates it, with no approval by the Direction RH unless
it switches that on.

![The suspension saved as a draft](./screenshots/78-suspension-brouillon.png)

The suspension does not end on its own: when the agent comes back, click **Reprise de service**
on it, enter the date of return and the decision, attach the decision and submit it. An early or
late return is accepted. Until the reprise is validated, the agent stays suspended, even after the
planned last day.

#### What a suspension changes

From its first day, once validated, and until the day before the validated reprise:

- the agent shows as **En disponibilité** or **Détaché** on their summary and in the agent list,
  where the status filter finds them;
- they neither validate nor approve: the entries that would go to them go to the next superior;
  they cannot submit entries of their own either;
- their post counts as vacant: another chef can be appointed, and an interim of that post shows
  **poste vacant**;
- pay and medical care, when those modules arrive, give nothing to the agent or their dependants.

### Record an exit (Sortie)

For **Gestion de carrière** and its head of service, on receipt of the signed decision or
certificate: a retirement, a death, a licenciement, a révocation, an inaptitude or a resignation
(the reasons are kept in Référentiels → Sorties et suspensions). The agent's record is never
deleted. The **Carrière** card shows the exit under **Sortie**, with its reason, the last day in
service, the decision and the status; for a death, it lists the **ayants droit**: the wife and the
children who were dependants on that day.

![An agent who has retired: the header and the Sortie block](./screenshots/79-fiche-sortie.png)

Click **Enregistrer la sortie**, choose the reason (only those that apply to agents; the form
names the piece it requires), enter
the **last day in service** (included), the reference and date of the decision, and click
**Enregistrer**.

![Recording a retirement](./screenshots/80-sortie-ajouter.png)

- The last day must fall within the agent's contract and cannot come before the latest entry of
  the record (an assignment, a classification, a suspension…). It may be in the future for a
  planned retirement. An agent has one exit.
- Attach the required piece (the retirement decision, the death certificate…) on the agent's
  [documents page](#events-and-their-required-pieces-événements-et-pièces-exigées) and click
  **Soumettre**: your superior validates it, then the **Direction RH approves it**.

#### What an exit changes

From the day after the last day in service, once approved:

- the agent shows as **Sorti** (with **Sorti le …** in the header) and leaves the agent list, which
  shows them again when **Sorti** is chosen in the status filter;
- nothing can be entered for the agent after that day (contract, post, classification, interim,
  suspension, wife, child…); documents can still be added;
- they neither validate nor approve, their post counts as vacant, their seniority stops, and pay
  and medical care, when those modules arrive, give them nothing;
- if they had a SyRH account, it can no longer sign in: the sign-in page says why.

### Retirement forecast (Retraites)

For every profile that opens **Agents**: **Retraites** in the side menu lists the agents in
service by the year they are due to retire. An agent retires at whichever comes first: the
retirement age (65) or the career length (30 years from the hiring date, without the periods
of mise en disponibilité); both values are kept in Référentiels → **Paramètres**. The date shown
is the **last day in service**: the day before the 65th birthday or before the 30th anniversary
of the career.

![The retirement forecast: overdue agents, then one block per year](./screenshots/81-retraites.png)

- **En retard** comes first: agents whose date has passed and whose exit is not recorded yet.
  Record their [exit](#record-an-exit-sortie).
- Then one block per year, with its number of agents. **Horizon** sets how many years are shown
  (1 to 15, 5 by default); **Service** keeps one unit and the units below it; **Motif** keeps the
  age or the career departures.
- The tags **Dans 3 mois**, **Dans 6 mois** and **Dans 12 mois** mark the agents due soon.
  **Carrière suspendue**: the agent is en disponibilité, so only the age is counted until they
  resume. **Données incomplètes**: no validated contract in force, so only the age is counted.
- **Exporter (Excel)** downloads the same list, with the same filters, as an Excel file.

The agent's summary shows the same date, under **Retraite prévue le**, with its tag.

![The forecast on the agent's summary](./screenshots/82-fiche-retraite.png)

### Record a sanction or a distinction

For **Gestion de carrière** and its head of service, on receipt of the signed decision. The
**Carrière** card lists the agent's sanctions and distinctions under **Sanctions et
distinctions**, newest first, each with its type, date, effect, reason, decision and status.

![Sanctions and distinctions on the Carrière card](./screenshots/83-fiche-sanctions.png)

Click **Nouvelle sanction** or **Nouvelle distinction**, choose the type, then enter the date of
effect, the reason, the reference and date of the decision, and click **Enregistrer**. The form
asks only for what the type needs (set in Référentiels → **Sanctions et distinctions**):

- a **retenue**: the percentage withheld and for how many months;
- a **mise à pied**: its **Dernier jour** (the date of effect is its first day) and its deduction;
- a **prime**: the amount in Congolese francs.

![Recording a mise à pied with its deduction](./screenshots/84-sanction-ajouter.png)

![The sanction saved as a draft](./screenshots/85-sanction-brouillon.png)

- The date must fall within the agent's contract and before any exit; the decision cannot be
  dated after the date of effect, nor in the future. Several entries may share a day.
- Attach the decision on the agent's
  [documents page](#events-and-their-required-pieces-événements-et-pièces-exigées) and click
  **Soumettre**: your superior validates it. A **sanction** is then **approved by the Direction
  RH**; a **distinction** needs no approval. Both rules can be changed in Référentiels →
  **Circuits de validation**.

![Recording a prime exceptionnelle with its amount](./screenshots/86-distinction-ajouter.png)

#### What a sanction or a distinction changes

- A mise à pied **does not change the agent's position**: they stay in service, with their
  benefits; its dates are shown on the card and in the timeline.
- The deduction and the amount are recorded for pay, which will apply them once the Paie module
  arrives. Only validated entries count.

#### Who reads the sanctions

Sanctions are confidential. Only **Gestion de carrière**, its head of service, the **Direction
RH** and the **Auditeur** see them, on the card and in the timeline. The other profiles that open
an agent's file see the distinctions only: for them, the sanctions are simply absent.

![The same card, read by the Social profile: the distinctions only](./screenshots/87-fiche-sanctions-lecteur.png)

### Record an absence (Ajouter une absence)

For **Administration du personnel** and its head of service. The **Absences** card on the agent's
summary lists their absences, newest first: the type, the first and last day, the length in
days, the status, the reason and the piece. Every profile that opens Agents reads it.

![The Absences card: a maladie cut short and a congé annuel](./screenshots/98-fiche-absences.png)

Click **Ajouter une absence**, choose the type, enter the first and last day and the reason, and
click **Enregistrer**. Under the type, SyRH recalls what it does to pay and its longest length
(set in Référentiels → [Absences](#absences)); under the dates, the length in days.

![Recording a maladie with its certificat médical](./screenshots/99-absence-ajouter.png)

- **The piece.** When the type needs one (the certificat médical for a maladie, the ordre de
  mission for a mission), choose it in the agent's documents or upload it from the form. A draft
  may wait for its piece; it is required to submit.
- **The dates** fall within a contract in force, before any exit and outside a suspension. Two
  absences of the same agent cannot share a day, and an absence cannot be longer than its type
  allows: SyRH says so under the field.
- **The circuit.** The absence is saved as a **Brouillon**. Click **Soumettre**: your superior
  validates it. After a rejection, **Corriger** reopens the form, then submit it again. A type
  marked **Sans validation** skips the circuit: the absence is **Validée** as soon as it is saved,
  so its piece is needed at once.
- A validated absence can no longer be corrected. Two actions remain:
  - **Retour anticipé**: the agent came back early. Enter the last day actually absent; the
    planned dates stay on the card (« fin prévue le … ») and the length is counted to the new last
    day.
  - **Annuler l'absence**, with a reason: the absence stays on the card, in the timeline and in
    the audit log, marked **Annulée**, but no longer counts.

Only validated absences count. Their effect on pay is recorded for the Paie module, which will
apply it once it arrives.

**For a congé annuel**, under the dates the form also counts the working days of the leave and
the balance left after it: « 5 jours ouvrés · solde après : 3 jours ». When the leave goes beyond
the balance, it says so in orange: the leave can still be recorded and submitted, but it will
need the Direction RH's approval (see [Annual leave](#annual-leave-congé-annuel)).

![A congé annuel beyond the balance](./screenshots/102-absence-solde.png)

**Confidential pieces.** A certificat médical is read only by the profiles its type allows
(Social, Administration du personnel and the Direction RH in the demo). The others see the
absence with **Pièce confidentielle** in place of the file.

### Annual leave (Congé annuel)

The **Congé annuel** card on the agent's summary shows the agent's leave for a year, the current
one by default; choose another year in the list at the top right. Every profile that opens Agents
reads it.

![The Congé annuel card](./screenshots/101-fiche-conge.png)

- **Report**: the days carried in from the previous year (**Solde initial** in the year of the
  opening balance). They must be taken by 31 December: what is left of them shows as **À
  perdre** during the year, and as **Perdus** once the year is over;
- **Acquis**: the days earned so far this year, and for the whole year. An agent earns 1 day per
  month of service, plus 1 day a year for every 5 years of seniority (« dont 2 jours
  d'ancienneté »). Both numbers are set in Référentiels → [Paramètres](#paramètres). A month of
  suspension earns nothing;
- **Pris**: the working days of validated congés annuels; **En attente**: those submitted and
  not yet validated, which already count;
- **Solde**: report + acquis − pris − en attente. A negative balance carries into the next year
  and comes off its days.

Below, the year's congés annuels with their working days, Monday to Friday, holidays left out (see
[Jours fériés](#jours-fériés)).

**Beyond the balance.** When a congé annuel is submitted for more working days than the balance
on its first day, it goes on to the **Direction RH** after your superior, whatever the circuit of
absences says. The **Validations** page shows why: « Au-delà du solde : 3 jours. » Nothing is
refused for the balance.

![A leave beyond the balance on the Validations page](./screenshots/103-validations-au-dela.png)

**Solde initial.** When SyRH starts, **Administration du personnel** and its head of service
record each agent's balance from the paper register: click **Solde initial**, enter the year, the
days left on 1 January of that year (half days and negative balances allowed) and the reason, and
click **Enregistrer**. Then **Soumettre**: your superior validates it. Once validated, it replaces
the carry of that year and SyRH computes nothing before it. Without one, SyRH counts from the
agent's first contract. An agent has one opening balance; it can be corrected while it is a draft
or rejected, never deleted.

### The leave planning (Planning des congés)

**Planning des congés** in the menu shows a month of congés annuels for every profile that opens
Agents: one row per agent in service, one column per day. Weekends and holidays are shaded;
validated leave is filled, leave awaiting validation hatched (point at a day to read the leave's
dates). Choose a **Service** (sub-units included) and move from month to month with the arrows.
Click an agent to open their summary at the **Congé annuel** card.

![The Planning des congés page](./screenshots/104-planning-conges.png)

On a phone, the grid scrolls sideways; the agents' names stay in place.

### Sick and maternity leave (Maladie et maternité)

Both are recorded with **Ajouter une absence** and their certificat médical, like any absence
(see [Record an absence](#record-an-absence-ajouter-une-absence)), with a few rules of their own.

**Maladie.** Under the dates, the form shows the agent's sick leave over the 12 months ending on
the last day: « Cumul de maladie sur 12 mois : 60 jours sur 184 ». It adds up every certificate,
in calendar days, validated or awaiting validation. Six months are counted from the first day of
the leave, so 181 to 184 days.

- A single absence longer than six months is refused.
- When several certificates together pass six months, the form says so in orange. The leave can
  still be submitted: after your superior, it goes on to the Direction RH, with « Au-delà de six
  mois de maladie : N jours » on the **Validations** page.
- The **Absences** card shows the cumul today (**Maladie sur 12 mois**).

![A sick leave past six months of cumul](./screenshots/105-absence-maladie.png)

The reason (**Motif**) is read by every profile that opens Agents: do not write a diagnosis there.

**Maternité.** Offered for female agents only. Enter the first day: SyRH sets the last day three
months later, or the last day of the contract when it ends sooner. The expected and actual birth
dates are optional and do not move the leave.

![A maternity leave: SyRH sets the last day](./screenshots/106-absence-maternite.png)

Once the leave is validated, **Date de naissance** on the card records or corrects the actual
date, and **Retour anticipé** an early return. Only Administration du personnel, Social, their
heads of service and the Direction RH see the birth dates.

Their days for pay are on the **Relevé pour la paie** page, below.

### Overtime (Heures supplémentaires)

**Heures supplémentaires** in the menu lists every overtime entry, newest first, for every profile
that opens Agents. Filter by **Matricule ou nom**, **Mois** (the month the work starts in),
**Service** (sub-units included) and **Statut**. Click an agent to open their summary at the
**Heures supplémentaires** card.

![The Heures supplémentaires page](./screenshots/111-heures-sup.png)

**Enter overtime.** For Administration du personnel and its head of service, once the work is done
and with the authorisation signed beforehand. Click **Ajouter des heures**:

1. choose one or more **Agents** who did the same work at the same time;
2. enter the **Date**, the start (**De**) and the end (**À**), by quarters of an hour. An end at or
   before the start is on the next day;
3. describe the work (**Travail effectué**);
4. under **Autorisation préalable**, enter its date, who signed it, and attach the signed document.
   A copy goes into each agent's file;
5. click **Enregistrer et soumettre**.

![Two agents, with the bands and the ceiling warning](./screenshots/112-heures-dialog.png)

SyRH shows how the hours split between the
[bands](#heures-supplémentaires) before you save: here a Saturday from 18 h to 2 h gives 1 hour of
working day, 5 of night and 2 of weekly rest.

SyRH refuses:

- work that has not ended yet, or longer than 12 hours;
- an authorisation dated after the day of the work;
- an agent out of contract, suspended or absent that day, or with other overtime at the same time.

If one agent is refused, nothing is saved: SyRH names each one and says why. Remove them, or
correct the entry, and save again. In the same way, an absence cannot be recorded over a day of
overtime until the overtime is cancelled.

**Who validates.** Your superior, on the **Validations** page. When the agent's hours of the month,
validated or waiting, pass the ceiling, the dialog warns you and the entry then goes on to the
Direction RH, with « Au-delà du plafond mensuel : 11 h sur 10 h. ».

**On the agent's summary**, the card gives the month's total and every entry. Correct a rejected
entry there, then submit it again. A validated entry does not change: click **Annuler les heures**,
give the reason, and enter it again if needed.

![The Heures supplémentaires card](./screenshots/113-fiche-heures.png)

### The monthly statement for pay (Relevé pour la paie)

**Relevé pour la paie** in the menu (formerly « Absences pour la paie ») shows, for a month, the
days of absence that change each agent's pay, and the overtime. Administration du personnel,
Rémunération, their heads of service and the Direction RH read it. Nothing is typed there: the
figures come from the validated absences and overtime.

![The Relevé pour la paie page](./screenshots/107-absences-paie.png)

How the days of absence are counted:

- only absences that change pay count: **Non rémunérée**, **Retenue sur salaire** and **Transport
  non versé**. Paid absences are left out;
- Monday to Saturday, without Sundays and public holidays. The calendar days are shown next to
  them. An absence recorded Monday to Friday counts 5 days; run it to Saturday to count 6;
- an agent absent the whole month counts 26 days, whatever the month's length. An agent who worked
  at least one day never counts more than 25. The 26 is the parameter **Jours de paie d'un mois
  complet**.

**Heures supplémentaires du mois** gives each agent's overtime by band. Work that passes midnight
on the last day of a month is split between the two months.

Choose a **Service** (sub-units included) and move from month to month with the arrows.

**Submit the statement.** Once the month is complete, Administration du personnel or its head of
service clicks **Soumettre le relevé**. The statement covers the whole ARPTC, whatever service is
shown. If some absences or overtime are not validated yet, SyRH lists them: they are not counted,
but do not block the statement.

![Submitting the statement, with entries not validated yet](./screenshots/108-releve-soumettre.png)

The figures are then fixed. The author's superior validates or rejects the statement on the
**Validations** page, where the month's name opens the figures.

- **Validated**: the figures are those Rémunération uses.
- **Rejected**: the reason shows on the page. Correct the entries, then click **Soumettre le
  relevé** again; any colleague of the service can do it.

The first statement can be for this month or any earlier one: choose it with care, since the
months before it can no longer be submitted. Then one statement follows another, without a gap.

**Corrections.** When an absence or overtime of a month already validated is recorded late, changed
or cancelled, the fixed figures do not change. The difference appears under **Corrections des mois
précédents** in the next statement, as plus or minus days or hours, once only. The pay of that month settles it as
an [adjustment](#adjustments-of-closed-months-rappels).

### Record a month's absences for a service (Saisie du mois)

For Administration du personnel and its head of service. On **Relevé pour la paie**, click
**Saisie du mois**, choose a service, then the type of absence. Click the days each agent was
absent, then **Enregistrer et soumettre**.

![The Saisie du mois grid, with four days chosen for two agents](./screenshots/109-saisie-mois.png)

- Days that follow each other become one absence. A Sunday or a holiday between two days does not
  separate them; a Saturday left out does.
- Absences already recorded are in violet, hatched until validated. They cannot be clicked, nor can
  Sundays and holidays.
- All the absences are saved and submitted together. If one is refused, nothing is saved and SyRH
  says which agent and why.
- The grid offers the types that need no piece: **Absence autorisée** and **Absence injustifiée** by
  default. Sick, maternity and annual leave are recorded on the agent's summary.
- The service and the month are locked while days are chosen: save, or click **Tout effacer**.

Your superior then validates each absence on the **Validations** page.

### The monthly attendance report (Présences)

**Présences** in the menu shows, for a month, the days each agent was expected at work, present and
absent, and the absenteeism rate. Administration du personnel, its head of service, the Direction RH
and the Auditeur open it. Nothing is typed there: an agent is present unless an absence says
otherwise.

![The Présences page, by agent](./screenshots/114-presences.png)

Choose a **Service** (sub-units included), move from month to month with the arrows, and switch
between **Par agent** and **Par service**. A unit's figures include those of the units below it.

![The same month by service](./screenshots/115-presences-services.png)

How the days are counted:

- **Attendus**: Monday to Friday, without public holidays, while the agent is under contract and not
  suspended. The current month stops today;
- each type of absence has its column, paid or not. **Présents** is what remains. A mission is in its
  own column, not in **Présents**;
- **En formation** counts the days of a validated training: neither present nor absent, so not in the rate;
- **Absentéisme**: the days of the types marked *, divided by the days expected. The types are chosen
  in [Référentiels → Absences](#absences);
- an agent transferred during the month has their days split between the two services.

The figures are always up to date: an absence entered or cancelled late changes a past month.
Absences not validated yet are not counted; the page says how many there are.

**Why it differs from the Relevé pour la paie.** The statement for pay counts Monday to Saturday, a
full month as 26 days, and only the absences that change pay. Its figures are fixed once submitted.

**Exporter (Excel)** gives a file with two sheets, by agent and by service. **Imprimer** prints the
view on screen on A4 landscape; choose **Enregistrer au format PDF** as the printer to keep a PDF.

### The absences of every agent (Absences)

**Absences** in the menu lists every absence, newest first, 25 a page, for every profile that
opens Agents. Filter by **Matricule ou nom**, **Type**, **Service** (the agent's unit on the
absence's first day, sub-units included), period (**Du**, **Au**: the absences that touch it) and
**Statut**. A shortened absence shows its planned end under its dates. Click an agent to open
their summary at the **Absences** card, where absences are recorded.

![The Absences page](./screenshots/97-absences.png)

When agents are in training, or soon will be, **En formation** appears above the list and shows them. The Formation service
enters these days (see [Training](#12-training-formation)): you have nothing to enter.

![The agents in training](./screenshots/212-absences-formation.png)

- An unpaid absence or a congé annuel on a day of training is refused, with the name of the training.
- An unpaid absence entered before the training was known no longer counts on these days, neither here nor for pay. If the
  month was already sent to pay, the next one carries the correction.

### Record a promotion or an échelon advancement (Nouveau classement)

For **Gestion de carrière** and its head of service, on receipt of the signed decision. Open the
agent's summary: the **Carrière** card lists every classification, newest first, with the
classification it follows, its kind (**Promotion** when the grade changes, **Avancement
d'échelon** otherwise), its effective date, its decision and its status.

![The Carrière card: an advancement to the 2025 grid, then a promotion](./screenshots/66-fiche-carriere.png)

Click **Nouveau classement**. Enter the effective date, then choose the grade and the échelon:
SyRH offers only those open on that date and higher than the previous classification (a higher
catégorie, a higher grade, or a higher échelon in the same grade). Enter the reference and date
of the decision, and click **Enregistrer**.

![Recording a promotion with its decision](./screenshots/67-classement-ajouter.png)

- A promotion needs its decision reference and date; they are marked **(obligatoire)** as soon
  as the grade changes. For an échelon advancement they are optional. Moving to the new grid of
  the same grade (same code) is an advancement.
- The effective date may be in the past (a retroactive decision) or in the future. The decision
  date cannot be in the future.
- A new classification comes after the agent's latest one, and only one change at a time: while
  a promotion or an advancement is a draft or awaiting validation, **Nouveau classement** is
  greyed out and says which change to finish first. A rejected change does not block.
- A lower classification is refused here: downgrades will come with sanctions.

The change is saved as a **Brouillon** and appears on the timeline as **Promotion** or
**Avancement d'échelon**, with its decision. The agent keeps the previous grade everywhere until
the change is validated and its effective date reached. Attach the **Décision** to the event on
the agent's [documents page](#events-and-their-required-pieces-événements-et-pièces-exigées)
(required for a promotion), then click **Soumettre** on the timeline. A promotion goes to your
superior, then to the Direction RH for approval; an advancement stops at your superior (see
[Which types need the Direction RH's approval](#which-types-need-the-direction-rhs-approval)).

![The promotion saved as a draft](./screenshots/68-classement-brouillon.png)

While it is a draft or after a rejection, **Corriger** reopens the form; changing the grade turns
an advancement into a promotion or back. Once submitted, it cannot be changed until the decision.

### Record an agent's wife (Enregistrer l'épouse)

For **Administration du personnel** and its head of service, on receipt of the marriage
certificate. Open the agent's summary: the **Dépendants** card shows **Ajouter l'épouse**.

![The Dépendants card of a married agent](./screenshots/50-fiche-dependants.png)

Enter her names, date and place of birth and the date of the marriage, as written on the
certificate, and click **Enregistrer**.

![Adding the wife](./screenshots/51-conjoint-ajouter.png)

- A female agent's husband is never a dependant: the button does not show for a female agent,
  and SyRH refuses it.
- An agent has one wife at a time: once she is recorded, the button disappears until her status
  as a dependant ends (see [End a dependant's status](#end-a-dependants-status-mettre-fin-à-la-qualité-de-dépendant)).
- The marriage cannot be in the future, nor before the birth of either spouse.

The wife is saved as a **Brouillon** and appears on the timeline as **Mariage**. She counts as a
dependant only once validated. Attach the **Acte de mariage** to the Mariage event on the agent's
[documents page](#events-and-their-required-pieces-événements-et-pièces-exigées), then click
**Soumettre** on the timeline: it goes to your superior (see [Validations](#8-validations)).

![The wife saved as a draft](./screenshots/52-conjoint-brouillon.png)

While she is a draft or after a rejection, **Corriger** reopens the form. Once submitted, she
cannot be changed until the decision.

![The Mariage submitted for validation](./screenshots/53-conjoint-soumis.png)

### Record a child (Enregistrer un enfant)

For **Administration du personnel** and its head of service, on receipt of the birth certificate.
The children of a female agent count as well as those of a male agent, and there is no maximum
number. Open the agent's summary: the **Dépendants** card shows **Ajouter un enfant**.

![The Dépendants card with a wife and two children](./screenshots/54-fiche-enfants.png)

Enter the child's names, sex, date and place of birth, as written on the certificate, and click
**Enregistrer**.

![Adding a child](./screenshots/55-enfant-ajouter.png)

- A child is recorded once: when both parents are agents, record the child under one of them
  only. SyRH refuses a child with the same names and date of birth already recorded, and names
  the agent who has it.
- The birth cannot be in the future, nor before the agent's birth.
- A child who has already reached the age limit (25 completed years, see the general parameters)
  is no longer a dependant and is refused.

The child is saved as a **Brouillon** and appears on the timeline as **Naissance**. It counts as
a dependant only once validated. Attach the **Acte de naissance** to the Naissance event on the
agent's [documents page](#events-and-their-required-pieces-événements-et-pièces-exigées), then
click **Soumettre** on the timeline: it goes to your superior (see [Validations](#8-validations)).

![The child saved as a draft](./screenshots/56-enfant-brouillon.png)

While it is a draft or after a rejection, **Corriger** next to the child reopens the form. Once
submitted, it cannot be changed until the decision.

![The Naissance submitted for validation](./screenshots/57-enfant-soumis.png)

### End a dependant's status (Mettre fin à la qualité de dépendant)

For **Administration du personnel** and its head of service. A wife or a child stops being a
dependant on one of these causes, each proved by its own piece:

| Cause | For | Piece to attach |
| --- | --- | --- |
| **Décès** (death) | the wife or a child | Acte de décès |
| **Divorce** | the wife | Jugement de divorce |
| **Mariage de l'enfant** (the child marries) | a child | Acte de mariage |

On the agent's summary, click **Fin de qualité** next to the dependant (it shows only on a
validated dependant). Choose the cause and enter its date, as written on the piece: the form
names the piece to attach. Click **Enregistrer**.

![Ending a child's status for her marriage](./screenshots/59-fin-qualite-ajouter.png)

The end is saved as a **Brouillon** and appears on the timeline as **Fin de qualité de
dépendant**. Until it is validated, the dependant still counts. Attach the piece to that event on
the agent's [documents page](#events-and-their-required-pieces-événements-et-pièces-exigées), then
click **Soumettre**: it goes to your superior (see [Validations](#8-validations)). While it is a
draft or after a rejection, **Corriger** next to the end reopens the form.

![The end saved as a draft](./screenshots/60-fin-qualite-brouillon.png)

- The date cannot be in the future, nor before the marriage (for the wife) or the birth (for a
  child).
- A dependant ends once; the end of a dependant that is not validated yet is refused: correct or
  leave its entry instead.
- **25 years**: nothing to enter. A child stops being a dependant on the day of its 25th
  birthday (the age limit of the general parameters), whatever the reason; the dashboard warns
  90 days before.
- **Remarriage**: once the wife's end is validated, **Ajouter l'épouse** shows again. The new
  marriage cannot precede the end of the previous one.

![A divorced wife, shown in grey; a new wife can be recorded](./screenshots/61-epouse-divorcee.png)

### Interns (Stagiaires)

**Stagiaires** in the menu is the register of interns. It is separate from the agents': an intern has
no matricule and is in no agent list, count or pay. Every profile that opens Agents reads it;
**Administration du personnel** and its head of service keep it.

![The Stagiaires page](./screenshots/117-stagiaires.png)

Filter by name, school (**Établissement**), host unit (sub-units included), type and status. Click a
name to open the intern's page.

#### Enter an intern

Click **Ajouter un stagiaire** and fill in the person, then the internship: first and last day, type,
school (the names already used are suggested), host unit, supervisor (**Encadreur**, an agent in
service on the first day) and, if there is one, the monthly allowance in USD.

![Entering an intern already registered](./screenshots/118-stagiaire-ajouter.png)

If an intern with the same name and date of birth exists, SyRH shows them: open their page and use
**Ajouter un stage** instead. One intern does one internship at a time.

**Enregistrer et soumettre** sends the internship to your superior for [validation](#8-validations).
Once submitted it no longer changes, unless it is rejected. The intern's name and birth details are
then corrected by the head of service or the Direction RH only; the phone and email stay open.

#### Extend, end early or cancel

![An intern's page, with an extended internship](./screenshots/119-stagiaire.png)

- **Prolonger ou terminer**: a new last day, later or earlier, with the reason. It counts once your
  superior has validated it. The first date stays on the page.
- **Annuler le stage**: for an internship that did not take place, with the reason. It stays on the
  page but no longer counts.

Neither is possible once the certificate is issued.

**Documents** holds the scanned papers (PDF, JPEG or PNG), all optional. A wrong one is withdrawn with
a reason, never deleted. Documents, phone and email are read by Administration du personnel, its head
of service and the Direction RH.

#### The certificate (Attestation de stage)

From the last day of a validated internship, click **Établir l'attestation**. The certificate gets its
number (`ATS/2026/0001`, starting again each year) and today's date, once: opening it again shows
the same one. **Imprimer** prints it on A4, for the Direction RH to sign.

![The certificate](./screenshots/120-attestation.png)

Check the dates and the name first: after the certificate is issued, the dates no longer change.

#### The month's allowances (Primes du mois)

**Primes du mois**, at the top of the Stagiaires page, lists what each validated internship with an
allowance gives in a month. A full month gives the full amount; a partial one, the amount × days of
internship ÷ days of the month. The list is always up to date; **Exporter (Excel)** gives it as a
file. Administration du personnel, Rémunération, their heads of service and the Direction RH read it.

![The month's allowances](./screenshots/121-primes.png)

#### Hire an intern

For **Gestion de carrière** and its head of service: **Engager**, on the intern's page, opens
[Engager un agent](#hire-an-agent-engager-un-agent) with the identity, phone and email filled in. If a
phone or email is filled in, add the address and the town, or clear them. The contract starts after
the last day of the internship. Once saved, the intern's page and the agent's summary link to each
other, and the intern gets no new internship.

### Day labourers (Journaliers)

**Journaliers** in the menu is the register of people paid by the day. Like the interns', it is separate
from the agents'. Every profile that opens Agents reads it; **Administration du personnel** and its head
of service keep it. The rates, the amounts and the days worked are read by Administration du personnel,
Rémunération, their heads of service and the Direction RH.

![The Journaliers page](./screenshots/122-journaliers.png)

#### Enter a day labourer

Click **Ajouter un journalier** and fill in the person, then the engagement: first and last day, task
(**Tâche**; the ones already used are suggested), service and daily rate in USD.

![Entering a day labourer already registered](./screenshots/123-journalier-ajouter.png)

If someone with the same name and date of birth exists, SyRH shows them: open their page and use
**Ajouter un engagement** instead. A person has one engagement at a time; a new rate is a new engagement.

**Enregistrer et soumettre** sends the engagement to your superior for [validation](#8-validations). Once
submitted it no longer changes, unless it is rejected.

![A day labourer's page](./screenshots/124-journalier.png)

- **Prolonger ou terminer**: a new last day with the reason, which counts once validated. It cannot come
  before a day already worked.
- **Annuler l'engagement**: for an engagement without any day worked.
- **Documents**: optional, withdrawn with a reason and never deleted, as for an intern.

#### The days worked (Jours prestés)

**Jours prestés**, at the top of the Journaliers page, has one row per person and one box per day. Click
the days worked, then **Enregistrer**: the whole grid is saved at once, or nothing if a day is refused.
Boxes are open within a validated engagement, up to today. Sundays and holidays are in grey; they can be
ticked and are paid at the normal rate.

![The month's days and the statement for pay](./screenshots/125-jours-prestes.png)

#### The statement for pay (Relevé pour la paie)

Below the grid is what the month gives: days × rate for each engagement. At the end of the month, click
**Soumettre le relevé**. Your superior validates it, and its lines no longer change. Months are sent in
order, one at a time, even a month without days; a rejected one is submitted again. **Exporter (Excel)**
gives the same figures as a file.

You can still change a day of a month already sent. The difference comes in the next statement, under
**Corrections des mois précédents**. The months before your first statement are never sent.

#### Hire a day labourer

**Engager**, on their page, works as for [an intern](#hire-an-intern). The contract starts after the last
day worked; from its first day, no day can be ticked any more. Earlier days can still be corrected.

### Certificates, decisions and letters (Attestations et décisions)

The agent's page has a card **Attestations et décisions**: the documents issued for the agent. Gestion de carrière and
Administration du personnel issue them; the Direction RH and the Auditeur read them.

1. Click **Éditer un document** and choose the template, for example **Attestation de service**.
2. SyRH fills the text with the validated record. What the record lacks stands as `[à compléter : …]`: write it, or correct
   the record first. The document cannot be issued while one is left.
3. Read the text again, change it if needed, then click **Éditer**. The PDF opens with its number, such as `AS/0001/2026`.
4. Print it and have it signed.

![A certificate filled from the record](./screenshots/217-editer-document.png)

After an exit, the function, the grade and the contract are those of the last day in service: use **Certificat de fin de
service**.

An issued document does not change. If it is wrong, click **Annuler**, give the reason, take the signed original back, and
issue another one. The cancelled one stays in the list; its PDF is marked **ANNULÉ**.

### The templates (Référentiels → Modèles de documents)

![The templates](./screenshots/218-modeles-documents.png)

**Nouveau modèle** adds one; the pencil corrects one; **Retirer** takes it out of the choices without deleting it.

- **Insérer un champ** puts a piece of the record in the text, such as `{{nom_complet}}`. Only the fields of this list exist.
- `{{e}}` writes « e » for a woman and nothing for a man: `né{{e}}`.
- Two stars on each side make **bold**; « - » at the start of a line makes a list; an empty line separates two paragraphs.
- **Essayer (PDF)** shows the result with an invented agent, before saving.

A template corrected does not change the documents already issued. Its code starts their numbers: it no longer changes after the
first one.

### Lists and reports (Listes)

**Listes**, in the menu, makes any list of the staff. Everyone who opens the agents can use it.

![A list, its filters and its first rows](./screenshots/219-listes.png)

1. Choose a **Liste** to start from: those of SyRH (staff, fixed-term contracts, exits, children, career events, absences,
   trainings), yours, or the ones shared with you. Or choose **Ce que la liste montre** to start from nothing.
2. Set the day, or the period.
3. Choose the **Colonnes**. The arrows beside each one move it.
4. Add **Filtres**: they all apply together. Add **Tris**, three at most.
5. The first 100 rows show below. **Excel** gives them all; **PDF** too, with twelve columns at most.

**Enregistrer** keeps the columns, filters and sorts under a name, not the dates nor the rows. Tick the box to share it. Only its
author can change it (**Remplacer**) or take it out (**Retirer**).

Only validated data is listed. The service of an absence or a training is the agent's on its first day. The phone numbers
and addresses are offered only to those who may read them. Pay and medical care have their own reports, in **Paie** and
**Social**.

### Import existing files (Importer les dossiers existants)

For the **Direction RH**, once, when SyRH goes live: the agents already at the ARPTC are loaded
from a spreadsheet instead of being hired one by one. On the **Agents** page, click **Importer
des dossiers**.

![The import page](./screenshots/62-import-page.png)

1. **Télécharger le modèle** downloads an Excel file with one sheet per kind of row: **Agents**
   (identity and, if known, contact details), **Contrats**, **Affectations**, **Classements**,
   **Épouses**, **Enfants**. Every other sheet names its agent by matricule, so an agent can
   have several contracts, assignments and classifications, from the oldest. The grey line of
   each sheet is an example: SyRH ignores it. The **Codes** sheet lists the contract types,
   units, functions, grades and échelons to use. Copy the existing files into it; dates are
   written `JJ/MM/AAAA`.
2. Choose the filled file and click **Vérifier**. SyRH checks every row with the same rules as
   the screens, saves nothing, and lists each error with its sheet, its row (as Excel numbers it)
   and its column. A row whose agent is refused is not checked further. Correct the file and
   check it again. For 500 agents, count half a minute.

![The errors of a file](./screenshots/63-import-erreurs.png)

3. When the check finds no error, it shows how many rows of each kind will be saved, and
   **Importer** becomes available. Choosing another file requires a new check.

![A file ready to import](./screenshots/64-import-pret.png)

4. **Importer** saves everything, or nothing if an error appears. The imported agents, their
   history and their dependants count as already validated: they do not go through
   [Validations](#8-validations). Each row is recorded in the audit with your name.

![The import done and the list of imports](./screenshots/65-import-fait.png)

- The import only adds agents: a matricule already in SyRH, or twice in the file, is refused.
  Agents keep the matricule written in the file; the next one suggested at hiring follows them.
- The same file cannot be imported twice. **Imports effectués** lists every import with its
  date, its author and what it saved.
- Scanned pieces are attached afterwards on each agent's [documents page](#7-agents-supporting-documents-pièces-des-agents).

## 7. Agents' supporting documents (Pièces des agents)

**Pièces des agents** keeps the scanned copy of each agent's supporting documents: signed
contract, identity document, diploma, decisions, civil-status certificates. Files are PDF, JPEG
or PNG, up to the size set in the **Paramètres** tab (10 Mo in the demonstration). They are stored
encrypted on the server and can only be opened from SyRH, by a signed-in user.

Who can see them: every profile that opens **Agents**. **Gestion de carrière** and
**Administration du personnel** (and their heads of service) also add and retire documents.

### Find an agent's documents

Open **Pièces des agents** in the side menu. In the **Agent** field, type part of the matricule
or of the name, then pick the agent in the list. (Or open the agent's summary and click **Pièces**.) Their documents show newest first, with the
type, the file name and format, the date printed on the document, the size, and when and by whom
it was added. The address of the page keeps the agent, so you can bookmark it or send it to a
colleague.

![The documents of an agent](./screenshots/22-pieces-agent.png)

On each row:

- the arrow-out-of-box icon opens the document in a new tab;
- the arrow-down icon downloads it, with its original name;
- the red eye icon retires it (see below), if your profile may.

### Add a document

1. Click **Ajouter une pièce**.
2. Choose the **Type de pièce**. Only the types open today, and that your profile may read, are
   offered.
3. If you wish, give the **Date de la pièce**: the date printed on the document.
4. Click **Choisir un fichier** and pick the scan.
5. Click **Déposer**. A bar shows the progress, then **Pièce déposée** confirms it.

SyRH refuses a file that is not a PDF, JPEG or PNG, an empty file, a file over the size limit,
and the same file already added for this agent with this type. The reason shows under the field.
A file renamed to `.pdf` without being one is refused too: SyRH reads its content, not its name.

![A Word file refused](./screenshots/24-pieces-ajouter.png)

### Retire a document added by mistake

A document is never deleted. If one was added to the wrong agent, with the wrong type, or is
unreadable, retire it: click the red eye icon, give the reason (10 characters at least), then
**Retirer**. It leaves the list but stays on file. Add the right document again if needed.

![Retiring a document](./screenshots/25-pieces-retirer.png)

Switch on **Afficher les pièces retirées** to see retired documents, greyed, with the reason, who
retired them and when. They still open. A retirement cannot be undone.

![Retired documents shown, with their reason](./screenshots/23-pieces-retirees.png)

### Confidential documents

Some document types are confidential, for example the medical certificate or the identity
document. A lock shows next to their type. Only the profiles chosen for that type see these
documents at all: for the others, they are simply not in the list. The demonstration reserves the
medical certificate to **Social**, its head of service and **Direction RH**.

![A Social user sees the medical certificate, with its lock](./screenshots/26-pieces-confidentielle.png)

Which types are confidential, and for whom, is set by the administrator of the reference data in
the administration site (`/admin/`, **Types de pièce**).

### Events and their required pieces (Événements et pièces exigées)

Below the documents, **Événements et pièces exigées** lists the agent's events, newest first:
the hiring (**Engagement**, the first contract), each **Renouvellement de contrat**, each
**Mutation ou changement de fonction** (a new assignment), each **Promotion** (a new grade) and
each **Avancement d'échelon** (a new échelon in the same grade). An assignment or a
classification dated on the hiring day shows **Engagement (inclus)**: its pieces are those of the
contract.

Each event lists the pieces it requires, as set in **Référentiels → Pièces justificatives**, with
a tick when one is attached and an empty circle when it is missing. The tag at the top right says
**Complet** or how many mandatory pieces are missing. Optional pieces never count as missing.
An event with missing pieces cannot be submitted nor validated. Once submitted, its pieces are
frozen: **Joindre** and the removal disappear, and the card says why. They open again if the
entry is rejected.

![The hiring of an agent, missing the diploma](./screenshots/27-evenements.png)

The pieces required are those in force **on the date of the event**, not today: someone hired in
2015 still needs the criminal record extract that was required until 2024; someone hired in 2025
does not.

#### Attach a piece

1. Click **Joindre** next to the missing piece.
2. Pick one of the agent's documents: those of the right type come first. Documents already
   attached to this event are not offered.
3. Click **Joindre**. The tick appears and the tag updates.

If the scan is not in the file yet, click **Déposer une nouvelle pièce**: the add dialog opens
with the type already chosen, and the new document is attached as soon as it is added.

![Attaching the diploma](./screenshots/28-evenements-joindre.png)

**Joindre une autre pièce** attaches any other document to the event. One document can justify
several events: a decision moving and promoting an agent on the same day counts for both.

![One decision for a transfer and a promotion](./screenshots/29-evenements-mutation.png)

#### Remove a link

Click the cross next to an attached document to remove the link: the document stays in the
agent's file and can be attached again. Retiring a document (above) also takes it off its events,
which may become incomplete again.

#### Confidential pieces

A confidential piece counts for everyone, but only the profiles allowed to read it see the file.
The others see **Pièce confidentielle fournie**.

![A Formation user sees the identity document as provided, without the file](./screenshots/30-evenements-confidentielle.png)

Attaching and removing are done by **Gestion de carrière** and **Administration du personnel**
(and their heads of service); everyone who opens **Agents** sees the events and their status.

## 8. Validations

Who enters does not validate. Every hiring, contract renewal, mutation, promotion, échelon
advancement, wife, child, end of a dependant's status, internship,
[bank account](#bank-accounts-comptes-bancaires) and [loan](#loans-and-advances-prêts-et-avances) entered in SyRH is a **saisie** (an entry) that goes through these steps:

1. **Brouillon**: the author enters it and attaches its pieces. It is not in force.
2. **Soumise**: the author submits it to their superior.
3. **À approuver**: for the types that need it, the directeur approves it for the Direction RH.
4. **Validée**: the entry is in force: the agent's status, post, grade and seniority use it.

At steps 2 and 3, the entry can be **Rejetée** with a reason. It goes back to its author, who
corrects it and submits it again.

**Who validates.** The superior of the author, by function: an attaché de bureau's entry goes to
the chef de bureau of their bureau, a chef de bureau's to the chef de service, a chef de
service's to the directeur. SyRH finds them from the post of each person: their unit and their
function's [hierarchical level](#fonctions). When a post is vacant, the entry goes to the next
level up. The directeur makes no entries. The author never validates their own entry, whatever
their function.

For this, each user account must be linked to its agent. The **Administrateur système** sets it
in the administration site (`/admin/`), on the user's page, under **Circuit de validation**.

The **Validations** entry of the side menu shows how many entries wait for you.

### Submit an entry and follow it

Open the agent's summary and click **Soumettre** on the event, or use **Validations → Mes
saisies**. SyRH refuses while a mandatory piece is missing, and names it.

**Mes saisies** lists everything you entered, with its status. A rejected entry shows the reason:
correct what it says (the pieces on the agent's documents page, the dates in the administration
site), then click **Soumettre** again.

![Mes saisies: an entry rejected with its reason, another validated](./screenshots/47-mes-saisies.png)

### Validate or reject

**À valider** lists the entries waiting for you: the type, the agent, the author and their unit,
the date and how long it has waited, and whether its pieces are complete. Open the agent's
summary or **Voir les pièces** to check them.

![The entries waiting for a chef de bureau](./screenshots/45-validations-a-valider.png)

- **Valider** asks for confirmation. The entry is in force at once, or goes to the directeur when
  its type needs the approval of the Direction RH. When the directeur validates, the same click
  approves it.
- **Rejeter** asks for the reason, in ten characters at least. The author sees it.

![Rejecting with a reason](./screenshots/46-validations-rejet.png)

The directeur sees the entries to approve in the same tab, with **Approuver**.

![Approving for the Direction RH](./screenshots/49-validations-approuver.png)

### Follow every entry (Direction RH)

**Suivi**, for the Direction RH only, lists every entry waiting, where it waits (**Validation** or
**Approbation Direction RH**), the author's unit and for how long.

![Suivi: every entry waiting](./screenshots/48-validations-suivi.png)

### Which types need the Direction RH's approval

In **Référentiels → Circuits de validation**, the Direction RH chooses, for each type of entry,
whether the directeur must approve it after the superior. Everyone can read it. A change applies
to the entries submitted afterwards. At first, the hiring, the promotion, the sanction, the exit,
the exclusion from medical cover, the closing of the pay and the switch to SyRH's pay need it.

![The approval rule of each type of entry](./screenshots/43-circuits-validation.png)

## 9. Alerts (Alertes)

Every morning SyRH looks for the deadlines coming up and opens an **alert** for each one that
enters one of its lead times, for example 90 then 30 days before. Only validated entries count:
a contract, suspension or interim waiting in the validation circuit opens nothing yet.

| Type of alert | Due date | Lead times | Closes when |
| --- | --- | --- | --- |
| Enfant atteignant la limite d'âge | The child's 25th birthday | 90, 30 days | The end of dependant status is validated, the birth date is corrected |
| Fin de période d'essai | The last day of probation | 30, 15 days | The date is corrected |
| Fin de contrat | The last day of a CDD or a stage | 90, 30 days | A validated contract starts the next day (a renewal), the date is corrected |
| Départ à la retraite | The last day in service of the retirement forecast (age or 30 years of career) | 365, 180, 90 days | The date moves (a suspension not counted, a corrected birth date) |
| Fin de suspension | The planned end of the last period of a mise en disponibilité or a détachement | 30, 15 days | A renewal is validated (the alert moves to the new end), the reprise de service is validated |
| Fin d'intérim | The last day of the interim | 30, 7 days | The date is corrected |
| Limite de congé de maladie | For an agent on sick leave: the day their cumul passes six months if the leave goes on | 30 days | The agent comes back |
| Retour de congé de maternité | The day after the leave's last day | 15 days | The leave is shortened (the alert moves) or cancelled |
| Fin de stage | The last day of an intern's internship | 30, 7 days | The internship is extended or ended early (the alert moves) or cancelled |
| Congés de maladie répétés | The day there are no longer 3 separate sick leaves within 12 months | Opens at once | The count falls below 3, or a further leave opens a new alert |

For every type, an agent whose exit is validated on or before the due date gets no alert, and
their open alerts are resolved. Child alerts go to Administration du personnel, its chef de
service and the Direction RH; the five career alerts to Gestion de carrière, its chef de service
and the Direction RH; the sick leave limit and the end of an internship to Administration du personnel, its chef de service and
the Direction RH; the return from maternity leave to the first two; repeated sick leave to the
Direction RH only. Certificates with no working day between them count as one leave. The lead times and the profiles can be changed (see below).

The **Alertes** entry of the side menu shows only for the profiles that receive at least one
kind of alert.

![The open alerts, as Administration du personnel reads them](./screenshots/89-alertes.png)

![The career alerts, as Gestion de carrière reads them](./screenshots/92-alertes-carriere.png)

Each row shows the **Échéance** (the due date) with how far off it is, red within 30 days and
orange within 90, the person (a link to the agent's file or the intern's page), what the alert is about (the child with
their birth date, the contract, the suspension or the interim with its dates, or the reason of
the retirement), the type of alert and the **Délai atteint**: the lead time that opened it. A
deadline found 20 days ahead has two rows, one for 90 days and one for 30.

- **Ouvertes** is the default: the deadlines still ahead, soonest first.
- **Échues** lists the alerts whose day has passed, **Résolues** those whose deadline went away
  (see the last column of the table above). Both show the closed alerts of the last 90 days,
  with the day they closed.
- **Type d'alerte** keeps one kind of alert.

Apart from marking alerts seen (see below), nothing is entered on this page: an alert closes by itself on the next morning's run once its
deadline has passed or gone away.

**Dernier calcul.** The line above the list says when the last run took place and what it
opened, marked past due and resolved. It turns **orange** when no run has taken place today yet
and **red** when the last run failed: tell the system administrator, who reads the error in
Référentiels.

### What is new: the bell and « vue »

Each user keeps track of the alerts they have seen; seeing one does not change it for the other
profiles who receive it. An alert you have not seen yet is **new**:

- the **bell** in the top bar shows how many of your open alerts are new (« 9+ » past nine); it
  shows no number when there are none, and no bell at all for a profile that receives no alert.
  It updates on every page change and every five minutes;
- a click on the bell opens the ten latest open alerts, new ones first with a red dot. Click one
  to mark it seen and open the Alertes page; **Tout marquer comme vu** marks them all;
  **Voir toutes les alertes** opens the page;
- on the Alertes page, a new alert has the **Nouvelle** tag and a **Marquer comme vue** button;
  **Tout marquer comme vu**, above the list, marks every alert you receive, open or closed.

![The bell's panel, with the new alerts first](./screenshots/94-cloche.png)

Opening the page marks nothing: an alert stays new until you click it or mark it. A past due or
resolved alert no longer counts in the bell, seen or not.

### The daily email

After the morning run, each user who receives alerts gets one email listing the alerts that run
opened for them, grouped by type, with the due date, the agent, what it is about and the lead
time, and a link to the Alertes page. No email is sent on a morning without new alerts, nor to
an account without an email address. Turn it off in
[Mes préférences](#your-preferences-mes-préférences).

### Alert types (Référentiels → Alertes)

The **Alertes** tab of Référentiels lists each type of alert with its lead times, the profiles
who receive it and whether it is active. The **Dernier calcul** line is repeated above the
list; for the system administrator, a failed run shows its error there.

![The alert types and the last run](./screenshots/90-referentiels-alertes.png)

The profiles that edit the reference data click the pencil at the end of a row to change:

- the **Délais**: days before the due date, 1 to 730, separated by commas, for example
  `120, 60, 30`;
- the **Profils destinataires**: who reads the alerts of this type;
- **Actif**: an inactive type opens no alert, and its open alerts are resolved on the next run.

![Changing the lead times of an alert type](./screenshots/91-type-alerte-modifier.png)

A change applies from the next morning's run; an alert already open stays open. Every change is
recorded in the audit log.

## 10. Pay (Paie)

The **Paie** module is open to Rémunération, its Chef de service and the Direction RH. It will
compute the monthly pay; for now it holds the **months of pay** (périodes), from their opening to
their closing, the **calculation** of the month's pay, the
[**control report**](#the-control-report-état-de-contrôle) that says why it changed, the **items typed** for the month (éléments du
mois), the **pay items** (rubriques de paie) the payslip is made of, and their **scales**
(barèmes): the amounts and rates each item takes, by date. It also prints the
[payslips](#payslips-bulletins-de-paie) and the [registers and returns](#registers-and-returns-états-et-déclarations) of
a month, keeps the **header** of the payslips (en-tête du bulletin), and makes the
[files of the banks](#bank-transfers-virements) from the agents' [accounts](#bank-accounts-comptes-bancaires). Its
first months are compared with the official payroll in the [parallel run](#parallel-run-double-paie).

### Months of pay (Périodes)

The **Périodes** tab lists the months of pay, newest first. A month is:

- **Ouverte**: it exists, and work on its pay has not started;
- **En cours**: Rémunération works on it, or its closing waits for validation;
- **Clôturée**: its closing is approved, and nothing in it changes any more.

**Voir** shows a month's history: who started it, submitted, validated, rejected or approved its
closing, when, and the reason of a rejection.

![A closed month, its figures and its history](./screenshots/129-paie-periodes.png)

**From opening to closing (Rémunération).**

1. **Ouvrir un mois** opens the month after the last one. Only the very first month is chosen: the
   first one paid with SyRH. One month at a time can be **Ouverte**.
2. **Démarrer le traitement** starts the work, once the month before is closed. The next month can
   be opened while the current one waits for validation, but not started.
3. **Verser la prime de scolarité**, once a year, adds the school bonus to the month in progress,
   usually September or October. The month then carries the mark **Prime de scolarité**. SyRH refuses
   a second month in the same calendar year. **Retirer la prime de scolarité** takes it off, until
   the closing is submitted.
4. **Soumettre la clôture** shows the month's four figures first: the agents paid, the gross total, the
   deductions and the net pay. Confirming **saves the figures** of every agent and sends the month to the
   validation circuit. The month is then locked. While an agent is **À compléter**, the window gives their
   number and **Voir le calcul** instead, and the month cannot be submitted. It cannot either while the
   [control report](#the-control-report-état-de-contrôle) has an anomaly to justify: the window says how
   many, with **Voir l'état de contrôle**. The month's
   [statement for pay](#the-monthly-statement-for-pay-relevé-pour-la-paie) must be validated first:
   until then, the page says so, with a link to it, and the button is not shown.

![The closing waits for the statement for pay](./screenshots/137-paie-cloture-releve.png)

![Choosing the month of the school bonus](./screenshots/135-paie-prime-scolarite.png)

![Submitting the closing of a month](./screenshots/130-paie-soumettre-cloture.png)

![The closing waits for an anomaly](./screenshots/149-paie-cloture-anomalie.png)

The Chef de service — Rémunération validates the closing in **Validations**, then the directeur
approves it for the Direction RH, which closes the month. They approve the figures saved at the submission:
**Validations** shows no amount, and its link opens the month in **Périodes**, with its four figures,
**Voir le calcul** and **Voir l'état de contrôle**. A rejection, with its reason, makes the month editable again, and its calculation
follows the files again: correct it, then submit it again from **Périodes**. The account that submits
must be linked to an agent, as for every entry to validate.

A closed month cannot be reopened by anyone: a correction goes through the next month, as an
[adjustment](#adjustments-of-closed-months-rappels).

**What the saved figures lock.** Once a month is submitted, its figures no longer follow the files: a change
of name, grade or dependant, or a new scale, leaves them as they are. In the same way:

- a [scale](#pay-scales-barèmes) version dated before the end of the month is no longer corrected:
  **Barèmes** shows **Verrouillée** instead of the pencil. Enter a new version;
- a [pay item](#pay-items-rubriques) on one of its payslips keeps its nature, mode, role and base. Its labels,
  its order and its closing date can still change.

A rejection unlocks both, unless an earlier month used them.

### The month's calculation (Calcul)

The **Calcul** tab shows, for any month of pay, what each agent in
service is due: the base salary, the seniority bonus, the interims and overtime, the family
allowances, the school bonus in its month, the housing, the transport, the deductions and the net pay. It opens on the month in
progress. Rémunération, its Chef de service and the Direction RH read it.

Three sums are shown:

- **Total brut**: base salary + seniority bonus + interims + overtime + family allowances + school
  bonus + the gains [added by Rémunération](#the-items-added-by-rémunération), before any deduction.
  Housing and transport are statutory benefits and are not in it.
- **Retenues**: the deduction for unjustified absence, the CNSS, the IPR, the union dues, the
  deductions by decision, the added deductions and the [loans and advances](#loans-and-advances-prêts-et-avances).
- **Net à payer**: total brut + housing + transport paid + added benefits − deductions.

**Voir** also gives the **Prestation**: base salary + transport paid − deduction for absence.

![The calculation of a month](./screenshots/131-paie-calcul.png)

Nothing here is typed. A message says what the page shows:

- **Simulation**: the figures of today, computed when the page opens, from the agents' files, the month's
  statement, the [items of the month](#items-of-the-month-éléments-du-mois) and the scales. To change a
  figure, correct its source.
- **Chiffres enregistrés**: the figures saved when the closing was submitted, with the day and the state of
  the closing. They no longer change.

A month closed before SyRH saved the figures has none, and the page says so.

![A closed month in Calcul](./screenshots/142-paie-calcul-enregistre.png)

**Where the absences and the overtime come from.** A message above the totals says it:

- **Chiffres provisoires**: the month's
  [statement for pay](#the-monthly-statement-for-pay-relevé-pour-la-paie) is not validated yet. The page
  reads the absences and overtime validated so far, so the figures can still change.
- **Relevé validé**: the page reads the statement. An absence or overtime entered, changed or cancelled
  afterwards no longer moves this month: it comes as a correction in the next statement.
- **Ce mois précède le premier relevé**: the month came before the statements and will not have one.

The message also gives the number of agents whose statement corrects earlier months. **Voir** lists these
corrections; their difference is paid or withheld as an [adjustment](#adjustments-of-closed-months-rappels). A second message names the agents whose overtime cannot be
paid because they have no day in service in the month, with their hours.

**How the days are counted.** A full month is 26 days, whatever its length. The days that count run
from Monday to Saturday, without public holidays.

- Each of these days out of service (before a hire, after an exit, during a mise en disponibilité
  or a détachement) removes one day of 26.
- Each of these days of unjustified absence deducts 1/26 of base salary + transport.
- Each of these days of sickness or maternity withholds 1/26 of the transport, and nothing else.
- When the agent's grade or a scale changes during the month, each part of the month is paid at its
  own amounts.

**The seniority bonus (Prime d'ancienneté)**, also called the prime d'annuité, is paid every month:
the amount per year of the agent's grade × their completed years of seniority.

- The years are read on the 1st of the month. An anniversary on the 1st counts that month; on any
  later day, it counts from the next month. Below one year there is no bonus.
- It follows the days due, like the base salary, when the agent is hired, leaves, is suspended or
  changes grade in the month.
- Absences, sickness and maternity do not reduce it.

**The variables** column adds the interim bonus, the overtime and the added gains (**autres**), each shown
below the sum.

- **Interim bonus (Prime d'intérim)**: the amount of the agent's own grade, not of the post they hold by
  interim, for the days of the interim. A full month gives the whole amount. Absences do not reduce it.
- **Overtime (Heures supplémentaires)**: the hourly rate is the base salary / 26 days / 8 hours. Each band
  adds its rate, set in [Référentiels](#5-reference-data-référentiels): hourly rate × hours × (100 % + rate).
  The salary is that of the first day of work in the month: a promotion raises the hourly rate from the next
  month.

None of them changes the CNSS, the IPR or the union dues.

![Overtime, an interim and a deduction by decision](./screenshots/138-paie-calcul-variables.png)

In this example, Ilunga is an AT1, at 990 USD: 990 / 26 / 8 = 4.7596 an hour. Two hours on a working day
at + 30 % give 12.38, and one hour at night at + 60 % gives 7.62. The interim from 10 to 24 December has 13
counted days: 200 / 26 × 13 = 100.00. The 10 % withheld by decision is 99.00.

**The family allowances (Allocations familiales)** are paid every month: an amount for each dependent
child, without a maximum, and one for the wife.

- The dependants are counted on the 1st of the month, or on the first counted day in service of an
  agent hired later. A birth, a marriage, a divorce or a death on the 1st counts that month; on any
  later day, it counts from the next month. So does a child's 25th birthday, the age limit set in the
  general parameters.
- Only validated events count.
- They follow the days due. Absences, sickness and maternity do not reduce them.

**The school bonus (Prime de scolarité)** is paid once a year, with the month chosen in
[Périodes](#months-of-pay-périodes): the amount per child of the agent's grade × their dependent
children, up to **Nombre maximal d'enfants pris en charge** (6). It is paid in full, whatever the
days due. It shows below the family allowances, in the **Famille** column.

**Voir** shows how an agent's figures are reached: the years of seniority, the number of dependants,
the parts of the month, the monthly amounts, the days and the absences. It names no dependant.

![An agent with seven children, in the month of the school bonus](./screenshots/134-paie-calcul-famille.png)

In this example, Mbala has seven children: the family allowances are 7 × 20 = 140.00. The school
bonus is paid for six of them, at 100 USD for an AT1: 6 × 100 = 600.00.

Before choosing the month of the school bonus, check that its scale is entered: without it, every
agent with a child becomes **À compléter**.

![An agent promoted in the month, with two days of absence](./screenshots/132-paie-calcul-agent.png)

In this example, Lukusa is an AT1 until 15 December, then an ATP. The AT1 base salary is 990 USD:
990 / 26 × 13 days = 495.00. The ATP one is 1 210 USD: 1 210 / 26 × 13 days = 605.00. Two days of
absence as an AT1 deduct (990 + 150) / 26 × 2 = 87.69, of which 76.15 of base salary: the deductions
are computed on 1 100 − 76.15 = 1 023.85. Lukusa has 7 completed years and both grades
give 10 USD a year: the bonus is 10 × 7 = 70.00, half of it in each part of the month.

**The deductions (Retenues).** The CNSS (5 %), the IPR and the union dues (2 %) are computed on the
same base: the month's base salary less its part lost to unjustified absence. The bonuses, the
allowances, the housing and the transport are not in it.

- The IPR takes the rate of the bracket the base falls in, on the whole base. A base equal to a
  bracket's ceiling is still in that bracket.
- The rates and the brackets are those in force on the 1st of the month. A new version dated later in
  the month applies from the next one.
- Any other open pay item of nature **Retenue** computed as **Taux × base** is deducted too.

**The deduction by decision (Retenue sur décision)** comes from a validated sanction that carries one: its
rate × the base salary of the days it covers, without the days already lost to an unjustified absence.

- It is taken after the CNSS, the IPR and the union dues, which it does not reduce.
- It stops before the net pay falls below zero; the detail then says **réduite**.
- Rémunération sees its dates, rate and amount only, never the sanction or its reason.

**Part patronale** is what the ARPTC pays on top. It is never deducted from the agent. It shows
**taux à renseigner** until its rate is entered in [Barèmes](#pay-scales-barèmes).

**The CNSS number.** An agent without a CNSS number on the 1st of the month has a pending
affiliation: the CNSS is 0.00, and the other deductions are taken. The page gives the number of
these agents; tick **sans numéro CNSS** to list them. Rémunération and its Chef de service enter
the numbers in Django admin, under **Affiliations à la CNSS**: the agent, the number and the
affiliation date. An agent affiliated on the 1st, or by their first day of work when hired later in
the month, pays the CNSS that month; otherwise, from the next month.

**The CNSS of the earlier months** is withheld with the first pay after the affiliation, for every closed
month where it was pending. Each month has its own line, such as **Cotisation CNSS, octobre 2026**, at the
base and the rate of that month, whatever the salary is today. It does not change the IPR, the union dues or
what the ARPTC pays. It never takes the net pay below zero: the oldest months go first, whole, and **Voir**
says how many wait for the next pay. A month closed without figures is not recovered.

![The CNSS of two earlier months](./screenshots/143-paie-calcul-rattrapage.png)

In this example, Tshimanga was affiliated on 1 December. October and November were paid before: the CNSS of
both is withheld with December, on top of December's own.

![An agent whose CNSS affiliation is pending](./screenshots/136-paie-calcul-cnss.png)

In this example, Kitenge was hired on 10 December and has no CNSS number yet. The base is 570 / 26 ×
18 days = 394.62, in the first bracket: IPR 39.46 and union dues 7.89, so 47.35 in all. The net pay
is 394.62 + 32.61 of [added gains](#the-items-added-by-rémunération) + 117.69 of housing + 58.85 of
transport − 47.35 = 556.42.

**Agents to complete.** An agent whose grade is not recorded, or whose grade has no amount in the
scales, or whose overtime has no band rate, or whose deductions exceed the pay, is marked **À compléter** and left
out of the totals. The month cannot be submitted until every one is completed. Tick **agents à compléter** to list
them, and open one to read what is missing.

**Housing and transport.** Both are amounts per grade, paid by days due. No absence reduces the
housing. The **Avantages** column adds both and the benefits added by Rémunération. Below it are the
transport that sickness or maternity withholds, and the part of the added benefits. **Voir** gives each
amount; **Jours dus** gives the days of absence below the days due.

![An agent on sick leave during the month](./screenshots/133-paie-calcul-maladie.png)

In this example, Bahati is sick from 1 to 23 December, 20 counted days. Six days of transport are
paid: 180 / 26 × 6 = 41.54, and 138.46 is withheld. The base salary, the bonus and the housing are
whole. The ARPTC still has to confirm that sick leave withholds the transport only.

#### The items added by Rémunération

Every open item of [Rubriques](#pay-items-rubriques) counts in the calculation. Its **mode** says how the
amount is found, and its **nature** where it goes: a gain in the gross total, a benefit in the net pay only,
a deduction in the deductions, an employer contribution in what the ARPTC pays on top.

- **Barème par grade**: the amount of the agent's grade, by days due. Absences do not reduce it. A grade
  at 0 in the scale gets nothing.
- **Taux × base**: the rate and the item in force on the 1st of the month. The base salary is the one
  really paid, less the unjustified absence. A gain on the **Total brut** does not count itself, nor
  another gain of the same kind.
- **Montant saisi** and **Quantité × taux**: what is typed in
  [Éléments du mois](#items-of-the-month-éléments-du-mois), in full.

None of them changes the CNSS, the IPR or the union dues, which are on the base salary only.

**A bonus paid once, such as a thirteenth month or a year-end bonus.** Either type it for the agents
concerned, or, for everyone by grade, add an item **Barème par grade** opened on the 1st of the month and
closed on the 1st of the next one, then enter its scale.

**When a scale is missing**, every agent concerned becomes **À compléter**: enter it as soon as the item is
added. **When the deductions exceed the pay**, the agent is **À compléter** too, with the excess in USD. SyRH
does not choose which deduction to reduce: correct one of them.

![The added items in an agent's calculation](./screenshots/140-paie-calcul-elements.png)

In this example, Mbala is an AT1, at 990 USD: the **Prime de fonction** of the grade is 50.00, the **Prime de
rendement** is 3 % of 990 = 29.70, and the **Gratification** typed for the month is 100.00. An advance of
150.00 is withheld.

#### Adjustments of closed months (Rappels)

A decision recorded late can change a month already paid: a promotion validated in December from 1 November, a
child declared late, an absence added or cancelled in the next statement, a scale dated back. The closed month
does not change. SyRH computes it again with today's files and puts the **difference** in the month in progress.
Nothing is typed, and nobody can remove it: to change an adjustment, correct its source.

![The adjustments of the month in progress](./screenshots/155-paie-rappels.png)

- **dont rappels** gives their total on the net pay, plus or minus. The other totals, the gross total and the
  deductions, include them.
- **Voir** gives, for each closed month, why it changed, then the difference item by item. The CNSS, the IPR and
  the union dues are those of that month: an adjustment never moves the month in progress to a higher bracket.
- An absence or overtime recorded late counts once the **statement** of the month in progress is validated, not
  before.

![Why a closed month changed, and the difference item by item](./screenshots/156-paie-rappels-agent.png)

In this example, Tshibangu is promoted from AEP to AGM from 1 November, after November was closed. The base salary
of November lacks 110.00, the housing 30.00 and the transport 15.00, less 20.90 of CNSS, IPR and union dues on the
110.00: 134.10 more with December.

**When the agent owes more than the month pays**, the net pay is 0.00 and the rest waits: this is the **trop-perçu**.
The next pay withholds it, as far as its net pay allows, and so on until nothing is left. Read the **Calcul** tab
before submitting: an agent could receive nothing that month.

**An agent no longer paid in the month**, for example after an exit recorded late, is named above the totals with
the amount due or owed. Their [final settlement](#final-settlement-décomptes-finals) pays or recovers it.

**A closed month that can no longer be computed**, for example because the grade of that time is missing, makes the
agent **À compléter**, with the month in the reason.

A month closed before SyRH saved the figures has no adjustment. Type the difference in
[Éléments du mois](#items-of-the-month-éléments-du-mois).

### The control report (État de contrôle)

The **État de contrôle** tab compares each agent's pay with the month before, item by item, and says why it
changed. Rémunération works on it before the closing; its Chef de service and the Direction RH approve the pay
on it. It opens on the month in progress.

![The control report of the month in progress](./screenshots/147-paie-controle.png)

- The table on the left gives the **totals** of both months. The one beside it leads from one net pay to the
  other: the agents who came in, those who left, those whose pay changed.
- Below, **one row per agent whose pay changed**, with the net pay before and after, the difference and its
  causes. Agents paid the same are only counted. An agent **À compléter** is named, and not compared.
- The **arrow** at the start of a row opens the items: what was paid before, what is paid now, and the effect
  on the net pay. A deduction that grows counts as a minus.

![The items and the causes of a difference](./screenshots/150-paie-controle-agent.png)

In this example, Lukusa is promoted on 16 December and has two days of unjustified absence. Her net pay grows by
250.58: the base salary, the housing and the transport of the new grade, two added items and a gratuity, less
87.69 for the absence. The CNSS and the IPR changed for both reasons.

**Filter** by service, with those under it, by cause, or by the smallest difference. The totals do not follow the
filters. **PDF** and **Excel** download the rows on screen: the files hold salaries, keep them where only the
people concerned can open them. **Comparé à** takes any earlier month that has figures, for information.

A month has no report when the month before has no saved figures, as the first one paid with SyRH. It can be closed
without one.

#### Anomalies and their justification

A difference must come from something recorded: a promotion, an absence, a typed item, a new scale. Two cases are
**anomalies**, marked in red:

- **sans événement enregistré**: a file was changed after a month was paid, with no validated event. For example a
  hiring date corrected by hand. It shows under the cause **Rappel**, with the closed months and the amount it
  gives, to justify once;
- **Sans cause trouvée**: SyRH cannot explain the difference.

An event validated late is not an anomaly: the cause **Rappel** gives its date. The other causes of the agent then
say **réglé par un rappel**. The month after, **Rappels payés avec la paie de…** explains why the pay comes back
to its usual amount. **Trop-perçu** is what was withheld, and what is left. **Prêt ou avance** is a loan that starts,
ends, is suspended, or is cut because the pay is too small.

The closing waits until each anomaly is either corrected in the agent's file or justified in writing:

1. Choose **Voir les anomalies**.
2. Choose **Justifier** under the cause, and write what was corrected and on which decision, in 10 to 500
   characters.
3. **Enregistrer**. The justification shows under the cause, with its author and its date. **Corriger la
   justification** changes it or withdraws it.

![Justifying an anomaly](./screenshots/148-paie-controle-justifier.png)

If the difference changes afterwards, the justification no longer counts and must be written again. Rémunération
and its Chef de service can justify; the Direction RH reads.

The report is **saved when the closing is submitted**, with its justifications, and no longer changes. A rejection
opens it again, and the justifications already written are still there.

### Payslips (Bulletins de paie)

A month has payslips as soon as its closing is submitted. They are PDF files of one A4 page, in French and
English, for Rémunération, its Chef de service and the Direction RH:

- **everyone's, in one file**: **Bulletins de paie**, in **Périodes** under the month's four figures, or at the
  top of **Calcul**. The payslips follow each other by unit, then by name. The file's bookmarks lead to
  an agent;
- **one agent's**: the PDF button at the end of their row in **Calcul**, or **Bulletin de paie** at the
  bottom of their detail.

![A payslip](./screenshots/144-bulletin.png)

Until the Direction RH approves the closing, each page is marked **PROVISOIRE / PROVISIONAL**, and so is the
file name. Do not hand these out: a rejection replaces them. A simulation has no payslip, and neither has a
month closed before SyRH saved the figures.

A payslip prints the saved figures. Printed again later, it is the same, even if the agent's file or the
scales have changed: only **Imprimé le** differs. On the page:

- **Quantité** gives the days, the hours or the quantity, and **Taux, base** the rate. For days it is the
  daily rate, the monthly amount divided by 26, with four decimals;
- **Base imposable** is the base salary less the unjustified absences. It is for information and enters no
  total;
- a CNSS number not yet known prints **en cours / pending**, and the CNSS of a past month names its month;
- an [adjustment](#adjustments-of-closed-months-rappels) follows the month's own line: **Rappel, Salaire de base,
  novembre 2026 / Adjustment, …**. A negative deduction gives money back;
- **État civil** appears only for an agent whose wife SyRH counts as a dependant: SyRH does not record the
  civil status of the others;
- the share ARPTC pays to the CNSS is not printed.

The downloaded files hold salaries: keep them where only the people concerned can open them.

### Payslips by email (Bulletins par courriel)

Once the Direction RH approves a month's closing, SyRH can send each agent their own payslip by email,
as a PDF, at the address of their contact details (**Coordonnées**). The sending is in **Périodes**, in
the closed month's detail, under **Bulletins par courriel**. Rémunération and its Chef de service send;
the Direction RH sees the outcome.

1. Choose the month in **Périodes**, then **Envoyer les bulletins par courriel**.
2. The confirmation says how many agents will receive theirs, and how many have no address. Nobody sees
   the addresses, in SyRH or in its emails: only the agent receives their payslip.
3. **Envoyer**. SyRH's sending service does the work: you can leave the page, or watch it count.

![Sending the payslips of a closed month](./screenshots/173-paie-envoi-confirmer.png)

**What became of each payslip.** The counts give **Envoyés**, **Échecs**, **Sans adresse** and
**Décédés**. **Voir les agents** lists everyone with their outcome and its time; a failure shows the
mail server's answer, such as an address it refuses. Search an agent or keep one outcome.

![What became of each payslip](./screenshots/172-paie-envois.png)

**Sending again.** **Renvoyer ce qui reste** sends only the payslips that have not left: the failures,
and the agents who have an address since. A payslip already sent never leaves twice. When an agent has
no address, the Administration du personnel enters it in their file, then you resend.

- The payslip of a **deceased agent** does not leave: it goes with the final settlement.
- The email gives no amount: the figures are only in the attached PDF.
- If the mail server cannot be reached, SyRH stops and counts the rest as failures; check
  [the mail account](#the-mail-account-messagerie) with the system administrator, then resend.
- An agent who has left still receives the payslip of their last month, if they have an address.

### Parallel run (Double paie)

Before SyRH pays the agents, it computes the same months as the official payroll, and the two are compared item by
item. This is the **Double paie**, in the tab of that name. While it lasts, the official payroll pays: SyRH refuses the
transfers and the emails of these months, their payslips carry **DOUBLE PAIE — NE PAS REMETTRE**, and
**Périodes** marks them **Double paie**. Rémunération and its Chef de service work on it; the Direction RH reads.

**Start it.** Open the first month in **Périodes**, choose it in **Double paie**, then **Démarrer la double paie**. The
month must not be closed yet. The run can be cancelled until its first month is closed.

![The months of the parallel run](./screenshots/174-paie-double.png)

**Import the official figures**, each month:

1. **Importer**, then **Télécharger le modèle**: an Excel file with one row per agent and one column per item, and none
   of SyRH's figures.
2. Copy into it what the official payroll paid. An empty cell counts as zero. **Net à payer** is required, and must be
   what the items give, to the cent.
3. Choose the file, then **Importer**. If SyRH finds errors, it lists them all with their row and saves nothing: correct
   the file and import it again. A new import replaces the last one.

![A file with errors: nothing is saved](./screenshots/175-paie-double-erreurs.png)

**Compare.** **Comparer** shows the totals, the differences by item, then one row per difference: what the official
payroll paid, what SyRH computes, and the effect on the net pay. An agent paid on one side only is one difference.
Before the closing the comparison follows the files day by day; the closing fixes SyRH's side. **PDF** and **Excel**
download it: they hold salaries.

![The two payrolls of a month compared](./screenshots/176-paie-double-comparaison.png)

**Explain every difference**, even of one cent. Choose **Expliquer** on a row, a cause (a rounding, another rule, an error
on one side…) and what differs, in writing. When many agents have the same difference, click the item under **Par
rubrique**, tick the box of the heading, then **Expliquer**: one explanation serves them all. If an amount changes
afterwards, its explanation no longer counts and must be written again.

![One explanation for several agents](./screenshots/177-paie-double-expliquer.png)

**Switch to SyRH.** Once the last two months closed are imported and fully explained, **Soumettre la bascule** appears;
until then the page says what is missing. The Chef de service validates it in **Validations**, then the Direction RH
approves it. Imports and explanations are blocked meanwhile, and open again after a rejection.

![Submitting the switch](./screenshots/178-paie-double-bascule.png)

Once approved, SyRH pays the month after the last one closed, and the official payroll must stop. This cannot be
undone. The months of the run stay readable, and are never paid by SyRH.

**A late change to a month of the run**, such as a promotion entered after the switch, is not paid as an adjustment: SyRH
does not know what the official payroll did. **Calcul** and **État de contrôle** name the agent, the month and the
amount. Check what the agent received, then type what is due or to withhold in
[**Éléments du mois**](#items-of-the-month-éléments-du-mois).

### Bank accounts (Comptes bancaires)

The **Comptes bancaires** tab shows where each agent is paid: the account in force, and the new one when there
is one. Search by name, matricule or account number, or use **Compte** to see only the agents without a
validated account, those waiting or those to correct.

![The agents' bank accounts](./screenshots/151-paie-comptes.png)

**A second person validates each account.** Rémunération and its Chef de service enter; the Direction RH reads.

1. Click **Enregistrer** on the agent's row, or **Changer** for a new bank or number.
2. Choose the bank, type the number as on the bank's document, and give the first day of pay on this account.
3. **Soumettre** sends it to your superior, who finds it in [Validations](#8-validations) with the account it
   replaces.

![Entering an account](./screenshots/152-paie-compte-saisir.png)

Until it is validated, the agent is paid on the former account, or not at all without one. If it is rejected,
the reason shows in the list: **Corriger** submits it again, **Retirer la saisie** drops it. An agent has one
entry at a time.

A validated account no longer changes: enter the next one, from its date. The accounts recorded before this
check existed count as validated.

### Bank transfers (Virements)

Once a month is closed, the **Virements** tab makes the **transfer order** (ordre de virement) and one Excel file
per bank. SyRH sends nothing to the banks: you give them the files. Rémunération and its Chef de service make the
orders; the Direction RH reads them and downloads the files.

![The transfers of a month](./screenshots/153-paie-virements.png)

The first table says where the month's net pay is: already in an order, to transfer now, or waiting. The three add
up to the month's net pay.

1. Choose the month. Read **À virer maintenant** and **En attente**.
2. Click **Créer l'ordre de virement**, check the amount, then **Créer l'ordre**. If an account has changed since
   the page was opened, SyRH asks you to read the figures again.
3. Download the **Excel** file of each bank: name, account number, amount.

An order never changes, and an agent is paid once per month. The files can be downloaded again at any time: they
hold the names, accounts and amounts of that day.

**The agents left out** are listed under **En attente** with the reason: no account, an account waiting, rejected
or valid from a later day, a closed bank. Once their account is validated, **Créer un ordre complémentaire** pays
them, and only them.

#### A transfer sent back by the bank

Open the order with **Voir les virements**, then click **Signaler un retour** on the agent's row and write what the
bank's notice says. Only the Chef de service of Rémunération can, since the agent is then paid again.

![Marking a returned transfer](./screenshots/154-paie-virement-retour.png)

The agent goes back to **En attente** until a **new account** is validated, so that the money does not leave for the
same place. If the number was right, enter the same one again, from today. A mistake is undone with **Annuler le
retour**, until the agent is in a new order.

These files hold names, accounts and salaries: keep them where only the people concerned can open them.

### Items of the month (Éléments du mois)

The **Éléments du mois** tab holds what Rémunération types for one month: a bonus, an allowance, an
advance. It opens on the month in progress. Rémunération and its Chef de service type; the Direction RH
reads.

![The items of the month](./screenshots/139-paie-elements.png)

Above the list is the total of each item. Search by matricule, name or reason, or pick a **Rubrique**.

**Adding (Rémunération).** **Ajouter** asks for:

1. the **Rubrique**, among the items computed as **Montant saisi** or **Quantité × taux** and open on the 1st
   of the month;
2. one or several **Agents**, who all get the same values. If one of them cannot have the entry, nothing is
   saved, and the message names them;
3. the **Montant**, or the **Quantité** and the **Taux unitaire**, in USD, above zero;
4. the **Motif**: the decision or the reason.

![Typing the same bonus for several agents](./screenshots/141-paie-element-ajouter.png)

An agent has one entry per item and month: correct it rather than adding a second one. The agent must have
a day in service in the month. The amount is paid or withheld in full, even for an incomplete month.

The pencil **corrects** the values and the reason, and the bin **removes** the entry, which the audit log
keeps.

**Who checks.** The entries have no validation of their own: they are validated with the month's
closing, by the Chef de service — Rémunération then the directeur. Once the closing is submitted, the page
says so and nothing can be changed; a rejection opens the entries again. Read the list and its totals
before submitting or validating.

If an agent has no day in service left in the month, for example after an exit entered late, **Calcul**
names them with the entry, which is not paid.

#### The agents' share of the care (Quotes-parts des soins)

When the ARPTC leaves part of the medical care to the agent, that part is withheld from the pay. The rate is the parameter
**Soins : quote-part de l'agent**, in **Référentiels**. With no value, there is no share, and nothing to do here.

![The shares to take](./screenshots/203-paie-quotes-parts.png)

1. Click **Quotes-parts des soins**. SyRH lists the agents and what they owe, on the invoices Social has had validated.
2. Choose the **Retenue**: a deduction whose amount is typed. Create one in **Rubriques** the first time.
3. If some shares are in francs, type the rate of the day. It is written in the reason of each entry.
4. Click **Reprendre dans la paie**. Each agent receives one entry, which you can correct like the others.

An agent without a day of service in the month, or who already has an entry of that deduction, stays in the list for later.
If you remove an entry, its share comes back to the list. You see names and amounts only: the care itself is confidential.

### Loans and advances (Prêts et avances)

The **Prêts et avances** tab holds what the ARPTC lent to its agents: **loans** paid back over several months, and
**advances** on the salary. SyRH withholds the instalment each month and stops when everything is paid back.
Rémunération and its Chef de service enter them; the Direction RH reads.

![The loans and the advances](./screenshots/157-paie-prets.png)

Each row gives the instalment, what is left, the month of the last instalment and the state: **En validation**,
**Rejeté**, **À venir**, **En cours**, **Suspendu**, **Remboursé** or **Arrêté**. **Voir** gives the instalments month by
month and the changes.

**To record one:**

1. Choose **Nouveau prêt ou avance**, then the agent. SyRH shows their last net pay, and what their other loans already
   take each month.
2. Choose **Prêt** or **Avance sur salaire**, then the amount, the number of months (120 at most) and the first month
   withheld. It must be a month whose closing is not submitted.
3. Write the reason: the decision or the request.
4. **Soumettre**. Your superior validates it in **Validations**. Nothing is withheld before.

![Entering a loan](./screenshots/158-paie-pret-saisir.png)

The instalment is the amount divided by the months, rounded up to the cent: the last one is smaller. Here, 1 000 USD
over 3 months is withheld as 333.34, 333.34 and 333.32. There is no interest.

**For a loan that started before SyRH**, enter what is left to pay back and the months that remain.

**A validated loan is never edited.** Choose **Voir**, then **Changer le prêt**, and one of:

- **Suspendre la retenue**: for 1 to 24 months. Nothing is withheld, and the last instalment moves by as many months;
- **Remboursement anticipé**: the agent paid back all or part another way, for example in cash. The instalment stays the
  same and the loan ends earlier;
- **Arrêter la retenue**: nothing more is withheld. Use it for a loan entered by mistake, or when the ARPTC gives up
  what is left.

Each change is validated like the loan, and counts from then on. One change at a time can wait. A rejected loan or
change is corrected or withdrawn from this tab.

![Recording an early repayment](./screenshots/159-paie-pret-changer.png)

**In the pay.** Loans and advances are withheld last, once everything else is: the advances first, then the oldest loans.
They never bring the net pay below zero. What the pay cannot bear is withheld after the last month planned. **Calcul**
gives the total, and **Voir** each instalment with what is left. The payslip prints the instalment, with what is left beside it.

![A loan and an advance in an agent's pay](./screenshots/160-paie-calcul-prets.png)

In this example, Kalala has an advance of 200.00, withheld at once, and a loan of 1 500.00 over 10 months: 150.00
withheld, 1 350.00 left.

**No limit protects the net pay**: a large instalment can leave an agent with nothing. Compare it with the last net pay
before you submit. The ARPTC still has to set its rules on amounts.

**An agent who is no longer paid** is named at the top of the tab, with what is still owed. Their
[final settlement](#final-settlement-décomptes-finals) withholds all of it, as far as it can.

**Do not enter an advance twice.** An advance recorded here is withheld on its own: do not type it in
[Éléments du mois](#items-of-the-month-éléments-du-mois) as **Avance sur salaire** as well. Keep that item for an
advance already typed before this tab existed.

#### Bank loans (Prêts bancaires)

An agent who changes bank may still owe a loan to the bank that paid them: that bank can no longer withhold it from
the salary, so it asks the ARPTC to do it. The same comes when an agent dies owing a bank. SyRH withholds it from the
pay and tells you each month what to pay each bank.

**To record one**, from the bank's letter:

1. **Nouveau prêt ou avance**, then **Prêt bancaire**.
2. The **Cause**: **Changement de banque**, or **Décès**. For a death, only agents whose exit by death is validated are
   offered.
3. The **Banque qui a prêté**, and the **Référence de la banque** if the letter gives one.
4. Attach the **Courrier de la banque**, a PDF, JPEG or PNG. Without it the loan cannot be submitted.
5. **Reste dû**: what remains due according to the letter. After a change of bank, the number of months and the first
   month withheld too. After a death there are none: all of it is withheld with the final settlement.
6. The reason, then **Soumettre**. Your superior validates it with the letter in hand, in **Validations**.

![Entering a bank loan after a change of bank](./screenshots/169-paie-pret-bancaire-saisir.png)

**SyRH refuses** a loan from the bank where the agent's account still is: that bank withholds it itself. Change the
account first, in [Comptes bancaires](#bank-accounts-comptes-bancaires).

**In the pay.** The bank loans come last: the ARPTC's advances and loans are withheld first, then the oldest bank
loan. The net pay never falls below zero; what it cannot bear is withheld after the last month planned. The payslip
gives **Retenue pour prêt bancaire** with what is left. The changes are the same as for a loan: **Suspendre la retenue**
when the bank grants a delay, **Remboursement anticipé** when the agent paid the bank directly, **Arrêter la retenue**
when the bank says the loan is settled. Each needs the bank's letter in the reason.

**What to pay each bank** is in [États et déclarations](#registers-and-returns-états-et-déclarations), under
**Retenues pour prêts bancaires**.

### Final settlement (Décomptes finals)

When an agent leaves, the **Décomptes finals** tab settles their account: the leave they did not take, their
indemnities, and what they still owe. Rémunération and its Chef de service prepare it; the Direction RH reads.

![The agents who left and their settlements](./screenshots/161-paie-decomptes.png)

Every agent whose exit is validated is here, with a state: **À préparer**, **En validation**, **Rejeté**, **À payer**,
**Payé** or **Annulé**. Exits from before the first pay of SyRH show when you choose **Avant la première paie** or
search for the agent.

**To prepare one:**

1. Choose **Préparer**. SyRH proposes the **days of leave** left on the last day of service. Change them if needed, by
   half days, and say why. A day is worth the monthly base salary divided by 26.
2. **Ajouter une ligne** for each indemnity, or for a deduction such as equipment not returned: the item, the amount and
   the reason. SyRH does not know how much each indemnity is: type what the decision says.
3. Read the **estimate**: the pay of the month with the settlement, what is withheld and the net pay.
4. **Soumettre**. Your superior validates it in **Validations**. Nothing is paid before.

![Preparing a settlement, with its estimate](./screenshots/162-paie-decompte-saisir.png)

In this example, Mbala worked until 5 December: 256.99 for the month, 28 days of leave at 990 a month, 1 066.15, and
an indemnity of 1 200.00. The net pay is 2 523.14 USD.

**When it is paid.** With the pay of the month of the exit, or with the next one when that month is closed: the agent is
then on the pay with 0 day. Validate it before the closing is submitted; after that, it goes to the next month.

**What the agent owes** is withheld from this pay: what was paid in excess, the CNSS to catch up, then **all that is
left of their loans**, even suspended or not started. The net pay never goes below zero. The tab, **Calcul** and the
payslip show what the agent still owes. Record what they pay back for a loan as a **Remboursement anticipé**.

![A settlement validated, to pay with December](./screenshots/163-paie-decompte-voir.png)

**To change it**: a rejected settlement is corrected or withdrawn here. One already validated does not change: choose
**Voir**, then **Annuler ce décompte** with the reason, and prepare another. Once paid, choose **Compléter** to pay
something that was forgotten.

**If the leave balance changes** after the entry, for example when a leave is cancelled, the validation is refused: reject the
settlement, then correct it.

**After a death**, the pay is left out of the bank transfer. **Virements** and **Voir** name the wife and the children who
were dependants on that day.

**On the payslip**, « Décompte final / Final settlement » is printed under the header. **Calcul** shows the same lines,
and the control report explains them: they never need a justification.

![The settlement in the calculation](./screenshots/164-paie-calcul-decompte.png)

**If nothing is due nor owed**, submit a settlement with 0 day and no line: the exit leaves the list of those to prepare.

### Registers and returns (États et déclarations)

The **États et déclarations** tab gives the pay registers of a month and the figures to declare to the CNSS, the
DGI, the INPP and the ONEM. Rémunération, its Chef de service and the Direction RH read it.

Choose the **Mois** and the **État**. A month is there once its closing is submitted. Until the closing is approved,
its figures are **provisoires**: the page says so, and so do the files.

| État | What it holds |
|---|---|
| **Livre de paie** | Every payslip of the month, line by line, with its totals |
| **Journal de paie** | One row per agent, with a subtotal per unit and the total of the month |
| **Récapitulatif par rubrique et par service** | The total of each item and of each service; what corrects an earlier month is apart |
| **Déclaration CNSS** | Per agent: the CNSS number, the base, the agent's share, ARPTC's share |
| **Déclaration DGI** | Per agent: the dependants, the base, the rate and the IPR withheld |
| **Déclaration INPP**, **Déclaration ONEM** | Per agent: the base and ARPTC's share |
| **Retenues pour prêts bancaires** | For one bank: what was withheld from its borrowers, and what is left |

![The journal of a closed month](./screenshots/165-paie-etats-journal.png)

**Retenues pour prêts bancaires** is made for one bank at a time: choose it in **Banque**. Only the banks that
lent to an agent withheld that month are offered. Each row gives the agent, the bank's reference, the cause, what was
withheld and what is left; the total is what the ARPTC pays the bank. Send the bank its own file only: it lists no
other bank's borrowers. SyRH sends nothing and makes no transfer to the bank.

![What to pay a bank for its loans](./screenshots/170-paie-etats-banque.png)

**Search** an agent, a service or an item: the tables keep only what matches, without the totals. **PDF** and
**Excel** always download the whole document. The files hold salaries: keep them where only the people concerned can
open them. In the Excel file, each row carries its agent and its unit, so you can filter and add up.

![The livre de paie](./screenshots/166-paie-etats-livre.png)

![The summary by item](./screenshots/167-paie-etats-recapitulatif.png)

**A return gives figures to copy** onto the form of the body, in USD. SyRH sends nothing and does not print the
official form. Its rows come in up to three parts:

- the **month** itself;
- **Mois antérieurs**: what corrects an earlier month, with that month on the row;
- **Affiliation en cours**, for the CNSS only: the agents to declare once their CNSS number is known.

![The CNSS return](./screenshots/168-paie-declaration-cnss.png)

**« à renseigner »** means that the rate of ARPTC's share was not entered when the month was closed. The base is given,
the amount is not. Enter the rate in [Barèmes](#pay-scales-barèmes): it counts for the months closed afterwards. The
rates of the INPP and of the ONEM do not come with SyRH.

A return adds up the items whose **Organisme** is that body, in [Rubriques](#pay-items-rubriques).

### Pay items (Rubriques)

The **Rubriques** tab lists every line a payslip can hold, in the order of the payslip: the gains
first, then the deductions, the statutory benefits, and what ARPTC pays on top of the salary.
Each item shows:

- its **code** and **libellé**, with the English label below it, for the bilingual payslip;
- its **nature**: **Gain**, **Retenue** (deduction), **Avantage légal** (housing and transport,
  added to the net) or **Cotisation patronale** (paid by ARPTC, not taken from the agent);
- how it is **computed** (**Calcul**):
  - **Barème par grade**: an amount per grade;
  - **Taux × base**: a rate times the base shown below it, the base salary or the gross total;
  - **Quantité × taux**: days or hours times a rate, both typed in
    [Éléments du mois](#items-of-the-month-éléments-du-mois);
  - **Montant saisi**: an amount typed there, such as an advance;
  - **Calculé par SyRH**: computed by SyRH itself; what it computes is shown below, such as the
    IPR or the family allowances;
- **Déclarée à**, for a deduction or an employer's share: the body whose
  [return](#registers-and-returns-états-et-déclarations) counts it;
- the **Imposable** and **Cotisable** tags. Only the base salary carries both. On an added item they have no
  effect: the IPR and the CNSS are on the base salary only.

![The pay items](./screenshots/126-paie-rubriques.png)

Search by code or label, in French or English, and pick a **Nature** to see only those items.
Change the **Rubriques au** date to see the items as they were on another day.

**Adding or changing an item (Rémunération).** **Ajouter** opens a form with the code, both
labels, the nature, the calculation mode, the two tags and the **Ordre**, the item's place on the
payslip among the items of the same nature. **Taux × base** asks for its **Base**, and **Calculé
par SyRH** for its **Rôle**; only one open item may hold a role. A deduction and an employer's share may
have an **Organisme**: it changes no pay, only the return that counts the item. The menu at the end of a row
corrects an item, **replaces it at a date** (the old item stops on that date and the new one
starts, with its values unless you change them) or closes it. An item that has entries in
**Éléments du mois** keeps its nature, mode and base. An item is never deleted, and every change
is recorded in the audit log. The Direction RH reads the list without these buttons.

### Pay scales (Barèmes)

The **Barèmes** tab lists the items that take values, with the values in force today and the
date they apply from. An item without values yet shows **À renseigner**. Depending on the item,
its values are:

- an **amount per grade**, in USD: base salary, housing, transport, interim bonus, school bonus
  (per child), and seniority bonus (per year of seniority);
- a **rate**: union dues, the CNSS share of the agent, and the shares of ARPTC for the CNSS, the INPP and the ONEM;
- the **IPR brackets**: the rate of the bracket the base salary falls in applies to the whole
  base salary;
- the **family allowances**: an amount per dependent child and one for the wife.

The other items (advances, loans, absences, overtime) take no scale here.

**Voir** shows an item's versions, newest first, and the values of the one chosen: the version
**En vigueur** applies today. A version applies from its date until the next one, so a raise
recorded today for 1 January keeps the current values until 31 December.

![The base salary by grade](./screenshots/127-paie-baremes.png)

**A new version (Rémunération).** **Nouvelle version** opens a form filled with the values in
force: choose the **Date d'effet** and change what changes. For an amount per grade, the form
lists the grades open on that date, each one required (zero is allowed). For the IPR, **Ajouter
une tranche** adds a bracket before the last one, which has no upper limit; each bracket's
**Plafond** must be above the previous one. The pencil at the end of a version corrects it, until a
month from its date on is submitted (**Verrouillée**). A
version is never deleted, and every change is in the audit log.

![A new version of the base salary](./screenshots/128-bareme-nouvelle-version.png)

The CNSS (5 %), union dues (2 %) and family allowances (20 USD per child, 30 USD for the wife)
come with SyRH, from 1 January 2015. The shares ARPTC pays to the CNSS, the INPP and the ONEM, the grade
amounts and the IPR brackets are Rémunération's to enter.

### The header of the payslips (En-tête du bulletin)

The **En-tête du bulletin** tab holds the address printed at the top of the payslips. SyRH comes with the
ARPTC's logo; until an address is entered, the payslips print without one.

![The header of the payslips](./screenshots/145-paie-en-tetes.png)

**Changing it (Rémunération).** **Nouvel en-tête** asks for a **Date d'effet** and an **Adresse** of four lines
at most. **Choisir un autre logo** replaces the ARPTC's with a PNG or JPEG picture of 1 MB at most, and
**Remettre le logo de l'ARPTC** goes back to it. **Aperçu** shows an invented payslip, marked
**SPÉCIMEN**, and saves nothing: check it before **Enregistrer**.

![A new header](./screenshots/146-paie-en-tete-nouveau.png)

A month takes the header in force on its last day; the months before the first header take the first one.
Once a month is closed, the headers it can print are no longer corrected, and the page says why: add a new
one, dated after that month. The Direction RH reads the list without these buttons.

## 11. Social

The **Social** module is open to Social, its Chef de service and the Direction RH. For now it holds the **providers**,
the hospitals, pharmacies, laboratories and opticians the ARPTC has an agreement with, their **price lists**, the **care
vouchers**, the **exclusions** and the **invoices** the providers send.

### Hospitals and providers (Prestataires)

The list shows each provider with its type, its town and the state of its agreement (convention) **today**:

| State | Meaning |
| --- | --- |
| **En vigueur** | An agreement covers today; below, its last day, or **sans fin** |
| **À venir** | Nothing covers today, but an agreement will start |
| **Terminée** | The last agreement has ended |
| **Aucune** | No agreement is recorded |

Find a provider by its code, name or town, or keep one **Type** or one state (**Convention**).

![The list of providers, with the state of their agreement](./screenshots/179-social-prestataires.png)

Click a name to open its card: the contact details, then every agreement, newest first. The Direction RH reads the
same pages, without the buttons described below.

![The card of a hospital, with its two agreements](./screenshots/180-social-fiche.png)

**Add a provider.** **Ajouter un prestataire** asks for a type, a code, a name and a town; the rest can wait. The code
is yours to choose, and is never given to another provider. Enter the agreement in the same form, or untick
**Enregistrer aussi sa convention** and add it later. SyRH refuses a second provider with the same type, name and town.

![A new provider with its agreement](./screenshots/181-social-nouveau.png)

**Correct a provider.** **Corriger**, on its card. When a hospital changes its name or address, correct it here rather
than adding another one, so that everything about it stays together. The [audit log](#13-the-audit-log-journal-daudit)
keeps the old values.

**Renew an agreement.** **Ajouter**, beside **Conventions**, and give the new dates. The last day is included: an
agreement that ends on 31/12 is followed by one that starts on 01/01. Two agreements of a provider cannot overlap. If
the current one has no last day, give it one first, with its pencil.

**End an agreement early.** Click its pencil and change its **Dernier jour couvert**.

Nothing is deleted here. A provider added by mistake can stay without an agreement.

### Price lists (Tarifs)

**Tarifs** holds what each provider charges, act by act. Choose a provider, or click **Voir les tarifs** on its card.

A price list changes over time, so it is kept in **versions**. A version holds the whole list from a date, and applies
until the day before the next one. SyRH opens the one **En vigueur** today; choose another beside the provider.

![The price list of a hospital, in force today](./screenshots/182-social-tarifs.png)

Search the acts by code or label, or keep one **Catégorie**. **Télécharger** gives the version as an Excel file. The
Direction RH reads and downloads; only Social and its Chef de service see the buttons described below.

**See what changed.** **Changements** compares the version with the one before: the prices changed, the acts added and
withdrawn, and the labels or categories changed.

![What changed since the version before](./screenshots/183-social-changements.png)

**Import a new version from Excel.**

1. Click **Nouvelle version** and give the first day the new prices apply.
2. Download the template: **Modèle rempli** already holds the current list, **Modèle vide** holds none.
3. Fill it in: one row per act, with its code, label, unit price and currency (USD or CDF). The category is optional.
   Keep every act: one that is not in the file will have no price.
4. Choose the file, then **Voir les changements**. Nothing is saved yet.
5. Read the changes, then click **Enregistrer la version**.

![The changes of a file, shown before saving](./screenshots/184-social-import.png)

If the file has errors, SyRH saves nothing and lists them with their row and column. Correct the file and choose it
again.

![The errors of a file, by row and column](./screenshots/185-social-import-erreurs.png)

If a version already starts that day, SyRH says so, and the button becomes **Remplacer la version**. The earlier one is
marked **Remplacée**: you can still read it, but it no longer counts.

**Type a new version.** In **Nouvelle version**, start from a copy of the version before, or from an empty list. Then use
**Ajouter un acte**, the pencil to correct an act, and the bin to withdraw it.

> A version counts from its date as soon as it is saved, even while you are still correcting it. No approval is asked.

**Correct a mistake.** **Corriger la date** moves the start of a version. **Annuler la version** sets it aside for good,
and the version before goes on. The [audit log](#13-the-audit-log-journal-daudit) keeps every change.

### Care vouchers (Bons de soins)

**Bons de soins** lists every voucher, newest first. Find one by its number, a name or a matricule; keep a period, a
provider, a care type, a status, or only the emergencies (**Urgences**). Click a number to open its card. The Direction RH reads
the same pages, without the buttons described below.

![The list of care vouchers](./screenshots/186-social-bons.png)

**Issue a voucher.**

1. Click **Nouveau bon** and find the agent by matricule or name.
2. Choose the **Bénéficiaire**: the agent, their wife or a child. Those who are not covered are listed below, with the
   reason.
3. Choose the provider, among those under agreement today, and the care type.
4. Read the last day of validity, then click **Émettre le bon**.

![A new voucher: who is covered, and its last day](./screenshots/187-social-bon-nouveau.png)

A voucher is valid for 30 days, the day of issue included. It ends earlier when a right already known to end does: the
contract, the agreement, an exit, a child's 25 years. SyRH then says why.

SyRH refuses a voucher when the agent is not « En activité » (on détachement, en disponibilité, or gone), and then to
their dependants too. A wife or a child must be validated in the agent's file first.

> A voucher counts as soon as it is issued, and cannot be corrected. Check it before you click. One issued by mistake is
> cancelled, as explained below.

**Record an emergency.** When the care came before the voucher, click **Bon d'urgence**. Give the day of the care, then
the agent, the provider and the reason. SyRH checks who was covered **on that day**. **Soumettre** sends it to your
superior, who finds it in **Validations**; it counts only once validated.

![An emergency's voucher, entered after the care](./screenshots/188-social-urgence.png)

If it is rejected, its card shows the reason. The one who entered it clicks **Corriger et soumettre**: the voucher keeps
its number.

![A rejected emergency, with the reason](./screenshots/189-social-urgence-rejetee.png)

**Change the care types.** **Types de soin** adds a type, renames one, or closes it with its switch. A closed type is no
longer offered, and stays on the vouchers already issued. Renaming one does not change them either.

**Print a voucher.** Open its card and click **Imprimer**: the PDF downloads, and the beneficiary takes the page to the
provider. An emergency's voucher prints once it is validated.

![The printed voucher](./screenshots/192-social-bon-papier.png)

The card lists every print, with its day and who made it. To print again, click **Réimprimer**, then **Imprimer le
duplicata**: the new page is marked « Duplicata n° 1 », then n° 2, so that two copies are never taken for two vouchers.

![The card of a voucher printed several times](./screenshots/190-social-bon-imprime.png)

**Check a voucher.** Each page carries a verification code, in letters and as a QR code. When a provider asks whether a
voucher is genuine:

1. Click **Vérifier un bon**.
2. Type the code, such as `K7QF-2M9X`, or read the QR code with a scanner. Capitals, spaces and the hyphen do not matter.
3. Compare what SyRH shows with the paper: every name and date must be the same.

![A genuine voucher, found by its code](./screenshots/191-social-bon-verifier.png)

« Aucun bon ne porte ce code » means that the paper does not come from SyRH, or that the code was misread. The code is on
the paper only: no page of SyRH shows it. SyRH also warns when the voucher was cancelled, was already used or has expired.

**Follow a voucher.** Its status says where it stands today:

| Status | Meaning |
| --- | --- |
| **Émis** | It can be used |
| **Utilisé** | The care was given. A validated emergency always is |
| **Facturé** | Its provider sent an invoice that carries it. Correct the invoice first if that is a mistake |
| **Expiré** | Its last day has passed and nobody said it was used |
| **Annulé** | It is worth nothing any more |

**Mark it used, or cancel it.** Open its card.

- **Marquer utilisé** asks for the day of the care, as the provider gives it. You can still do it after the last day, for a
  day when the voucher was valid. If the day is wrong, click **Retirer l'utilisation** and mark it again.
- **Annuler le bon** asks for a reason, and is final. The voucher no longer prints, and the check of its code says that it
  is cancelled. Only the Chef de service cancels a validated emergency.

![The card of a voucher that was used](./screenshots/193-social-bon-utilise.png)

**Vouchers to review.** When an agent leaves or is suspended, when a dependant or an agreement ends, a voucher already
issued stays valid until you decide. SyRH counts these vouchers above the list: click **À revoir** to open them. Each card
gives the reason. Cancel the voucher, or leave it if the care must go ahead.

Social and its Chef de service also receive an [alert](#9-alerts-alertes), **Bon de soins bientôt expiré**, 3 days before the
last day of a voucher nobody has used.

> The Direction RH checks codes and sees the prints and the statuses, but neither prints, marks nor cancels.

### People without medical cover (Exclusions)

**Exclusions** lists who has lost their medical cover, and for how long.

![The exclusions](./screenshots/201-social-exclusions.png)

To exclude somebody, click **Nouvelle exclusion**: choose the agent, then who is excluded: the agent alone, a wife, a child,
or **L'agent et toute sa famille**. Give the first day, a last day if there is one, and the reason.

![A new exclusion](./screenshots/202-social-exclusion-nouvelle.png)

- The Chef de service — Social validates it, then the Direction RH approves it. **Until then, nothing changes.**
- From its first day, no voucher can be issued for that person, even after an emergency. The vouchers already issued move to
  **À revoir**: cancel them, or let the care go ahead.
- An approved exclusion cannot be rewritten. **Mettre fin** gives it a last day, or an earlier one, at once and without a new
  validation. The person is covered again the next day.
- A rejected exclusion stays in the list with its reason. Enter another one if needed.

### Invoices of the providers (Factures)

**Factures** holds the invoice each provider sends for a month, line by line, exactly as it was received. The newest month
comes first. Filter by number, provider, month or state, and click a number to open an invoice.

![The invoices received](./screenshots/194-social-factures.png)

**Record an invoice.** Click **Nouvelle facture**, then give the provider, the number and date written on the invoice, the
month it covers, its total and its currency. SyRH refuses a number this provider already used.

**Enter its lines**, in one of two ways:

- **From Excel.** Download the template (**Modèle vide**), fill in one row per act, and choose the file. A file with errors
  is refused whole, and the errors are listed by row and column. Later, **Importer les lignes** replaces the lines already
  there with those of a corrected file.
- **By hand.** Open the invoice and click **Ajouter une ligne**.

![An invoice and its lines](./screenshots/195-social-facture.png)

> Copy what the provider wrote, even when it is wrong: a missing voucher number, a price too high, a wrong amount. Never
> correct it here. SyRH only warns you, and keeps the line as it is.

![A line whose amount is not quantity × price](./screenshots/196-social-facture-ligne.png)

**Total écrit** is the total on the invoice, and **Somme des lignes** what the lines add up to. SyRH tells you when they
differ: first check that no line is missing.

**Correct a typing mistake** with **Corriger**, the pencil or the bin of a line. **Annuler la facture** asks for a reason
and is final: the invoice stays readable, and its number can be used again.

**Control the invoice.** **Contrôle** compares each line with its voucher and with the price list of the day of the care. It
shows the amount invoiced, contested and to pay, then the lines that do not agree, each with every reason:

| Anomaly | Meaning | Contested |
| --- | --- | --- |
| **Sans bon** | No voucher number, or no valid voucher with it | The whole line |
| **Bon déjà facturé** | On an earlier invoice, or the same act twice the same day | The whole line |
| **Bon annulé**, **Hors validité** | The voucher was not valid for that care | The whole line |
| **Autre patient**, **Autre prestataire** | The voucher names somebody else | The whole line |
| **Acte hors grille**, **Autre devise** | The price list has no such act, or in the other currency | The whole line |
| **Prix trop élevé** | Above the price list | What is above |
| **Erreur de calcul** | Not quantity × unit price | What is above |

![The control of an invoice](./screenshots/197-social-controle.png)

Choose an anomaly to read its lines alone. The pencil corrects a line you typed wrong; the control follows at once.
**État des écarts** gives all of it in Excel. A total written above the sum of the lines is contested too, and SyRH never
pays more than the total written.

**Decide otherwise.** When a line deserves another amount than the control gives, click its tick box icon, then give the
amount admitted and the reason. Zero refuses the whole line. **Revenir au contrôle** withdraws the decision, and so does
correcting the line.

![Deciding on the amount admitted](./screenshots/198-social-decision.png)

**Submit it.** **Soumettre** shows the amount to pay and the amount contested, then sends the invoice to your superior, who
opens it from [Validations](#8-validations). The Direction RH approves it too when an amount is contested, when the amount
to pay is above the parameter **Facture de soins : seuil d'approbation**, when that parameter has no value, or when the
invoice is in CDF.

- **Soumise** or **À approuver**: it no longer changes, whatever happens to the price lists.
- **Rejetée**: the reason is shown on top. Correct the invoice, then submit it again; only its author can.
- **Validée**: **Montant à payer** is what ARPTC owes. The invoice can no longer be cancelled. SyRH does not record the
  payment.

![A validated invoice, with the amount to pay](./screenshots/199-social-facture-validee.png)

**Tell the provider.** On a validated invoice with an amount contested, **Relevé des contestations** gives a PDF to sign and
send: each line contested, with its reason, and the totals. It names no other patient and no other provider. The provider
may put a corrected line on its next invoice: the voucher of a line refused whole can be invoiced again.

> Several lines on one voucher are normal, for a stay in hospital for example.

> The Direction RH reads the invoices and their control, and approves them. Nobody else sees them: they name patients.

### What the care cost (Consommation)

**Consommation** adds up what the validated invoices admit, by agent, by beneficiary, by provider or by month. It starts
from January of this year; change the months, or choose one provider.

![The consumption by agent](./screenshots/200-social-consommation.png)

- An agent's row counts the whole family. Click the name to see each beneficiary, then **Tous les agents** to go back.
- An act counts in the month of its **invoice**, not of the care. An invoice not yet validated counts nowhere.
- Dollars and francs are never added together.
- **Sans bon rattaché** gathers the lines Social admitted without a valid voucher of that patient.
- **Réductions des factures** appears when a provider wrote a total below its own lines: ARPTC pays the total written.

**Excel** gives the table on screen, and every act behind it.

## 12. Training (Formation)

The **Formation** module is open to Formation, its Chef de service, the Direction RH and the Auditeur. The first two write in
it, the others read.

### The sessions (Sessions)

A **session** is a training given once: by one organisation, in one place, on given dates. **Sessions** lists those of a
year, with how many agents take part. The state follows the dates: **Prévue**, **En cours**, **Terminée**; or **Annulée**.

![The sessions of the year](./screenshots/207-formation-sessions.png)

Click **Nouvelle session**. Choose the training and the organisation in the catalogue: SyRH proposes the place and the
length, which you may change.

![A new session](./screenshots/208-formation-session-nouvelle.png)

- **Coût total**: for the whole session, travel included. Leave it empty until you know it. In CDF, also give the rate of the
  day.
- **Places**: SyRH refuses more agents than this number.
- A past session can be entered too.

### The participants

Click a session to open it, then **Inscrire des agents**. Choose one or several agents. SyRH refuses the whole list, and says
who and why, when an agent:

- is not in service on the first or the last day;
- already follows another session on these days;
- is already on the list, or no place is left.

![A session and its participants](./screenshots/209-formation-participants.png)

Your Chef de service then validates: from **Validations**, one by one, or from the session with **Valider les inscriptions**,
all at once. An agent refused stays on the list with the reason, and can be enrolled again.

An agent who has a leave, a mission or another absence on the days of a session to come is refused too.

**Retirer** takes out an agent already validated who will not come. **Corriger** changes the session, and refuses dates that
an agent enrolled cannot follow. **Annuler la session** is final. Both **Retirer** and **Annuler la session** ask for a
reason.

### The results and the certificates

Once a session is over, the list says how many results are missing. Open the session and click **Saisir les résultats**.
SyRH proposes **Présent** and **Réussite** for everyone: change only what differs, then save the whole list at once.

![The attendance and the results](./screenshots/210-formation-resultats.png)

- **Présent en partie** asks for the hours the agent followed.
- **Absent** has no result.
- **Sans évaluation** is for a training without a test.

**Certificat**, beside an agent, adds the certificate or diploma: its title and the scanned file (PDF, JPEG or PNG). The file
joins the documents of the agent's record. A new file replaces the old one, which is kept as retired.

Once results are entered, the session can no longer be cancelled, nor an agent withdrawn: mark the agent absent instead.

### The trainings in the agent's record

The page of an agent has a card **Formations**: the trainings to come and those followed, with their result and certificate,
then **Compétences acquises**, the skills of the trainings followed without failing. Everyone who opens the record reads it.

![The trainings of an agent](./screenshots/211-fiche-formations.png)

### The needs of the services (Besoins)

**Besoins** lists what the services ask for, for a year. Click **Nouveau besoin** and give the training, the service, how many
agents and the priority.

![The needs of the year](./screenshots/213-formation-besoins.png)

**Suite** says what becomes of it: **À étudier**, **Au plan en préparation**, **Au plan**, or **Écarté**. **Écarter** asks for
a reason; the need stays on the list, and **Reprendre** brings it back.

### The yearly plan and its budget (Plan et budget)

1. Choose the year and click **Préparer le plan**. SyRH starts from the needs: one line per training, its agents added up.
2. Give each line its cost in USD, and its quarter if you know it. Add or take out trainings.
3. Click **Soumettre**. Your Chef de service validates, then the Direction RH approves, in **Validations**.

![A plan in preparation](./screenshots/214-formation-plan-preparation.png)

- **Reprendre les besoins** adds the trainings asked for since then.
- A plan sent back shows the reason. Correct it and submit it again.
- **Réviser le plan** prepares a new version of an approved plan. The approved one stays in force until the new one is
  approved.

Under it, SyRH compares the approved budget with the sessions of the year:

![The plan and its budget](./screenshots/215-formation-plan.png)

- **Réalisé**: the cost of the sessions that are over. **Engagé**: of those to come or under way.
- **Reste**: in red when the budget is exceeded. SyRH shows it, and refuses nothing.
- **Hors plan**: a training given without being in the plan. Its cost counts in the total.
- **sans coût**: a session whose cost is not entered yet, so the figures are not complete.

**An enrolment outside the plan** needs the Direction RH after your Chef de service: when the training is not in the approved
plan of the year, or when the year has no approved plan.

### The statistics of a year (Statistiques)

**Statistiques** says who was trained in a year, for how many hours and at what cost, by **Service**, **Sexe**, **Catégorie**
or **Formation**. It counts the sessions that are over.

![The statistics by service](./screenshots/216-formation-statistiques.png)

- **Agents formés**: those who came, even in part. An agent trained twice counts once.
- **Part formée**: among the agents in service at the end of the year, or today.
- **Coût**: the cost of a session is shared equally between the agents enrolled, those who did not come included.
- **À compléter** says what is missing: attendances or costs not entered. The figures are right once it is gone.
- The service and the category are those of the agent on the first day of the session.

**Excel** gives the four tables, and one row per agent and session.

### The catalogue (Catalogue)

**Catalogue** lists the trainings the ARPTC may give its agents, with their field, their usual length and the skills they
give. The search looks in all of these.

![The training catalogue](./screenshots/204-formation-catalogue.png)

Click **Ajouter une formation**. Only the title and the field (**Domaine**) are required.

![A new training](./screenshots/205-formation-nouvelle.png)

- **Domaine**: SyRH proposes the fields already used. Pick one of them when it fits, so that the trainings of a field stay
  together.
- **Compétences acquises**: what an agent can do after the training.

The pencil corrects a training. **Retirer** takes it out of the catalogue: it stays in the list, marked **Retirée**, and
**Remettre** puts it back. Nothing is deleted.

### The organisations (Organismes)

**Organismes** lists who gives the trainings: schools, firms, international bodies, and the ARPTC itself for a training given
by its own people. It works like the catalogue. Two organisations cannot have the same name in the same town.

![The organisations](./screenshots/206-formation-organismes.png)

## 13. The audit log (Journal d'audit)

The **Journal d'audit** records every change made in SyRH: who made it, when, on which record,
and the values before and after. Nobody can change or delete an entry.

Who can open it: **Auditeur**, **Direction RH** and **Administrateur système**. Each sees only
the entries of the modules their profile may open, plus changes to user accounts (**Comptes**).

![The audit log filtered on one author, with the Module list open](./screenshots/17-audit-module-menu.png)

### Find an entry

Use the filters above the list. You can combine them:

- **Période**: pick a start date and an end date in the calendar;
- **Auteur**: type part of the name of the person who made the change;
- **Module**: for example Référentiels or Comptes;
- **Action**: for example Création (creation) or Modification.

The number of matching entries shows at the top right. Click **Effacer les filtres** to see all
entries again. The newest entries come first. Use the page numbers at the bottom to see older
ones.

![Entries for the Référentiels module](./screenshots/18-audit-referentiels.png)

### See the detail of a change

Click a row. The **Détail de l'entrée** panel opens on the right, with:

- the action, the record concerned, its table and module;
- the date and time, and the author;
- a table of the fields that changed, with the value **Avant** (before) and **Après** (after).

Passwords are always masked (••••••): the log only records that one changed.

![The detail of an entry: a grade's closing date was set](./screenshots/19-audit-entry.png)

Close the panel with the cross at its top right, or press Échap (Escape).

## 14. System status and mail (Système, Messagerie)

### Backups (Sauvegardes)

**Système** also shows the last backup of SyRH, whether its copy reached the other site, and the last restore test. A yellow message
says what is missing; the same message comes by email each morning until it is fixed. The person who runs the server has the
steps in `docs/deployment.md`.

![The backups on the Système page](./screenshots/223-sauvegardes.png)

### Accounts: a lost phone, a locked account

For the system administrator, in Django admin (**/admin/**, which opens after signing in to SyRH), under **Utilisateurs**: tick the
account, choose the action, then click **Exécuter**.

- **Réinitialiser la double authentification**: at the next sign-in, the user scans a new code. Check first that it is really them
  asking.
- **Déverrouiller la connexion**: ends the fifteen minutes.

![The accounts, in Django admin](./screenshots/224-admin-utilisateurs.png)

Both, and each lock, are in the audit log.

For the **Administrateur système** only. **Système** shows whether the application is running:
the state of the API and the database version. If SyRH cannot reach its server, the page says
**API injoignable** (API unreachable). **Messages** says which mail settings SyRH sends with.

![The Système page](./screenshots/20-systeme.png)

The **Design** entry, also for the system administrator, shows the colours and components SyRH is
built with. End users do not need it.

### The mail account (Messagerie)

For the **Administrateur système** only. **Messagerie** holds the account SyRH sends its emails with:
the payslips and [the daily email](#the-daily-email) of the alerts. Ask your mail administrator for
these settings:

- **Serveur** and **Port**: the mail server, such as `smtp.arptc.cd`, and its port;
- **Sécurité**: **STARTTLS** on port 587, **SSL** on port 465. **Aucune** sends the password in clear:
  keep it for a server inside the ARPTC's network;
- **Compte** and **Mot de passe**: the account SyRH signs in with. The password is stored encrypted and
  is never shown again, even to you. Leave it empty to keep the one saved; **L'effacer** removes it;
- **Adresse de l'expéditeur** and **Nom de l'expéditeur**: what the agents see as the sender, such as
  `paie@arptc.cd` and « ARPTC — Rémunération ».

**Envoyer l'essai** sends a test message to the address you choose, with the settings on the screen,
saved or not. If it fails, SyRH gives the reason: a refused password, an unreachable server, a secure
connection that fails. Then **Enregistrer**: the next email uses the new settings.

![The mail account](./screenshots/171-messagerie.png)

**En service** says where the settings come from. Until they are saved here, SyRH uses those its
server was installed with, if any; otherwise the emails are only written to the server's log.
**Revenir aux réglages du serveur** forgets the settings saved here. Every change is in the
[audit log](#13-the-audit-log-journal-daudit), without the password.

## 15. Using SyRH on a smaller screen

On a narrow window or a tablet, the side menu shrinks to icons. Hover over an icon to see the
module's name. The agent search field is hidden, and the buttons of the Référentiels screen move
to their own line.

![Référentiels on a narrow screen: the side menu shows icons only](./screenshots/21-narrow-screen.png)

## 16. Common questions

**I forgot my password.**
Ask the system administrator to set a new one, then change it from your account menu
([section 4](#change-your-password)).

**A module I need is not in my menu.**
Your profile does not include it. Ask the system administrator to review your profile.

**I see "Aucun profil ne vous est attribué".**
Your account exists but has no profile yet. Ask the system administrator to give you one.

**A page says it could not load ("n'a pas pu être chargé"), or "Connexion impossible pour le
moment".**
The server did not answer. Wait a moment and try again. If it continues, tell the system
administrator.

**I cannot change anything in Référentiels.**
Only the editors of a list see **Ajouter** and the **⋮** menu: Gestion de carrière and the
Administrateur système for most lists, Rémunération for the banks (see
[Who changes the reference data](#who-changes-the-reference-data)). Ask one of them if a value is
wrong.

**SyRH refuses to submit: "Aucun supérieur hiérarchique ne peut valider cette saisie".**
No superior was found above your post: you are the directeur, or your post (assignment) is
missing. Ask the Direction RH to check your post, or ask a colleague to enter it.

**SyRH says my account is not linked to an agent.**
Ask the system administrator to link your account to your agent record.

**An entry waits for a colleague who is absent.**
There are no deputies yet. The Direction RH sees it in **Validations → Suivi**.

**Can I change or delete an audit log entry?**
No. The log is permanent, and nobody can change it, not even the administrator.

---

*Screenshots taken from 19 November 2026 with the demonstration data and accounts
(`create_demo_users`, `create_demo_organisation`, `create_demo_classification`,
`create_demo_fonctions`, `create_demo_types_contrat`, `create_demo_pieces`). To retake them,
see `docs/capture_screenshots.py`.*
