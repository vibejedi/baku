# Baku

Naga Industries' local AI assistant for Windows (Python, `src/baku/`), and Naga Node (JavaScript, `naga-node/`), the
app that puts a Naga machine on peaqOS and runs the DePIN trial. The naga.industries website, its build log (`/dev`)
and Naga's $NAGA business and legal notes live in `vibejedi/Naga-Industries`, not here.

| Folder | What | Test |
|---|---|---|
| `src/baku/`, `tests/` | Baku: chat, PC health, controls, and the Node and Rewards pages | `pip install -e ".[dev]" && pytest` |
| `naga-node/` | Naga Node: wallet, peaqOS activation, on/off, the DePIN trial | `cd naga-node && npm ci && npm test` |

## Naga Node

- Uses peaq's SDK (`@peaqos/peaq-os-sdk`, telemetry off). `naga-node/README.md` lists what works and what was
  checked against peaq mainnet.
- `naga-node/` imports nothing from outside its folder, so it can be audited on its own.
- Baku reaches it only through `naga-node service` and the route list in `src/baku/node.py`. Add a route there only
  on purpose, and never one that sets which program runs.
- `naga-node/AUDIT.md` is the auditor's brief: update it when the wallet, the local server, the service, activation,
  the operator service, the rewards rules or the trial change.
- Keep the copy true: Naga Node connects no paid work yet.
- Never commit a wallet, a recovery phrase, a private key or an admin token. Test runs use `NAGA_NODE_HOME` set to
  an empty folder. Baku never stores a passphrase or a phrase.
- Spending real PEAQ (an activation) needs the owner's go-ahead each time.

## Baku

- Public claims, all confirmed: it runs on the machine, keeps data private, works offline, speaks every language.
  Nothing else about Baku is confirmed.

## $NAGA wording (any user-facing text)

$NAGA unlocks perks; it is never an investment. Naga buys and locks the $NAGA machine bond; never ask a buyer to buy
or bond $NAGA. Rewards are for the work a machine does, shown as ranges with the electricity cost and "Profitability
varies. You may receive as little as ₱0". Never promise a price, a return, yield, passive income or a machine that
pays for itself. No price, chart or buy link. Machine Rewards are paid in USDC. The creator-fee split is directional
and can change.

## Tests and the build log

Every Naga Node or Baku test posted on naga.industries/dev must be a run that happened, with its screenshot or
recording. Never a mock-up, a render or a planned result.

## Writing

Plain English, short sentences, "we" and "you", real numbers and named things, no em dashes.
