# Document templates — requirements

Roadmap phase **9.1 Document templates**: certificates, decisions and letters filled from the agent's record, from templates HR
edits itself. It opens milestone 9.

Branch: `feature/document-templates`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `TRA-09` (« générer attestations, décisions et courriers à partir de modèles modifiables par les
  RH ») and `CAR-20` (« éditer attestation de service, certificat de fin de service et autres documents de sortie depuis des
  modèles »).
- **Already in place**: the history of each agent (milestones 2 and 3), the fonts, the logo and the PDF answer
  (`core/pdf.py`), the ARPTC's address by date (header of the payslips, 6.11), the encrypted files of the agent (2.7).

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Decisions

### The templates

- **D1 — A template** has a code, a name, a kind (attestation, décision, courrier), a title, a text, a signatory, and is in use
  or not. The text holds fields between double braces, such as `{{nom_complet}}`, `**bold**`, and lists with `- `.
- **D2 — The fields are a closed list**, written in SyRH: identity, post, grade, contract, hiring date, seniority, exit, last
  transfer, last change of grade. A field that does not exist is refused when the template is saved.
- **D3 — No pay, no sanction, no care, no phone or address** **(recommended)**: a template cannot take out what its reader may
  not see.
- **D4 — Who edits them** **(recommended)**: the profiles that edit the reference data (Gestion de carrière, its chef, the
  administrator) and Administration du personnel. In « Référentiels › Modèles de documents ».
- **D5 — Trying it** gives the PDF of what is typed, with an invented agent, before saving.
- **D6 — Five to start with**: attestation de service, certificat de fin de service, décision de promotion, décision de
  mutation, courrier. Their wording is for HR to correct (`Q79`).

### Issuing a document

- **D7 — From the agent's record**: choose a template; SyRH fills it with validated data only; the text can still be changed;
  issue.
- **D8 — What is missing is said**: `[à compléter : grade]` stands in the text, and the document is not issued while one is
  left.
- **D9 — After the exit**, the post, the grade and the contract are those of the last day in service.
- **D10 — A number** per template and year: `AS/0001/2026`. Never reused.
- **D11 — An issued document never changes**: its text is kept, so it always prints the same. A mistake is cancelled with a
  reason, then issued again; the copy cancelled prints with « ANNULÉ ».
- **D12 — No circuit** **(recommended)**: the document is signed on paper, and what it says is already validated.
- **D13 — Who issues and cancels**: Gestion de carrière, Administration du personnel and their chefs. The Direction RH and the
  Auditeur read them; the others do not see the card.

Out of scope: electronic signature; documents for interns and day labourers; a Word file; sending by email.

## Open points

`Q79`, a new question. The merge does not wait for it.

| Point | Assumption until answered |
| --- | --- |
| Is the wording right, and who signs what? | The five templates are proposals; the signatory is typed in each |
| Must the certificates give the salary? | No |
