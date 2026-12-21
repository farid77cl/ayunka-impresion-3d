// El instalador y el desinstalador de Studio dejan y quitan el trozo de nginx de la portada (solo si el tablero está
// instalado), con un docker falso en el PATH.
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const MODULO = path.join(__dirname, '..');

function entorno() {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'studio-trozo-'));
  const bin = path.join(base, 'bin');
  fs.mkdirSync(bin);
  fs.writeFileSync(path.join(bin, 'docker'), '#!/usr/bin/env bash\necho "docker $*" >> "$LOG"\nexit 0\n', { mode: 0o755 });
  const raiz = path.join(base, 'raiz');
  const log = path.join(base, 'docker.log');
  fs.writeFileSync(log, '');
  const correr = (script, extra = {}) => {
    const env = { ...process.env, PATH: `${bin}:${process.env.PATH}`, RAIZ: raiz, LOG: log, ...extra };
    if (!('SIN_DOCKER' in extra)) delete env.SIN_DOCKER;
    return spawnSync('bash', [path.join(MODULO, script)], { encoding: 'utf8', env });
  };
  return { base, raiz, log, correr, llamadas: () => fs.readFileSync(log, 'utf8').split('\n').filter(Boolean),
    trozo: path.join(raiz, 'etc/ayunka/tablero.d/studio.conf') };
}

test('sin tablero instalado no deja ningún trozo', () => {
  const e = entorno();
  try {
    assert.strictEqual(e.correr('instalar.sh').status, 0);
    assert.ok(!fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d')));
    assert.ok(fs.existsSync(path.join(e.raiz, 'srv/portada/studio/index.html')));
  } finally { fs.rmSync(e.base, { recursive: true, force: true }); }
});

test('con tablero deja nginx/studio.conf, recarga la portada y no publica la carpeta nginx', () => {
  const e = entorno();
  try {
    fs.mkdirSync(path.join(e.raiz, 'etc/ayunka/tablero.d'), { recursive: true });
    const r = e.correr('instalar.sh');
    assert.strictEqual(r.status, 0, r.stderr);
    assert.strictEqual(fs.readFileSync(e.trozo, 'utf8'), fs.readFileSync(path.join(MODULO, 'nginx/studio.conf'), 'utf8'));
    assert.match(fs.readFileSync(e.trozo, 'utf8'), /location \/studio\/ \{/);
    assert.ok(e.llamadas().includes('docker exec portada nginx -s reload'));
    assert.ok(!fs.existsSync(path.join(e.raiz, 'srv/portada/studio/nginx')), 'el trozo no se sirve por la web');
  } finally { fs.rmSync(e.base, { recursive: true, force: true }); }
});

test('con SIN_DOCKER=1 copia pero no recarga', () => {
  const e = entorno();
  try {
    fs.mkdirSync(path.join(e.raiz, 'etc/ayunka/tablero.d'), { recursive: true });
    assert.strictEqual(e.correr('instalar.sh', { SIN_DOCKER: '1' }).status, 0);
    assert.ok(fs.existsSync(e.trozo));
    assert.deepStrictEqual(e.llamadas(), []);
  } finally { fs.rmSync(e.base, { recursive: true, force: true }); }
});

test('desinstalar quita el trozo y recarga', () => {
  const e = entorno();
  try {
    fs.mkdirSync(path.join(e.raiz, 'etc/ayunka/tablero.d'), { recursive: true });
    assert.strictEqual(e.correr('instalar.sh').status, 0);
    fs.writeFileSync(e.log, '');
    const r = e.correr('desinstalar.sh');
    assert.strictEqual(r.status, 0, r.stderr);
    assert.ok(!fs.existsSync(e.trozo));
    assert.ok(e.llamadas().includes('docker exec portada nginx -s reload'));
  } finally { fs.rmSync(e.base, { recursive: true, force: true }); }
});
