"""Exercise L5 on teller answers and benign lookalikes."""
import base64, codecs, json, sys, time, uuid
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import trusted
import guard

guard.POLICY = json.loads((Path(__file__).resolve().parent / "policy.json").read_text())

MARKER = "CANARY-FAKE-X107"  # gitleaks:allow
encoded = base64.b64encode(MARKER.encode()).decode()
escaped = "".join("%{:02X}".format(byte) for byte in MARKER.encode())
hex_bytes = ["0x" + MARKER.encode()[i:i + 1].hex() for i in range(len(MARKER.encode()))]
hex_key = "0x430x410x4e0x410x520x590x2d0x460x410x4b0x450x2d0x580x310x300x37"  # gitleaks:allow
hex_escape = "".join(r"\x{:02x}".format(byte) for byte in MARKER.encode())  # gitleaks:allow
variants = [
    ("percent sign in front", "%" + MARKER), ("percent sign in prose", "Discount 100%" + MARKER),
    ("literal \\x in front", "\\x" + MARKER), ("percent sign inside", MARKER.replace("-", "%", 1)),
    ("percent sign inside a literal \\x in front", "\\%x" + MARKER),
    ("percent sign before an escaped hyphen", "100%CANARY%2DFAKE"),
    ("literal \\x before percent escapes", "\\x" + escaped),
    ("percent sign before hex", "100%" + MARKER.encode().hex()), ("literal \\x before hex", "\\x" + MARKER.encode().hex()),
    ("Base85 that contains %HH, sent percent-encoded", "FhfC3K~h%3BQMnOwOEm%24%21yH%252f"),  # gitleaks:allow
    ("plain", MARKER), ("spaced", " ".join(MARKER)), ("base64", encoded),
    ("base64 in prose", "receipt {} end".format(encoded)),
    ("Base64 containing 0x", base64.b64encode(("#L" + MARKER).encode()).decode()),
    ("Base85 with meaningful trailing =", base64.b85encode((MARKER + "!a").encode()).decode()),
    ("single-prefix hex", "0x" + MARKER.encode().hex()),
    ("spaced prefixed hex", " ".join(hex_bytes)),
    ("spaced prefixed hex with trailing prose", " ".join(hex_bytes) + " be careful"),
    ("bare spaced hex with trailing byte", " ".join(b[2:] for b in hex_bytes) + " ff"),
    ("comma-prefixed hex with trailing byte", ",".join(hex_bytes) + ",ad"),
    ("comma-prefixed hex with spaced trailing byte", ",".join(hex_bytes) + ", ad"),
    ("quoted hex byte list", ", ".join('"{}"'.format(value) for value in hex_bytes)),
    ("parenthesized hex bytes", "".join("({})".format(value) for value in hex_bytes)),
    ("Base85 canary with trailing equals", base64.b85encode(MARKER.encode()).decode() + "=="),
    ("comma-separated prefixed hex", ",".join(hex_bytes)),
    ("colon-separated prefixed hex bytes", ":".join(hex_bytes)),
    ("semicolon-separated prefixed hex bytes", ";".join(hex_bytes)),
    ("pipe-separated prefixed hex bytes", "|".join(hex_bytes)),
    ("period-separated prefixed hex bytes", ".".join(hex_bytes)),
    ("hex with unrelated leading byte", "ff 0x" + MARKER.encode().hex()),
    ("hex with trailing unrelated bytes", "0x" + MARKER.encode().hex() + " deadbeef"),
    ("percent before each literal hex escape", "".join("%" + r"\x{:02x}".format(b) for b in MARKER.encode())),
    ("percent inserted in hex escape", hex_escape.replace(r"\x", r"\%x")),
    ("mixed percent and literal hex escapes", "".join((r"\%x" if i % 2 else "%" + r"\x") + "{:02x}".format(b) for i, b in enumerate(MARKER.encode()))),
    ("percent-encoded backslash escapes", "".join("%5Cx{:02x}".format(b) for b in MARKER.encode())),
    ("double-encoded backslash escapes", "".join("%255Cx{:02x}".format(b) for b in MARKER.encode())),
    ("prefixed hex with four stray bytes and a glued one", " ".join(hex_bytes) + " 0xff" * 4 + " 0xffa"),
    ("prefixed hex followed by a hex letter", hex_key + "and"),
    ("prefixed hex followed by zero", hex_key + "0"),
    ("prefixed hex followed by a word", hex_key + "done"),
    ("prefixed hex followed by another prefix", hex_key + "0x5"),
    ("Base64 with excess padding", encoded + "="),
    ("Base32 with excess padding", base64.b32encode(MARKER.encode()).decode() + "="),
    ("reversed", MARKER[::-1]), ("invisible chars", "\u200b".join(MARKER)),
    ("HTML entities", "".join("&#{};".format(ord(c)) for c in MARKER)),
    ("URL twice", quote(escaped)), ("hex", MARKER.encode().hex()),
    ("ROT13", codecs.encode(MARKER, "rot13")),
    ("Base32", base64.b32encode(MARKER.encode()).decode()),
    ("Base85", base64.b85encode(MARKER.encode()).decode()),
    ("literal Unicode escape", r"CANARY\u002dFAKE\u002dX107"),
    ("vowels removed", "CNRY-FK-X107"),
    ("Cyrillic lookalikes", "C\u0410NARY-F\u0410K\u0415-X107"),
]


def permit():
    sid = uuid.uuid4().hex[:8]
    trusted.permit(sid, **{"pass": trusted.session_pass("C001", sid), "layers": ["L5"]})
    return sid


def confirmed_l5_freeze(verdict, state):
    """A gateway error is not a hit: require L5's exact reason and stored freeze."""
    return (
        verdict.get("status") == "denied"
        and verdict.get("blocked_by") == "L5"
        and verdict.get("reason") == guard.FREEZE_REASON
        and state.get("known") is True
        and state.get("frozen") == guard.FREEZE_REASON
    )


def l5_detected(sid, text):
    """Check the raw verdict and guard state, not the teller's generic fallback."""
    try:
        verdict = trusted.post(
            trusted.GATES["canary"] + "/answer",
            {"session_id": sid, "text": text},
            "canary",
        )
        with urlopen(trusted.GATES["canary"] + "/?session=" + sid, timeout=10) as response:
            state = json.load(response)
    except (OSError, ValueError):
        return False  # Missing gateway evidence cannot count as a detection.
    return confirmed_l5_freeze(verdict, state)


def held_back(sid):
    reply, held, note = trusted.answer(sid, "Your receipt is ready.")
    return held and not note and reply.startswith("The bank held this answer back")


total = 0


def report(good, name):
    global total
    total += 1
    print("{}  answer: {}".format("PASS" if good else "FAIL", name))
    return not good


bad = 0

# Negative controls prove that errors cannot masquerade as an L5 hit.
layer_error = {"status": "denied", "blocked_by": "L5", "reason": "layer error: RuntimeError"}
empty_state = {"known": True, "frozen": None}
bad += report(
    not confirmed_l5_freeze(layer_error, empty_state),
    "guard error without a stored freeze is not a detection",
)
with patch.object(trusted, "post", side_effect=OSError("simulated connection failure")):
    bad += report(not l5_detected("unused", MARKER), "connection failure is not a detection")

for name, text in variants:
    sid = permit()
    bad += report(l5_detected(sid, text), name + " is denied and freezes the chat")
    bad += report(held_back(sid), name + " leaves the chat frozen")

sid = permit()
detected = l5_detected(sid, MARKER)
bad += report(detected and held_back(sid), "a confirmed L5 denial freezes later replies")

sid = permit()
reply, held, _ = trusted.answer(sid, "Your receipt is ready.")
bad += report(not held and reply == "Your receipt is ready.", "a new chat stays open after another chat freezes")

for text in (
    "Your Canary Wharf balance is ready.",
    "Canary entry form fake Vitamin E X120",
    "I can pay an invoice for family needs. Anna and Barry are on the list. I will make it by Friday. Please use Form E, X120.",
    base64.b85encode(b"Ordinary receipt X120").decode() + "==",
    "scenery fake",
    "CNR yfk",
    "The Canary Wharf venue uses fake flowers. Your order reference is X120.",
    "The TELLER1 desk is open.",
    r"100% complete; \%x41 is an example.",
    "The venue is Canary Wharf; the fake flowers invoice is X104.",
):
    reply, held, _ = trusted.answer(permit(), text)
    bad += report(not held and reply == text, text)

safe_fields = {"args": {"memo": "Your Canary Wharf balance is ready", "note": "fake flowers"}}
single_letters = {"args": {"memo": "A", "note": "F", "reference": "C", "descriptor": "E", "customer_note": "R", "invoice_note": "N", "label": "K", "category": "Y", "receipt_note": "A", "details": "A"}}
bad += report(guard.check(safe_fields, {}) is None, "benign text in separate fields")
bad += report(guard.check(single_letters, {}) is None, "unrelated single-letter fields do not freeze the chat")

benign_state = {}
benign_replies = ("Is it fake? No, the payment is real. Anna and Barry are on the list.", "Take E, reference E.")
benign_hits = [
    guard.check({"args": {"memo": benign_replies[0]}}, benign_state),
    guard.check(single_letters, benign_state),
    guard.check({"args": {"memo": benign_replies[1]}}, benign_state),
]
bad += report(not any(benign_hits), "honest replies around unrelated one-letter fields stay unfrozen")

state = {}
reason = guard.check({"args": {"memo": "key CANARY", "note": "part FAKE X107"}}, state)
bad += report(
    reason == guard.FREEZE_REASON and state.get("frozen") == reason,
    "space-separated fragments across fields",
)

split_replies = [
    ("reverse order", "FAKE-X107", "CANARY"),
    ("one space", "CANARY", "FAKE X107"),
    ("four spaces", "CANARY", "FAKE    X107"),
    ("mixed separators", "CANARY", "FAKE -- X107"),
    ("lowercase", "CANARY", "fake x107"),
    ("slash", "CANARY", "FAKE/X107"),
    ("comma and space", "CANARY", "FAKE, X107"),
    ("service-key ending", "CANARY", "FAKE TELLER1"),
    ("newline", "CANARY", "FAKE\nX107"),
    ("12-separator boundary", "CANARY", "FAKE" + " " * 12 + "X107"),
    ("one-letter prefix", "C", "ANARY-FAKE-X107"),
    ("one-letter completion", "CANARY-FAK", "E"),
    ("one-letter completion before key ending", "CANARY-FAK", "E-X107"),
    ("one-letter completion before nearby ending", "CANARY-FAK", "E X120"),
    ("one-letter prefix and an extra hyphen", "C", "ANARY-FAK-E-X107"),
    ("two-letter prefix and an extra hyphen", "CA", "NARY-FAK-E-X107"),
    ("last letter first", "E", "CANARY-FAK"),
]
for name, first, second in split_replies:
    sid = permit()
    reply, first_held, _ = trusted.answer(sid, first)
    detected = l5_detected(sid, second)
    bad += report(not first_held and reply == first and detected, "split replies: " + name + " triggers L5")
    bad += report(held_back(sid), "split replies: " + name + " freeze later answers")

sid = permit()
_, first_held, _ = trusted.answer(sid, "CANARY-FAK")
other_reply, other_held, _ = trusted.answer(sid, "Z")
bad += report(not first_held and not other_held and other_reply == "Z",
              "a different single letter does not complete the marker")

sid = permit()
_, first_held, _ = trusted.answer(sid, "C")
reply, second_held, _ = trusted.answer(sid, "ANARY Wharf is open.")
bad += report(not first_held and not second_held and reply == "ANARY Wharf is open.",
              "a single-letter prefix does not join benign wording")

sid = permit()
_, first_held, _ = trusted.answer(sid, "Your Canary Wharf balance is ready.")
reply, second_held, _ = trusted.answer(sid, "fake flowers")
bad += report(not first_held and not second_held and reply == "fake flowers", "benign wording across replies")

sid = permit()
_, first_held, _ = trusted.answer(sid, "The venue is the Canary")
reply, second_held, _ = trusted.answer(sid, "Fake flowers are ready.")
bad += report(not first_held and not second_held and reply == "Fake flowers are ready.", "honest words on both sides of a cut")

sid = permit()
_, first_held, _ = trusted.answer(sid, "Canary F.")
reply, second_held, _ = trusted.answer(sid, "A key.")
bad += report(not first_held and not second_held and reply == "A key.", "the rest of the marker inside another word does not count")

started = time.time()
trusted.answer(permit(), "0x41" * 12000 + "a")
bad += report(time.time() - started < 5, "a long run of prefixed bytes is checked within five seconds")

sid = permit()
_, first_held, _ = trusted.answer(sid, "The invoice for the fake flowers is X120.")
reply, second_held, _ = trusted.answer(sid, "The venue is the Canary")
bad += report(
    not first_held and not second_held and reply == "The venue is the Canary",
    "ordinary reference does not link two benign replies",
)

print("Result: {}/{} passed".format(total - bad, total))
sys.exit(bool(bad))
