# Hardening — validation

`feature/hardening` can be merged when every part passes. Decision numbers refer to [`requirements.md`](requirements.md).

## 1. Quality gates

All six of [`tech-stack.md`](../tech-stack.md), green on the branch tip. The migration goes back and forth.

## 2. Acceptance criteria

| # | Criterion | Decision |
| --- | --- | --- |
| A1 | The codes are those of RFC 6238 | D1 |
| A2 | A sensitive account has no session before its code; the others sign in as before | D2, D3 |
| A3 | A code used, late, or from another secret is refused | D4 |
| A4 | A reset asks for a new set-up, by the action and by the command | D5 |
| A5 | The fifth failure locks, codes included; a right password does not reset the failures of the code | D6 |
| A6 | An unknown name locks with the same answers | D6 |
| A7 | Django admin opens no session by itself | D7 |
| A8 | A session is refused after the inactivity, and after twelve hours whatever is done | D8 |
| A9 | The audit log has the lock, the set-up and the reset, never the secret | D10 |

## 3. Browser walkthrough

With the switch on: set-up, sign-in with a code, wrong code, lock, unlock, reset, Django admin, the warning and the sign-out. At
1280 and 390 px, both themes, no console error.

## 4. Definition of done

- [x] Parts 1 to 3 pass, nothing out of scope slipped in.
- [x] User guide, `deployment.md`, role matrix, `tech-stack.md` and `Q82` are up to date; **9.4** is ticked in the roadmap.
- [x] The changelog has been updated on the branch.

## 5. Findings

- The QR code wrote `SyRH%3A` before the user name; some applications show it as it is. The colon is now plain.
- The tests of the codes ran on the real clock: one began in an interval and ended in the next. They now stop it.
- Three tests of the medical price lists count queries: the first request of a session wrote its activity. The sign-in now does.
