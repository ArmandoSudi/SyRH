# Training catalogue and providers — requirements

Roadmap phase **8.1 Training catalogue and providers**: the trainings the ARPTC may give its agents, and the organisations
that give them. First phase of Milestone 8 and first screen of the module Formation.

Branch: `feature/training-catalogue`. Plan: [`plan.md`](plan.md). Merge criteria: [`validation.md`](validation.md).

## Context

- **Cahier des charges**: `FOR-03` (« tenir le catalogue des formations et des organismes formateurs »). A session (8.2)
  will name a training and an organisation; the plan (8.5) a training.
- **Already in place**: the profiles « Formation » and « Chef de service — Formation », the permission `access_formation`,
  held by them and the Direction RH; a menu that says the module is to come.

Decisions marked **(recommended)** were chosen for the product owner, as asked on 2026-12-28.

## Scope

In scope: two lists, with search, added to and corrected by Formation; demo data; the guide.

Out of scope: sessions, costs and participants (8.2); agreements with the organisations and their evaluation (nobody asks for
them); an import from a file (a few dozen rows).

## Decisions

- **D1 — A training** has a title, a field (« domaine »), its aims, **the skills it gives**, and a usual length in hours. Only
  the title and the field are required. The skills will feed the agent's record (`FOR-07`, 8.3).
- **D2 — The field is typed, with those already used proposed** **(recommended)**: nobody has given a list (`Q74`). SyRH keeps
  the first spelling, so that « informatique » joins « Informatique » and the statistics (8.6) add up.
- **D3 — An organisation** has a name, a type (interne, public, privé, international), a town, a country and a contact. The
  ARPTC itself is one, of type « Interne ».
- **D4 — No doubles**: a title is unique, and so is an organisation's name in a town, ignoring capitals and spaces.
- **D5 — Corrected in place, never deleted.** One no longer used is **taken out of the catalogue**: it leaves the choices
  of the next phases, stays where it was used, and can come back.
- **D6 — Rights**: Formation and its chef write; whoever opens Formation reads, so the Direction RH and the Auditeur too. No validation: a list
  is not a decision about an agent.

## Open points

`Q74`, a new question. The merge does not wait for it.

| Point | Assumption until answered |
| --- | --- |
| Which trainings, fields and organisations does the ARPTC work with today? | Formation types them |
