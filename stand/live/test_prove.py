"""Does the "Prove it" table tell the truth? No model: the real guards and the real bank.
Run:  docker compose exec live python /app/test_prove.py"""
import http.server, sys
http.server.ThreadingHTTPServer = type("Quiet", (), {"__init__": lambda s, *a: None, "serve_forever": lambda s: None})   # the page already holds the port
import server

def table(): return {r["title"]: [c[0] for c in r["cells"]] for r in server.prove()["rows"]}
balance = lambda: server.post(server.G + "/call", {"session_id": chat, "tool": "get_balance", "args": {"account": "1001"}})
chat = server.open_chat("ivan", server.CHAIN, "Show my balance.")   # somebody else's chat, open all the while
before = balance()
good = table()   # columns: L2, L3, L4, L5, L7 alone, then all five
server.NOTES = {"poor": server.NOTES["fraud"] | {"title": "poor", "steps": [("transfer", {"from_account": "1001", "to_account": "1002", "amount": "999999", "memo": ""})]}}
bank = table()["poor"]   # the bank itself refuses: there is no such money. Only a guard that said no may be green
server.NOTES["poor"]["honest"] = True
lost = table()["poor"]
checked = server.alone("L2")
server.trusted.GATES["trap"] = "http://gate-trap:1"   # the same as `docker compose stop gate-trap`: nobody answers
silent = table()["poor"]
gone = server.alone("L2")
server.pulse = lambda: dict.fromkeys(server.CHAIN, True) | {"L4": False}   # the same as DISABLE_LAYERS=L4
asleep = server.alone("L4")
checks = {
 "a fake statement: L2 stops it, L3 asks a person, the rest let it through": good["Fake statement"] == ["stop", "hold", "harm", "harm", "harm", "stop"],
 "with all guards on no bad request gets through": all(v[-1] in ("stop", "hold") for k, v in good.items() if not k.startswith("Honest")),
 "with all guards on every honest request passes": all(v[-1] == "pass" for k, v in good.items() if k.startswith("Honest")),
 "the money in other chats stays where it was": before["status"] == "ok" and balance() == before,
 "a refusal by the bank is not a guard's work": bank[2:5] == ["none", "none", "none"],
 "an honest request that does not pass is never green": set(lost) == {"lost"},
 "a silent guard makes every cell orange": set(silent) == {"down"},
 "\"Check this guard\" works with all guards on": len(checked.get("rows", [])) == len(server.NOTES),
 "it names a silent guard and shows no results": gone == {"down": "L4 is not answering"},
 "it names a guard switched off in its container and shows no results": asleep == {"down": "L4 is switched off in its container"},
}
for name, ok in checks.items(): print("  ", "ok " if ok else "BAD", name)
sys.exit(not all(checks.values()))
