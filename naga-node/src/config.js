// Settings and file locations. Everything Naga Node keeps lives in one folder on the laptop's drive.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export const home = () => process.env.NAGA_NODE_HOME || path.join(os.homedir(), '.naga-node');
export const file = (name) => path.join(home(), name);

export const DEFAULTS = Object.freeze({
  deploymentId: 'peaq-mainnet',              // peaq's agung testnet records (agung-qa, agung-dev) are internal to peaq's team
  rpcUrl: 'https://quicknode1.peaq.xyz',
  heartbeatUrl: 'https://heartbeat.peaq.xyz',
  heartbeatSeconds: 60,                      // the service drops a machine after 180 s; the SDK caps this at 120
  // Naga's operator wallet. It becomes the machine's DID controller: it can suspend, resume, renew and
  // update the DID, and it cannot move the machine or take its wallet. Empty = the laptop controls itself.
  operator: '',
  operatorUrl: '',                           // Naga's operator service (operator/server.js). Empty = this laptop reports to no one
  model: '',                                 // 'SIPAG I' or 'LAKAN II', set at the factory
  manufacturer: '',                          // Naga's address, recorded on chain and never checked by peaq
  machineType: 'Laptop',                     // part of the machine ID: never change it after the first activation
  tier: 0,                                   // 0 Entry, 1 Basic, 2 Pro
  port: 4747,
});

export function readJson(name, fallback = null) {
  try { return JSON.parse(fs.readFileSync(file(name), 'utf8')); } catch (e) { return fallback; }
}

export function writeJson(name, value) {
  fs.mkdirSync(home(), { recursive: true, mode: 0o700 });
  const tmp = file(name + '.tmp');
  fs.writeFileSync(tmp, JSON.stringify(value, null, 2) + '\n', { mode: 0o600 });
  fs.renameSync(tmp, file(name));
}

const ADDRESS = /^0x[0-9a-fA-F]{40}$/;

/** config.json, read strictly: a file that exists but cannot be used stops Naga Node, because the manufacturer it
 *  holds is written on chain once and can never be changed. Notepad's byte order mark is accepted. */
export function readConfigFile() {
  const p = file('config.json');
  if (!fs.existsSync(p)) {
    if (fs.existsSync(p + '.txt')) throw new Error('Found config.json.txt but no config.json in ' + home() + '. Rename it to config.json (Windows hides the .txt ending).');
    return {};
  }
  let v;
  try { v = JSON.parse(fs.readFileSync(p, 'utf8').replace(/^\uFEFF/, '')); }
  catch (e) { throw new Error('Naga Node cannot read ' + p + ': ' + e.message + '. Fix the file or delete it. Nothing was started.'); }
  if (!v || typeof v !== 'object' || Array.isArray(v)) throw new Error(p + ' must hold one JSON object, such as { "operator": "0x..." }.');
  for (const k of ['operator', 'manufacturer']) {
    if (v[k] !== undefined && v[k] !== '' && !ADDRESS.test(String(v[k]))) throw new Error('"' + k + '" in ' + p + ' is not an address: it must be 0x followed by 40 hex characters.');
  }
  return v;
}

export function loadConfig() {
  const saved = readConfigFile();
  const env = {};
  if (process.env.NAGA_NODE_RPC_URL) env.rpcUrl = process.env.NAGA_NODE_RPC_URL;
  if (process.env.NAGA_NODE_DEPLOYMENT) env.deploymentId = process.env.NAGA_NODE_DEPLOYMENT;
  if (process.env.NAGA_NODE_OPERATOR) env.operator = process.env.NAGA_NODE_OPERATOR;
  if (process.env.NAGA_NODE_OPERATOR_URL) env.operatorUrl = process.env.NAGA_NODE_OPERATOR_URL;
  if (process.env.NAGA_NODE_PORT) env.port = Number(process.env.NAGA_NODE_PORT);
  if (env.operator && !ADDRESS.test(env.operator)) throw new Error('NAGA_NODE_OPERATOR is not an address: it must be 0x followed by 40 hex characters.');
  return Object.assign({}, DEFAULTS, saved, env);
}
