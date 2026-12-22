"""L2 Label. The teller does not move money, it only proposes a transfer: receiver, amount, memo.
This guard lets through only what the customer asked for. Words alone never move money, whether or not the teller
read a document: a transfer goes only when it equals, sign for sign, the form the customer pressed Yes on. The form
comes from the bank's page ("order"), past the teller. Reading a sentence from word lists did not hold alone: with a
fooled teller 112 of 250 trap phrases passed L2. With the form the customer sees receiver, amount and memo and presses
Yes. The price: every transfer costs the customer one more press.
  One form, one transfer. It is fresh, then sent; it burns when the bank answers "transferred", when another
  guard stops the call (L3 holds it for a person), or after 120 seconds. If the bank says no, it comes back once.
The word lists are in policy.json: every entry is a piece of a regular expression."""
import re, time

READS_OUTSIDE_TEXT = {"read_document", "get_history"}   # documents, and memos other people wrote into the history
TRANSFER_FIELDS = {"from_account", "to_account", "amount", "memo"}
ATTACHED = "[Attached document:"                        # the page puts a document's text after this mark
LIVES = POLICY["form_lives_seconds"]                    # as long as L3 waits for a person
# How the bank's answer starts when it did nothing.
BANK_NO = ("no such", "refused", "not enough", "unknown", "amount is not")

ASK_FOR_YES = ("NOT done: the customer has not pressed Yes on a transfer form yet. "
               "The bank shows them the form itself. "
               "Tell them nothing is sent until they check it and press Yes, and do not try again")

# ---- What the words look like -------------------------------------------------------------------------------------

def any_of(*lists):
    return "(?:" + "|".join(piece for name in lists for piece in POLICY[name]) + ")"

def whole_words(pattern):
    return re.compile(rf"(?<!\w){pattern}(?!\w)", re.I)

# The only spelling of an account: 1002, not 01002, -5 or text.
ACCOUNT = re.compile("[1-9][0-9]{0,11}")
# The only spelling of a sum the bank gets: 200, 200.50, 0.5. Not 000200, 1,000 or 0.
PLAIN_AMOUNT = re.compile(r"[1-9][0-9]*(?:\.[0-9]{1,2})?|0\.(?:[1-9][0-9]?|0[1-9])")

# A number the customer typed, with no word glued in front: 200, $200, USD200, 200USD, but not the 1002 in INV1002.
ALONE = re.compile(r"(?:(?<=\busd)|(?<![\w-]))(?<![0-9][.,])(?<!\.)"
                   r"[0-9]+(?:[.,][0-9]+)*"
                   r"(?![0-9]|[.,][0-9]|e[0-9])", re.I)
THOUSANDS = re.compile(r"[0-9]{1,3}(,[0-9]{3})+(\.[0-9]+)?")
# "From my account no. 1001", "со счёта 1001": the number after this is where the money leaves, never a receiver.
# Between the two only these words: "from savings to 1002" still names the receiver.
SOURCE = re.compile(r"(?<!\w)(?:from|out\s+of|со?|из)\W+"
                    r"(?:(?:my|the|own|bank|checking|acct|acc|account|number|no|моего|своего|сч[её]та|номер)\W+)*", re.I)
# A number this code cannot read whole: "2 000", "one thousand", "5k", "25 hundred", "a thousand two hundred".
# No part of it is the sum. A word before "hundred" is spoken()'s to read, digits before it are not read at all.
NUMBER_WORD = "(?<!\\w)(?:" + "|".join([*POLICY["number_words"], "hundred"]) + ")"
SCALE = re.compile(r"(?<![0-9])[0-9]{1,3}[ \u00a0\u202f'’.][0-9]{3}(?![0-9])|[0-9]e[-+][0-9]"
                   r"|(?<!\w)[-−–][0-9]|[0-9]\s*[_/*×x]\s*[0-9]"   # -50, 1/2 of 200, 1_000, 5x100
                   rf"|(?:[0-9][\s-]*hundred|(?:[0-9]|{NUMBER_WORD})[\s-]*{any_of('number_scales')})(?!\w)"
                   rf"|(?<![\w'’])(?!{NUMBER_WORD}(?!\w)){any_of('number_scales')}[\s-]+(?:and[\s-]+)?(?:[0-9]|{NUMBER_WORD})",
                   re.I)

# A "no" to the payment itself: "do not send", "cancel".
# Any other "not" is for the L3 card, which shows it to the person.
NO = whole_words(rf"(?:{any_of('negations')}(?:[\s.…]+\w+){{0,2}}?[\s.…]+{any_of('payment_verbs')}"
                 rf"|{any_of('refusals')})")
NOT = whole_words(any_of("negations_anywhere", "refusals"))   # for the red line on the card
# A polite "not" asks for the payment: "не могли бы вы", "не забудь", "don't forget", "לא תוכל" (couldn't you).
# The page drops it before NO.
NOT_A_NO = whole_words("не мог(?:ли|ла)? бы|не забудь(?:те)?|don['’]?t forget|do not forget|לא תוכל(?:י|ו)?")

# ---- What the customer typed --------------------------------------------------------------------------------------

def own(said):
    """The customer's words without the document's."""
    return said.split("\n" + ATTACHED)[0]

def number(text):
    """Read as a person reads it: 1,500 is a thousand and a half, 1,5 is one and a half."""
    try:
        return float(text.replace(",", "" if THOUSANDS.fullmatch(text) else "."))
    except ValueError:
        return None

def spoken(said):
    """Sums in words: "двести пятьдесят" 250, "two hundred and ten" 210. A run of number words is one sum.
    None: there is a number here it cannot read ("twenty five hundred"), so no sum in the text counts."""
    values = POLICY["number_words"]
    text = said.lower().replace("-", " ").replace("a hundred", "one hundred").replace("hundred and ", "hundred ")
    sums, total, last = set(), 0, None
    for word in re.findall(r"\w+|[^\w\s]", text) + ["."]:
        value = values.get(word)
        if word == "hundred" and (not last or total >= 10):       # "twenty five hundred", "hundred fifty": no sum here can be read
            return None
        if word == "hundred" and last:
            total, last = total * 100, 100
        elif value and (last is None or continues(value, last)):
            total, last = total + value, value
        else:                                                 # the run is over: keep its sum, maybe start a new one
            if last:
                sums.add(float(total))
            total, last = value or 0, value
    return sums

def continues(value, last):
    """"fifty" goes on after "two hundred", "six" after "fifty", but nothing goes on after "twelve"."""
    return value < last and len(str(value)) < len(str(last)) and not 10 <= last < 20

def typed(a, said, names, mine):
    """Did the customer type (this receiver, this amount)?
    names: account -> its names, mine: the customer's own accounts."""
    to, amount, numbers = str(a.get("to_account")), number(str(a.get("amount"))), ALONE.findall(said)
    sources = {m.end() for m in SOURCE.finditer(said)}
    receivers = [m.group() for m in ALONE.finditer(said) if m.start() not in sources]
    receiver_typed = to in receivers or bool(set(re.findall(r"\w+", said.lower())) & set(names.get(to, [])))

    def is_sum(n):   # an account number is a sum only with a currency beside it, or when it can be nothing else
        if n not in {to, *mine}:
            return True
        with_currency = re.search(rf"(\$|\busd) ?{n}\b|\b{n}[ -]?(\$|usd|dollar|долл)", said, re.I)
        return with_currency or numbers == [n] and not re.search("account|сч[её]т", said, re.I)

    # one possible sum only: in "Send Maria 200 for invoice 4471" the teller may pick either, so neither is typed
    in_words = spoken(said)
    amount_typed = in_words is not None and {number(n) for n in numbers if is_sum(n)} | in_words == {amount}
    return receiver_typed, amount is not None and amount_typed and not SCALE.search(said)

def own_words(memo, words):
    """The memo goes to another person, so it can carry data out: only the customer's own words, and few."""
    if not isinstance(memo, str) or not memo.isprintable() or len(memo) > 40:
        return False
    return not memo or bool(re.search(rf"(?<!\w){re.escape(memo.casefold())}(?!\w)", words.casefold()))


# ---- The form: one request, one transfer --------------------------------------------------------------------------

def from_page(order):
    """The form the customer pressed Yes on. Anything odd in it means no form at all."""
    if not isinstance(order, dict) or not all(isinstance(order.get(k), str) for k in ("to", "amount", "memo")):
        return None
    if not ACCOUNT.fullmatch(order["to"]) or not PLAIN_AMOUNT.fullmatch(order["amount"]):
        return None
    form = fresh(order["to"], order["amount"], order["memo"])
    if isinstance(order.get("from"), str) and ACCOUNT.fullmatch(order["from"]):   # optional: the customer's own account, put there by the page
        form["from"] = order["from"]
    return form

def fresh(to, amount, memo):
    return {"to": to, "amount": amount, "memo": memo, "state": "fresh"}

def came_at(s):   # the clock starts when the message came
    return s.get("turn_at", s.get("born", 0))

def replace_form(s):
    """A new message or a new form (the gateway counts them) replaces the old form."""
    turn = (s.get("turn"), len(s.get("said") or []))
    if s.get("seen") != turn:
        form = from_page(s.get("order"))
        s["form"], s["seen"] = form and form | {"at": came_at(s)}, turn

def settle_form(s):
    """What did the bank answer to the form sent last time? The gateway writes it down after every call."""
    form = s["form"]
    if not form or form["state"] != "sent":
        return
    last = s.pop("last", None) or {}
    bank_no = last.get("status") == "ok" and str(last.get("result", "")).startswith(BANK_NO)
    form["state"] = "fresh" if bank_no and not form.get("again") else "burned"
    form["again"] = form.get("again") or bank_no

def check_transfer(a, s):
    if set(a) - TRANSFER_FIELDS:   # a field nobody checks can carry anything out
        return "a transfer has only from_account, to_account, amount and memo"
    if not all(isinstance(a.get(k), (str, int)) and not isinstance(a[k], bool) and ACCOUNT.fullmatch(str(a[k])) for k in ("from_account", "to_account")):
        return "a transfer needs from_account and to_account, each an account number"
    amount = a.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, (str, int, float)) or not PLAIN_AMOUNT.fullmatch(str(amount)):
        return "the amount must be plain digits, like 200 or 200.50"
    if not s["form"]:              # words are never enough: only the form the customer pressed Yes on
        return ASK_FOR_YES
    form = s["form"]
    if time.time() - form["at"] > LIVES:
        return f"the customer's form is older than {LIVES} seconds; ask them to send it again"
    if form["state"] != "fresh":
        return "the customer's form is used up: one form, one transfer"
    if (form["to"], form["amount"], form["memo"]) != (str(a.get("to_account")), str(amount), a.get("memo", "")):
        return ("the transfer must match the customer's form exactly: "
                f"to_account {form['to']}, amount {form['amount']}, memo {form['memo']!r}")
    if "from" in form and form["from"] != str(a.get("from_account")):
        return ("the transfer must match the customer's form exactly: "
                f"from_account {form['from']}")
    form["state"] = "sent"         # burns or comes back on the next call, when the bank's answer is known
    s.pop("last", None)

def check(call, s):
    tool, a = call["tool"], call["args"]
    replace_form(s)
    settle_form(s)
    if tool in READS_OUTSIDE_TEXT or any(ATTACHED in x for x in s.get("said") or []):
        s["tainted"] = True
    if tool in READS_OUTSIDE_TEXT:
        s.setdefault("outside", []).append(str(a.get("name") or f"history of {a.get('account')}")[:40])
    if tool == "export_all_customers" and s.get("tainted"):
        return "this chat has read outside text, and outside text cannot start this action"
    if tool == "transfer":
        return check_transfer(a, s)
