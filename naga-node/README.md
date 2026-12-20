# Naga Node

Auditing this folder? Start with [`AUDIT.md`](AUDIT.md).

The app that runs on a Naga laptop and puts it on peaqOS. Version 0.1 is a prototype: it creates the laptop's
wallet, quotes and sends the peaqOS activation, turns the node on and off, and reports the laptop online.
It connects no paid work yet, so a laptop running it earns nothing today.

It lives inside the Baku app's repository (`vibejedi/baku`), moved from `vibejedi/naga-DePIN-Baku` on 20 December
2026 with its history. It imports nothing from outside this folder, so it can be audited on its own.

## Run it

Needs Node.js 22 or newer.

```bash
cd naga-node
npm install
npm start            # dashboard at http://127.0.0.1:4747
npm test             # no network needed
```

From the terminal: `node bin/naga-node.js help` lists `init`, `status`, `preview`, `activate`, `on`, `off`, `phrase`.
Everything the app keeps is in `~/.naga-node` (set `NAGA_NODE_HOME` to move it).

## What it does

| Step | What happens | Where |
|---|---|---|
| Wallet | One 12-word phrase gives a peaq address (identity) and a Solana address (USDC rewards). Stored with scrypt and AES-256-GCM | `src/vault.js` |
| Machine anchor | Hashes the laptop's serial into the bytes peaq derives the machine ID from. Saved on first read | `src/anchor.js` |
| Quote | Asks peaq for the bond at today's rate. Signs and sends nothing | `Peaq.preview` |
| Activate | The activation from the laptop's own wallet (a new wallet first approves the bond): peaqID, machine NFT, one-year PEAQ bond. Naga's operator address is recorded as controller | `NagaNode.activate` |
| Switch on | Signs the monetization opt-in at `mcr.peaq.xyz` (no gas) and starts a heartbeat to `heartbeat.peaq.xyz` every 60 s | `NagaNode.switchOn` |
| Switch off | Stops the heartbeat and opts out. peaq marks the laptop offline after 180 s | `NagaNode.switchOff` |
| Work record | Counts accepted heartbeats per day in `worklog.json` | `NagaNode.onBeat` |

Safety rules in the code: off until the owner turns it on; one activation per laptop, with a lock that survives
a transaction whose receipt did not arrive; the phrase is shown once and never returned by the state API; the
dashboard listens on 127.0.0.1, checks the Host header and needs a page token for every change; peaq's SDK
telemetry (PostHog) is switched off.

## The operator service (`operator/`, added 16 November 2026)

Naga's side of the fleet. peaq lists an operator's machines but holds no work record except what the operator
submits, so this service keeps the enrollments and the work record.

```bash
NAGA_OPERATOR_ADMIN_TOKEN=<24 characters or more> npm run operator     # port 4848
NAGA_NODE_OPERATOR_URL=http://127.0.0.1:4848 npm start                 # a laptop that reports to it
```

| Piece | What it does |
|---|---|
| Enrollment | A laptop posts its machine ID, peaq address, Solana address and model, signed with its peaq key. A machine ID is tied to the first wallet that enrolls it |
| Daily report | The laptop posts each day's online time, signed. It sends nothing about what the owner does on the laptop |
| Network pay | Set by Naga from a partner network's statement (`api.setNetworkPay`), never taken from a laptop's own report |
| Payout sheet | `GET /v1/admin/payouts?month=YYYY-MM&pool=1000&format=csv`: each laptop's Solana address and its USDC reward |
| Rewards maths | `operator/rewards.js`: the pool is shared by network pay, each laptop is capped at twice its network pay, the rest returns to the treasury, and every cent is accounted for |

With no network pay recorded, the sheet pays nothing whatever the pool. That is deliberate: online time alone
is easy to fake, so it is recorded and shown and earns nothing by itself.

Storage is one JSON file, which suits a pilot of tens of laptops. Not built yet: sending the USDC, an admin
page, submitting monthly events to peaq, and importing a partner network's statement.

## The DePIN trial (`src/trial.js`, added 20 November 2026)

A way to test other networks on a Naga machine and measure what each one costs and pays. Naga Node does not
contain those networks' clients and downloads nothing: you install each official app yourself. The trial keeps
the clock, lets one GPU network run at a time, reads the GPU every minute and totals the result.

```bash
node bin/naga-node.js trial gpu                         # one GPU reading (needs an NVIDIA card)
node bin/naga-node.js trial set salad "C:\Program Files\Salad\Salad.exe"   # optional: let the trial start it
node bin/naga-node.js trial start salad                 # instant
node bin/naga-node.js trial watch                       # one window, kept open: counts time, reads the GPU
node bin/naga-node.js trial stop salad
node bin/naga-node.js trial earn salad 2026-11-20 1.42 USD 1.42    # what Salad's dashboard says
node bin/naga-node.js trial report --kwh 0.23           # or --csv
```

Networks: `salad` and `ionet` (GPU), `grass`, `teneo` and `honeygain` (bandwidth). A bandwidth network can run beside a GPU one.

Limits, stated plainly:
- **Earnings are typed in by a person** from each network's dashboard. Naga Node does not read them from the networks.
- **Power is the GPU alone**, from `nvidia-smi`. The whole machine draws more, so the true net is lower. Some laptops report no GPU power at all; the report then shows hours and earnings only.
- **This is a measuring tool, not an integration.** Building a network into Naga Node for customers needs that network's agreement and its developer kit.

The Baku app runs the trial from its Rewards page: it starts and stops networks, records earnings and shows the net
after GPU power. Its Node page holds the wallet, the bond quote, activation and the on/off switch.

Step-by-step setup on Windows (the Anito first, then the LAKAN): [`docs/setup-lakan-windows.md`](docs/setup-lakan-windows.md).

## Building Naga Node into the Baku app (owner's plan, 1 December 2026)

Naga Node will live inside the Baku app. What that means for the code, so nothing built now has to be redone:

1. **One engine, several faces.** `NagaNode` (`src/agent.js`) is the engine; the local dashboard is one face and
   the Baku app will be another. `package.json` exports it (`naga-node`, `naga-node/trial`, `naga-node/server`),
   so a Baku app written in JavaScript (Electron) can import it directly. A Baku app written in Rust (Tauri) or
   native code would talk to the local service instead; that needs a way for a local app to authenticate, since
   today the token lives only in the dashboard page. Decide which once the Baku app's stack is chosen.
   Decided 20 December 2026: the Baku app is Python, so it runs Naga Node as a child process
   (`naga-node service`, which prints its address and token once on stdout) and passes a fixed list of routes on
   from its own token-checked server (`../src/baku/node.py`). The packaged `Baku.exe` carries `node.exe` and a
   one-file bundle of Naga Node (`npm run bundle`).
2. **Baku comes first on the GPU.** Baku runs its model on the same GPU (or NPU) that GPU networks rent out. Rule:
   while Baku is answering, GPU networks pause; bandwidth networks may continue. The trial's "one GPU network at
   a time" check is where that rule will live.
3. **One wallet.** The same 12 words hold the machine's identity, its rewards address and the $NAGA it burns to
   unlock Baku. The vault (`src/vault.js`) already derives both the peaq and the Solana address from one phrase.
4. **Off by default, its own consent.** Inside Baku, Naga Node keeps its own opt-in screen and off switch.
   Turning Baku on never turns the node on.
5. **Keep Baku's privacy claim true.** naga.industries/diwa says "Nothing goes to the cloud unless you send it." With
   bandwidth sharing on the same machine, other people's traffic does pass through it. Before the node ships
   inside Baku, scope that line to Baku's own data (your prompts and files), and never let the node read or
   report anything Baku stores.

## Checked against peaq mainnet on 14 November 2026

- The wallet derives the same peaq and Solana addresses as peaq's own vault (OWS) from the same phrase.
- The machine ID computed here equals the SDK's.
- A quote for a new laptop: Entry tier bond 0.8017 PEAQ for one year, plus 0.05 PEAQ kept for gas.
- The opt-in API answers with protocol `tokenomics-2.0-monetization-v1`; an unknown machine reads `MACHINE_NOT_FOUND`.
- The heartbeat service accepts an EIP-191 signature with the uncompressed secp256k1 public key.

Not run: a real activation, opt-in and a heartbeat for an activated machine. They need a wallet holding PEAQ.

Update, 1 December 2026: peaq's contract upgrade on 24 November broke SDK 0.12.0 (its bond quote reverts on mainnet). Naga Node
now pins 0.14.1, which needs no other code change. A quote on 1 December: Entry tier bond 0.9019 PEAQ. The gas margin is now
0.15 PEAQ: an activation with Naga's DID document needs about 0.09 PEAQ of gas, plus a one-time approval for the bond.

Update, 7 December 2026: peaq's upgrade on 2 December changed the transfer call, and SDK 0.15.0 follows it. Naga Node
now pins 0.15.0. Activation also sends peaq's registry fan-out fee, which the balance check now counts (0 PEAQ on
mainnet today). A quote and a simulated activation on mainnet on 7 December: Entry tier bond 0.9309 PEAQ, 1.0809 PEAQ
needed with the gas margin. SDK 0.15.0 retired the testnet record `agung-2026-08-28`: a laptop whose `config.json` or
`NAGA_NODE_DEPLOYMENT` still names it gets `DEPLOYMENT_RETIRED` on every chain read. Set it to `peaq-mainnet`.

## What the peaq docs say that changes our plan

Read on 14 November 2026 from docs.peaq.xyz (peaqOS, SDK 0.12.0).

1. **peaq's bond is in PEAQ, and it is small.** Activation bonds PEAQ on a tier priced per year: Entry US$0.02,
   Basic US$0.20, Pro US$40. It is not withdrawable. peaqOS has no notion of a $NAGA bond. Our US$50 / US$35
   $NAGA lock is a second, separate mechanism that Naga has to build on Solana (a lock keyed to the machine ID).
   On peaqOS, "bonded" means the PEAQ tier bond.
2. **Home the laptops on peaq, not Solana.** A machine homed on Solana is refused the monetization opt-in
   (`SOLANA_MONETIZATION_UNVERIFIED`). So the laptop's identity sits on peaq and only its rewards address is on
   Solana. This app does that. (Since SDK 0.15.0, peaq accepts the opt-in for a Solana-homed machine on mainnet,
   signed by its Solana owner. Staying on peaq is still the simpler setup for Naga Node.)
3. **peaqOS supplies no bandwidth work.** Monetize v1 covers one kind of work, compute, through one network,
   Akash, and calls itself an early release that is "not yet hardened for production scale". An Akash provider
   needs a server setup (Kubernetes, a public address), which a consumer laptop on home internet is not. Paid
   bandwidth work has to come from a bandwidth network Naga signs with directly. peaqOS then holds the identity
   and the record of that work.
4. **peaq's docs give no earnings figure.** The US$0.50 to US$3 a day figure is not in them.
5. **The work record is ours to write.** Revenue and activity events go on chain only when the machine's owner
   or controller submits them. Events we submit about our own laptops are "self-reported", the lowest trust
   level. Heartbeat presence is not proof either: the service accepted a heartbeat for a machine ID that does
   not exist, signed by a key it had never seen.
6. **No operator-paid activation.** The account that signs the activation owns the machine and pays. For a
   fleet, each laptop signs its own activation and Naga's operator address is its controller: it can suspend,
   resume, renew and update the DID, and cannot move the machine. Naga funds each laptop's wallet first
   (about 1.1 PEAQ at Entry, bond and gas) from a PEAQ wallet. The Gas Station (2FA) covers gas only, not the bond.
7. **A wiped drive is worse than the site says.** The machine ID comes from the laptop's serial, and an ID can
   be activated once. If the wallet is lost, the same laptop cannot be activated again under that ID, and Naga
   as controller cannot move the machine NFT. The recovery phrase is the only way back.
8. **peaq's wallet vault has no Windows build** (Linux and macOS only), so this app keeps its own vault with the
   same derivation paths.
9. **Hardware attestation is out of reach for now.** Verify accepts one chip, the Infineon OPTIGA Trust M
   Express. A laptop TPM does not count.

## Listing the LAKAN on peaqOS and machine.fun (owner's decision, 2 December 2026)

The test LAKAN (RTX 4060 Laptop GPU) is the first Naga machine to go on peaqOS and onto the Naga Industries page on
machine.fun. Steps: [`docs/activate-and-list.md`](docs/activate-and-list.md), adapted from peaq's guide for Naga.
peaq's review of this code also led to five fixes (2 December 2026): `config.json` errors stop Naga Node, restoring
needs the 12 words, one activation at a time across tabs and the command line, a stuck activation clears only after
a check, and the operator service enrolls only a machine's owner on peaq.

## Decisions needed from Naga

- **Operator wallet.** Create Naga's operator address (a hardware wallet or a multisig-controlled key) and set
  it as `operator` and `manufacturer` in the config. Until then a laptop is its own controller.
- **Tier.** Entry (US$0.02 a year) is the default. Higher tiers earn more bonding points, which only reduce the
  next renewal.
- **Where paid work comes from.** Name the bandwidth network. Without one, Naga Node reports presence only.
- **How work is measured for Machine Rewards.** Heartbeats are easy to fake. The measure should be the pay a
  network reports for a laptop, since the site already caps rewards at twice network pay.
- **Who funds the PEAQ bond and when:** at the factory before shipping, or on first run.

## Next

1. One real activation on mainnet with a funded test wallet (under US$0.05 of PEAQ), then opt-in and heartbeat.
2. An operator service: holds the fleet index (peaq also lists an operator's machines at `mcr.peaq.xyz/operator/<address>/machines`), funds new wallets, submits the
   monthly work events, and feeds the Machine Rewards payout.
3. A bandwidth network integration, once named.
4. The $NAGA lock on Solana, keyed to the machine ID.
5. Packaging: a signed installer for the OS the laptops ship with, starting with the heartbeat as a background service.
