# Questions ouvertes — SIRH ARPTC

État au 23 décembre 2026. Ces questions complètent le
[cahier des charges](cahier-des-charges-sirh-arptc.md) (section 13). Cocher une question et noter la
réponse sous elle quand elle est tranchée, puis reporter la règle dans le cahier des charges.

Les réponses de l'ARPTC du 26 novembre 2026, puis celles de la Rémunération du 14 décembre 2026,
sont notées sous leur question. Une question cochée est
tranchée ; une **réponse partielle** laisse la question ouverte, avec ce qui reste à préciser.

En attendant, le MVP traite chaque point comme un **paramètre** ou applique l'hypothèse indiquée.

## 1. Dépendants

- [x] **Q1 — Enfants à charge au-delà de 25 ans.** Le droit est-il prolongé pour études ?
  - Concerne : ADM-15, ADM-16.
  - Hypothèse MVP : aucune prolongation, fin du droit à 25 ans.
  - **Réponse (26 novembre 2026) :** l'enfant est pris en charge jusqu'à 25 ans révolus. À 25 ans,
    la prise en charge prend fin, quelle que soit la raison (pas de prolongation pour études). Un
    enfant qui se marie n'est plus pris en charge non plus.

## 2. Carrière et sortie

- [ ] **Q2 — Autres motifs de sortie définitive.** Faut-il prévoir licenciement, fin de contrat,
  révocation, inaptitude ?
  - Concerne : section 2.2, CAR-16.
  - Hypothèse MVP : référentiel des motifs paramétrable, avec décès, démission et retraite au départ.
    Appliquée par la roadmap 1.6 (motifs de sortie).
  - **Réponse partielle (26 novembre 2026) :** les motifs de sortie sont le licenciement, la
    révocation, l'inaptitude, le décès et la retraite.
  - **Réponse de la Rémunération (14 décembre 2026) :** s'y ajoutent la rupture de contrat CDD et la
    rupture de contrat pendant la période d'essai ; un stagiaire sort en fin de stage, un consultant
    en fin de consultance.
  - Reste à préciser : la démission, prévue en section 2.2 du cahier des charges, n'est pas dans
    cette liste : reste-t-elle un motif de sortie ?
- [x] **Q3 — Mise en disponibilité et 30 ans de carrière.** La période de mise en disponibilité
  compte-t-elle dans les 30 ans, comme celle de détachement ?
  - Concerne : section 2.3, CAR-14, SOC-07.
  - Hypothèse MVP : indicateur « compte dans l'ancienneté » par type de suspension. Appliquée par
    la roadmap 1.6 : la mise en disponibilité ne compte pas dans les données de démonstration.
  - **Réponse (26 novembre 2026) :** pendant la mise en disponibilité, l'ancienneté de l'agent est
    suspendue : cette période ne compte pas dans les 30 ans de carrière.
- [x] **Q4 — Portée de « l'agent ne bénéficie de rien ».** La règle s'applique-t-elle à la mise en
  disponibilité comme au détachement ? Suspend-elle aussi les bons de soins des dépendants ?
  - Concerne : section 2.3, CAR-08.
  - Hypothèse MVP : paie, allocations familiales et bons de soins suspendus dans les deux cas,
    dépendants compris.
  - **Réponse (26 novembre 2026) :** un agent mis en disponibilité ou en détachement ne bénéficie
    d'aucun avantage de l'ARPTC : ni avantage financier (salaire, primes…), ni service comme la
    prise en charge médicale, pour lui comme pour ses dépendants.
- [x] **Q5 — Format du matricule.** Faut-il le générer automatiquement sous la forme
  préfixe / numéro d'ordre / année d'engagement, comme sur le bulletin fourni ?
  - Concerne : SOC-01.
  - **Réponse (26 novembre 2026) :** le SIRH génère le matricule à l'enregistrement de l'agent, et
    les RH peuvent le modifier. Forme : `AR/0000/25`, où `0000` est un numéro qui s'incrémente à
    chaque recrutement et `25` les deux derniers chiffres de l'année d'engagement.

## 3. Rémunération

- [x] **Q6 — Prime d'ancienneté et prime d'annuité.** S'agit-il de la même prime ? Selon quel barème
  évolue-t-elle ?
  - Concerne : CAR-10, REM-26.
  - **Réponse (26 novembre 2026) :** la prime d'ancienneté et la prime d'annuité sont la même prime.
    Son barème est paramétrable par grade.
- [x] **Q7 — Composantes liées au grade.** Lesquelles dépendent du grade : salaire de base, logement,
  transport, autres ?
  - Concerne : REM-24.
  - **Réponse (26 novembre 2026) :** toutes les composantes du salaire dépendent du grade et se
    paramètrent par grade.
- [ ] **Q8 — Transport pendant la maladie et la maternité.** Est-il retenu au prorata des jours
  d'absence ? Le reste du salaire est-il maintenu en totalité, sans limite de durée ?
  - Concerne : ADM-05, ADM-06, REM-27.
  - Hypothèse MVP : retenue au prorata des jours, reste du salaire maintenu.
  - **Réponse partielle (26 novembre 2026) :** pendant le congé de maternité, d'une durée de trois
    mois, le transport est retenu en totalité. Le congé de maladie, d'un jour à six mois, fait aussi
    l'objet d'une retenue sur salaire pendant la période du congé.
  - Reste à préciser : pendant le congé de maladie, la retenue porte-t-elle sur le transport seul ou
    sur tout le salaire, et au prorata des jours d'absence ?
  - État du SIRH (15 décembre 2026) : chaque jour de maladie ou de maternité retient 1/26 du
    transport ; le reste du salaire est maintenu.
- [x] **Q9 — CNSS avec affiliation « en cours ».** La quote-part ouvrière est-elle nulle tant que
  l'affiliation n'est pas faite, puis régularisée ?
  - Concerne : REM-03, section 7.6.
  - **Réponse (26 novembre 2026) :** oui : la quote-part ouvrière est nulle tant que l'affiliation
    n'est pas faite, puis elle est régularisée.
- [x] **Q10 — Liste complète des gains et retenues.** Quelles autres rubriques peuvent figurer sur un
  bulletin : intérim, heures supplémentaires, allocations familiales, prêts, avances ?
  - Concerne : REM-01, REM-30.
  - **Réponse (26 novembre 2026) :** oui : intérim, heures supplémentaires, allocations familiales,
    prêts et avances. Les rubriques se gèrent dans le système, qui permet d'en ajouter ou d'en
    retirer.
- [x] **Q11 — Valeurs des barèmes.** Grille salariale, prime d'intérim, majorations des heures
  supplémentaires, allocations familiales, cotisation syndicale, taux de CNSS et barème de l'IPR.
  - Concerne : REM-23. Ce sont des paramètres à renseigner dans le système, non à coder.
  - **Réponse (26 novembre 2026) :** les valeurs dépendent du grade.
  - **Réponse de la Rémunération (14 décembre 2026) :**
    - Prestation = salaire de base + transport, le transport étant une dépense engagée par l'agent.
      Un mois compte 26 jours ; x jours d'absence non justifiée retirent
      (salaire de base + transport) / 26 × x.
    - IPR : sur le salaire de base seul, au taux de la tranche où il tombe, appliqué à tout le
      salaire de base (par exemple 0 à 400 USD : 10 % ; 401 à 800 USD : 12 %). Les tranches et
      leurs taux se paramètrent.
    - Cotisation syndicale : 2 % du salaire de base.
    - CNSS : 5 % du salaire de base à la charge de l'agent, le reste à la charge de l'ARPTC.
    - Allocations familiales : 20 USD par enfant, 30 USD pour l'épouse.
    - Prêt interne : accordé par l'ARPTC, retenu sur le salaire chaque mois pendant la durée
      convenue jusqu'au remboursement complet.
    - Prêt bancaire : pour un agent décédé avant d'avoir remboursé un prêt bancaire, ou qui change
      de banque de paiement, le reste dû est retenu sur son salaire et l'ARPTC paie la banque
      directement.
    - Bulletins : générés après chaque paiement et envoyés à chaque agent à son adresse
      électronique ; le compte de messagerie d'envoi (adresse et mot de passe) se paramètre dans
      le système.

- [ ] **Q40 — Périodicité des allocations familiales.** Les 20 USD par enfant et 30 USD pour
  l'épouse sont-ils versés chaque mois ? Le nombre d'enfants qui y ouvrent droit est-il plafonné,
  comme pour la prime de scolarité ?
  - Concerne : REM-32, roadmap 6.7.
  - Hypothèse en attendant : chaque mois, pour chaque enfant à charge, sans plafond ; montants
    paramétrables. SyRH compte les dépendants au 1er du mois et suit les jours dus (phase 6.7).
- [ ] **Q41 — Part patronale de la CNSS.** Quel est le taux de la part de l'ARPTC ?
  - Concerne : REM-03, roadmap 6.8.
  - Hypothèse en attendant : un paramètre que la Rémunération renseigne. Sans taux, le calcul
    affiche « taux à renseigner » et la paie des agents ne change pas (phase 6.8).
- [ ] **Q42 — Retenue pour un prêt bancaire.** Pour un agent décédé, le reste dû est-il retenu sur
  son décompte final ? Pour un changement de banque, est-il retenu en une fois ou par mensualités,
  et sur quelle pièce (tableau d'amortissement, courrier de la banque) ? Comment l'ARPTC paie-t-elle
  la banque (virement, chèque), et quel relevé la banque attend-elle ? La retenue passe-t-elle avant
  ou après les prêts de l'ARPTC ?
  - Concerne : REM-05, REM-08, roadmap 6.19.
  - Hypothèse en attendant : tout le reste dû retenu avec le décompte final pour un décès ;
    mensualités pour un changement de banque, sur courrier de la banque joint au prêt, refusé si
    l'agent est encore payé par cette banque ; retenue après les avances et les prêts de l'ARPTC,
    sans descendre sous un net à payer de zéro ; chaque mois, « États et déclarations » donne à
    chaque banque ce qui a été retenu, et l'ARPTC la paie hors de SyRH.
- [ ] **Q43 — Registre des consultants.** Quel service tient le registre des consultants, et qui
  valide leurs engagements ?
  - Concerne : roadmap 5.10.
  - Hypothèse en attendant : l'Administration du personnel, comme pour les stagiaires et les
    journaliers, validée par le supérieur de l'auteur.
- [ ] **Q44 — Mois incomplet.** Pour un agent engagé, sorti ou suspendu en cours de mois, retire-t-on
  de 26 ses jours hors service, ou paie-t-on ses jours de service ? Dans un mois de 24 jours
  ouvrables, 12 jours de service donnent 14 jours dans le premier cas et 12 dans le second.
  - Concerne : REM-25, roadmap 6.4.
  - Hypothèse en attendant : les jours hors service sont retirés de 26, comme les absences.
- [ ] **Q45 — Base des retenues en cas d'absence.** La CNSS, l'IPR et la cotisation syndicale se
  calculent-ils sur le salaire de base avant ou après la retenue pour absence ?
  - Concerne : REM-03, roadmap 6.8.
  - Hypothèse en attendant : après. La base est le salaire de base réellement payé (phase 6.8).
- [ ] **Q46 — Mise à pied.** Les jours de mise à pied sont-ils payés ?
  - Concerne : roadmap 6.9.
  - État du SIRH (15 décembre 2026) : la mise à pied ne change pas le statut. Elle ne réduit la paie
    que si la sanction porte un taux de retenue (phase 6.9) ; ses jours ne sont pas retirés.
- [ ] **Q47 — Prime d'ancienneté : absence et détachement.** Un agent absent sans justification tout
  le mois touche-t-il quand même la prime ? Les années de détachement, qui comptent dans
  l'ancienneté, augmentent-elles la prime au retour de l'agent ?
  - Concerne : CAR-10, REM-26, roadmap 6.5.
  - Hypothèse en attendant : oui dans les deux cas.
- [ ] **Q48 — Logement.** Le logement est-il versé à tous les agents, même à ceux que l'ARPTC loge ?
  Un agent absent sans justification tout le mois le garde-t-il ?
  - Concerne : REM-24, section 7.6, roadmap 6.6.
  - Hypothèse en attendant : oui dans les deux cas.
- [ ] **Q49 — Prime de scolarité.** Est-elle versée pour chaque enfant à charge, même s'il n'a pas
  l'âge d'aller à l'école ? Un agent engagé ou parti pendant le mois du versement la reçoit-il en
  entier ? Un agent suspendu tout ce mois la perd-il ?
  - Concerne : REM-32, roadmap 6.7.
  - Hypothèse en attendant : oui dans les trois cas.
- [ ] **Q50 — Cotisation syndicale.** Tous les agents la paient-ils, ou seulement les membres du
  syndicat ?
  - Concerne : REM-03, roadmap 6.8.
  - Hypothèse en attendant : tous les agents.
- [ ] **Q51 — Affiliation à la CNSS en cours.** Pendant cette période, l'ARPTC doit-elle sa propre
  part ? La part de l'agent non retenue est-elle rattrapée en un mois ou en plusieurs ?
  - Concerne : REM-03, roadmap 6.8 et 6.10.
  - Hypothèse en attendant : la part de l'ARPTC est calculée pour tous. La part de l'agent est
    rattrapée en une fois, avec la première paie qui suit l'affiliation, sans que le net passe sous
    zéro : le reste attend la paie suivante (phase 6.10).
- [ ] **Q52 — Taux horaire des heures supplémentaires.** Combien d'heures compte un jour de paie ? Le
  taux horaire se calcule-t-il sur le seul salaire de base ? Les directeurs et les autres cadres
  sont-ils payés pour leurs heures supplémentaires ?
  - Concerne : ADM-10, REM-23, roadmap 6.9.
  - Hypothèse en attendant : salaire de base du mois / 26 / 8, pour tous les agents. Les 8 heures
    sont un paramètre.
- [ ] **Q53 — Prime d'intérim.** Est-ce le montant du grade de l'intérimaire ou celui du poste
  remplacé ? Les absences la réduisent-elles ? Y a-t-il une durée minimale ?
  - Concerne : CAR-09, Q11, roadmap 6.9.
  - Hypothèse en attendant : le grade de l'intérimaire, au prorata des jours d'intérim, sans
    réduction pour absence ni durée minimale.
- [ ] **Q54 — Retenue sur décision.** La retenue fixée par une sanction porte-t-elle sur le seul salaire
  de base ? Se calcule-t-elle avant ou après la CNSS et l'IPR ? La loi fixe-t-elle un maximum ?
  - Concerne : CAR-11, roadmap 6.9.
  - Hypothèse en attendant : le taux s'applique au salaire de base des jours payés ; la CNSS et l'IPR
    ne changent pas ; la retenue s'arrête avant que le net devienne négatif.
- [ ] **Q55 — Prime d'une distinction.** Enregistrée en francs congolais, est-elle payée avec le
  salaire, et à quel taux de change ?
  - Concerne : CAR-11, roadmap 6.22.
  - État du SIRH (16 décembre 2026) : elle n'entre pas dans la paie. La Rémunération peut la saisir en
    USD dans « Éléments du mois » (phase 6.21).
- [ ] **Q56 — CNSS et IPR sur les primes ajoutées.** Les primes que la Rémunération ajoute (gratification,
  treizième mois, prime de fin d'année) sont-elles soumises à la CNSS, à l'IPR et à la cotisation
  syndicale ?
  - Concerne : REM-01, REM-03, REM-07, roadmap 6.21.
  - Hypothèse en attendant : non. Les trois portent sur le seul salaire de base (phase 6.21).
- [ ] **Q57 — Prime par grade et mois incomplet.** Une prime fixée par grade est-elle réduite par les
  absences injustifiées ? L'est-elle pour un agent engagé ou parti pendant le mois ?
  - Concerne : REM-07, REM-24, roadmap 6.21.
  - Hypothèse en attendant : elle suit les jours dus, comme le logement ; les absences ne la réduisent
    pas.
- [ ] **Q58 — État civil.** Le SIRH doit-il enregistrer l'état civil de chaque agent (célibataire,
  marié, divorcé, veuf), et sur quelle pièce pour un agent de sexe féminin, dont le mari n'est pas
  à charge ?
  - Concerne : REM-29 (modèle du bulletin, section 7.6), roadmap 6.11.
  - Hypothèse en attendant : le bulletin porte « Marié / Married » quand une épouse est comptée à
    charge. Pour les autres agents, la ligne n'apparaît pas.
- [ ] **Q59 — En-tête et cachet du bulletin.** Quelle adresse faut-il imprimer ? Le cachet de
  l'employeur est-il apposé à la main ou imprimé ? Les termes anglais conviennent-ils ? Un exemplaire
  du bulletin actuel permettrait de comparer les deux.
  - Concerne : REM-29, roadmap 6.11.
  - Hypothèse en attendant : sans adresse tant que la Rémunération ne l'a pas saisie dans « Paie ›
    En-tête du bulletin » ; un emplacement vide pour le cachet et la signature. Le logo a été reçu le
    16 décembre 2026.
- [ ] **Q60 — État de contrôle.** Une promotion enregistrée après le mois auquel elle s'applique est
  expliquée par sa décision : la Rémunération doit-elle malgré tout la justifier par écrit ? Quelle est
  la présentation de l'état de contrôle actuel ? Un exemplaire permettrait de comparer les deux.
  - Concerne : REM-12 à REM-17, roadmap 6.12.
  - Hypothèse en attendant : un événement validé en retard explique l'écart, avec la mention
    « enregistré après la paie de… » ; seule une modification sans événement validé est à justifier.
- [ ] **Q61 — Fichiers de virement.** Chaque banque accepte-t-elle une ligne d'en-tête, et veut-elle un
  total, une référence ou le matricule de l'agent ? SyRH doit-il aussi imprimer la lettre de l'ordre de
  virement ? Qui signale un virement retourné par la banque ?
  - Concerne : REM-20, REM-28, roadmap 6.13.
  - Hypothèse en attendant : une ligne d'en-tête, puis le nom, le numéro de compte et le montant, sans
    total ; pas de lettre ; seul le chef de service de la Rémunération signale un retour, car l'agent est
    alors payé à nouveau, sur un nouveau compte validé.

- [ ] **Q62 — Rappels et trop-perçus.** Quand une décision tardive fait qu'un agent doit de l'argent,
  l'ARPTC le retient-elle en une fois ou sur plusieurs mois, et jusqu'à quelle part du salaire ? L'IPR
  d'un rappel est-il celui du mois concerné ou celui du mois de paiement ? Jusqu'où peut remonter un rappel ?
  - Concerne : REM-06, REM-08, roadmap 6.14.
  - Hypothèse en attendant : retenu dès la paie suivante, dans la limite du net à payer, le reste attendant
    les mois d'après ; CNSS, IPR et cotisation syndicale du mois concerné ; aucune limite dans le passé.
- [ ] **Q63 — Prêts et avances.** Qui peut en recevoir, jusqu'à quel montant ou quelle part du salaire, et
  peut-on en avoir plusieurs à la fois ? Y a-t-il des intérêts ? La Direction RH approuve-t-elle chaque prêt ?
  Comment l'argent est-il remis à l'agent ? Que devient le reste quand l'agent quitte l'ARPTC ou décède ?
  - Concerne : REM-05, roadmap 6.15 et 6.16.
  - Hypothèse en attendant : aucun plafond ni intérêt, plusieurs prêts possibles ; le supérieur valide, sans
    approbation de la Direction RH ; la retenue ne fait jamais descendre le net à payer sous zéro.
- [ ] **Q64 — Décompte final.** Un jour de congé non pris vaut-il 1/26 du salaire de base seul, ou avec le logement
  et le transport ? Les jours pris en trop sont-ils retenus ? Quelles indemnités sont dues selon le motif de sortie
  (préavis, fin de carrière, licenciement, décès), et comment se calculent-elles ? Portent-elles la CNSS ou l'IPR ?
  Comment les ayants droit sont-ils payés, et sur quel document ? Comment récupérer ce qu'un agent doit encore ?
  - Concerne : REM-08, CAR-17, roadmap 6.16.
  - Hypothèse en attendant : salaire de base / 26 par jour ; aucun jour retenu ; indemnités saisies avec leur motif,
    sans cotisation ni impôt ; après un décès, paie hors virement avec la liste des ayants droit ; le reste dû est
    affiché et récupéré hors de SyRH.
- [ ] **Q65 — États de paie et déclarations.** À quoi ressemblent le livre et le journal de paie actuels ? Quels
  formulaires la CNSS, la DGI, l'INPP et l'ONEM demandent-ils, sur papier ou en fichier, à quelle fréquence, dans
  quelle devise et à quel taux de change ? Quels sont les taux de l'INPP et de l'ONEM, et sur quelle base : le salaire
  de base ou le total brut ? Sous quels numéros l'ARPTC est-elle connue de ces organismes ?
  - Concerne : REM-19, REM-21, roadmap 6.17.
  - Hypothèse en attendant : SyRH donne les chiffres du mois, en USD, à recopier sur le formulaire ; INPP et ONEM sur
    le salaire de base, « à renseigner » tant que leur taux n'est pas saisi.
- [ ] **Q66 — Bulletins par courriel.** Quel serveur de messagerie et quel compte enverront les bulletins, et depuis
  quelle adresse ? Le PDF doit-il être protégé par un mot de passe ? Le bulletin d'un agent décédé est-il envoyé à
  quelqu'un ? Un agent peut-il refuser de le recevoir par courriel ?
  - Concerne : principe 9 de la mission, roadmap 6.20.
  - Hypothèse en attendant : l'Administrateur système saisit le compte dans « Messagerie » ; le PDF part sans mot
    de passe, à l'adresse des coordonnées de l'agent ; rien ne part pour un agent décédé ; tous les agents qui ont
    une adresse le reçoivent.
- [ ] **Q67 — Double paie.** Quels sont les deux mois comparés, et qui paie les agents pendant ces mois ? La paie
  officielle peut-elle donner ses chiffres rubrique par rubrique, dans Excel ? À partir de quel écart faut-il une
  explication écrite ? Que fait-on pour un agent que la paie officielle a mal payé ? Qui signe la bascule ?
  - Concerne : roadmap 6.18.
  - Hypothèse en attendant : la paie officielle paie jusqu'à la bascule ; ses chiffres sont recopiés dans un modèle
    Excel de SyRH ; tout écart, même d'un centime, s'explique par écrit ; ce qui est dû à l'agent, ou à lui retenir, se
    saisit dans « Éléments du mois » après la bascule ; la Direction RH approuve la bascule, une fois les deux
    derniers mois clôturés entièrement expliqués.

## 4. Social

- [x] **Q12 — Plafonds de prise en charge médicale.** Existe-t-il des plafonds, et une quote-part à
  charge de l'agent ?
  - Concerne : SOC-M-05, SOC-M-18.
  - **Réponse (26 novembre 2026) :** il n'y a pas de plafond de prise en charge médicale.
  - Reste à préciser : une quote-part reste-t-elle à charge de l'agent ? À quel taux, et le même pour tous les soins et
    tous les grades ? Est-elle retenue en une fois ?
  - Hypothèse en attendant : aucune. Le paramètre « Soins : quote-part de l'agent » (%) est vide ; dès qu'il a une valeur,
    ce taux du montant admis est retenu sur la paie, en une fois.
- [ ] **Q13 — Hôpitaux et prestataires conventionnés.** Combien sont-ils, et dans quel format
  transmettent-ils la facture et la grille tarifaire ?
  - Concerne : SOC-M-07, SOC-M-09, SOC-M-11.
  - **Réponse partielle (26 novembre 2026) :** les hôpitaux transmettent leurs factures et leurs
    grilles tarifaires sous format Excel. L'ARPTC veut saisir les tarifs dans le SIRH, puis
    rapprocher chaque fin de mois les factures soumises.
  - Reste à préciser :
    - le format complet des fichiers (colonnes), que l'ARPTC définira plus tard ;
    - la liste des hôpitaux et des prestataires conventionnés, avec le type, la ville et le contact de chacun ;
    - leurs conventions : ont-elles un numéro et une date de fin, ou se renouvellent-elles d'elles-mêmes ?
    - leurs grilles tarifaires : chaque acte a-t-il un code, repris sur les factures ? Les prix sont-ils en USD, en
      CDF, ou dans les deux devises ?
  - État du SIRH (23 décembre 2026) : « Social › Prestataires » les enregistre avec leurs conventions datées ; le
    numéro et la date de fin sont facultatifs. « Social › Tarifs » garde leurs grilles par versions datées, saisies ou
    importées dans le modèle Excel de SyRH, où les prix de l'hôpital sont recopiés ; chaque acte y a un code et une
    devise, USD ou CDF.
- [ ] **Q68 — Bons de soins.** Combien de jours un bon est-il valable ? Quels types de soin l'ARPTC utilise-t-elle ?
  Une urgence doit-elle être signalée dans un délai, et avec quelle pièce ? Est-elle couverte chez un prestataire sans
  convention ? Le bon papier actuel a-t-il une numérotation à poursuivre ? Un bon déjà émis reste-t-il honoré quand
  l'agent est suspendu ou quitte l'ARPTC avant de l'utiliser ? L'annulation d'un bon doit-elle être validée ?
  - Concerne : SOC-M-01, SOC-M-02, SOC-M-04, SOC-M-06, roadmap 7.3 et 7.5.
  - Hypothèse en attendant : 30 jours, à changer dans les paramètres ; huit types de soin, que le service Social
    modifie ; une urgence sans délai ni pièce, avec un motif, validée par le supérieur de l'auteur, et seulement chez un
    prestataire sous convention le jour des soins ; une numérotation propre au SIRH (BS/26/00001), qui repart à 1 chaque
    année. Le bon s'arrête à la fin d'un droit déjà connue le jour de son émission. Si le droit prend fin ensuite, le
    SIRH signale le bon et le service Social décide de l'annuler ou non. L'annulation d'un bon ne demande pas de
    validation ; celle d'une urgence validée revient au chef de service.
- [ ] **Q69 — Bon de soins imprimé.** Le bon papier actuel a-t-il des mentions que celui du SIRH n'a pas ? Qui le signe
  à l'ARPTC, et faut-il un cachet ? Quel numéro de téléphone ou quelle adresse donner au prestataire pour faire
  vérifier un code ? Un hôpital devrait-il pouvoir le vérifier lui-même, sans appeler ? Combien d'exemplaires remet-on ?
  - Concerne : SOC-M-03, SOC-M-04, roadmap 7.4 et 7.5.
  - Hypothèse en attendant : une page A4 en français, avec une case à signer pour le service Social et une pour le
    prestataire ; le prestataire contacte le service Social, qui vérifie le code dans le SIRH ; un exemplaire, les
    suivants portant la mention « Duplicata ».
- [ ] **Q70 — Factures des prestataires.** Quelles colonnes les fichiers Excel des hôpitaux ont-ils ? Une même facture
  peut-elle mêler des USD et des CDF ? Faut-il joindre la facture papier numérisée ?
  - Concerne : SOC-M-11, Q13, roadmap 7.6.
  - Hypothèse en attendant : le modèle Excel du SIRH (bon, patient, date des soins, code et libellé de l'acte, quantité,
    prix unitaire, montant), où la facture est recopiée ; une seule devise par facture ; pas de pièce jointe.
- [ ] **Q71 — Contrôle des factures.** Une hospitalisation qui se prolonge après le dernier jour du bon demande-t-elle un
  nouveau bon ? Un prix peut-il dépasser un peu celui de la grille ?
  - Concerne : SOC-M-12 à SOC-M-14, roadmap 7.7.
  - Hypothèse en attendant : les soins donnés après le dernier jour du bon sont signalés, et le service Social tranche ;
    aucune tolérance sur les prix.
- [ ] **Q72 — Paiement des factures de soins.** À partir de quel montant la Direction RH approuve-t-elle une facture ? Le
  SIRH doit-il noter le jour où elle est payée ? Qui signe le relevé des contestations envoyé au prestataire ?
  - Concerne : SOC-M-15, SOC-M-16, Q21, roadmap 7.8.
  - Hypothèse en attendant : le paramètre « Facture de soins : seuil d'approbation » (USD) est vide, et la Direction RH
    approuve toutes les factures ; une facture contestée ou en CDF est toujours approuvée ; le paiement reste hors du
    SIRH ; le chef de service Social signe le relevé.
- [ ] **Q73 — Exclusions de la prise en charge.** Qui peut être exclu, pour quels motifs, et qui le décide ? L'exclusion
  porte-t-elle sur tous les soins, ou parfois sur un type de soin ou un prestataire ? A-t-elle une durée maximale ?
  - Concerne : SOC-M-05, roadmap 7.10.
  - Hypothèse en attendant : l'agent, une épouse, un enfant ou toute la famille, pour tous les soins, avec un motif libre et
    sans durée maximale ; saisie par le service Social, validée par son chef, approuvée par la Direction RH.

### Formation

- [ ] **Q74 — Catalogue des formations.** Quelles formations, quels domaines et quels organismes l'ARPTC utilise-t-elle
  aujourd'hui ? Une liste existe-t-elle ?
  - Concerne : FOR-03, roadmap 8.1.
  - Hypothèse en attendant : le service Formation les saisit ; le SIRH propose les domaines déjà utilisés.
- [ ] **Q75 — Coût et inscription aux sessions.** Le coût d'une session comprend-il le voyage et les indemnités ? Le chef du
  service Formation suffit-il pour valider une inscription, ou le supérieur de l'agent doit-il aussi donner son accord ?
  - Concerne : FOR-04, FOR-09, roadmap 8.2 et 8.5.
  - Hypothèse en attendant : un seul coût total, voyage compris ; le chef du service Formation valide seul.
- [ ] **Q76 — Évaluation des formations.** Le participant et son supérieur évaluent-ils la formation ? Sur quel formulaire,
  et combien de temps après ?
  - Concerne : FOR-08, qui n'a pas de phase dans la feuille de route.
  - Hypothèse en attendant : le SIRH garde la présence, le résultat et le certificat, pas l'évaluation.
- [ ] **Q77 — Agents en formation.** Le transport est-il versé pendant une formation ? L'Administration du personnel doit-elle
  être prévenue par courriel, ou la liste de la page « Absences » suffit-elle ?
  - Concerne : FOR-06, roadmap 8.4.
  - Hypothèse en attendant : le transport est versé ; la liste suffit.
- [ ] **Q78 — Budget de formation.** Qui fixe le budget annuel de formation ? Le SIRH doit-il refuser une session qui le
  dépasse, et faut-il un budget par service ?
  - Concerne : FOR-02, FOR-09, roadmap 8.5.
  - Hypothèse en attendant : le budget est la somme des lignes du plan approuvé ; un dépassement s'affiche, sans rien bloquer.
- [ ] **Q79 — Attestations et décisions.** Les textes des cinq modèles de départ conviennent-ils, et qui signe chacun d'eux ?
  Le numéro (`AS/0001/2026`) suit-il la numérotation de la DRH ? Une attestation peut-elle indiquer le salaire ?
  - Concerne : TRA-09, CAR-20, roadmap 9.1.
  - Hypothèse en attendant : le DRH signe les attestations, le Directeur général les décisions ; les RH corrigent les textes
    dans « Référentiels › Modèles de documents » ; aucun modèle n'indique de salaire.
- [ ] **Q80 — Rapports standard.** Quels rapports chaque service envoie-t-il aujourd'hui, à qui, à quel rythme et sous quelle
  forme ? Pouvez-vous nous en donner un exemplaire de chacun ?
  - Concerne : TRA-06, TRA-07, roadmap 9.2.
  - Hypothèse en attendant : les sept listes fournies avec le SIRH et les états de chaque module suffisent ; chacun compose
    et partage les siennes.
- [ ] **Q81 — Tableau de bord.** La Direction générale consulte-t-elle le tableau de bord avec son propre profil ? La masse
  salariale suivie est-elle bien le coût pour l'ARPTC : bruts, avantages légaux et cotisations patronales ?
  - Concerne : TRA-08, roadmap 9.3.
  - Hypothèse en attendant : chacun voit les chiffres des modules qu'il ouvre ; la Direction RH les voit tous ; la masse
    salariale est ce coût, pour les mois clôturés.
- [ ] **Q82 — Double authentification.** Les utilisateurs de la paie, du social et de l'administration ont-ils tous un
  téléphone au travail pour y lire un code ? La déconnexion après 30 minutes sans activité et le verrouillage de 15 minutes
  après 5 échecs conviennent-ils ?
  - Concerne : NF-01, NF-02, roadmap 9.4.
  - Hypothèse en attendant : oui ; le code vient d'une application du téléphone, sans SMS ni réseau, et l'administrateur du
    système réinitialise un téléphone perdu.
- [ ] **Q83 — Copie des sauvegardes.** Quelle machine, sur quel autre site de l'ARPTC, reçoit la copie chaque nuit ? Qui garde, hors
  du serveur, la phrase de chiffrement des sauvegardes et la clé des documents ? **À régler avant la mise en service.**
  - Concerne : NF-07, NF-04, roadmap 9.5 et 9.6.
  - Hypothèse en attendant : trente jours et douze mois de sauvegardes sur le serveur ; SyRH signale chaque matin l'absence
    de copie hors site.
- [ ] **Q84 — Serveur de production.** Quel serveur de l'ARPTC reçoit SyRH, sous quel nom sur le réseau et avec quel
  certificat ? Qui l'installe et qui le surveille ? Où va l'environnement de formation ? **À régler avant la mise en
  service.**
  - Concerne : TEC-03, NF-03, NF-04, NF-06, NF-09, NF-11, roadmap 9.6.
  - Hypothèse en attendant : un serveur Ubuntu comme celui de test ; les étapes sont écrites dans `docs/production.md`.
- [ ] **Q85 — Formation des utilisateurs.** Combien de personnes par service, et qui est le référent de chacun ? Quelles
  dates, quelle salle, et qui anime les neuf séances ? **À régler avant la mise en service.**
  - Concerne : section 12.5 du cahier des charges, roadmap 9.7.
  - Hypothèse en attendant : les manuels par profil et le plan de formation, avec ses exercices, sont prêts dans
    `docs/manuels` ; les séances ont lieu dans les deux semaines avant l'ouverture, sur le serveur de formation (Q84).

## 5. Technique et organisation

- [x] **Q14 — Logiciels existants à interfacer.** Y a-t-il un logiciel de paie et un logiciel
  comptable en place ? Quel mode de liaison avec la pointeuse : interface directe ou import de fichier ?
  - Concerne : ADM-01, REM-22, TEC-04, REP-01.
  - **Réponse (26 novembre 2026) :** prévoir seulement la saisie des jours d'absence d'un agent,
    pour le calcul de son salaire. Cette saisie est faite par l'Administration du personnel.
- [x] **Q15 — Effectif chiffré.** Nombre d'agents, de stagiaires, de journaliers et d'utilisateurs du
  SIRH.
  - Concerne : NF-08, NF-09.
  - **Réponse (26 novembre 2026) :** 500 agents, 30 stagiaires, 20 journaliers et 30 utilisateurs du
    SIRH. Pour l'instant, seuls les agents de la Direction des Ressources Humaines utilisent le
    SIRH.
- [x] **Q16 — Modèle du fichier Excel de virement.** Quelles colonnes chaque banque attend-elle ?
  - Concerne : REM-20, REM-28.
  - **Réponse (26 novembre 2026) :** la banque attend un fichier Excel avec les colonnes : nom,
    numéro de compte, montant.
- [ ] **Q27 — Organigramme de l'ARPTC.** Quelles sont les directions, départements, services et
  bureaux, avec leur sigle, et quels sont les sites (siège et représentations provinciales) ?
  Existe-t-il un niveau entre la direction et le département (division) ? La Direction générale
  est-elle au-dessus des directions, ou à leur niveau ?
  - Concerne : section 4.1 (structure organisationnelle), NF-11, roadmap 1.1.
  - Hypothèse en attendant : quatre niveaux ; la Direction générale et chaque représentation
    provinciale sont enregistrées comme des directions. Les RH saisissent la structure réelle
    dans l'administration.
  - **Réponse partielle (26 novembre 2026) :** l'organigramme de l'ARPTC a été transmis :
    - Collège, puis Président, avec le Secrétariat du Président ;
    - rattachés au Président : Cellule d'Études, Audit Interne, Guichet Unique, Communications &
      Relations Publiques ;
    - neuf directions, chacune avec ses unités :
      - Direction Technique des Télécoms : Agences, Assignation de fréquences, Planification du
        Spectre, Numérotation & Autres Ressources, Normalisation & Agrément ;
      - Direction de Régulation Marchés Télécoms : Opérateurs et Prestataires, Interconnexion &
        Tarification, Ingénierie ;
      - Direction Économie et Prospectives : Observatoire du Marché, Service Universel des Télécoms,
        Études et Prospectives ;
      - Direction de Régulation Postale : Opérateurs et Prestataires, Service Universel ;
      - Direction Systèmes Informatiques : Réseaux & Systèmes informatiques, Maintenance & Gestion
        de Matériels informatiques, Développement d'Applications & de la Base de données ;
      - Direction de Réglementation Affaires Juridiques : Réglementation, Veille Juridique et
        Documentation, Affaires Juridiques ;
      - Direction de Ressources Humaines : Gestion du Personnel, Gestion des Carrières ;
      - Direction des Finances : Contrôle de Gestion, Trésorerie Générale, Services Généraux ;
      - Direction Relations Internationales : Télécoms, Poste.
  - Reste à préciser :
    - le niveau des unités sous les directions (service ou bureau) ;
    - le sigle de chaque unité, et les sites (siège et représentations provinciales) ;
    - la place du Collège, du Président et des cellules rattachées dans la structure du SIRH.
  - **Précision (26 novembre 2026) :** à l'ARPTC, département et direction désignent le même
    niveau : il n'y a pas de niveau département distinct sous les directions. Les bureaux ne
    figurent pas sur l'organigramme : les RH les ajoutent à la main dans le SIRH.
- [ ] **Q28 — Grille de classification de l'ARPTC.** Quelles sont les catégories et les grades,
  avec leur sigle et leur ordre, et combien d'échelons compte chaque grade ? Un grade
  appartient-il toujours à une seule catégorie ? Les échelons sont-ils numérotés à partir de 1
  dans chaque grade ?
  - Concerne : section 4.1 (catégories, grades, échelons), CAR-06, REM-24, roadmap 1.2.
  - Hypothèse en attendant : trois niveaux imbriqués (catégorie, grade, échelon), chaque grade
    dans une seule catégorie, échelons numérotés par grade. Les RH saisissent la grille réelle
    dans l'administration.
- [x] **Q29 — Liste des fonctions de l'ARPTC.** Quelles sont les fonctions, avec leur sigle et
  leur intitulé, et lesquelles sont des postes de responsabilité (direction d'une unité ou d'une
  équipe) ? Une fonction exige-t-elle une catégorie ou un grade minimum ?
  - Concerne : section 4.1 (fonctions), section 4.2 (position), CAR-08, CAR-09, roadmap 1.3.
  - Hypothèse en attendant : une liste plate, chaque fonction de nature « responsabilité » ou
    « exécution », sans lien avec la grille. Les RH saisissent la liste réelle dans
    l'administration.
  - **Réponse (26 novembre 2026) :** les fonctions sont : attaché de bureau, chef de bureau, chef de
    service, directeur. Elles se gèrent dans le système.
  - Reste à préciser : le sigle de chaque fonction, et si une fonction exige une catégorie ou un
    grade minimum.
- [ ] **Q30 — Types de contrat de l'ARPTC.** Existe-t-il d'autres types que CDI, CDD, stage et
  journalier (apprentissage, consultance, détachement entrant) ? Lesquels exigent une date de fin,
  et lesquels admettent une période d'essai ? Quelle est la durée de la période d'essai, dépend-elle
  du type de contrat ou de la catégorie, et un CDD peut-il être renouvelé, combien de fois ?
  - Concerne : section 4.1 (types de contrat), section 4.2 (contrat), CAR-03, CAR-04, roadmap 1.4.
  - Hypothèse en attendant : les quatre types de la section 4.1, chacun avec deux règles
    (« durée déterminée », « période d'essai ») ; la durée de l'essai et les renouvellements ne
    sont pas modélisés. Les RH saisissent la liste réelle dans l'administration.
  - **Réponse de la Rémunération (14 décembre 2026) :** l'ARPTC emploie des consultants, qui sortent
    en fin de consultance. SyRH leur prévoit un registre à part, comme pour les stagiaires et les
    journaliers (roadmap 5.10).
- [ ] **Q31 — Pièces justificatives de l'ARPTC.** Quels types de pièces existent, et pour chaque
  événement (engagement, promotion, mutation, détachement, mise en disponibilité, reprise,
  intérim, sanction, distinction, sortie, mariage, naissance, fin de qualité de dépendant,
  formation), lesquelles sont obligatoires et lesquelles facultatives ? Une pièce exigée dépend-elle
  parfois de l'agent (catégorie, type de contrat, nationalité) ? L'Administration du personnel
  doit-elle modifier elle-même les pièces exigées pour les dépendants ?
  - Concerne : section 4.1 (types de pièces justificatives), SOC-04, CAR-02, ADM-14, roadmap 1.5.
  - Hypothèse en attendant : une pièce exigée ne dépend que de l'événement ; la Gestion de
    carrière et l'administrateur saisissent la liste réelle dans l'administration.
- [ ] **Q32 — Motifs de sortie et positions de suspension de l'ARPTC.** Quels motifs de sortie et
  quelles positions de suspension existent, avec quel sigle et quelle pièce exigée pour chacun ?
  Quelles sont la durée maximale et le nombre de renouvellements réels de chaque position ? Le
  préavis de démission a-t-il une durée fixe à paramétrer ?
  - Concerne : sections 2.2, 2.3 et 4.1 (motifs de sortie), CAR-08, CAR-16, roadmap 1.6.
  - Hypothèse en attendant : les quatre motifs de la section 2.2 et les deux positions de la
    section 2.3 ; pas de paramètre de préavis. La Gestion de carrière et l'administrateur
    saisissent la liste réelle dans l'administration.
  - **Réponse de la Rémunération (14 décembre 2026) :** motifs de sortie : licenciement, rupture de
    contrat CDD, fin de stage, fin de consultance, rupture de contrat pendant la période d'essai,
    en plus de la retraite, du décès, de la révocation et de l'inaptitude. Les sigles, les pièces
    exigées et les positions de suspension restent à préciser.
- [x] **Q33 — Banques de l'ARPTC.** Par quelles banques les agents sont-ils payés, avec quel sigle
  et quel code SWIFT/BIC ? La Gestion de carrière doit-elle pouvoir ajouter une banque quand elle
  enregistre le compte d'un nouvel agent ?
  - Concerne : section 4.1 (banques), REM-20, REM-28, roadmap 1.7.
  - Hypothèse en attendant : une liste fictive de démonstration ; la Rémunération et
    l'administrateur saisissent la liste réelle dans l'administration. Le modèle du fichier de
    virement attend la réponse à Q16.
  - **Réponse (26 novembre 2026) :** les banques font partie des paramètres gérés dans le système.
    Un agent a une banque et un numéro de compte.
  - Reste à préciser : le code SWIFT/BIC de chaque banque, et qui peut ajouter une banque.
- [x] **Q34 — Valeurs des paramètres généraux.** Quel est le nombre maximal d'enfants pris en
  charge, et depuis quand chaque valeur (âge limite des enfants, nombre maximal, âge de la
  retraite, durée de carrière) s'applique-t-elle ? L'Administration du personnel ou la
  Rémunération doivent-elles modifier elles-mêmes les paramètres des dépendants ? Les délais
  d'alerte (12, 6 et 3 mois) doivent-ils être des paramètres ?
  - Concerne : sections 2.2 et 4.1, ADM-15 à ADM-17, CAR-14, roadmap 1.8.
  - Hypothèse en attendant : 25, 65 et 30 ans ; un nombre maximal fictif en démonstration ; la
    Gestion de carrière et l'administrateur saisissent les valeurs dans l'administration ; les
    délais d'alerte sont tranchés par la roadmap 4.2.
  - **Réponse (26 novembre 2026) :** il n'y a pas de nombre maximal d'enfants enregistrés comme
    dépendants. En revanche, six enfants au plus bénéficient de la prime de scolarité, versée pour
    chaque enfant à la rentrée scolaire de septembre, dont le montant dépend du grade du parent.
  - **Réponse de la Rémunération (14 décembre 2026) :** la prime de scolarité se verse une fois l'an,
    généralement en septembre ou en octobre ; c'est un forfait par enfant selon le grade, à
    paramétrer.
  - Reste à préciser : la date d'effet de chaque valeur, qui modifie les paramètres des dépendants,
    et si les délais d'alerte sont des paramètres.
- [x] **Q35 — Coordonnées des agents.** L'Administration du personnel doit-elle aussi modifier
  l'adresse, les téléphones, le courriel et la personne à contacter en cas d'urgence ? Tous les
  services doivent-ils voir l'adresse et les téléphones d'un agent, ou seulement les services RH
  qui en ont besoin ? Un agent peut-il avoir plusieurs personnes à contacter en cas d'urgence ?
  - Concerne : section 4.2 (coordonnées), roadmap 2.2.
  - Hypothèse en attendant : la Gestion de carrière et son chef de service les modifient ; tous
    les profils qui ouvrent le module Agents les lisent ; une seule personne à contacter.
  - **Réponse (26 novembre 2026) :** seule la Direction RH a accès à l'adresse et aux numéros de
    téléphone d'un agent.
  - Reste à préciser : qui saisit et modifie les coordonnées, et si un agent peut avoir plusieurs
    personnes à contacter en cas d'urgence.
- [ ] **Q36 — Format des numéros de compte.** Quel est le format du numéro de compte de chaque
  banque (longueur, chiffres seuls, clé de contrôle, RIB ou IBAN) ? Qui valide le compte d'un
  agent, et la Gestion de carrière doit-elle le saisir à l'engagement ?
  - Concerne : REM-20, REM-28, roadmap 2.5 et 2.11.
  - Hypothèse en attendant : lettres majuscules, chiffres, espaces et tirets, de 5 à 34
    caractères ; la Rémunération et son chef de service saisissent les comptes . Depuis la
    roadmap 6.13, leur supérieur hiérarchique valide chaque compte avant tout virement.
- [x] **Q37 — Pièces confidentielles.** Quels types de pièce sont confidentiels (certificat
  médical, pièce d'identité, autres) et quels profils doivent les lire ? Le nom du fichier
  déposé peut-il apparaître dans le journal d'audit pour tous ses lecteurs ?
  - Concerne : NF-03, TRA-03, roadmap 2.6.
  - Hypothèse en attendant : le certificat médical est lu par le Social, son chef de service et
    la Direction RH ; la pièce d'identité par la Gestion de carrière, l'Administration du
    personnel, leurs chefs de service et la Direction RH ; le nom du fichier reste visible dans
    le journal d'audit.
  - **Réponse (26 novembre 2026) :** la confidentialité se paramètre : chaque type de pièce peut
    être marqué confidentiel, à tout moment.
  - Reste à préciser : le nom du fichier déposé peut-il apparaître dans le journal d'audit pour tous
    ses lecteurs ?
- [x] **Q38 — Analyse antivirus des pièces.** Les fichiers déposés doivent-ils passer par un
  antivirus sur le serveur de l'ARPTC avant d'être enregistrés ?
  - Concerne : TRA-03, NF-03, déploiement en production.
  - Hypothèse en attendant : aucune analyse dans SyRH ; seuls les PDF, JPEG et PNG, reconnus à
    leur contenu, sont acceptés, et ils ne sont jamais servis sous un autre type.
  - **Réponse (26 novembre 2026) :** pas d'analyse antivirus.

- [ ] **Q39 — Pièces d'un renouvellement et d'un avancement.** Quelles pièces exige le
  renouvellement d'un contrat ? Et l'avancement d'échelon dans le même grade : faut-il toujours
  une décision ? Un simple changement de fonction dans la même unité exige-t-il les mêmes pièces
  qu'une mutation ?
  - Concerne : SOC-04, CAR-02, CAR-06, CAR-08, roadmap 2.7.
  - Hypothèse en attendant : renouvellement, contrat signé obligatoire ; avancement, décision
    facultative ; changement de fonction et mutation, un seul événement.
  - **Réponse partielle (26 novembre 2026) :** un changement de fonction exige une pièce de
    mutation.
  - Reste à préciser : les pièces du renouvellement d'un contrat, et si l'avancement d'échelon exige
    toujours une décision.

## 6. Circuits de validation

À trancher avant la phase 2.11 de la feuille de route (circuit de validation). Le principe retenu :
chaque service saisit, son chef de service valide, et la Direction RH n'approuve que les décisions
qui engagent l'ARPTC (argent, droit, carrière) ; pour le reste, elle supervise l'avancement et les
exceptions.

Proposition de circuits, à confirmer avec les questions ci-dessous. La Direction RH approuve les
**décisions** (engager, promouvoir, sanctionner, clôturer la paie, adopter un plan, payer une
facture importante) et supervise les **opérations** (congés, absences, bons, inscriptions).

| Processus | Saisie | Validation | Approbation de la Direction RH | Suivi par la Direction RH |
| --- | --- | --- | --- | --- |
| **Congé annuel** | Administration du personnel | Chef de service | Non, sauf hors règle (au-delà du solde, période interdite) | Soldes de congés, taux d'absentéisme |
| **Congé de maladie** | Administration du personnel, avec le certificat médical | Chef de service | Non | Absences longues ou répétées (alerte) |
| **Heures supplémentaires** | Administration du personnel, avec l'autorisation préalable | Chef de service | Seulement au-delà d'un plafond mensuel ou du budget | Coût des heures supplémentaires par service |
| **Ajout d'un enfant à charge** | Administration du personnel, avec l'acte de naissance | Chef de service | Non : la règle est objective | Dossiers sans pièce justificative |
| **Engagement** | Gestion de carrière (dossier et contrat) | Chef de service | **Oui** : engage le budget et crée un lien juridique | Effectif par rapport au budget |
| **Promotion, changement de grade** | Gestion de carrière | Chef de service | **Oui** : décision formelle avec effet sur la paie | Promotions par année, équité entre services |
| **Sanction disciplinaire** | Gestion de carrière | Chef de service | **Oui**, souvent avec une commission | Nombre et nature des dossiers |
| **Paie mensuelle** | Rémunération calcule à partir des données validées | Chef de service Rémunération, sur l'état de contrôle | **Oui, la clôture** : une approbation pour toute la paie, pas bulletin par bulletin | Masse salariale, écarts inexpliqués (REM-12 à REM-17) |
| **Bons de soins** | Social | Aucune : le bon est émis aussitôt, le SIRH refusant toute personne non couverte | Non | Dépenses médicales, anomalies de facture |
| **Bons d'urgence** | Social, après les soins, avec le motif | Chef de service Social | Non, sauf si la règle est activée | Urgences rejetées ou en attente |
| **Facture hospitalière** | Social, rapprochée des bons et de la grille tarifaire | Chef de service Social | **Oui**, si le montant à payer dépasse un seuil ou est contesté | Dépenses médicales mensuelles |
| **Exclusion des soins** | Social, avec le motif | Chef de service Social | **Oui** : retire un droit | Exclusions en cours |
| **Plan de formation** | Formation | Chef de service Formation | **Oui**, une fois par an : c'est un budget | Budget consommé, sessions réalisées |
| **Inscription à une formation** | Formation | Chef de service Formation | Non, si elle figure au plan approuvé | — |
| **Sortie (démission, retraite, décès)** | Gestion de carrière | Chef de service | **Oui** : met fin au contrat et déclenche le décompte final | Départs à la retraite prévus (CAR-14) |

Dans un établissement public comme l'ARPTC, certaines de ces décisions sont en outre signées
au-dessus de la Direction RH, souvent par le Directeur général (voir Q22).

Conséquences attendues pour le SIRH :

- l'approbation est une règle **par type d'opération**, pas une relecture systématique ;
- les seuils (plafond d'heures supplémentaires, montant de facture) sont des **paramètres** ;
- la Direction RH a besoin d'une **vue des processus** (ce qui attend, où, depuis quand, les rejets
  et les exceptions), pas seulement des dossiers ;
- l'approbation de la paie repose sur l'**état de contrôle** : la Direction RH approuve les totaux
  et les exceptions, sans revoir chaque bulletin.

Questions à trancher :

- [x] **Q20 — Opérations soumises à l'approbation de la Direction RH.** Pour quels types
  d'opération le circuit s'arrête-t-il au chef de service, et pour lesquels faut-il en plus
  l'approbation de la Direction RH ?
  - Concerne : TRA-01, TRA-02, section 3.
  - Hypothèse MVP : validation par le chef de service pour toutes les saisies ; approbation de la
    Direction RH en plus pour l'engagement, la promotion et le changement de grade, la sanction, la
    sortie, la clôture de la paie et le plan de formation. Les congés, absences, heures
    supplémentaires, dépendants, bons de soins et inscriptions à une formation prévue s'arrêtent au
    chef de service.
  - **Réponse (26 novembre 2026) :** le fait qu'une opération doive être soumise à la Direction RH
    est paramétrable, par type d'opération.
- [ ] **Q21 — Seuils de remontée à la Direction RH.** Au-delà de quels seuils une opération
  courante doit-elle être approuvée par la Direction RH : plafond mensuel d'heures supplémentaires
  par agent ou par service, montant d'une facture hospitalière, congé au-delà du solde, autres ?
  - Concerne : ADM-09, ADM-10, SOC-M-15, SOC-M-16.
  - Hypothèse MVP : seuils paramétrables, vides au départ (aucune remontée).
  - **État du SIRH (27 novembre 2026) :** pas de seuil ; seule l'approbation par type
    d'opération est paramétrable (Référentiels → Circuits de validation).
- [ ] **Q22 — Décisions signées hors du SIRH.** Quelles décisions relèvent du Directeur général ou
  d'une commission (engagement, promotion, sanction, révocation) ? Le SIRH doit-il faire circuler la
  demande jusqu'à la signature, ou seulement enregistrer la décision signée ?
  - Concerne : CAR-01, CAR-06, CAR-11, CAR-16.
  - Hypothèse MVP : le SIRH enregistre la décision signée (référence, date, signataire) avec sa
    pièce justificative.
  - **État du SIRH (27 novembre 2026) :** rien ne circule hors de la Direction RH ; la décision
    signée est jointe comme pièce justificative.
- [x] **Q23 — Saisie faite par un chef de service.** Qui valide une saisie faite par le chef de
  service lui-même, puisque l'auteur ne peut pas valider ?
  - Concerne : TRA-01, section 3 (séparation des tâches).
  - Hypothèse MVP : la Direction RH.
  - **Réponse (26 novembre 2026) :** la validation suit la hiérarchie : la saisie d'un attaché de
    bureau est validée par le chef de bureau, celle d'un chef de bureau par le chef de service,
    celle d'un chef de service par le directeur. Le niveau hiérarchique est donné par la **fonction**
    de l'agent qui saisit, du plus haut au plus bas : directeur, chef de service, chef de bureau,
    attaché de bureau. Le directeur ne fait pas de saisie : il est responsable de l'ensemble des RH.
- [ ] **Q24 — Suppléants et délais.** Qui valide en l'absence du chef de service ? Au bout de
  combien de jours une saisie en attente doit-elle être signalée, ou passer au suppléant ?
  - Concerne : TRA-02, TRA-04.
  - Hypothèse MVP : suppléant désigné par paramétrage ; alerte après un délai paramétrable.
  - **État du SIRH (27 novembre 2026) :** pas de suppléant ; un poste vacant est sauté et la
    saisie remonte au niveau suivant ; l'onglet Suivi montre depuis combien de jours elle attend.
- [ ] **Q25 — Rejet et correction.** Après un rejet motivé, l'auteur corrige-t-il la même saisie et
  la soumet-il à nouveau, ou en crée-t-il une nouvelle ? La saisie rejetée reste-t-elle consultable ?
  - Concerne : TRA-01, TRA-10.
  - Hypothèse MVP : l'auteur corrige et soumet à nouveau la même saisie ; chaque rejet et son motif
    restent dans l'historique.
  - **État du SIRH (27 novembre 2026) :** construit selon l'hypothèse : l'auteur corrige la même
    saisie et la soumet à nouveau ; chaque rejet et son motif restent dans l'historique.
- [ ] **Q26 — Suivi des processus par la Direction RH.** Quelles vues attend-elle pour superviser
  sans tout revoir : saisies en attente par étape et par service, ancienneté des attentes, rejets et
  leurs motifs, exceptions (pièces manquantes, échéances dépassées, écarts de paie inexpliqués) ?
  - Concerne : TRA-08, REM-12 à REM-17.
  - Hypothèse MVP : un tableau des saisies en attente par étape et par service, avec leur ancienneté.
  - **État du SIRH (27 novembre 2026) :** l'onglet Suivi de la page Validations liste les saisies
    en attente, leur étape, l'unité de l'auteur et depuis combien de jours.

## 7. Points rédigés sans confirmation

Ces éléments du cahier des charges sont des propositions, non des réponses de l'ARPTC.

- [ ] **Q17 — Références légales.** Les textes cités en section 11 (Code du travail, CNSS, IPR, INPP,
  ONEM, Code du numérique) le sont de mémoire ; la Direction juridique doit confirmer la liste et les
  versions applicables.
- [ ] **Q18 — Seuils et durées proposés.** Planning de neuf mois en six phases, disponibilité de 99 %,
  délais de calcul, alertes de retraite à 12, 6 et 3 mois, conservation du journal d'audit 10 ans.
- [ ] **Q19 — Périmètre du MVP.** Quels modules et quelles exigences entrent dans la première version ?

## Déjà tranché

Pour mémoire, ces points ont reçu une réponse et sont intégrés au cahier des charges.

| Point | Réponse |
| --- | --- |
| Pièce pour le conjoint | Acte de mariage |
| Époux d'une agente | Non pris en compte comme dépendant |
| Limite d'âge des enfants | 25 ans |
| Nombre maximal d'enfants | Aucun pour les dépendants ; six au plus pour la prime de scolarité (Q34, 26 novembre 2026) |
| Départ des 30 ans de carrière | Date d'engagement à l'ARPTC |
| Détachement | Compte dans les 30 ans de carrière |
| Mise en disponibilité | 2 ans, renouvelable une fois |
| Barèmes | Paramètres à renseigner dans le système |
| Devise et paiement | USD uniquement, par virement bancaire |
| Total brut du bulletin | Inclut la prime d'ancienneté |
| Base de l'IPR | Salaire de base seul, au taux de sa tranche, tranches paramétrables (14 décembre 2026) |
| Prestation | Salaire de base + transport ; 26 jours par mois ; retenue de 1/26 par jour d'absence non justifiée (14 décembre 2026) |
| Cotisation syndicale | 2 % du salaire de base (14 décembre 2026) |
| CNSS, part de l'agent | 5 % du salaire de base (14 décembre 2026) |
| Allocations familiales | 20 USD par enfant, 30 USD pour l'épouse (14 décembre 2026) |
| Prime de scolarité | Une fois l'an, septembre ou octobre, forfait par grade paramétrable (14 décembre 2026) |
| Prêts | Prêt interne retenu chaque mois jusqu'au remboursement ; reste d'un prêt bancaire retenu et payé à la banque par l'ARPTC (14 décembre 2026) |
| Bulletins de paie | Envoyés par courriel à chaque agent après chaque paiement (14 décembre 2026) |
| Pointeuse | Pas d'interface : l'Administration du personnel saisit les jours d'absence (Q14, 26 novembre 2026) |
| Sites | Tous les sites |
| Hébergement | Serveurs de l'ARPTC |
| Portail agent | Versions ultérieures |
| Réalisation | Développement interne |
| Accès de l'Auditeur | Ne consulte ni la paie ni le détail des soins (17 novembre 2026) |
| Accès de la Direction RH | Consulte tous les modules RH, détail des soins compris (17 novembre 2026) |
