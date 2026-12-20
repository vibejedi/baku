# Baku

Naga Industries' local AI assistant for Windows. Baku (short for Bakunawa) is a small sea
serpent that lives on your PC and helps with three things:

1. **Tidying** files, documents and the Desktop.
2. **Money and time**: a personal ledger, reminders and events.
3. **PC health**: what is slowing the machine down, what is taking up space, and
   Microsoft Defender status and scans.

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
Python needed. Ollama is required only for the chat, on devices that have it.

## Hardware tiers

Baku picks a tier at startup from the NVIDIA GPU's memory. The "Ask Baku" assistant is
offered only on the GPU tier.

| Tier | Chosen when | Assistant | Image generation |
|---|---|---|---|
| `gpu` | 6 GB+ VRAM (Naga Lakan II, RTX 5060 8 GB) | `qwen3:8b` | planned |
| `cpu` | otherwise (Naga Sipag I, integrated graphics) | none | off |

On the `cpu` tier the Control Center runs without a model and needs no Ollama. The chat is
hidden; the quick actions, the health fixes and a "My day" page for reminders and spending
run the same tools from buttons, and anything that changes the PC still asks first.

The model is a starting point and has not been benchmarked on the device. Setting
`BAKU_MODEL` on the `cpu` tier switches the assistant on there, for experiments.
Override with environment variables:

| Variable | Purpose |
|---|---|
| `BAKU_TIER` | Force `gpu` or `cpu` |
| `BAKU_MODEL` | Any Ollama model that supports tool calling |
| `BAKU_OLLAMA_URL` | Ollama address (default `http://127.0.0.1:11434`) |
| `BAKU_HOME` | Where the database and undo journal live (default `%LOCALAPPDATA%\Baku`) |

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

## Development

```bash
pip install -e ".[dev]"
```

```bash
pytest
```

Layout: `src/baku/agent.py` is the conversation loop, `src/baku/llm.py` talks to Ollama,
and each file in `src/baku/tools/` registers tools with the `@tool` decorator.
