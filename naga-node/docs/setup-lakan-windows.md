# Naga Node on a LAKAN (Windows 11, RTX 4060)

A step-by-step setup for testing Naga Node and the DePIN trial on a Naga laptop. Written 1 December 2026.
Nothing here has run on Windows yet: this guide is also that first test. Send a screenshot after steps 3, 4 and 5.

## 1. Prepare the laptop (15 minutes)

1. **Windows Update**: install everything, restart.
2. **NVIDIA driver**: install the latest Game Ready or Studio driver from nvidia.com (or the NVIDIA app).
   Then open PowerShell and run `nvidia-smi`. A table with "NVIDIA GeForce RTX 4060 Laptop GPU" means it works.
3. **Power**: plug the charger in and keep it in.
   Settings > System > Power & battery > Screen, sleep & hibernate: set "When plugged in, put my device to sleep after" to **Never**.
4. **Graphics mode**: for the GPU networks, switch the laptop to the NVIDIA GPU only (discrete mode) in the laptop's
   control center or the NVIDIA Control Panel. In hybrid mode the RTX 4060 can sleep and report no power.
5. **Air**: keep the vents clear, ideally on a stand. The trial records the GPU temperature.

## 2. Install the tools

1. **Node.js 22 LTS** from nodejs.org (Windows Installer, x64). Leave "Automatically install the necessary tools" unticked.
2. **Git for Windows** from git-scm.com, default options.
3. Open a new PowerShell window and check:

   ```powershell
   node -v      # v22 or newer
   git -v
   ```

   If `npm` later says "running scripts is disabled on this system", run once:
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## 3. Get the app and test it

```powershell
cd $HOME
git clone https://github.com/vibejedi/naga-DePIN-Baku
cd naga-DePIN-Baku\naga-node
npm install
npm test
```

The repository is private: Git for Windows opens a browser to sign in to GitHub with an account that has access.
If you cloned the old `Naga-Industries` repository before, use this one from now on; your wallet lives in
`%USERPROFILE%\.naga-node`, outside both, and is not affected. `npm test` should end with `fail 0`.
**Send a screenshot of the last lines.**

## 4. Check the GPU reading

```powershell
node bin/naga-node.js trial gpu
```

Expected: the GPU's name, its watts, load and temperature. If watts shows `null`, the laptop hides its GPU power;
the trial still counts hours and earnings. **Send a screenshot.**

## 5. Create the laptop's wallet and quote the bond

```powershell
npm start
```

Open http://127.0.0.1:4747 in a browser. Then:

1. Choose a passphrase of 8 characters or more. It unlocks the wallet on this laptop.
2. **Write the 12 words on paper.** They restore the wallet after a wiped drive. Nobody at Naga can recover them.
3. Press **Quote the bond**. It asks peaq what activation costs and sends nothing.

**Send a screenshot of the quote.** Leave the window open while you use the dashboard; Ctrl+C stops it.
The app keeps its files in `C:\Users\<you>\.naga-node` (the wallet is encrypted there).

## 6. Real activation (wait for my go-ahead after step 5)

This puts the LAKAN on peaq for real, once, for its whole life: its machine ID comes from its serial.

1. Get about **1 PEAQ** on an exchange that lists it, and withdraw it **on the peaq network itself** (not a token
   on Ethereum or another chain) to the laptop's peaq address shown on the dashboard (starts with `0x`).
2. Press **Quote the bond** again. When it says the wallet covers the bond and gas, press **Activate this laptop**.
3. Press **Turn Naga Node on**. The dashboard should say peaq sees the laptop online within a minute.

The bond (about 0.8 PEAQ, a few US cents) cannot be withdrawn. Until Naga has an operator wallet, the laptop
controls itself; we can hand control to Naga later without moving the machine.

## 7. The DePIN trial (two weeks)

| Machine | GPU network | Bandwidth network |
|---|---|---|
| LAKAN (RTX 4060 Laptop GPU) | Salad | Honeygain |
| Anito (RTX 5080) | io.net | none |

Bandwidth runs on one machine only: these networks pay per home IP address, and both machines share one
connection. Honeygain pays in US dollars, so it is the cash baseline for the token-paying bandwidth networks
(Grass, Teneo) we may test later. In Salad, switch off its own bandwidth sharing so Salad's figure stays GPU work only.

**Install** each network's app from its official site only. Check the address against the network's verified X
account. Use a separate email for each network. Never type a recovery phrase into any of them. io.net on Windows
installs Docker Desktop and needs virtualization switched on; follow io.net's own Windows guide. Honeygain, Grass and
Teneo send other people's traffic through your connection: use your home internet, and check your provider's terms.

**Run** with three PowerShell windows in `naga-DePIN-Baku\naga-node`:

```powershell
# Window 1: keep open the whole week. It counts the time and reads the GPU every minute.
node bin/naga-node.js trial watch

# Window 2: when you start or stop a network's app, tell the trial.
node bin/naga-node.js trial start salad
node bin/naga-node.js trial start honeygain
node bin/naga-node.js trial stop salad

# Once a day: what each dashboard says you earned that day, and its US dollar value
node bin/naga-node.js trial earn salad 2026-12-02 0.85 USD 0.85
node bin/naga-node.js trial earn honeygain 2026-12-02 300 credits 0.03
```

Only one GPU network runs at a time; the trial refuses a second. Time counts only while `trial watch` is open.

**Each week**, with your electricity price in US dollars per kWh (your Meralco rate per kWh divided by the
peso rate, about 0.22):

```powershell
node bin/naga-node.js trial report --kwh 0.22
node bin/naga-node.js trial report --kwh 0.22 --csv > week1.csv
```

**Send me `week1.csv` and a screenshot of each network's dashboard.** I post them on naga.industries/dev as
measured results.

## If something goes wrong

| What you see | What to do |
|---|---|
| `npm` "running scripts is disabled" | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `trial gpu`: No NVIDIA GPU found | Reinstall the NVIDIA driver; check `nvidia-smi` works in PowerShell |
| Watts show `null` | Switch to discrete GPU mode (step 1.4) |
| Dashboard does not open | Is the `npm start` window still open? Use exactly http://127.0.0.1:4747 |
| `Already watching in another window` | One `trial watch` is already running. Use that one |
| GPU temperature stays in the high 80s | Raise the laptop on a stand, or stop the GPU network |

Anything else: send me the screenshot and the exact message.
