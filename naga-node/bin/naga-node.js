#!/usr/bin/env node
// naga-node: the command line. `naga-node run` starts the dashboard; the rest are one-shot commands.
import readline from 'node:readline';
import { NagaNode } from '../src/agent.js';
import { createServer } from '../src/server.js';
import { home } from '../src/config.js';
import { Trial, NETWORKS, csv, sampleGpu } from '../src/trial.js';

const HELP = `naga-node <command>

  run        Start the node and its dashboard (http://127.0.0.1:4747)
  service    For the Baku app: serve the API on a free local port, print {url, token} once, stop when Baku closes
  init       Create this laptop's wallet and show the recovery phrase once
  status     Show where this laptop stands on peaqOS
  preview    Quote the bond for activating this laptop. Sends nothing
  activate   Activate this laptop on peaqOS (asks first)
  on         Turn Naga Node on: opt in and start the heartbeat (stays running)
  off        Turn Naga Node off: stop and opt out
  phrase     Show the recovery phrase again

  trial gpu                              Read the GPU once (needs an NVIDIA card)
  trial set <network> <command> [args]   Say how to start a network's own client
  trial start <network>                  Start the clock (and the client, if set)
  trial watch                            Count the time and read the GPU every minute. Keep it open in its own window
  trial stop <network>                   Stop the clock (and the client)
  trial earn <network> <day> <amount> <unit> <usd>   Record what its dashboard says you earned
  trial report [--csv] [--kwh 0.23]      Hours, GPU energy, earnings and net per network
  Networks: salad, ionet, grass, teneo, honeygain. One GPU network at a time.

The passphrase is read from NAGA_NODE_PASSPHRASE or asked for. Files live in ${home()}.`;

function ask(question, hidden = false) {
  return new Promise((resolve) => {
    const rl = readline.createInterface({ input: process.stdin, output: process.stdout, terminal: true });
    if (hidden) rl._writeToOutput = (s) => { if (s.includes(question)) rl.output.write(question); };
    rl.question(question, (answer) => { rl.close(); if (hidden) process.stdout.write('\n'); resolve(answer); });
  });
}
const passphrase = async (prompt = 'Passphrase: ') => process.env.NAGA_NODE_PASSPHRASE || ask(prompt, true);
const show = (o) => console.log(JSON.stringify(o, null, 2));

const cmd = process.argv[2];
let node;
try { node = new NagaNode(); }
catch (e) { console.error('naga-node: ' + e.message); process.exit(1); }   // e.g. a config.json it cannot read

try {
  if (cmd === 'init') {
    const p = await passphrase('Choose a passphrase (8 characters or more): ');
    const r = node.setup(p);
    console.log('\nRecovery phrase. Write it on paper now. Anyone who has it controls this laptop\'s wallet,\nand without it a wiped drive loses the wallet for good:\n\n  ' + r.mnemonic + '\n');
    show(r.addresses);
  } else if (cmd === 'status') {
    if (node.snapshot().hasWallet) await node.unlock(await passphrase()).catch((e) => console.error(e.message));
    show(node.snapshot()); node.lock();
  } else if (cmd === 'preview') {
    await node.unlock(await passphrase()); show(await node.preview()); node.lock();
  } else if (cmd === 'activate') {
    await node.unlock(await passphrase());
    const q = await node.preview(); show(q);
    if (!q.ready) throw new Error('Send ' + q.shortfall + ' PEAQ to ' + node.snapshot().addresses.peaq + ' on peaq, then run this again.');
    const yes = process.argv.includes('--yes') || /^y(es)?$/i.test(await ask('Bond ' + q.net + ' PEAQ and activate this laptop? The bond cannot be withdrawn. (y/n) '));
    if (!yes) throw new Error('Nothing was sent.');
    show(await node.activate()); node.lock();
  } else if (cmd === 'on' || cmd === 'run') {
    const { url } = await createServer(node);
    console.log('Naga Node dashboard: ' + url);
    if (node.snapshot().hasWallet && (process.env.NAGA_NODE_PASSPHRASE || cmd === 'on')) {
      await node.unlock(await passphrase());
      if (cmd === 'on') show(await node.switchOn());
    }
    const stop = () => { node.lock(); process.exit(0); };   // the heartbeat stops; peaq marks the laptop offline by itself
    process.on('SIGINT', stop); process.on('SIGTERM', stop);
  } else if (cmd === 'service') {
    // Baku starts this as a child process and reads one JSON line. No page is served: Baku shows its own pages and
    // passes the token on every POST. Closing stdin (Baku quit or crashed) locks the wallet and exits.
    const trial = new Trial();
    if (trial.apps().some((a) => a.running)) trial.watch();   // a network left running keeps its clock
    const { url, token } = await createServer(node, { port: 0, pages: {}, trial });
    process.stdout.write(JSON.stringify({ url, token }) + '\n');
    const stop = () => { trial.unwatch(); node.lock(); process.exit(0); };
    process.stdin.on('end', stop); process.stdin.on('close', stop); process.stdin.resume();
    process.on('SIGINT', stop); process.on('SIGTERM', stop);
  } else if (cmd === 'off') {
    await node.unlock(await passphrase()); show(await node.switchOff()); node.lock();
  } else if (cmd === 'trial') {
    const [, , , sub, id, ...rest] = process.argv; const trial = new Trial();
    if (sub === 'gpu') show((await sampleGpu()) || { error: 'No NVIDIA GPU found (nvidia-smi did not answer).' });
    else if (sub === 'set') show(trial.setCommand(id, rest[0], rest.slice(1)));
    else if (sub === 'start') { show(await trial.start(id)); trial.unwatch(); console.log('Time counts only while "trial watch" runs. Keep it open in its own window.'); }
    else if (sub === 'watch') {
      const other = trial.claimWatch();
      if (other !== null) throw new Error('Already watching in another window or in the Control Center (process ' + other + ').');
      const done = () => { trial.releaseWatch(); process.exit(0); };
      process.on('SIGINT', done); process.on('SIGTERM', done);
      console.log('Watching. A GPU reading every minute while a network is running. Ctrl+C to stop watching.');
      const tick = async () => { const r = await trial.sample(); console.log(r ? new Date(r.t).toLocaleTimeString() + '  ' + r.on.join(' + ') + (r.watts != null ? '  ' + r.watts + ' W, ' + r.util + '% load, ' + r.temp + ' C' : '  (no GPU power reading)') : new Date().toLocaleTimeString() + '  nothing running'); };
      await tick(); setInterval(() => tick().catch((e) => console.error(e.message)), 60000);
    }
    else if (sub === 'stop') show(await trial.stop(id));
    else if (sub === 'earn') show(trial.earn(id, rest[0], parseFloat(rest[1]), rest[2], parseFloat(rest[3])));
    else if (sub === 'report') { const k = process.argv.indexOf('--kwh'); const r = trial.report({ usdPerKwh: k > 0 ? parseFloat(process.argv[k + 1]) : 0.23 }); process.argv.includes('--csv') ? process.stdout.write(csv(r)) : console.table(r); }
    else { console.log(HELP); process.exitCode = 1; }
  } else if (cmd === 'phrase') {
    console.log(node.phrase(await passphrase()));
  } else {
    console.log(HELP); process.exitCode = cmd && cmd !== 'help' && cmd !== '--help' ? 1 : 0;
  }
} catch (e) {
  console.error('naga-node: ' + String((e && (e.shortMessage || e.message)) || e).split('\n')[0]);
  process.exit(1);
}
