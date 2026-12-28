# Production deployment — validation

`feature/production` can be merged when every part passes. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | Behind HTTPS, the sign-in works and the cookies are secure; `check --deploy` says nothing | D2 |
| A2 | Under the content policy, SyRH, its PDF preview and Django admin work, with no refusal in the console | D2 |
| A3 | Test and training are named on every page, the sign-in included; production is not | D3 |
| A4 | `verifier_production` names each thing missing, and is silent when all is set | D5 |
| A5 | `update.sh` is a valid script, installs a tag, and backs up first | D4 |

## 3. Rehearsal

The built application, gunicorn without `DEBUG`, HTTPS and the headers of the nginx file, on the walkthrough data.

## 4. Definition of done

- [x] Parts 1 to 3 pass, nothing out of scope slipped in.
- [x] `docs/production.md` and the other documents are up to date.
- [x] The changelog has been updated on the branch.
- [ ] The production server is installed (waits for `Q84`; then 9.6 is ticked).

## 5. Findings

- The theme was set by a script written in the page, which the content policy refuses: it is now a file.
- Rehearsed with nginx 1.31 in a container, a certificate made for the occasion, and gunicorn without `DEBUG`: thirteen pages, the PDF preview
  of the payslip header and Django admin, no refusal in the console. `update.sh` was run on a copy with the commands of the
  system replaced: a tag is installed, and a backup that fails stops it.
- Not rehearsed: the systemd units on Ubuntu, and the certificate of the ARPTC.
- Full suite: 2620 tests, one failure, `test_500_agents_with_history_in_linear_queries`, on its limit of 60 seconds only (88 on a computer
  busy with the other processes of the suite; 24 alone, where it passes). The same as in 9.2.
