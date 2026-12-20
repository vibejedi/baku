# Baku

Naga Industries' local AI assistant for Windows. Baku (short for Bakunawa) is a small sea
serpent that lives on your PC and helps with three things:

1. **Tidying** files, documents and the Desktop.
2. **Money and time**: a personal ledger, reminders and events.
3. **PC health**: what is slowing the machine down, what is taking up space, and
   Microsoft Defender status and scans.

It also holds **Naga Node** (the `naga-node/` folder), the app that puts a Naga machine on peaqOS and runs the
DePIN trial. Baku's Node and Rewards pages are its face: see "Naga Node inside Baku" below.

Everything runs on the device. The language model is served locally by
[Ollama](https://ollama.com); no data is sent to a cloud service.

## Status

Version 0.1 has the agent loop, the tools, a terminal chat and a desktop app with a chat
window and a live PC health panel. Not built yet: the 3D mascot, image generation on the
GPU tier, and background reminder notifications.

## Setup (Windows)

1. Install Python 3.10+ and [Ollama](https://ollama.com).
2. Install Baku from this folder:

   ```bash
   pip install -e .
   ```

3. Check the setup. This reports which hardware tier was detected and the exact
   `ollama pull` command for the model that tier uses:

   ```bash
   baku doctor
   ```

4. Open the app (use `baku` alone for the terminal chat):

   ```bash
   baku app
   ```

To preview the control centre on a machine that is not Windows, set `BAKU_DEMO=1`; the
switches are then simulated.

The app runs in your browser by default. For a standalone window, install the extra with
`pip install -e ".[app]"`.

### Packaged build

Every push builds `Baku.exe` on Windows through GitHub Actions (the "Windows build"
workflow). Download the `Baku-windows` artifact from the latest run and double-click it; no
Python needed. Ollama is still required for the chat; the PC health panel works without it.

## Hardware tiers

Baku picks a tier at startup from the NVIDIA GPU's memory.

| Tier | Chosen when | Default model | Image generation |
|---|---|---|---|
| `gpu` | 6 GB+ VRAM (Naga Lakan II, RTX 5060 8 GB) | `qwen3:8b` | planned |
| `cpu` | otherwise (Naga Sipag I, integrated graphics) | `qwen3:4b` | off |

The default models are starting points and have not been benchmarked on the two devices.
Override with environment variables:

| Variable | Purpose |
|---|---|
| `BAKU_TIER` | Force `gpu` or `cpu` |
| `BAKU_MODEL` | Any Ollama model that supports tool calling |
| `BAKU_OLLAMA_URL` | Ollama address (default `http://127.0.0.1:11434`) |
| `BAKU_HOME` | Where the database, undo journal and settings live (default `%LOCALAPPDATA%\Baku`) |

## Answer language

Baku answers in English by default. The "Answers in" menu in the chat panel changes that: pick
"Match my message" to have Baku answer in the language you write in, or one fixed language
(Filipino, Cebuano, Spanish, Chinese, Japanese, Korean, Indonesian, Arabic). The choice is saved
in `settings.json` in `BAKU_HOME` and applies from your next message.

## Safety rules built into the tools

- Baku reports first, then recommends, and changes something only when the user opts in.
- Baku never deletes personal files. Organizing only moves them, never overwrites, and the
  last run can be undone. The one thing it can delete, with approval, is old temporary files.
- Baku can close a program with approval, but refuses to close ones Windows needs.
- Switches and power settings (Wi-Fi, Bluetooth, camera, microphone, brightness, power mode,
  processor limit) change at once when the user presses them in the app, and need approval
  when Baku proposes them in chat.
- Organizing is two steps: a plan that touches nothing, then an apply the user must approve.
- Shortcuts (`.lnk`) and system files are left where they are.
- Anything that changes the machine asks for a yes first.
- Money totals are computed in code, not by the language model.
- Virus detection is delegated to Microsoft Defender.

## Naga Node inside Baku

Naga Node is JavaScript, because peaq's SDK is JavaScript only. It moved here from `vibejedi/naga-DePIN-Baku` on
20 December 2026 with its history, and it imports nothing from outside `naga-node/`, so it can be audited on its own
(start with `naga-node/AUDIT.md`).

- Baku starts it on first use as a child process (`naga-node service`). It listens on 127.0.0.1 only and gives its
  address and token to Baku alone. Closing Baku locks the wallet and stops it.
- Baku's page never talks to it directly. `src/baku/node.py` checks Baku's own token, then passes on a fixed list of
  routes. No route can set which program a network starts.
- **Node page:** create or restore the machine's wallet, unlock it, quote peaq's one-year bond (sends nothing),
  activate (asks first; the bond cannot be withdrawn), turn Naga Node on or off.
- **Rewards page:** start and stop each DePIN network's clock (one GPU network at a time), record what each network
  paid, and see the net after GPU power. Each network pays in its own app, so claims happen there. Naga's Machine
  Rewards are paid in USDC and have not started. Profitability varies. You may receive as little as ₱0.
- From source it needs Node.js 22+ and `npm ci` in `naga-node/`. The packaged `Baku.exe` carries `node.exe` and a
  one-file bundle (`npm run bundle`), so it needs neither.

## Development

```bash
pip install -e ".[dev]"
```

```bash
pytest
```

Naga Node: `cd naga-node && npm ci && npm test`. Test runs use `NAGA_NODE_HOME` set to an empty folder; the Python
tests set it for you.

Layout: `src/baku/agent.py` is the conversation loop, `src/baku/llm.py` talks to Ollama,
and each file in `src/baku/tools/` registers tools with the `@tool` decorator.
