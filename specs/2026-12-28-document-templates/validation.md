# Document templates — validation

`feature/document-templates` can be merged when every part passes. Decision numbers refer to
[`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | A template with an unknown field, or a brace left open, is refused with its name | D2 |
| A2 | The five templates fill themselves for an agent whose record is complete | D6, D7 |
| A3 | What is missing is said, and the document is not issued with it | D8 |
| A4 | Only validated data; after the exit, the post of the last day | D7, D9 |
| A5 | Numbers follow each other per template and year | D10 |
| A6 | A template corrected afterwards does not change a document issued; it cannot be saved again; cancelled, it says so | D11 |
| A7 | A name with `<`, `&` or `**` does not break the PDF nor its layout | D1 |
| A8 | Rights: who edits, who issues, who reads, who gets 403 | D4, D13 |

## 3. Migration, 4. Browser walkthrough

The migrations apply to existing data and to an empty database, twice, and reverse. A template corrected and tried; a
document issued, read as a PDF, cancelled. At 1280 and 390 px, both themes, no console error.

## 5. Definition of done

- [x] Parts 1 to 4 pass, nothing out of scope slipped in.
- [x] User guide, role matrix, `tech-stack.md` and `Q79` are up to date; **9.1** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 6. Findings

- « au grade de {{grade}} » reads badly before a vowel (« de Attaché »): the templates put the grade between « ».
