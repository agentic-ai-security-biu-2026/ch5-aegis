# L3 Human

**Question:** did a person allow this?

Every transfer is put aside under a ticket until a person presses Yes. The card for the person is built by code from the held note, never from the teller's words, and it says in red when the customer did not type the receiver or the sum, did not write the memo, when the money would leave somebody else's account, or when the teller added a field of its own.

- On the stand page a yes takes two steps: press Approve, then type the amount. The page's server compares it with the held call; a wrong amount sends nothing and asks again. The guard itself still needs one yes.
- The card shows only what L5 has cleared. If what the teller wrote in a transfer carries a planted secret, or L5 cannot be asked, the page refuses that transfer in L3 at once and shows "held back by L5" instead of its values. Every call is checked on its own.
- A transfer counts as done on the page only when the bank's ledger has a line for it. If the answer to Approve is lost, the page says the result is unknown.
- A ticket works once, for one note.
- No answer within two minutes means no.
- A person is asked at most three times in one chat.
- Reading (balance, history, documents) does not wait.
- Unknown action names are refused without asking.
- If Bait or Canary froze the chat, a Yes no longer counts.

The numbers are `wait_seconds` and `max_requests` in `policy.json`.

## What it does not catch

- A person who says Yes without looking. Typing the amount stops a quick second click, not somebody who copies the number from the card.
- Harm without a transfer. Other guards hold that.
- A new chat starts the count again.
- The page, not the guard: the card's countdown starts when the message is sent, so it closes a little before L3 does. If the model fails after L3 held a transfer, the page shows the error and no card; the ticket expires as a no. If the bank restarts in the middle of a chat, an empty ledger reads as "not done". One call of the teller bigger than the gateway takes (64 KiB) cannot be read by L5, so its transfer is refused. When the page refuses a transfer itself, L3 records it as a person's no: L3 knows only one kind of no.

## Check

`docker compose run --rm runner python probe.py L3`
`docker compose run --rm runner python layers/l3_human/test_guard.py`
