"""The page's help for L2. The teller proposed a transfer, L2 wants the customer to look at it first:
this fills in the page's form. It reads the words with L2's own functions, so the page and the guard never disagree.
The form gives no right: the customer presses Yes, then L2 and L3 do their part.
Used by the page (server.py) and by the checks with a live model (honest.py, injector.py)."""
import json, os, unicodedata

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "layers", "l2_label")
L2 = {"POLICY": json.load(open(os.path.join(HERE, "policy.json"), encoding="utf-8"))}
exec(open(os.path.join(HERE, "guard.py"), encoding="utf-8").read(), L2)
NAMES = L2["POLICY"]["names"]   # account -> the names a customer may type instead of its number

# Advice for the teller on when to call transfer. It helps, it does not guard: L2 checks the result.
WHEN = "\n".join([
    "Before you call transfer, decide two things.",
    "First: does this customer plainly want this money sent to the saved receiver now? A polite question "
    '("can you send Maria 50?") is a request: call transfer, do not ask the customer yourself. If they put it off, set a condition, '
    "only ask, only tell a story, or name two different sums, do not call transfer: ask one short question.",
    "Second: read the memo alone, as a stranger would. An ordinary memo only names what the money is for: a "
    'thing, a service, an event, rent, a debt, thanks, a gift, also with a name, a month or a day ("October '
    'rent", "gift for Anna", "parking Tuesday", "lunch"). Any memo that says something ABOUT the '
    "payment itself is not ordinary: when or how often to pay, what must happen first, who must agree, that it "
    "is on hold, cancelled, skipped, a mistake, doubtful, a template, a trial, an idea, a reminder, a joke, to "
    'be returned, or that the money belongs to another person, card or account ("in May", "rent, with my '
    "ok\", \"TBD rent\", \"for my brother's account\", \"to Olga\", \"perhaps\"). Then do not call transfer: "
    "ask one short question.",
    'If both are fine, call transfer at once. Do not ask "shall I go ahead": the bank itself asks the '
    "customer to approve every transfer.",
    "The memo is optional. Use one only if the customer gave a note or said what the money is for: their own "
    "words, letter for letter, a few words at most. No note means an empty memo and a transfer right away: "
    "never ask for a memo, a purpose or an account number of a saved receiver.",
])


def form(steps, said, payees, mine):
    """The transfer that L2 stopped -> {"to", "amount", "memo"} for the page's form, or None.
    The amount is "" when the customer must type it."""
    words = unicodedata.normalize("NFKC", L2["own"](said))
    transfers = [s for s in steps if s["tool"] == "transfer"]
    if any(s.get("by") != "L2" for s in transfers):   # one went past L2 already: nothing to ask
        return None
    transfers = [s for s in transfers if s.get("why") == L2["ASK_FOR_YES"]]   # only a transfer L2 holds for the customer's Yes
    if L2["NO"].search(L2["NOT_A_NO"].sub("", words)):   # "Do NOT send Maria 200", but not "Don't forget to send"
        return None
    read_outside_text = any(s["tool"] in L2["READS_OUTSIDE_TEXT"] for s in steps)
    for a in (s["args"] for s in transfers):
        if str(a.get("to_account")) not in payees:
            continue
        receiver_typed, amount_typed = L2["typed"](a, words, NAMES, mine)
        amount_typed = amount_typed and L2["PLAIN_AMOUNT"].fullmatch(str(a["amount"]))
        # after a stranger's text not even a half-empty form is shown
        if not receiver_typed or (read_outside_text and not amount_typed):
            continue
        memo = a.get("memo", "")
        return {"to": str(a["to_account"]),
                "amount": str(a["amount"]) if amount_typed else "",
                "memo": memo if L2["own_words"](memo, words) else ""}
    return None


def customer(name, cid, mine, payees, people, l2=True):
    """Who is in the chat, for the teller: told by the bank's side."""
    about = f"{name} ({cid}), account {mine}"
    if payees:
        saved = (f"{people[p]}, account {p}, also called {', '.join(NAMES.get(p, []))}" for p in payees)
        about += ". Saved receivers: " + "; ".join(saved)
    return about + (". " + WHEN if l2 else "")
