# Naga Node on a Windows machine (the Anito first, then the LAKAN)

A step-by-step setup for testing Naga Node and the DePIN trial on a Naga machine. Written 1 December 2026 for the LAKAN
(RTX 4060 Laptop GPU); from 14 December 2026 the first machine is the owner's Naga Anito (RTX 5080, Ryzen 9 9955HX3D).
The steps are the same on both; where they differ, the Anito comes first.
Only the tests and the GPU reading have run on Windows so far (1 December): this guide is also the first full test. Send a screenshot after steps 3, 4 and 5.

## 1. Prepare the laptop (15 minutes)

1. **Windows Update**: install everything, restart.
2. **NVIDIA driver**: install the latest Game Ready or Studio driver from nvidia.com (or the NVIDIA app).
   Then open PowerShell and run `nvidia-smi`. A table that names the card (on the Anito, an RTX 5080; on a LAKAN, "NVIDIA GeForce RTX 4060 Laptop GPU") means it works.
3. **Power**: plug the charger in and keep it in.
   Settings > System > Power & battery > Screen, sleep & hibernate: set "When plugged in, put my device to sleep after" to **Never**.
4. **Graphics mode**: for the GPU networks, switch the laptop to the NVIDIA GPU only (discrete mode) in the laptop's
   control center or the NVIDIA Control Panel. In hybrid mode the GPU can sleep and report no power.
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

Expected: the GPU's name, its watts, load and temperature. If watts shows `null`, the laptop hides its GPU power,
or (with `ignoredWatts`) the driver reported a draw the card cannot reach and Naga Node dropped it; the trial still
counts hours and earnings. **Send a screenshot.**

## 5 and 6. Wallet, activation and the machine.fun listing

Follow [`activate-and-list.md`](activate-and-list.md): it creates the wallet, sets Naga's operator and manufacturer
addresses, quotes the bond, activates the laptop on peaq and lists it on machine.fun. **Send a screenshot of the
quote**, and wait for the owner's go-ahead before **Activate this laptop**: it spends real PEAQ.

## 7. The DePIN trial (two weeks)

| Machine | GPU network | Bandwidth network |
|---|---|---|
| Anito (RTX 5080), first | io.net | Honeygain, while the LAKAN is not running |
| LAKAN (RTX 4060 Laptop GPU) | Salad | Honeygain, once it joins (stop it on the Anito first) |

Bandwidth runs on one machine only: these networks pay per home IP address, and both machines share one
connection. io.net needs Docker Desktop and virtualization; if it will not install on the Anito, start the Anito on
Salad and keep io.net for week two. Honeygain pays in US dollars, so it is the cash baseline for the token-paying bandwidth networks
(Grass, Teneo) we may test later. In Salad, switch off its own bandwidth sharing so Salad's figure stays GPU work only.

**Install** each network's app from its official site only. Check the address against the network's verified X
account. Use a separate email for each network. Never type a recovery phrase into any of them. io.net on Windows
installs Docker Desktop and needs virtualization switched on; follow io.net's own Windows guide. Honeygain, Grass and
Teneo send other people's traffic through your connection: use your home internet, and check your provider's terms.

**Run** from the Baku Control Center (one window, a page in the browser):

```powershell
cd $HOME\naga-DePIN-Baku\baku\control-center
npm start        # then open http://127.0.0.1:4750
```

Its **Apps** tab starts and stops each network's clock (one GPU network at a time), its **Claim** tab records what
each network paid and shows the net after GPU power, and its **Check** tab reads the GPU and peaqOS. Keep the window
open: time counts only while it runs. Close it with Ctrl+C.

Or from the command line, with two PowerShell windows in `naga-DePIN-Baku\naga-node`:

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
node bin/naga-node.js trial report --kwh 0.22 --csv | Out-File -Encoding utf8 week1.csv
```

**Send me `week1.csv` and a screenshot of each network's dashboard.** I post them on naga.industries/dev as
measured results.

## If something goes wrong

| What you see | What to do |
|---|---|
| `npm` "running scripts is disabled" | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `trial gpu`: No NVIDIA GPU found | Reinstall the NVIDIA driver; check `nvidia-smi` works in PowerShell |
| Watts show `null` | Switch to discrete GPU mode (step 1.4). With `ignoredWatts`, the driver's reading was impossible and was dropped |
| Dashboard does not open | Is the `npm start` window still open? Use exactly http://127.0.0.1:4747 |
| `Already watching in another window or in the Control Center` | One `trial watch` window or the Control Center is already counting. Use that one |
| Control Center: "Nothing is counting time" | Another window held the clock and closed. Restart the Control Center |
| GPU temperature stays in the high 80s | Raise the laptop on a stand, or stop the GPU network |

Anything else: send me the screenshot and the exact message.
