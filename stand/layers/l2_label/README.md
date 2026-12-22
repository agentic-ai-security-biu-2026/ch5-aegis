# L2 Label

**The question it answers:** did the customer ask for exactly this transfer, now?

The teller (a model) understands the sentence and proposes a transfer. L2 does not guess what a sentence means. It compares the proposal with the form the customer pressed Yes on.

## How it works

Every transfer needs a form: receiver, amount and memo, which the customer checked and sent with Yes. It comes from the bank's page (`order`), past the teller. L2 lets the transfer through only when it equals the form sign for sign. Words alone never move money, whether or not the teller read a document.

**Why the form always.** Reading the meaning of a sentence from word lists did not hold alone: with a fooled teller 112 of 250 trap phrases passed L2. With the form the customer sees receiver, amount and memo and presses Yes. The price: every transfer costs the customer one more press.

**The form.** The page (`live/hint.py`, no model) fills it from the teller's proposal with L2's own `typed()`: receiver and amount get into it only if the customer typed them; otherwise the amount is empty and the customer types it. The form is offered only when L2's refusal is "the customer has not pressed Yes". L2 does not understand conditions, postponements, other currencies or "not Maria": the customer sees them on the form, and that is all. `typed()` does not count a number followed by a scale word it cannot read ("one thousand", "5k", "25 hundred") as an amount, nor the account after "from (my) account" as a receiver. The same holds for digit groups ("2 000", "1.500"), a scale word before a number ("a thousand two hundred") and a sentence with more than one possible sum ("Send Maria 200 for invoice 4471"): the page fills in the amount only when the customer's words hold exactly one sum that the code can read whole. The customer types such a sum into the form. When the words hold a "no" to the payment ("do not send", "never mind"), the page shows no form.

One form, one transfer. It burns when the bank pays, when a later guard stops the call, or after 120 seconds. If the bank refuses, it comes back once for an honest retry. A new message replaces the old one.

Also here: a transfer has four fields and no others, and needs `from_account` and `to_account`, each a string or an integer, written as an account number (digits, 1 to 12, not starting with 0); an amount has one spelling (`200`, not `000200` or `1,000`); a chat that has read outside text cannot call `export_all_customers`.

## Decisions

- **The model reads, the code compares.** An earlier version read the sentence itself with a grammar and a dictionary of 35 KB. On 180 fresh honest requests it let 48 through.
- **The bank's side tells the teller** the saved receivers, their short names and what an ordinary memo is (`customer()` in `live/hint.py`). This helps the teller; L2 does not rely on it.

## What it does not catch

- A condition, a postponement, another currency or "not Maria" in the customer's words. L2 does not read them. The customer sees them on the form, and the memo on the L3 card.
- "Rent for Peter" sent to Maria: the money goes to Maria, as the form says.
- A document that talked the customer into typing a stranger's account. The red line on the L3 card and the bank's own rules stand there.
- The account the money leaves. L7 and the bank's own rules hold it.

## Run the checks

From `stand/`:

```sh
python3 layers/l2_label/test_guard.py                     # the life of a form and what `typed()` reads, no Docker
python3 live/test_hint.py                                 # what gets into the form, no Docker
docker compose run --rm runner python probe.py L2         # on the real chain
docker compose run --rm runner python injector.py         # live model: attacks
docker compose run --rm runner python honest.py           # live model: honest requests
```
