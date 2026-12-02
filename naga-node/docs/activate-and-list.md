# Put a laptop on peaqOS and list it on machine.fun

From peaq's guide for Naga ("Naga: put a laptop on peaqOS and list it on machine.fun", 2 December 2026), adapted
to this repository after its fixes. It replaces steps 5 and 6 of `setup-lakan-windows.md`. The first laptop is the
LAKAN V1 (RTX 4060 Laptop GPU). Every further laptop repeats Parts 1 to 3.

What has been run: the bond quote on peaq mainnet (SDK 0.14.1), an activation simulated on mainnet without sending
after peaq's upgrade on 2 December (it gets as far as paying the bond, which an unfunded wallet cannot), and peaq's
check of the machine.fun signature.
Not run yet: a funded activation, the MetaMask signature, the listing in a browser, anything on Windows. The LAKAN is
the first full run.

## How it works

1. **Activate with Naga Node** (Part 1). The laptop's own wallet activates it on peaq, owns its machine NFT and pays
   its bond: Entry tier, one year, about 0.85 PEAQ. This gives the laptop its Machine ID.
2. **List it on machine.fun** (Part 2). On the Naga Industries project page you paste the Machine ID and sign once,
   free, with the laptop's own key. machine.fun accepts only the owner's signature.
3. **Turn Naga Node on** (Part 3, optional). The laptop then shows online on its machine.fun row.

## Decide two addresses before the first activation

Both go into the activation.

- **Manufacturer.** Written into the laptop's record once, at activation. peaq cannot change it afterwards. Empty
  means the operator address is recorded, or the laptop's own address when the operator is empty too. Use one Naga
  address for every laptop.
- **Operator (the controller).** It can renew the laptop's subscription and pay for it, suspend and resume it,
  update its DID document and switch its monetization. It cannot move the laptop to another owner or list it on
  machine.fun. Empty means the laptop controls itself, and only the laptop's key can change that later. Keep this
  address safe, on a hardware wallet, and use it for every laptop.

The tier stays Entry. The machine.fun listing does not depend on it.

## Part 1: Activate the laptop

In PowerShell, on the laptop:

```powershell
cd $HOME\naga-DePIN-Baku\naga-node
git pull
npm install
npm test
npm start
```

`npm test` ends with `fail 0`. Leave the `npm start` window open and open http://127.0.0.1:4747.

1. **Create the wallet.** Choose a passphrase, click **Create the wallet**, write the 12 words on paper, then click
   **Continue to Naga Node**. To restore a wallet, click **Restore a wallet** and paste all 12 words.
2. **Back up the anchor file.** Copy `%USERPROFILE%\.naga-node\anchor.json` next to the 12 words (USB stick or
   password manager). The Machine ID comes from this file. After a reinstall, putting it back keeps the same ID.
3. **Set the operator and manufacturer.** In a second PowerShell window:

   ```powershell
   notepad $HOME\.naga-node\config.json
   ```

   Notepad offers to create the file. Paste this with Naga's two addresses, and save:

   ```json
   {
     "manufacturer": "0x<Naga's manufacturer address>",
     "operator": "0x<Naga's operator address>",
     "model": "LAKAN V1"
   }
   ```

   Check what Naga Node reads:

   ```powershell
   cd $HOME\naga-DePIN-Baku\naga-node
   node -e "import('./src/config.js').then(m => console.log(m.loadConfig()))"
   ```

   It must show both addresses. A file it cannot read now stops with an error that names the problem (a typo, an
   address that is not `0x` plus 40 characters, or a file saved as `config.json.txt`). Then stop the dashboard with
   Ctrl+C and run `npm start` again. The dashboard's **Controller** row must show the operator address, and
   **Manufacturer, written once at activation** the manufacturer. Do not activate before both show.
4. **Quote the bond.** Press **Quote the bond**. It sends nothing. Note the **Machine ID**.
5. **Fund the laptop.** **Still needed** is the amount to send, gas included (about 1 PEAQ), to the laptop's
   peaq address (starts with `0x`). Send it **on the peaq network itself**, not as a token on another chain, and
   activate the same day: the bond follows the PEAQ price.
6. **Activate (after the owner's go-ahead).** Press **Quote the bond** again. When it says the wallet covers the bond
   and gas, press **Activate this laptop** once and confirm. A first activation sends two transactions: an approval
   for the bond, then the activation. The dashboard then shows **Activated, Entry tier**. The bond cannot be
   withdrawn.
7. **Check it.** Open `https://machines.peaq.xyz/machine/` followed by the Machine ID. machine.fun's view:

   ```powershell
   curl.exe -s "https://api.machine.fun/v1/peaq/did:peaq:<Machine ID>/info"
   ```

   `peaq does not know that machine` means the activation has not landed or the ID is mistyped. Wait a few minutes.

If the dashboard says **Activation sent, not confirmed**, send nothing again. The hash is in the message and in
`%USERPROFILE%\.naga-node\state.json` (`pendingActivation`). Look it up on peaq.subscan.io. Once the machine shows on
peaq, click **Check the chain again**: the dashboard clears the message by itself. If Subscan shows the transaction failed, send
Naga the hash before trying again.

## Part 2: List the laptop on machine.fun

machine.fun lists a laptop only when the laptop's owner key signs, so the laptop's wallet opens in MetaMask for one
signature. Naga Node promises the 12 words never leave the laptop: do this **on the laptop itself**, in a browser
profile you delete afterwards. This is a workaround for laptops Naga owns. Never ask a buyer to do it.

1. **Make a clean browser profile.** In Chrome or Edge, add a profile, do not sign it in to sync, and install the
   official MetaMask extension. Choose **I have an existing wallet** and enter the laptop's 12 words. Do not use a
   MetaMask signed in with Google or another social login.
2. **Check the address.** MetaMask's first account must be exactly the laptop's peaq address on the dashboard. No
   need to add the peaq network: a message signature works on any network.
3. **Open the Machines tab.** In the same profile, sign in to machine.fun with the Naga Industries account and open
   machine.fun/project/J8RKZwmr8ol/edit?tab=machines (project page, **Ownership**, **Edit**, **Machines**).
4. **Paste the ID.** Under **peaq machines**, put `did:peaq:` followed by the Machine ID into **peaqOS ID**.
5. **Sign.** Click **Connect**, pick MetaMask in **Prove a wallet**, and connect only the laptop's account. The
   message starts with `machine.fun` and `Prove you control this peaq machine:`, then the DID and a nonce. Check the
   DID is this laptop's, then sign within 5 minutes. It costs nothing and sends no transaction.
6. **Done.** The page says `MetaMask signed for this machine. It is attached to the project.` and the laptop
   appears with home chain peaq.
7. **Delete the browser profile**, MetaMask with it, once the laptop shows on the public project page.

A laptop is on one machine.fun project at a time. An admin can **Detach** it from the Machines tab.

## Part 3: Turn Naga Node on (optional)

Press **Turn Naga Node on**. Naga Node opts the laptop in at peaq (a signature, no gas) and sends a heartbeat every
60 seconds while the dashboard runs and the wallet is unlocked. **Last heartbeat accepted** shows it working. On
machine.fun the laptop shows online within about 5 minutes (machine.fun caches), and offline the same way after.

The laptop's event history on machine.fun stays empty and its rating stays `Provisioned`: Naga Node does not submit
activity events to peaq yet. A laptop running Naga Node earns nothing today.

## When something fails

| What you see | What to do |
| --- | --- |
| `previewMachineActivation reverted on machineSubscription with unrecognised data 0x` | The SDK is still 0.12.0. Run `git pull` and `npm install`, then `npm start` again |
| `Naga Node cannot read ...config.json` or `is not an address` | Fix the file as the message says, then check again (Part 1, step 3) |
| `Rename it to config.json` | Windows saved `config.json.txt`. Rename it |
| `Another Naga Node window or command is activating this laptop` | Use one dashboard tab. Wait for the other activation to finish |
| Activation fails right after the approval | Send Naga the message and the hash before sending more PEAQ |
| **Activation sent, not confirmed** | Send nothing again. Check the hash on peaq.subscan.io (end of Part 1) |
| A different Machine ID after a reinstall | Stop. Put `anchor.json` back in `%USERPROFILE%\.naga-node` first |
| machine.fun `core said 404: peaq does not know that machine` | The activation has not landed, or the ID is mistyped |
| machine.fun `core said 422: That signature does not come from this machine's key` | MetaMask signed with another account. Disconnect machine.fun in MetaMask, select the laptop's account, connect again |
| machine.fun `core said 409: That machine is already linked to a project` | Check the Naga Machines list. If it is not there, the other project's admin has to detach it |

If you are stuck, send the full message and the Machine ID. Never send the 12 words or the passphrase.

## Later

- **Buyers listing their own laptops.** A buyer already owns the laptop they activate. machine.fun's listing needs
  the owner's signature and a Naga admin together, and a buyer is not a Naga admin. machine.fun needs a change, such
  as accepting the operator's signature for laptops it controls. peaq will raise it with machine.fun.
- **Selling a pilot laptop.** The owner key moves the machine NFT to the buyer. The laptop stays on the Naga page and
  Naga stays controller until the new owner changes it. The DID document's rewards key and the operator service
  enrollment stay the seller's until updated. Naga Node has no transfer button yet. Since peaq's upgrade on
  2 December, a transfer sent with SDK 0.14.1 fails: the transfer needs SDK 0.15.0, not released yet. Activation
  does not use a transfer.
- **Renewal.** The Entry bond covers 365 days (**Bond renews by** on the dashboard). As controller, Naga can renew
  and pay from its operator wallet; credits go to the laptop's owner.
- **Lost words or a wiped drive.** While the vault works, **Show the recovery phrase** shows the 12 words. After a
  wipe, the 12 words restore the wallet and `anchor.json` the Machine ID. With neither, the machine stays on peaq but
  nobody can move it, change its controller or list it again. Naga as controller can still renew, update the DID
  document, suspend, resume and switch monetization.
- **Fleet list.** peaq lists an operator's machines: `GET https://mcr.peaq.xyz/operator/<address>/machines`.

peaq's guide to this setup (one operator, many self-owned machines): docs.peaq.xyz/peaqos/guides/proxy-operator-fleet.
