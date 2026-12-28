# User training and manuals — validation

`feature/training` can be merged when every part passes. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Each profile of `roles.py` has its manual, and so have the administrators | D1 |
| A2 | Every label in bold in a manual is a text of the application; every image exists | D4 |
| A3 | What a manual says a profile may do agrees with `docs/matrice-roles.md` | D1 |
| A4 | The PDFs read well on A4: no table cut, no image alone on a page | D3 |
| A5 | Each task of a manual's calendar has an exercise in the training plan, or is reading only | D6 |
| A6 | `docs/user-guide.html` weighs less than 25 MB, and its images stay readable | D7 |
| A7 | No password, no real name, no real address in the manuals | context |

## 2. Quality gates

`ruff` on the builders. No application code changes in this phase.

## 3. Definition of done

- [x] Parts 1 and 2 pass, nothing out of scope slipped in.
- [x] The changelog has been updated on the branch.
- [ ] The sessions have taken place (waits for `Q85`; then 9.7 is ticked).

## 4. Findings

- The labels in bold of the ten documents were compared with the texts of the application by a script: what is left are sentences, not labels.
- The English guide still asked for a password of 8 characters: it is 12 since 9.4.
- `docs/user-guide.html` went from 79.5 MB to 21 MB.
- The manuals have been read by their author only. Someone of each service should try one before the training.
