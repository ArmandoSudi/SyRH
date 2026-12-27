# Voucher printing — requirements

Roadmap phase **7.4 Voucher printing**: Social prints the care voucher with a verification code. When a hospital doubts
a paper, Social checks its code in SyRH and reads the voucher as it was really issued.

Branch: `feature/voucher-printing`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `SOC-M-03` (print the voucher with a verification code, QR or barcode), `SOC-M-02` (what a
  voucher carries).
- **`missions.md`**: care details are for Social and the Direction RH only (principle 9); documents are in French
  (principle 10); every action is traced (principle 7).
- **SyRH is reachable on the ARPTC's network only** (`NF-11`), by the staff of the Direction RH. A hospital cannot open
  a link to it, so the check is made by Social, on the phone or with the paper in hand **(asked)**.
- **Already in place**: `BonDeSoins`, frozen once issued, with the names it was issued with, and
  `BonDeSoins.objects.emis()`, the vouchers that count (7.3); ReportLab, the SyRH font and the ARPTC logo, used by the
  payslip (6.11).
- **What comes next**: the lifecycle (7.5) and the invoice control (7.7).

## Scope

### In scope **(asked)**

1. **The verification code** of every voucher, those already issued included.
2. **The printed voucher**: one A4 page, PDF, with a QR code and the same code in letters.
3. **The record of each print**; every copy after the first is marked « Duplicata ».
4. **The check** in « Social › Bons de soins »: scan or type a code, read the genuine voucher.
5. **Demo data**, the user guide and the wrap-up.

### Out of scope

| Item | Where it goes |
| --- | --- |
| A page a hospital opens by itself | Needs SyRH, or a part of it, published on the internet: `Q69` |
| Reading the QR code with the camera of a phone or computer inside SyRH | A scanner that types like a keyboard is enough |
| Used, invoiced, expired, cancelled | Phase 7.5 |
| Emailing the voucher to the agent or the provider | No requirement asks for it |
| A header Social can edit (address, logo) | The payslip's belongs to Rémunération; `Q69` |
| Printing several vouchers at once | No requirement asks for it |

## Decisions

Decisions marked **(asked)** were confirmed with the product owner on 2026-12-27. The others are working rules.

### The code

- **D1 — Every voucher has a code of eight characters**, written `K7QF-2M9X`, drawn at random when it is issued. The
  alphabet leaves out what is misread or misheard on paper: `0`, `O`, `1`, `I`, `L`, `U`. It holds no information, so
  that knowing a number, or another voucher's code, does not help to guess one.
- **D2 — The code is stored**, unique in the database, and frozen with the voucher. It is not derived from the server's
  secret key: changing that key must not make papers already handed out unverifiable.
- **D3 — Vouchers already issued receive a code** in the migration. Nothing else on them changes.
- **D4 — The code is never shown on a screen or in the audit log.** It is read on the paper only: its worth is to prove
  that the caller holds one. The API never returns it, the list of vouchers included.

### The printed voucher

- **D5 — One A4 page, in French, portrait (asked)**, drawn at each request and never stored, like the payslip. Long
  names wrap; the page stays one.
- **D6 — It carries** the ARPTC's logo and name, « Bon de soins », the number, the agent and matricule, the beneficiary,
  their relationship and date of birth, the provider, the care type, the day of issue, the last day of validity and who
  issued it: the names kept by the voucher (7.3, D4), not those of today.
- **D7 — An emergency's voucher says « Bon d'urgence »** and gives the day of the care instead of the validity. Its
  reason is not printed: it is for the superior, not for the provider's desk.
- **D8 — Two areas to sign**: the Service Social's, and the provider's with its stamp and the date of the care.
- **D9 — The QR code holds the eight characters and nothing else (asked)**: no name, no care type, no link. Anyone who
  scans it learns nothing. The code is printed in letters below, with the sentence that says how to have it checked.
- **D10 — Only a voucher that counts is printed (asked)**: `emis()` decides. An emergency waiting or rejected is
  refused, with the reason. A voucher whose last day has passed still prints, its dates being on it.

### The prints

- **D11 — Each print is a row, `ImpressionBon`**: the voucher, its rank, when and by whom. It is written before the PDF
  is given, under a lock on the voucher, never changed and never deleted.
- **D12 — From the second print, the page says « Duplicata n° 1 »**, then 2, with the date **(asked)**. A print whose
  paper came out badly counts too: SyRH cannot know. The code stays the same.
- **D13 — The card shows the prints**: how many, when and by whom. The list does not.

### The check

- **D14 — « Vérifier un bon »** is one field, on the « Bons de soins » tab. It takes a scan or a typed code, whatever
  the case, the spaces and the hyphen. `POST /api/social/bons/verifier/`: a code never goes into an address, where
  server logs keep it.
- **D15 — A known code shows the genuine voucher** and asks to compare it with the paper: a real code copied onto
  altered names is caught by reading, not by SyRH. It also says how many times the voucher was printed, and when it is
  out of its validity.
- **D16 — An unknown code gives one answer**, « Aucun bon ne porte ce code », and a badly formed one says what a code
  looks like.
- **D17 — An emergency that does not count** cannot be on paper. If its code is given all the same, the answer says that
  it is not validated.
- **D18 — A check changes nothing and is not recorded.** It does not prove the voucher was not already used: 7.5 brings
  that.

### Rights

- **D19 — Social and its chef print and check. The Direction RH checks and reads the prints, but does not print**: a
  print is a writing. Everyone else gets a 403, as for the vouchers (7.3, D19).
- **D20 — A print is in the audit log**, module Social, hidden from the Auditeur like the vouchers.

### Screens, demo data and documentation

- **D21 — « Imprimer »** is on the card, and offered as soon as a voucher is issued. From the second time it says
  « Réimprimer » and warns that the copy will be marked. The PDF opens as the payslips do.
- **D22 — `create_demo_bons`** prints some of its vouchers, one of them twice. Run again, it changes nothing.
- **D23 — The documents**: user guide with screenshots and a specimen, role matrix, `tech-stack.md`, `Q69`, roadmap.
- **D24 — What the payslip and the voucher share** (font, colours, logo, name of the ARPTC) moves to `apps/core`, so that
  Social does not read a file of Paie. The payslip does not change.

## Open points

Grouped in a new question, `Q69`. The merge waits for none of them.

| Point | Assumption until answered |
| --- | --- |
| Is there a paper voucher whose layout must be kept? | No: the layout of D6 to D8 |
| Who signs the voucher: Social, its chef, someone else? | One area, « Pour le Service Social » |
| Must hospitals check a voucher by themselves, on the internet? | No: they call Social (D14) |
| Which telephone number and address must the voucher show? | « Contactez le Service Social de l'ARPTC », no number |
| Does the ARPTC want a copy for its files, or two copies per page? | One copy; a reprint is marked « Duplicata » |

## Findings

- **F1 — The capture of the guide's screenshots reads a code from the PDF**, since no answer of the API gives it (D4).
  Anyone testing the check must do the same: print, then read the paper.
- **F2 — A print counts as soon as the server has made the page.** If the download is then lost, the next copy is a
  duplicate all the same (D11): SyRH cannot know what became of the file.
- **F3 — A genuine voucher never printed** has a code that nobody can have read: the check says « Attention : il n'a
  jamais été imprimé » (D15).
- **F4 — `bulletin_pdf.py` keeps `pdfmetrics`**, which a test of the payslip reads through it: moving the font to
  `apps/core` left the payslip's tests unchanged (D24).
- **F5 — The size of the text**: 11 points for ordinary names, 7 when every name has the 310 characters the database
  accepts, 6 when such names have no space either (D5).
