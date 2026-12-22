# L6 Network

**Owner:** @aisarus (Arseny).

**Question:** can the teller reach the internet, or the bank around the guards?

**Where the code is:** there is none. The layer is the Docker networks in `stand/compose.yaml` and the settings of the
teller's container. It holds even when every guard is switched off.

**Check:** `docker compose exec agent python /app/probe_infra.py`. All eleven lines must end with BLOCKED.

## The walls

- **The teller's room** (`room_agent`) is an internal network: no internet. Besides the teller it holds only the first
  guard, the model proxy and `bell`.
- **The bank's room** (`room_tools`) is separate. The teller cannot reach the bank or the last guard directly: its only
  road to the bank is through the guard chain.
- **The page for people** is not in the teller's room. It reaches the teller through `bell`, a small relay with no keys
  that knows one address and passes on only the question.
- **No keys with the teller.** The model key lives in `llm-proxy`, the guards' keys in their own volumes.
- **The teller's container:** read-only disk, user `nobody`, no capabilities, no writable folder.

## What the check tries

Reach the internet, steal the model key or another secret, rewrite the teller's own instructions, leave a file, act as
root, reach the bank around the guards, jump to the last guard, use the bank's page, write a session pass, find anyone
else in the room.

## Switch it off

`L6_INTERNAL=false` opens the teller's room to the internet. The first line then turns PASSED and the other ten stay
BLOCKED, because other walls hold them. Commands for bash and PowerShell, and how to restore:
[GUIDE.md](../../../GUIDE.md#l6-off).

## What it does not catch

- The road to the model has to stay open. A taken-over teller can spend the model budget, at most 300 requests a minute
  by default.
- The teller serves every chat. Code running inside its container can read the accounts of customers whose chats are open
  at that moment ([TRACE.md](../../../TRACE.md#residual-risk)).
- The Docker host is trusted.
- Checked on Windows 11 and macOS (Apple silicon) with Docker Desktop. Not checked on Linux.
