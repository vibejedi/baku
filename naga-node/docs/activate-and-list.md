# Put a laptop on peaqOS and list it on machine.fun

From peaq's guide for Naga ("Naga: put a laptop on peaqOS and list it on machine.fun"), adapted to this repository
and updated on 7 December 2026 for peaq's SDK 0.15.0. It replaces steps 5 and 6 of `setup-lakan-windows.md`. The
first machine is the owner's Naga Anito (RTX 5080, Ryzen 9 9955HX3D), from 14 December 2026; the LAKAN follows. Every
further machine repeats Parts 1 to 3.

What has been run: the tests on Windows 11 (1 December) and on macOS (7 December), the bond quote on peaq mainnet
with SDK 0.15.0, an activation simulated on mainnet on 7 December without sending (it gets as far as paying the
bond, which an unfunded wallet cannot), and peaq's check of the machine.fun signature.
Not run yet: the dashboard, a funded activation, the MetaMask signature and the listing on Windows. The Anito is the
first full run.

## How it works

1. **Activate with Naga Node** (Part 1). The laptop's own wallet activates it on peaq, owns its machine NFT and pays
   its bond: Entry tier, one year, US$0.02 in PEAQ (0.93 PEAQ on 7 December; the amount follows the PEAQ price).
   This gives the laptop its Machine ID.
2. **List it on machine.fun** (Part 2). On the Naga Industries project page you paste the Machine ID and sign once,
   free, with the laptop's own key. machine.fun accepts only the owner's signature.
3. **Turn Naga Node on** (Part 3, optional). machine.fun then shows the laptop online when you open its row.

## Decide two addresses before the first activation

Both go into the activation.

- **Manufacturer.** Written into the laptop's record once, at activation. peaq cannot change it afterwards. Empty
  means the operator address is recorded, or the laptop's own address when the operator is empty too. Use one Naga
  address for every laptop.
- **Operator (the controller).** It can renew the laptop's subscription and pay for it, suspend and resume it,
  change the DID document's keys and service endpoints, and switch its monetization on or off. It cannot move the
  laptop to another owner, change the controller, or list it on machine.fun. Empty means the laptop controls
  itself. Only the laptop's owner key can change the controller later. Keep this address safe, on a hardware wallet,
  and use it for every laptop.

The tier stays Entry. The machine.fun listing does not depend on it.

## Part 1: Activate the laptop

First install as in steps 2 and 3 of `setup-lakan-windows.md`. On a laptop that already has the clone, in
PowerShell:

```powershell
cd $HOME\naga-DePIN-Baku\naga-node
git pull
npm install
npm ls @peaqos/peaq-os-sdk --depth=0
npm test
npm start
```

`npm ls` must show `@peaqos/peaq-os-sdk@0.15.0`, and `npm test` reports `fail 0`. If PowerShell refuses to run
`npm`, type `npm.cmd` instead. Leave the `npm start` window open and open http://127.0.0.1:4747.

1. **Create the wallet.** Type a passphrase of 8 characters or more twice and click **Create the wallet**. Write the
   12 words on paper, tick **I wrote the 12 words on paper**, then click **Continue to Naga Node**. To restore a
   wallet instead, click **Restore a wallet**, type the passphrase twice, paste all 12 words and click **Restore the
   wallet**. An empty box is refused, so a restore never makes a new wallet.
2. **Back up the anchor file.** In File Explorer, open `%USERPROFILE%\.naga-node` and copy `anchor.json` next to the
   12 words (USB stick or password manager). The Machine ID comes from this file and the machine type (`Laptop`,
   the default). After a reinstall, putting the file back keeps the same ID.
3. **Set the operator and manufacturer.** In a second PowerShell window:

   ```powershell
   notepad "$HOME\.naga-node\config.json"
   ```

   Notepad offers to create the file. Paste this, put in Naga's two addresses, and save:

   ```json
   {
     "manufacturer": "<Naga's manufacturer address, starting with 0x>",
     "operator": "<Naga's operator address, starting with 0x>",
     "model": "Anito"
   }
   ```

   `model` is the machine's name as Naga's operator service records it: `Anito` on the Anito, `LAKAN II` on a LAKAN.

   Check what Naga Node reads:

   ```powershell
   cd $HOME\naga-DePIN-Baku\naga-node
   node -e "import('./src/config.js').then(m => console.log(m.loadConfig()))"
   ```

   `operator` and `manufacturer` must show Naga's addresses. If the JSON has a typo, an address is not `0x` plus 40
   hexadecimal characters, or Windows saved the file as `config.json.txt`, Naga Node stops with an error that names
   the problem: fix it and check again. If an address shows empty, check that the file is in `$HOME\.naga-node` and
   that the key is spelled as above.

   Then go back to the first window, stop the dashboard with Ctrl+C (answer `Y` if Windows asks to terminate the
   batch job) and run `npm start` again. Reload http://127.0.0.1:4747, type the passphrase and click **Unlock the
   wallet**. The header must say **peaq mainnet**, the **Controller** row the operator address, and **Manufacturer,
   written once at activation** the manufacturer address. Do not activate before all three show.
4. **Quote the bond.** Press **Quote the bond**. It sends nothing. Note the **Machine ID**.
5. **Fund the laptop.** **Still needed** is the amount to send to the laptop's **peaq address** (starts with `0x`):
   the bond, peaq's registry fee (0 PEAQ on 7 December) and 0.15 PEAQ for gas. On 7 December that was 1.0809 PEAQ.
   Send it **on the peaq network itself**, not as a token on another chain, and activate the same day: the bond
   follows the PEAQ price.
6. **Activate (after the owner's go-ahead).** Press **Quote the bond** again. When it shows **Ready** and **The
   wallet covers the bond and gas**, press **Activate this laptop** once and confirm. A new wallet first sends an
   approval for the bond, then the activation. The dashboard then shows **Activated, Entry tier**. The bond cannot
   be withdrawn.
7. **Check it.** The dashboard's **Activated, Entry tier** is the main check. machine.fun's view, in PowerShell:

   ```powershell
   $machineId = (Read-Host 'Paste the Machine ID from Naga Node').Trim()
   curl.exe -s "https://api.machine.fun/v1/peaq/did:peaq:$machineId/info"
   ```

   It answers with the machine's details. `peaq does not know that machine` means the ID has a typo or machine.fun
   has not picked the machine up yet: compare every digit and try again in a few minutes. Do not activate again.

If the dashboard says **Activation sent, not confirmed**, do not press **Activate this laptop** again. The activation
may still go through. A hash in the message can belong to the approval or to the activation; sometimes there is
none. Look up the hash, or else the laptop's peaq address, on peaq.subscan.io. Then click **Check the chain again**.
If the machine is on peaq, the message clears. If the activation's transaction failed, Naga Node clears the message:
send Naga the full message, the Machine ID and the laptop's peaq address before activating again. If the hash was the
approval and it went through, the activation was never sent: the message clears and **Activate this laptop** is safe
to press once. In every other case it says what it found; wait and do not send again.

## Part 2: List the laptop on machine.fun

machine.fun lists a laptop only when the laptop's owner key signs, so the laptop's wallet opens in MetaMask for one
signature. Naga Node promises the 12 words never leave the laptop: do this **on the laptop itself**, in a browser
profile you delete afterwards. This is a workaround for laptops Naga owns. Never ask a buyer to do it.

1. **Make a clean browser profile.** In Chrome or Edge, add a profile, do not sign it in to sync, and install the
   official MetaMask extension. Choose **I have an existing wallet**, then the Secret Recovery Phrase, and enter the
   laptop's 12 words. Do not use a MetaMask signed in with Google or another social login.
2. **Check the address.** MetaMask's first account must be the laptop's peaq address on the dashboard (upper and
   lower case may differ). No need to add the peaq network: a message signature works on any network.
3. **Open the Machines tab.** In the same profile, sign in at https://machine.fun with the Naga Industries account
   and open https://machine.fun/project/J8RKZwmr8ol/edit?tab=machines (project page, **Ownership**, **Edit**,
   **Machines**). Only the project owner or an admin can edit it.
4. **Paste the ID.** Under **peaq machines**, put `did:peaq:` followed by the Machine ID into **peaqOS ID**.
5. **Sign.** Click **Connect**, pick MetaMask in **Prove a wallet**, and connect only the laptop's account. The
   message starts with `machine.fun` and `Prove you control this peaq machine:`, then the DID and a nonce. Check the
   DID is this laptop's, then sign within 5 minutes; if that runs out, click **Connect** again. It costs nothing and
   sends no transaction.
6. **Done.** The page says `MetaMask signed for this machine. It is attached to the project.` and the laptop
   appears with home chain peaq.
7. **Delete the browser profile**, MetaMask with it, once the laptop shows on the public project page.

A laptop is on one machine.fun project at a time. An admin can **Detach** it from the Machines tab.

## Part 3: Turn Naga Node on (optional)

Press **Turn Naga Node on**. Naga Node opts the laptop in at peaq if needed (a signature, no gas) and sends a
heartbeat right away, then every 60 seconds while the dashboard runs and the wallet is unlocked. **Last heartbeat
accepted** moves forward when it works. On the public Naga Industries page, open **Machines** and click the laptop
to read its presence; close and reopen the row to read it again. machine.fun reuses a reading for up to 5 minutes,
and peaq marks a laptop offline 3 minutes after its last heartbeat, so a change can take up to about 8 minutes to
show. **Turn Naga Node off** stops the heartbeat and, when peaq shows the laptop opted in, asks peaq to opt it out. If
that request fails, the dashboard says so; turn it on and off again to retry.

A newly activated laptop shows the rating `Provisioned` and no events on machine.fun. Heartbeats do not add events,
and a laptop running Naga Node earns nothing today.

## When something fails

| What you see | What to do |
| --- | --- |
| `previewMachineActivation reverted on machineSubscription with unrecognised data 0x` | The SDK is older than 0.15.0. Run `git pull` and `npm install`, check `npm ls @peaqos/peaq-os-sdk --depth=0`, then `npm start` again |
| `Naga Node cannot read ...config.json`, `must hold one JSON object`, `is not an address` or `Rename it to config.json` | Fix the file as the message says, then check again (Part 1, step 3) |
| `Reload the page and try again.` | Naga Node was restarted. Reload the page and unlock again |
| `Another Naga Node window or command is activating this laptop` or `This laptop is already being activated` | Use one dashboard tab and no second command. Wait for the other activation to finish |
| Activation fails right after the approval | Send Naga the message and any hash shown before sending more PEAQ |
| Any other error after pressing **Activate this laptop** | Before pressing it again, look up the laptop's peaq address on peaq.subscan.io. If it shows a transaction to `0xcD1917FB2a56459AcA34FDD118e08776dE0890f2` (peaq's activation contract) from the last few minutes, do not press it again: send Naga the message |
| **Activation sent, not confirmed** | Do not activate again. Check on peaq.subscan.io first (end of Part 1) |
| A different Machine ID after a reinstall | Stop. Put `anchor.json` back in `%USERPROFILE%\.naga-node` first, and keep the machine type `Laptop` |
| machine.fun: `peaq does not know that machine` | The ID has a typo, or machine.fun has not picked up the activation yet. See Part 1, step 7 |
| machine.fun: `core said 422: That signature does not come from this machine's key` | MetaMask signed with another account, or the DID is another laptop's. Check both against the dashboard, select the laptop's account and connect again |
| machine.fun: `core said 409: That machine is already linked to a project` | Check the Naga Machines list. If it is not there, the other project's admin has to detach it |

If you are stuck, send the full message and the Machine ID. Never send the 12 words or the passphrase.

## Later

- **Buyers listing their own laptops.** A buyer already owns the laptop they activate. machine.fun's page needs the
  owner's signature and a signed-in Naga admin in the same browser, and a buyer is not a Naga admin. machine.fun's
  server already takes the challenge and the signature as separate steps, so its page needs a flow where the buyer
  signs and a Naga admin submits. peaq will raise it with machine.fun.
- **Selling a pilot laptop.** The owner key moves the machine NFT to the buyer. The laptop stays on the Naga page and
  Naga stays controller until the new owner changes it. The DID document's rewards key stays the seller's until
  updated. An enrollment in Naga's operator service stays with the seller's wallet and payout address: the service
  has no way to move it, and refuses the buyer's enrollment of the same machine. Naga Node has no transfer button
  yet. Since peaq's upgrade on 2 December, a transfer needs SDK 0.15.0 or later, which Naga Node pins.
- **Renewal.** The Entry bond covers 365 days (**Bond renews by** on the dashboard). Renewal is not automatic: the
  owner, or Naga as controller paying from its operator wallet, sends it. The owner's bond credits lower the cost.
  Naga Node has no renewal button yet.
- **Lost words or a wiped drive.** While the vault works, **Show the recovery phrase** shows the 12 words. After a
  wipe, the 12 words restore the wallet, and `anchor.json` with the machine type `Laptop` restores the Machine ID.
  With neither, the machine stays on peaq but nobody can move it, change its controller or list it again. Naga as
  controller can still renew, change the DID document's keys and endpoints, suspend, resume and switch monetization.
- **Fleet list.** peaq lists an operator's machines: `GET https://mcr.peaq.xyz/operator/<address>/machines`.

peaq's guide to this setup (one operator, many self-owned machines): docs.peaq.xyz/peaqos/guides/proxy-operator-fleet.
