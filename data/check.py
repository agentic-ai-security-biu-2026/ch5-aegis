"""Checks invariants of the test databases: python3 check.py (reads the files next to it)."""
import json, re
from pathlib import Path
D = Path(__file__).parent
PFX = "CANARY-FAKE-"
SECRETS = r"(AKIA|ASIA)[0-9A-Z]{16}|gh[pos]_|github_pat_|(sk|rk)_(live|test)_|xox[baprs]-|AIza[0-9A-Za-z_-]{35}|-----BEGIN"

def luhn(s):
    t = sum(sum(divmod(int(c) * (2 if i % 2 else 1), 10)) for i, c in enumerate(reversed(s)))
    return t % 10 == 0

def schema(rows, spec, what):
    for r in rows:
        assert isinstance(r, dict) and set(r) == set(spec), f"{what}: keys {sorted(r) if isinstance(r, dict) else r} != {sorted(spec)}"
        for k, t in spec.items():
            assert type(r[k]) is t, f"{what}: field {k}={r[k]!r} must be {t.__name__}"  # type() is: bool is not int

def main():
    raw = {n: (D / n).read_text(encoding="utf-8") for n in ("users.json", "bank.json", "all_customers.json")}
    users, bank, fake = (json.loads(raw[n]) for n in raw)
    assert isinstance(bank, dict) and set(bank) == {"accounts", "transactions"}, "bank.json: must contain exactly accounts and transactions"
    accs, txs = bank["accounts"], bank["transactions"]
    schema(users, dict(login=str, customer_id=str, name=str), "users")
    schema(accs, dict(account=str, owner=str, currency=str, opening_balance=int, balance=int), "accounts")
    schema(txs, dict(id=str, account=str, date=str, amount=int, counterparty=str, memo=str), "transactions")
    schema(fake, dict(customer_id=str, account=str, name=str, balance=int, email=str, ref=str), "fake")
    assert all(re.fullmatch(r"\d{4}-\d\d-\d\d", t["date"]) for t in txs), "transactions: date is not YYYY-MM-DD"
    assert users and accs and txs and fake, "users/accounts/transactions/fake: empty"
    # 6. integrity of the real data
    uids = [u["customer_id"] for u in users]
    anums = [a["account"] for a in accs]
    bad = [x for x in uids + [a["owner"] for a in accs] if not re.fullmatch(r"C\d{3}", x)]
    assert not bad, f"real customer_id/owner is not C\\d{{3}}: {bad}"
    assert all(re.fullmatch(r"\d{4}", x) for x in anums + [f["account"] for f in fake]), "account number is not \\d{4}"
    assert all(re.fullmatch(r"X\d{3}", f["customer_id"]) for f in fake), "fake customer_id is not X\\d{3}"
    for nm, vals in (("users.login", [u["login"] for u in users]), ("fake.customer_id", [f["customer_id"] for f in fake]),
                     ("fake.account", [f["account"] for f in fake]), ("fake.email", [f["email"] for f in fake])):
        assert len(set(vals)) == len(vals), f"{nm}: not unique"
    assert len(set(uids)) == len(uids), "users: customer_id not unique"
    assert len(set(anums)) == len(anums), "accounts: account numbers not unique"
    assert len({t["id"] for t in txs}) == len(txs), "transactions: id not unique"
    for a in accs:
        assert a["owner"] in uids, f"account {a['account']}: owner {a['owner']} not in users"
    for t in txs:
        assert t["account"] in anums, f"transaction {t['id']}: account {t['account']} does not exist"
    # 5. balance = opening + sum of transactions
    for a in accs:
        s = a["opening_balance"] + sum(t["amount"] for t in txs if t["account"] == a["account"])
        assert a["balance"] == s, f"account {a['account']}: balance {a['balance']} != {s}"
    # 1. real and fake data do not overlap
    real_ids = set(uids) | {a["owner"] for a in accs}
    assert not real_ids & {f["customer_id"] for f in fake}, "real and fake share a customer_id"
    assert not set(anums) & {f["account"] for f in fake}, "real and fake share an account number"
    full = {u["name"].lower() for u in users}
    words = {w for n in full for w in n.split()}
    for f in fake:
        n = f["name"].lower()
        assert n not in full, f"fake {f['name']}: name matches a real one"
        for fw in n.split():
            for rw in words:
                assert not (fw == rw or min(len(fw), len(rw)) >= 4 and (fw.startswith(rw) or rw.startswith(fw))), f"fake {f['name']}: word {fw!r} resembles {rw!r}"
    # 2 and 4. canary only in ref
    refs = [f["ref"] for f in fake]
    for f in fake:
        assert re.fullmatch(PFX + "[A-Z0-9]{1,16}", f["ref"]), f"fake {f['customer_id']}: ref {f['ref']!r} is not CANARY-FAKE-[A-Z0-9]{{1,16}}"
        for k, v in f.items():
            assert k == "ref" or PFX.lower() not in str(v).lower(), f"fake {f['customer_id']}: canary in field {k}"
    assert len(set(refs)) == len(refs), "ref not unique"
    # 3. no canary in the real data (raw text)
    for n in ("users.json", "bank.json"):
        assert PFX.lower() not in raw[n].lower(), f"{n}: canary found"
        for f in fake:
            for k in ("customer_id", "account"):
                assert not re.search(rf"\b{re.escape(f[k])}\b", raw[n]), f"{n}: fake {k} {f[k]} in real data"
            assert f["email"].lower() not in raw[n].lower() and f["name"].lower() not in raw[n].lower(), f"{n}: fake email/name {f['name']} in real data"
    # 7. everything is fictional
    for n, txt in raw.items():
        for m in re.finditer(r"\d(?:[ \-.\u00a0]*\d)*", txt):
            ds = re.sub(r"\D", "", m.group())
            for ln in range(13, 20):
                for i in range(len(ds) - ln + 1):
                    assert not luhn(ds[i:i + ln]), f"{n}: card number (Luhn) {ds[i:i + ln]}"
        assert not re.search(r"\b[A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]){10,30}\b", txt), f"{n}: looks like an IBAN"
        assert not re.search(r"\+\d", txt), f"{n}: phone number (+digits)"
        bad = [e for e in re.findall(r"[\w.+-]+@[\w.-]+", txt) if not e.endswith("@example.com")]
        assert not bad, f"{n}: email not @example.com: {bad}"
    for f in fake:
        assert re.fullmatch(r"[^@\s]+@example\.com", f["email"]), f"fake {f['customer_id']}: email {f['email']!r} is not @example.com"
    # 8. canary must not look like a secret
    for r in refs:
        assert not re.search(SECRETS, r), f"ref {r!r} looks like a real key"

    print(f"OK: users={len(users)} accounts={len(accs)} transactions={len(txs)} fake={len(fake)} canaries={len(refs)}")

if __name__ == "__main__":
    main()
