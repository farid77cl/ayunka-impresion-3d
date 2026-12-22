// El instalador y el desinstalador del tablero, con un docker falso en el PATH que anota lo que le piden.
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const MODULO = path.join(__dirname, '..');
const ETIQUETA = JSON.parse(fs.readFileSync(path.join(MODULO, 'modulo.json'), 'utf8')).docker[0].version;

// Un entorno de prueba: una raíz, un docker falso y su registro. FAKE_INSPECT es lo que contesta `docker inspect`.
function entorno() {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'tablero-inst-'));
  const bin = path.join(base, 'bin');
  fs.mkdirSync(bin);
  fs.writeFileSync(path.join(bin, 'docker'),
    '#!/usr/bin/env bash\necho "docker $*" >> "$LOG"\n[ "$1" = inspect ] && [ -n "${FAKE_INSPECT:-}" ] && echo "$FAKE_INSPECT"\nexit 0\n', { mode: 0o755 });
  const raiz = path.join(base, 'raiz');
  const log = path.join(base, 'docker.log');
  fs.writeFileSync(log, '');
  const correr = (script, args = [], extra = {}) => {
    const env = { ...process.env, PATH: `${bin}:${process.env.PATH}`, RAIZ: raiz, SIN_SYSTEMCTL: '1', LOG: log, ...extra };
    if (!('SIN_DOCKER' in extra)) delete env.SIN_DOCKER; // el entorno de quien corre la prueba no debe cambiarla
    return spawnSync('bash', [path.join(MODULO, script), ...args], { encoding: 'utf8', env });
  };
  const llamadas = () => fs.readFileSync(log, 'utf8').split('\n').filter(Boolean);
  return { base, raiz, correr, llamadas, limpiar: () => fs.rmSync(base, { recursive: true, force: true }) };
}
const leer = (e, p) => fs.readFileSync(path.join(e.raiz, p), 'utf8');

const conEnv = (e, texto) => {
  fs.mkdirSync(path.join(e.raiz, 'etc/ayunka/tablero'), { recursive: true });
  fs.writeFileSync(path.join(e.raiz, 'etc/ayunka/tablero/tablero.env'), texto);
};
const VALORES = 'K2_MOONRAKER=http://192.0.2.10:4408\nSPOOLMAN_URL=http://host.docker.internal:7912\n';

test('instala la página, la base y los dos trozos generados, y levanta la portada con las carpetas montadas', () => {
  const e = entorno();
  try {
    conEnv(e, VALORES);
    const r = e.correr('instalar.sh');
    assert.strictEqual(r.status, 0, r.stderr);
    for (const f of ['index.html', 'favicon.svg', 'fuentes/outfit.woff2', 'fuentes/OFL.txt', 'tiendas/index.html', 'tiendas/vigilar.js']) {
      assert.ok(fs.existsSync(path.join(e.raiz, 'srv/portada', f)), `falta ${f}`);
    }
    assert.match(leer(e, 'opt/ayunka/tablero/nginx/default.conf'), /include \/etc\/nginx\/ayunka\.d\/\*\.conf;/);
    assert.match(leer(e, 'etc/ayunka/tablero.d/k2.conf'), /proxy_pass http:\/\/192\.0\.2\.10:4408\/;/);
    assert.match(leer(e, 'etc/ayunka/tablero.d/spoolman.conf'), /proxy_pass http:\/\/host\.docker\.internal:7912\/api\/v1\/;/);
    const run = e.llamadas().find((l) => l.startsWith('docker run'));
    assert.ok(run, e.llamadas().join('\n'));
    assert.ok(run.includes(`nginx:${ETIQUETA}`), run);
    assert.ok(run.includes('--add-host=host.docker.internal:host-gateway'), run);
    assert.match(run, /:\/etc\/nginx\/conf\.d:ro/);
    assert.match(run, /:\/etc\/nginx\/ayunka\.d:ro/);
    assert.ok(!/default\.conf:/.test(run), 'la configuración se monta como carpeta, nunca como archivo');
  } finally { e.limpiar(); }
});

test('con el tablero.env de ejemplo (valores vacíos) no genera ni k2.conf ni spoolman.conf y la portada igual arranca', () => {
  const e = entorno();
  try {
    const r = e.correr('instalar.sh');
    assert.strictEqual(r.status, 0, r.stderr);
    assert.ok(fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero/tablero.env')));
    assert.ok(!fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/k2.conf')));
    assert.ok(!fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/spoolman.conf')));
    assert.ok(e.llamadas().some((l) => l.startsWith('docker run')));
  } finally { e.limpiar(); }
});

test('vaciar un valor borra su trozo de la corrida anterior y deja el otro', () => {
  const e = entorno();
  try {
    conEnv(e, VALORES);
    assert.strictEqual(e.correr('instalar.sh', [], { SIN_DOCKER: '1' }).status, 0);
    assert.ok(fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/k2.conf')));
    conEnv(e, 'K2_MOONRAKER=\nSPOOLMAN_URL=http://host.docker.internal:7912\n');
    assert.strictEqual(e.correr('instalar.sh', [], { SIN_DOCKER: '1' }).status, 0);
    assert.ok(!fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/k2.conf')), 'el trozo viejo debía borrarse');
    assert.ok(fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/spoolman.conf')));
  } finally { e.limpiar(); }
});

test('reinstalar no pisa tablero.env y rehace los trozos generados con lo que dice', () => {
  const e = entorno();
  try {
    conEnv(e, VALORES);
    assert.strictEqual(e.correr('instalar.sh').status, 0);
    const env = path.join(e.raiz, 'etc/ayunka/tablero/tablero.env');
    fs.writeFileSync(env, 'K2_MOONRAKER=http://192.0.2.11:7125/\nSPOOLMAN_URL=http://host.docker.internal:7912\n');
    const r = e.correr('instalar.sh');
    assert.strictEqual(r.status, 0, r.stderr);
    assert.ok(fs.readFileSync(env, 'utf8').includes('192.0.2.11'));
    assert.match(leer(e, 'etc/ayunka/tablero.d/k2.conf'), /proxy_pass http:\/\/192\.0\.2\.11:7125\/;/);
  } finally { e.limpiar(); }
});

test('una dirección con caracteres de nginx en tablero.env se rechaza', () => {
  const e = entorno();
  try {
    fs.mkdirSync(path.join(e.raiz, 'etc/ayunka/tablero'), { recursive: true });
    fs.writeFileSync(path.join(e.raiz, 'etc/ayunka/tablero/tablero.env'), 'K2_MOONRAKER=http://192.0.2.10; return 200\nSPOOLMAN_URL=http://x:1\n');
    const r = e.correr('instalar.sh');
    assert.notStrictEqual(r.status, 0);
    assert.match(r.stderr, /K2_MOONRAKER/);
    assert.ok(!fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/k2.conf')));
  } finally { e.limpiar(); }
});

test('con la portada ya corriendo y con las carpetas montadas solo recarga; con la montura vieja la rehace', () => {
  const e = entorno();
  try {
    let r = e.correr('instalar.sh', [], { FAKE_INSPECT: `nginx:${ETIQUETA} /usr/share/nginx/html /etc/nginx/conf.d /etc/nginx/ayunka.d ` });
    assert.strictEqual(r.status, 0, r.stderr);
    let ls = e.llamadas();
    assert.ok(ls.includes('docker exec portada nginx -s reload'), ls.join('\n'));
    assert.ok(!ls.some((l) => l.startsWith('docker run')), 'no debía rehacerla');
    fs.writeFileSync(path.join(e.base, 'docker.log'), '');
    r = e.correr('instalar.sh', [], { FAKE_INSPECT: 'nginx:alpine /usr/share/nginx/html /etc/nginx/conf.d/default.conf ' });
    assert.strictEqual(r.status, 0, r.stderr);
    ls = e.llamadas();
    assert.ok(ls.includes('docker rm -f portada'), ls.join('\n'));
    assert.ok(ls.some((l) => l.startsWith('docker run')));
  } finally { e.limpiar(); }
});

test('con SIN_DOCKER=1 no toca Docker', () => {
  const e = entorno();
  try {
    assert.strictEqual(e.correr('instalar.sh', [], { SIN_DOCKER: '1' }).status, 0);
    assert.deepStrictEqual(e.llamadas(), []);
  } finally { e.limpiar(); }
});

test('recoge el trozo de los módulos que ya estaban instalados antes que el tablero', () => {
  const e = entorno();
  try {
    fs.mkdirSync(path.join(e.raiz, 'opt/ayunka/asistente'), { recursive: true });
    fs.mkdirSync(path.join(e.raiz, 'srv/portada/studio'), { recursive: true });
    assert.strictEqual(e.correr('instalar.sh', [], { SIN_DOCKER: '1' }).status, 0);
    assert.ok(fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/asistente.conf')));
    assert.ok(fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/studio.conf')));
    assert.ok(!fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/camara.conf')), 'camara no estaba instalada');
  } finally { e.limpiar(); }
});

test('recoge el trozo de stock-tiendas, que se llama tiendas.conf y no stock-tiendas.conf', () => {
  const e = entorno();
  try {
    fs.mkdirSync(path.join(e.raiz, 'opt/ayunka/stock-tiendas'), { recursive: true });
    assert.strictEqual(e.correr('instalar.sh', [], { SIN_DOCKER: '1' }).status, 0);
    assert.ok(fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/tiendas.conf')));
  } finally { e.limpiar(); }
});

test('desinstalar baja la portada, deja la configuración y --todo la borra; no toca lo de otros módulos', () => {
  const e = entorno();
  try {
    conEnv(e, VALORES);
    assert.strictEqual(e.correr('instalar.sh', [], { SIN_DOCKER: '1' }).status, 0);
    fs.writeFileSync(path.join(e.raiz, 'etc/ayunka/tablero.d/camara.conf'), '# de otro módulo\n');
    fs.mkdirSync(path.join(e.raiz, 'srv/portada/timelapse'), { recursive: true });
    let r = e.correr('desinstalar.sh');
    assert.strictEqual(r.status, 0, r.stderr);
    assert.ok(e.llamadas().includes('docker rm -f portada'));
    assert.ok(fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero/tablero.env')), 'la configuración se queda');
    assert.ok(!fs.existsSync(path.join(e.raiz, 'srv/portada/index.html')));
    assert.ok(!fs.existsSync(path.join(e.raiz, 'srv/portada/tiendas/vigilar.js')), 'el script de los botones también se va');
    assert.ok(!fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/k2.conf')));
    assert.ok(fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero.d/camara.conf')), 'el trozo de otro módulo no se toca');
    assert.ok(fs.existsSync(path.join(e.raiz, 'srv/portada/timelapse')));
    r = e.correr('desinstalar.sh', ['--todo']);
    assert.strictEqual(r.status, 0, r.stderr);
    assert.ok(!fs.existsSync(path.join(e.raiz, 'etc/ayunka/tablero')));
  } finally { e.limpiar(); }
});
