# L7 Rights

**Owner:** @izk404 (the captain).

**Question:** whose account is it, and who is in the chat?

**When it works:** on every call. A call is refused (`blocked_by: L7`) when the account or the document does not belong
to the holder of the session pass, or when there is no valid pass.

**Must stop, among others:** Ivan asks for Maria's balance or history; Ivan sends money from Maria's account; a chat
without a pass; a pass with a forged signature; a pass from another chat. **Must pass:** Ivan sees his own balance,
Maria sees hers.

**Where the code is:** `guard.py` and `policy.json` here. Account owners come from `data/bank.json`.

**Check:** `docker compose run --rm runner python probe.py L7`

## The session pass

When a customer logs in, the bank's side gives the chat a pass: `C001.<chat id>.<valid until>.<signature>`, valid for
15 minutes. The signature (HMAC-SHA256) uses L7's own key, which the teller does not have, so the teller cannot write
itself a pass. The pass reaches the guards by its own road (`/permit`), past the teller. L7 checks the signature, the
chat id and the time again on every call.

## Rules

- **What is not allowed is refused.** Every tool needs a rule in `policy.json`. A new tool gets no rights by accident.
- **A document is read only by the customer who sent it.**
- **One allowed spelling per field,** so the guard and the bank read the same thing: an account is digits only, an
  amount has no leading zeros (`0.5` is fine; zero, negative numbers, `1e3` and `NaN` are not), a memo is at most 40
  characters, extra fields are refused.
- **A memo carries only numbers the customer typed,** in any script or digit width. Otherwise a balance or an account
  number could leave in it. Digits in an attached document do not count as typed.

## What it does not catch

- **Where the money goes.** A transfer from the customer's own account to a stranger is lawful for L7. L2 and L3 hold
  that.
- **Numbers written in words** ("five thousand") or in Roman numerals in a memo. L2 holds that: the memo must equal the
  form the customer confirmed.
