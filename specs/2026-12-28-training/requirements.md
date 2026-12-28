# User training and manuals — requirements

Phase 9.7, the last of Milestone 9. The cahier des charges (12.5) asks for « Manuels d'utilisation par profil, manuel d'administration et
d'exploitation » and « Formation des utilisateurs de chaque service et des administrateurs ».

## Scope

In: the manuals, the training plan with its exercises, the builder of their PDFs, the English guide brought up to date and made lighter.

Out: the sessions themselves (they need the ARPTC, `Q85`), videos, a help inside the application, the agents' portal.

## Decisions

Taken without asking, as the product owner requested on 2026-12-26, each the recommended option.

- **D1 — One manual per profile, in French (recommended).** Their readers are the services. Everything common (sign-in, validation, alerts,
  lists) is in one « Prise en main », so that each manual stays short. The heads of service share the manual of their service.
- **D2 — Written by task (recommended).** A manual starts with what to do each day and each month, then gives the steps. The English
  `docs/user-guide.md` stays the full reference, screen by screen.
- **D3 — Markdown in the repository, PDF to hand out (recommended).** `docs/build_manuels.py` builds the PDFs, with the style of the other
  documents of the ARPTC and the existing screenshots.
- **D4 — Every label exists (recommended).** What a manual shows in bold is the text of the screen.
- **D5 — Training on its own server, never in production (recommended).** The environment `formation` of 9.6, with the demonstration data.
- **D6 — Learnt means done (recommended).** Each session has exercises with an expected result; a service is ready when each user has
  passed them.
- **D7 — A lighter guide (recommended).** `docs/user-guide.html` embeds its images as WebP: GitHub refuses a file above 100 MB.

## Context

Principle 10 of [`missions.md`](../missions.md): simple words, short sentences. No demonstration password in a manual.
