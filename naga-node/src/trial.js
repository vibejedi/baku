// The DePIN trial: run other networks' own clients on a Naga machine and measure what each one
// really costs and pays. Naga Node does not contain those clients and downloads nothing. You install
// each network's official app yourself; this starts and stops it (if you give it the command), keeps
// one GPU network running at a time, samples the GPU every minute and adds up the result.
//
// What it measures: time on each network, GPU watts, load and temperature from nvidia-smi.
// What you type in: what each network's dashboard says you earned. No network here offers a public
// way to read that for you, and a figure we cannot check is better entered by a person than guessed.
import { execFile, spawn } from 'node:child_process';
import fs from 'node:fs';
import { file, home, readJson, writeJson } from './config.js';

export const NETWORKS = Object.freeze({
  salad:  { name: 'Salad',  uses: 'gpu' },
  ionet:  { name: 'io.net', uses: 'gpu' },
  grass:  { name: 'Grass',  uses: 'bandwidth' },
  teneo:  { name: 'Teneo',  uses: 'bandwidth' },
  honeygain: { name: 'Honeygain', uses: 'bandwidth' },
});

const run = (cmd, args) => new Promise((resolve) => execFile(cmd, args, { timeout: 8000 }, (err, out) => resolve(err ? '' : String(out))));

/**
 * One reading from the first NVIDIA GPU, or null when there is none. Watts are the GPU alone, not the whole machine.
 *
 * Laptop drivers can report a power draw the card cannot reach: a LAKAN's RTX 4060 Laptop GPU read 590 W at 0% load
 * (driver 616.64, 1 December 2026) against a 140 W cap. That driver answers [N/A] for power.limit and gives the cap
 * as the enforced limit, so the reader asks for every limit field and uses the first one with a number. A reading
 * above 1.25 times the cap is dropped (kept as ignoredWatts). With no cap at all, a laptop GPU above 200 W, or any
 * GPU above 600 W, is dropped too.
 */
export async function sampleGpu(exec = run) {
  const fmt = '--format=csv,noheader,nounits';
  let out = await exec('nvidia-smi', ['--query-gpu=name,power.draw,power.limit,enforced.power.limit,power.max_limit,utilization.gpu,temperature.gpu', fmt]);
  let rich = true;
  if (!out.trim()) { out = await exec('nvidia-smi', ['--query-gpu=name,power.draw,utilization.gpu,temperature.gpu', fmt]); rich = false; }   // an older driver that lacks a field
  const line = out.trim().split('\n')[0];
  if (!line) return null;
  const f = line.split(',').map((v) => v.trim());
  const n = (v) => (Number.isFinite(parseFloat(v)) ? parseFloat(v) : null);
  const [name, watts] = f;
  const [cap, util, temp] = rich ? [[f[2], f[3], f[4]].map(n).find((v) => v != null) ?? null, n(f[5]), n(f[6])] : [null, n(f[2]), n(f[3])];
  let w = n(watts);
  const ceiling = cap ? cap * 1.25 : /laptop/i.test(name) ? 200 : 600;
  const implausible = w != null && w > ceiling;
  if (implausible) w = null;
  return Object.assign({ gpu: name, watts: w, limitWatts: cap, util, temp }, implausible ? { ignoredWatts: n(watts) } : {});
}

export class Trial {
  constructor({ exec = run, now = () => Date.now(), spawnFn = spawn, intervalMs = 60000 } = {}) {
    this.exec = exec; this.now = now; this.spawnFn = spawnFn; this.intervalMs = intervalMs;
    this.children = {}; this.timer = null;
  }

  state() { return readJson('trial.json', { running: {}, commands: {}, earnings: [] }); }
  save(s) { writeJson('trial.json', s); return s; }
  known(id) { if (!NETWORKS[id]) throw new Error('Unknown network. Use one of: ' + Object.keys(NETWORKS).join(', ')); return NETWORKS[id]; }

  /** Tell the trial how to start a network's client, e.g. setCommand('salad', 'C:\\Program Files\\Salad\\Salad.exe'). */
  setCommand(id, cmd, args = []) { this.known(id); const s = this.state(); s.commands[id] = { cmd, args }; this.save(s); return s.commands[id]; }

  async start(id) {
    const net = this.known(id); const s = this.state();
    if (s.running[id]) throw new Error(net.name + ' is already running in this trial.');
    // Two GPU networks at once would fight for the card and neither number would mean anything.
    const clash = Object.keys(s.running).find((k) => NETWORKS[k].uses === 'gpu' && net.uses === 'gpu');
    if (clash) throw new Error('Stop ' + NETWORKS[clash].name + ' first. Only one GPU network runs at a time.');
    const c = s.commands[id];
    if (c) { const child = this.spawnFn(c.cmd, c.args, { detached: true, stdio: 'ignore' }); child.on && child.on('error', () => {}); child.unref && child.unref(); this.children[id] = child; }
    s.running[id] = { since: new Date(this.now()).toISOString(), launched: !!c };
    this.save(s); this.watch();
    return { network: net.name, launched: !!c, note: c ? 'Started its client.' : 'No command set: start ' + net.name + '\'s own app yourself. The clock is running.' };
  }

  async stop(id) {
    const net = this.known(id); const s = this.state();
    if (!s.running[id]) throw new Error(net.name + ' is not running in this trial.');
    const child = this.children[id]; if (child && child.kill) { try { child.kill(); } catch (e) { /* already gone */ } }
    delete this.children[id];
    const was = s.running[id]; delete s.running[id]; this.save(s);
    if (!Object.keys(s.running).length) this.unwatch();
    return { network: net.name, since: was.since, note: was.launched ? 'Stopped its client.' : 'Close ' + net.name + '\'s own app yourself. The clock has stopped.' };
  }

  /** Take one sample and append it to the log. Called every minute while anything runs. */
  async sample() {
    const s = this.state(); const on = Object.keys(s.running);
    if (!on.length) return null;
    const g = await sampleGpu(this.exec);
    const row = { t: new Date(this.now()).toISOString(), on, seconds: this.intervalMs / 1000, watts: g ? g.watts : null, util: g ? g.util : null, temp: g ? g.temp : null };
    fs.appendFileSync(file('trial-log.jsonl'), JSON.stringify(row) + '\n');
    return row;
  }
  /**
   * One sampler for the whole machine: two would count every minute twice. The sampler holds trial-watch.lock (its
   * process ID). Returns the process ID of another live sampler, or null once this process holds the lock.
   */
  claimWatch(pid = process.pid) {
    const lock = file('trial-watch.lock');
    try {
      const other = Number(fs.readFileSync(lock, 'utf8'));
      if (other && other !== pid) { process.kill(other, 0); return other; }   // throws when that process is gone
    } catch (e) { /* no lock, or a stale one */ }
    fs.mkdirSync(home(), { recursive: true, mode: 0o700 }); fs.writeFileSync(lock, String(pid));
    return null;
  }
  releaseWatch(pid = process.pid) {
    const lock = file('trial-watch.lock');
    try { if (Number(fs.readFileSync(lock, 'utf8')) === pid) fs.rmSync(lock); } catch (e) { /* gone */ }
  }
  /** Who is counting the time: this process, another one (its process ID), or nobody. */
  watcher() {
    if (this.timer) return 'here';
    try { const pid = Number(fs.readFileSync(file('trial-watch.lock'), 'utf8')); process.kill(pid, 0); return pid; } catch (e) { return null; }
  }

  /** Sample every minute while a network runs, unless another process (a "trial watch" window) already does. */
  watch() {
    if (this.timer || this.claimWatch() !== null) return;
    this.timer = setInterval(() => this.sample().catch(() => {}), this.intervalMs); this.timer.unref && this.timer.unref();
  }
  unwatch() { if (this.timer) { clearInterval(this.timer); this.timer = null; this.releaseWatch(); } }

  /** What the Control Center shows: every network, whether it runs, whether the trial can launch its client. */
  apps() {
    const s = this.state();
    return Object.entries(NETWORKS).map(([id, n]) => ({ id, name: n.name, uses: n.uses, running: !!s.running[id],
      since: s.running[id] ? s.running[id].since : null, launches: !!s.commands[id] }));
  }

  /** What a network's own dashboard says you earned that day. usd is its dollar value on the day. */
  earn(id, day, amount, unit, usd) {
    this.known(id);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) throw new Error('Give the day as YYYY-MM-DD.');
    if (!(amount >= 0) || !(usd >= 0)) throw new Error('Give the amount and its US dollar value as numbers, zero or more.');
    const s = this.state();
    s.earnings = s.earnings.filter((e) => !(e.network === id && e.day === day));
    s.earnings.push({ network: id, day, amount, unit: String(unit || 'USD'), usd });
    this.save(s); return s.earnings[s.earnings.length - 1];
  }

  /**
   * Hours, energy and money per network. GPU energy is charged to the GPU network that was running;
   * a bandwidth network is charged none, since it adds little to a machine that is already on.
   * The power figure is the GPU alone: the whole machine draws more, so the true net is lower.
   */
  report({ usdPerKwh = 0.23 } = {}) {
    let rows = [];
    try { rows = fs.readFileSync(file('trial-log.jsonl'), 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)); } catch (e) { /* no samples yet */ }
    const s = this.state();
    return Object.keys(NETWORKS).map((id) => {
      const mine = rows.filter((r) => r.on.includes(id));
      const seconds = mine.reduce((n, r) => n + r.seconds, 0);
      const withW = mine.filter((r) => r.watts != null);
      const gpu = NETWORKS[id].uses === 'gpu';
      const kwh = gpu ? withW.reduce((n, r) => n + r.watts * r.seconds / 3600000, 0) : 0;
      const earned = s.earnings.filter((e) => e.network === id).reduce((n, e) => n + e.usd, 0);
      const round = (v, d = 2) => Math.round(v * 10 ** d) / 10 ** d;
      return { network: NETWORKS[id].name, uses: NETWORKS[id].uses, hours: round(seconds / 3600, 1),
        avgGpuWatts: gpu && withW.length ? Math.round(withW.reduce((n, r) => n + r.watts, 0) / withW.length) : null,
        avgGpuLoad: gpu && withW.length ? Math.round(mine.reduce((n, r) => n + (r.util || 0), 0) / mine.length) : null,
        maxTemp: gpu && mine.length ? Math.max(...mine.map((r) => r.temp || 0)) : null,
        gpuKwh: round(kwh, 2), powerCostUsd: round(kwh * usdPerKwh), earnedUsd: round(earned), netUsd: round(earned - kwh * usdPerKwh),
        daysWithEarnings: s.earnings.filter((e) => e.network === id).length, running: !!s.running[id] };
    });
  }
}

export function csv(report) {
  const cols = ['network', 'uses', 'hours', 'avgGpuWatts', 'avgGpuLoad', 'maxTemp', 'gpuKwh', 'powerCostUsd', 'earnedUsd', 'netUsd', 'daysWithEarnings'];
  return [cols.join(',')].concat(report.map((r) => cols.map((c) => (r[c] == null ? '' : r[c])).join(','))).join('\n') + '\n';
}
