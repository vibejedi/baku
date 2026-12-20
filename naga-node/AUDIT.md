# Naga Node: audit brief

For the developer auditing this folder. Written 1 December 2026. Everything Naga Node needs is in `naga-node/`:
it imports nothing from the rest of this repository. The naga.industries website lives in a separate repository.

## What it is, and where it stands

Naga Node is the app that puts a Naga laptop or mini PC on peaqOS (peaq's machine identity layer), lets the owner
switch paid work on and off, and reports the machine's work to Naga so Naga can pay Machine Rewards in USDC.

It is a prototype:

- No machine has been activated on peaq mainnet yet. Read-only calls against mainnet have been made (quote,
  machine lookup, opt-in status, heartbeat service).
- No money moves. Nothing sends USDC; the operator service only produces a payout sheet.
- No paid work is connected. No bandwidth or compute network is integrated; `src/trial.js` only measures the
  networks' own apps running beside it.
- The test suite passes on Linux and on Windows 11 (a LAKAN with an RTX 4060 Laptop GPU, 1 December 2026). The
  dashboard, a wallet and activation have not been run on Windows yet.

## Layout

| Path | What it holds |
|---|---|
| `bin/naga-node.js` | The command line: `run`, `service`, `init`, `status`, `preview`, `activate`, `on`, `off`, `phrase`, `trial ...` |
| `src/agent.js` | `NagaNode`, the engine: wallet, activation, the on/off switch, heartbeat, work log, reporting to the operator |
| `src/vault.js` | Wallet: BIP-39 phrase, key derivation, encryption at rest |
| `src/anchor.js` | The machine anchor (hashed serial) and machine ID |
| `src/peaq.js` | Every call to peaq, through `@peaqos/peaq-os-sdk` 0.15.0 |
| `src/report.js` | The signed messages a machine sends to the operator |
| `src/server.js` | The local dashboard's HTTP server, also the API the Baku app reaches through `naga-node service` |
| `src/trial.js` | The DePIN trial: timekeeping, GPU sampling, earnings report |
| `src/config.js` | Settings and the data folder (`~/.naga-node`, or `NAGA_NODE_HOME`) |
| `ui/index.html` | The dashboard page |
| `operator/server.js` | Naga's operator service: enrollment, daily reports, payout sheet |
| `operator/rewards.js` | The Machine Rewards calculation |
| `operator/validate.js` | Shape checks on what machines send |
| `tests/` | `node --test`; no network needed (peaq and the GPU are stand-ins) |
| `docs/setup-lakan-windows.md` | Setup on a Windows laptop |
| `docs/activate-and-list.md` | Activation on peaq and the machine.fun listing, from peaq's guide |
| `README.md` | What works, what was checked against peaq mainnet, what peaq's docs change about the plan |

## Run it

Node.js 22 or newer.

```bash
cd naga-node
npm ci
npm test                      # 20 tests
npm start                     # dashboard on http://127.0.0.1:4747
NAGA_OPERATOR_ADMIN_TOKEN=<24+ chars> npm run operator     # operator service on :4848
```

Point `NAGA_NODE_HOME` at an empty folder to keep test runs away from a real wallet.

## The parts that hold secrets or move value

### 1. The wallet (`src/vault.js`)

- One 12-word BIP-39 phrase. peaq key: `m/44'/60'/0'/0/0` (viem). Solana key: `m/44'/501'/0'/0'`, derived by our own
  SLIP-0010 code. A test pins both addresses for the standard BIP-39 test phrase; those addresses were matched
  once against peaq's own wallet library (Open Wallet Standard) on 14 November 2026.
- At rest: scrypt (N = 2^15, r = 8, p = 1) to a 32-byte key, AES-256-GCM, random salt and IV, file mode 0600.
  The phrase is the plaintext; no key is stored in the clear.
- While unlocked, the phrase-derived keys are held in process memory. Locking drops the reference; nothing zeroes it.
- `createVault` refuses to overwrite an existing wallet.

### 2. The local dashboard (`src/server.js`)

- Binds 127.0.0.1 only. Every request must carry a `Host` of `127.0.0.1:<port>` or `localhost:<port>` (DNS rebinding).
- Every POST must carry a per-process random token that only the served page contains (cross-site requests).
- `GET /api/state` needs no token. It returns addresses, the machine ID and status, and never the phrase.
- `POST /api/phrase` returns the phrase for the right passphrase. There is no rate limit or lockout on wrong
  passphrases; any process on the machine can try. scrypt cost is the only brake.
- `POST /api/setup` with `restore: true` refuses an empty phrase; without `restore` it makes a new wallet.
- `createServer` serves the HTML files it is given (`pages`), each with the token. `naga-node service` passes none.
- `naga-node service` (for the Baku app): listens on a free port, prints `{url, token}` once on stdout to the
  parent, serves no page, and locks the wallet and exits when its stdin closes (Baku quit or crashed). Baku's server
  (`../src/baku/node.py`) checks Baku's own token and Host, then passes on only `GET state, trial, trial/gpu` and
  `POST refresh, setup, unlock, lock, phrase, preview, activate, clear-pending, on, off, trial/start|stop|earn`.
  Baku stores no passphrase or phrase; they pass through.
- With a `Trial` passed in (`service` does), it adds `GET /api/trial`, `GET /api/trial/gpu` and `POST
  /api/trial/start|stop|earn`. A page can start or stop a network's client only if the owner set its program from the
  command line (`trial set`); there is no route that sets a program, so a page cannot choose what runs.

### 2b. Settings (`src/config.js`)

- `config.json` holds the operator and manufacturer addresses. The manufacturer is written on chain once, at
  activation, so a file that exists but cannot be parsed, or an address that is not `0x` plus 40 hex characters,
  stops Naga Node with an error. A UTF-8 byte order mark (Notepad) is accepted; a lone `config.json.txt` is named.
- The dashboard shows the manufacturer that activation will write, until the laptop is activated.

### 3. Activation on peaq (`src/agent.js` `activate`, `src/peaq.js`)

- The activation is signed by the machine's own key (after a one-time approval for the bond on a new wallet): the machine owns its NFT and pays its bond.
- Sent with `expectedMachineId` and `maxNetPeaqAmount` at 105% of a fresh net bond quote, which the SDK checks before
  the approval and again before the activation. Gas and peaq's registry fee are outside that ceiling.
- Refused locally if the chain read fails, the machine already exists, or an earlier activation was sent and not
  confirmed (`pendingActivation` lock). A receipt timeout keeps the lock; any other error clears it.
- One activation at a time: `activationLock` takes a lock file (`activation.lock`, holding the process ID) before
  any network call, so two dashboard tabs, or the dashboard and the command line, cannot both send. A lock left by
  a process that is no longer running is removed.
- `POST /api/clear-pending` (the dashboard's **Check the chain again** while an activation is pending) clears the lock
  only after checking: if the machine is on chain the lock clears (a
  refresh does this by itself); if the lock holds a transaction hash, the receipt must show it reverted; a lock
  with no hash, a hash peaq does not know yet, or a successful activation is refused. A successful transaction to any
  other contract was the bond approval, whose activation was never sent: the lock clears. The check holds
  `activation.lock` while it runs, so no window or command can start an activation meanwhile, and it clears only the
  hash it checked. With nothing pending the button reads the chain.
- On success SDK 0.15.0 returns the activation's hash, which is recorded. On an error it can carry the approval's hash
  (the activation was then never sent) or the activation's hash (its receipt did not arrive in time, or it reverted);
  Naga Node keeps either as the pending lock.
- Open: if peaq accepts the signed activation but the answer never reaches the laptop, the SDK's error carries no hash
  and the lock clears. If the chain does not show the machine yet, a second press could send a second activation.
  The guide says to press **Activate this laptop** once and check on peaq.subscan.io after any error.
- A refresh that finds the machine on chain clears the lock even if peaq's opt-in API fails in the same refresh.

### 4. Opt-in and heartbeat (`src/peaq.js`)

- Both are EIP-191 signatures from the machine key, built by peaq's SDK.
- The heartbeat proves little: peaq's service accepted a heartbeat for a machine ID that does not exist, signed by
  an unknown key. Nothing pays on heartbeats.

### 5. The operator service (`operator/`)

- Machines sign enrollment and daily reports with EIP-191 over a canonical text (`src/report.js` `canonical`:
  sorted `key: value` lines). Messages older than 10 minutes, or more than 10 minutes in the future, are refused.
  Within that window a message can be replayed; reports are idempotent per machine and day, so a replay overwrites
  the same row.
- Enrollment checks peaq: the signing wallet must own the machine NFT (`ownerOf`, read through the SDK with a
  throwaway key that never signs). An unknown machine is refused, and a machine ID is then bound to that wallet.
- Admin endpoints take a bearer token compared in constant time. There is no TLS in the service itself: it must
  run behind HTTPS.
- Network pay is set only by `api.setNetworkPay`, from a partner network's statement. A machine's report never
  sets it (a test sends a forged figure and checks it is ignored). There is no HTTP endpoint for it yet.
- Storage is one JSON file written atomically (write, then rename). Fine for a pilot; not for concurrent writers.

### 6. The rewards calculation (`operator/rewards.js`)

The rules it implements, as published on naga.industries/node:

- The month's pool (today a directional 15% of Naga's $NAGA creator fees) is shared among machines by the network
  pay each received that month.
- A machine receives at most twice its network pay. What the caps leave over goes back to Naga's treasury.
- Online time earns nothing by itself.
- Whole US cents throughout. Invariant: paid + treasury = pool, which the tests check.

### 7. The trial (`src/trial.js`)

- Starts a command the user configured with `trial set` (detached). The command comes from the user's own config
  file; it is not fetched from anywhere.
- Parses `nvidia-smi` output. A power reading above the card's enforced cap (or above 200 W on a laptop GPU that
  reports no cap) is dropped as a driver fault: the LAKAN's driver reported 590 W at idle against a 140 W cap.
- Earnings are typed in by a person.
- One sampler per machine: `trial-watch.lock` holds the sampling process's ID, shared by `trial watch` and the Control
  Center. A lock whose process is gone is taken over; only its owner removes it.

## Questions we would like answered

1. Is the vault's construction sound (KDF parameters, GCM use, the custom SLIP-0010 code)?
2. Can a web page, another local user or another local process get the phrase, sign with the key, or change state
   through the dashboard?
3. Can a machine, or anyone else, inflate its rewards: forged or replayed reports, a second wallet for one machine,
   a machine ID that is not its own?
4. Is the rewards calculation correct at the edges: zero pay, one machine, many machines capped, a pool smaller
   than the number of machines in cents?
5. Can activation spend more than the quote, or be sent twice?
6. Supply chain: `@peaqos/peaq-os-sdk` is third-party and large (about 21 MB unpacked); it ships PostHog telemetry,
   which `src/peaq.js` switches off with `PEAQOS_TELEMETRY=0` unless the variable is already set. `viem` and
   `@scure/bip39` use `^` ranges in `package.json`; `package-lock.json` pins them. `ws` is overridden to 8.23.1: viem pins
   8.21.0, which `npm audit` flags (a memory-exhaustion DoS on WebSocket pongs). Naga Node opens no WebSockets, so it
   was not reachable; the override clears the audit.

## Known gaps (not built, or deliberately left)

- No USDC payout, no admin page, no import of a partner network's statement.
- No rate limit on the dashboard's passphrase endpoint or on the operator's public endpoints.
- No hardware attestation: a machine's identity rests on a hashed serial, and work events would be self-reported.
- If the serial is a firmware placeholder, the machine ID comes from the operating system's install ID, which
  changes when the OS is reinstalled.

## Promises the code must keep

These are on Naga's website; a change that breaks one is a bug.

- Naga Node is off until the owner switches it on, and the owner can switch it off at any time.
- It never reads or reports what the owner does on the machine: only its IDs, addresses, model and online time.
- A machine cannot set its own network pay.
- The recovery phrase never leaves the machine.
- The dashboard says plainly that no paid work is connected yet.

## Not in this repository, on purpose

The website (naga.industries/node, naga.industries/dev) and Naga's business and legal notes on the $NAGA token
are kept in Naga's website repository. The rules the code implements are restated above, so the audit does not need them.
