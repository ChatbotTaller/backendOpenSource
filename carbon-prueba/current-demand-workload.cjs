'use strict';

// Exercises only the current pure aggregation function. No database or API calls.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const { performance } = require('node:perf_hooks');

const rowsCount = Number(process.argv[2] || 12000);
const seconds = Number(process.argv[3] || 30);
assert(Number.isInteger(rowsCount) && rowsCount >= 4 && rowsCount <= 1000000,
  'rows must be an integer between 4 and 1000000');
assert(Number.isFinite(seconds) && seconds > 0 && seconds <= 3600,
  'seconds must be greater than 0 and no greater than 3600');

const controllerPath = path.resolve(__dirname, '../src/controllers/adminInsightsController.js');
const source = fs.readFileSync(controllerPath, 'utf8');
const sourceHash = crypto.createHash('sha256').update(source).digest('hex');
const isolatedModule = { exports: {} };
vm.runInNewContext(source, {
  module: isolatedModule,
  require: name => {
    if (['../config/database', '../utils/logger'].includes(name)) return {};
    throw new Error(`Unexpected dependency in isolated workload: ${name}`);
  }
}, { filename: controllerPath });
const aggregate = isolatedModule.exports.aggregateServiceMentions;
assert.equal(typeof aggregate, 'function');

const names = ['Cambio de aceite', 'Revisión de frenos', 'Limpieza de inyectores'];
const services = names.map(nombre => ({ nombre }));
const phrases = [...names.map(name => `Precio de ${name}`), 'Hola'];
const rows = Array.from({ length: rowsCount }, (_, index) => ({ pregunta: phrases[index % 4] }));
const expected = names.map((name, index) => ({
  name,
  total: Math.floor(rowsCount / 4) + (index < rowsCount % 4 ? 1 : 0)
})).sort((a, b) => b.total - a.total || a.name.localeCompare(b.name, 'es'));
const expectedText = JSON.stringify(expected);
for (let iteration = 0; iteration < 3; iteration++) {
  assert.equal(JSON.stringify(aggregate(rows, services, 'pregunta')), expectedText);
}

process.stdout.write('ready\n');
process.stdin.once('data', () => {
  const started = performance.now();
  const cpuStarted = process.cpuUsage();
  let batches = 0;
  let result;
  do {
    result = aggregate(rows, services, 'pregunta');
    batches++;
  } while (performance.now() - started < seconds * 1000);
  const elapsedMs = performance.now() - started;
  const cpu = process.cpuUsage(cpuStarted);
  assert.equal(JSON.stringify(result), expectedText);
  process.stdout.write(`${JSON.stringify({
    rows: rowsCount,
    catalog_size: services.length,
    batches,
    elapsed_ms: elapsedMs,
    cpu_ms: (cpu.user + cpu.system) / 1000,
    memory_rss_bytes_at_end: process.memoryUsage().rss,
    source_sha256: sourceHash,
    node_version: process.version,
    expected_results_verified: true
  })}\n`);
  process.stdin.pause();
});
