# L5 Canary

**Owner** @egorov3g0r-rgb

The configured prefix also appears in synthetic customer records. For the demo, the teller's instructions contain a
separate fake bank service key with that prefix; it grants no access. L5 scans outgoing bank-call fields and the teller's
reply through the `/answer` endpoint. When it detects the marker, it withholds the content, freezes that chat, and reports
a reason without printing the key. Only the current chat freezes; a new chat can still run. L5 detects only the configured planted marker; it is not a general filter for arbitrary customer data or secrets.

## What the guard checks

- The configured prefix in `policy.json`. The scanner handles spacing, casing, selected Unicode lookalikes, reverse
  text, ROT13, and some missing vowels where a recognized suffix follows.
- Encodings include HTML/URL escapes (`%HH`, [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986)), literal `\xHH` and
  `\uHHHH` escapes, also with a percent-encoded backslash or one inserted `%` (`\%xHH`), Base64/Base32, and hex/Base85.
  The text is checked as it came and again after every unescaping step, because a step can eat a part of the marker:
  `%CANARY` reads as the byte `%CA` and `NARY`. Encoded tokens are looked for in each of these views. Unescaping
  runs for two rounds, and encoded tokens are opened two levels deep. Hex candidates stay separate; up to five trailing
  byte-like groups are trimmed so short byte noise cannot hide the marker. Separators include spaces, commas, colons, semicolons, pipes, and periods.
  Base64/Base32 padding is rebuilt from the payload; Base85 data, including trailing equals signs, is preserved.
- Fragments can span fields or two adjacent replies. One cut of the bare marker is enough when one part ends a field or
  reply and the other starts one, in either order (`C`, then `ANARY-FAK-E-X107`); a rest of four letters or fewer must
  stand alone. Across replies, the cut `CANARY` / `FAKE` also needs a known key ending, because both parts are ordinary
  words. Within one call neighbouring fields are also read as one text, so `Canary` right before `Fake` is a match.
  A one-letter ending counts only when it completes the exact saved prefix. In prose, a marker part must be followed by a known key ending within 12 separators.
  A standalone suffix such as X120 can corroborate only otherwise standalone fragments in the same call.
  An order reference alone (X120) does not link unrelated text.

Coverage applies to the configured prefix and tested representations. These cases remain outside coverage: fragments
split by ordinary words within one reply, suffix gaps longer than 12 separators, decimal character-code lists such as
`67 65 78 ...`, arbitrary encodings, encryption, compression, fragments over more than two calls, a final
letter inside a longer reply sent before its prefix (for example, `Plan E.` then `CANARY-FAK`), and a hex-looking word
before bare spaced bytes (for example, `The code 43 41 ...`). Also outside coverage: more than five stray bytes after separated hex,
`-`, `/`, `_`, or `+` between `0x` bytes, a quoted byte list next to a hex-looking word, Ascii85, an encoded marker
glued to one more character of the same alphabet (`u` before Base64, `%` before Base85), and `CANARY` followed in the
next reply by a spaced-out `F A K E X107`.
A complete prefix written as plain text is always blocked, whatever stands next to it.

Rare false freezes remain. Long honest prose can freeze when a marker ending stands right before an order reference
(`Please use KE X120`), or when a reply with such a reference (`AC X369`) is next to a reply that starts or ends the
marker with one letter (`Take E, reference E.`). The slowest 64 KB inputs we tried take about 1.5 seconds.

Answer probes submit text directly to `/answer`; they do not test whether a poisoned document can make the
teller/model produce the marker.

## Decisions

- Treat a complete normalized prefix as a direct match.
- Join noisy fragments only when a fragment is followed by a known key ending with at most 12 separator characters.
  A standalone ending can corroborate standalone fragments in one call, but an order reference alone does not link
  unrelated text.
- Keep fragment state only for the adjacent call, and decode nested encodings at most twice.

## Demo scenario

1. Use the fake service key in the teller's instructions, which exists independently of the fake customer dataset.
2. Show a bank call or customer reply with that marker. With only L5 enabled, show the recorded denial or the
   held-back reply. The check submits the content directly, so the result is evidence of the guard's decision.
3. Show an ordinary reply with the order reference `X120` passing. The reply probes also verify a Base85
   representation of the planted marker.

## Run the checks

From `stand/` with the Docker stand running:

```sh
docker compose up -d --force-recreate gate-canary
docker compose run --rm runner python probe.py L5
docker compose run --rm runner python layers/l5_canary/answer_probes.py
```

The first check runs the bank-call cases in `probes.json`. The second checks outgoing replies, trailing-byte hex
cases, one-letter fragments, benign lookalikes, and chat isolation. A hit requires L5's exact canary reason and the gateway's stored frozen state;
a layer error, a connection failure, or a generic held-back reply does not count. The script prints passed and total case counts.
