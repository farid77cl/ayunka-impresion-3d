'use strict';
// Pruebas del puente: configuración, inicio de sesión con la cuenta del taller, modo con llave de servicio
// y reconexión. Corren con: node --test 'modulos/puente-impresora/tests/*.test.js'
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const net = require('net');
const path = require('path');
const { spawn } = require('child_process');

const PUENTE = path.join(__dirname, '..', 'k2-puente.js');
const puente = require(PUENTE);

function carpeta() { return fs.mkdtempSync(path.join(os.tmpdir(), 'puente-')); }
function escribirConfig(dir, cfg) {
  const ruta = path.join(dir, 'config.json');
  fs.writeFileSync(ruta, JSON.stringify(cfg));
  return ruta;
}
// Corre el puente como proceso y espera a que termine (o lo mata a los 8 s).
function correr(args, env) {
  return new Promise(resolve => {
    const p = spawn(process.execPath, [PUENTE, ...args], { env: { ...process.env, ...env } });
    let salida = '';
    p.stdout.on('data', d => { salida += d; });
    p.stderr.on('data', d => { salida += d; });
    const reloj = setTimeout(() => p.kill('SIGKILL'), 8000);
    p.on('close', (codigo, senal) => { clearTimeout(reloj); resolve({ codigo, senal, salida }); });
  });
}
const BASE = { impresoraIp: '192.0.2.10', espacio: 'ayunka', supabaseUrl: 'https://tu-proyecto.supabase.co' };
const CUENTA = { ...BASE, supabaseKey: 'tu-llave-publica', correo: 'taller@ejemplo.cl', contrasena: 'clave-de-ejemplo' };

test('sin config.json sale con código 2 y dice qué hacer', async () => {
  const r = await correr(['--config', path.join(carpeta(), 'config.json')], {});
  assert.equal(r.codigo, 2);
  assert.match(r.salida, /copia config\.example\.json a config\.json/);
});

test('la ruta de la config sale de --config, de la variable de entorno o de la carpeta del puente', () => {
  assert.equal(puente.rutaConfig(['--config', '/etc/x/c.json'], {}), '/etc/x/c.json');
  assert.equal(puente.rutaConfig(['--config=/etc/y/c.json'], {}), '/etc/y/c.json');
  assert.equal(puente.rutaConfig([], { AYUNKA_PUENTE_CONFIG: '/etc/z/c.json' }), '/etc/z/c.json');
  assert.equal(puente.rutaConfig([], {}), path.join(path.dirname(PUENTE), 'config.json'));
});

test('config sin ninguna credencial de Supabase sale con código 2 y un mensaje claro', async () => {
  const ruta = escribirConfig(carpeta(), BASE);
  const r = await correr(['--config', ruta], {});
  assert.equal(r.codigo, 2);
  assert.match(r.salida, /correo y contrasena/);
});

test('config con credenciales pero sin supabaseUrl sale con código 2 y lo dice, sin traza', async () => {
  const { supabaseUrl, ...sinUrl } = CUENTA;
  const ruta = escribirConfig(carpeta(), sinUrl);
  const r = await correr(['--config', ruta], {});
  assert.equal(r.codigo, 2);
  assert.match(r.salida, /supabaseUrl/);
  assert.doesNotMatch(r.salida, /\n\s+at /);
});

test('config con correo pero sin contraseña tampoco alcanza', async () => {
  const ruta = escribirConfig(carpeta(), { ...BASE, supabaseKey: 'tu-llave-publica', correo: 'taller@ejemplo.cl' });
  const r = await correr(['--config', ruta], { });
  assert.equal(r.codigo, 2);
});

test('config que no es JSON sale con código 2', async () => {
  const dir = carpeta();
  const ruta = path.join(dir, 'config.json');
  fs.writeFileSync(ruta, '{ esto no es json');
  const r = await correr(['--config', ruta], {});
  assert.equal(r.codigo, 2);
  assert.match(r.salida, /no es un JSON válido/);
});

test('modoDe: cuenta del taller, llave de servicio heredada o nada', () => {
  assert.equal(puente.modoDe(CUENTA), 'cuenta');
  assert.equal(puente.modoDe({ ...BASE, supabaseServiceKey: 'una-llave' }), 'servicio');
  assert.equal(puente.modoDe(BASE), null);
  // con las dos cosas gana la cuenta: es la que respeta RLS
  assert.equal(puente.modoDe({ ...CUENTA, supabaseServiceKey: 'una-llave' }), 'cuenta');
});

function clienteFalso(respuestasSesion) {
  const llamadas = { createClient: [], signIn: [] };
  const restantes = [...respuestasSesion];
  const createClient = (...args) => {
    llamadas.createClient.push(args);
    return { auth: { signInWithPassword: async cred => {
      llamadas.signIn.push(cred);
      const r = restantes.shift() || { data: { session: {} }, error: null };
      if (r.lanza) throw new Error(r.lanza);
      return r;
    } } };
  };
  return { createClient, llamadas };
}

test('modo cuenta: crea el cliente con la llave pública y el esquema ayunka, sin guardar la sesión', () => {
  const { createClient, llamadas } = clienteFalso([]);
  const avisos = [];
  const r = puente.crearCliente(CUENTA, createClient, m => avisos.push(m));
  assert.equal(r.modo, 'cuenta');
  const [url, llave, opciones] = llamadas.createClient[0];
  assert.equal(url, 'https://tu-proyecto.supabase.co');
  assert.equal(llave, 'tu-llave-publica');
  assert.equal(opciones.db.schema, 'ayunka');
  assert.equal(opciones.auth.persistSession, false);
  assert.equal(opciones.auth.autoRefreshToken, true);
  assert.deepEqual(avisos, []);
});

test('modo cuenta: iniciarSesion entra con el correo y la contraseña del config', async () => {
  const { createClient, llamadas } = clienteFalso([]);
  const { db } = puente.crearCliente(CUENTA, createClient, () => {});
  await puente.iniciarSesion(db, CUENTA, { log: () => {}, esperar: async () => {} });
  assert.deepEqual(llamadas.signIn, [{ email: 'taller@ejemplo.cl', password: 'clave-de-ejemplo' }]);
});

test('si el inicio de sesión falla, avisa y reintenta con espera creciente sin caerse', async () => {
  const { createClient, llamadas } = clienteFalso([
    { data: { session: null }, error: { message: 'Invalid login credentials' } },
    { lanza: 'fetch failed' },
    { data: { session: {} }, error: null },
  ]);
  const { db } = puente.crearCliente(CUENTA, createClient, () => {});
  const registro = [];
  const esperas = [];
  await puente.iniciarSesion(db, CUENTA, { log: m => registro.push(m), esperar: async ms => { esperas.push(ms); } });
  assert.equal(llamadas.signIn.length, 3);
  assert.deepEqual(esperas, [1000, 2000]);
  assert.ok(registro.some(m => /Invalid login credentials/.test(m)));
  assert.ok(registro.some(m => /fetch failed/.test(m)));
  assert.ok(registro.some(m => /Sesión iniciada/.test(m)));
  assert.ok(!registro.some(m => /clave-de-ejemplo/.test(m)), 'la contraseña no se escribe en el registro');
});

test('la espera entre intentos de sesión nunca pasa de 30 s', async () => {
  const fallos = Array.from({ length: 8 }, () => ({ data: { session: null }, error: { message: 'x' } }));
  const { createClient } = clienteFalso(fallos);
  const { db } = puente.crearCliente(CUENTA, createClient, () => {});
  const esperas = [];
  await puente.iniciarSesion(db, CUENTA, { log: () => {}, esperar: async ms => { esperas.push(ms); } });
  assert.equal(Math.max(...esperas), 30000);
});

test('modo servicio (heredado): usa la llave de servicio, avisa al arrancar y no inicia sesión', () => {
  const { createClient, llamadas } = clienteFalso([]);
  const avisos = [];
  const cfg = { ...BASE, supabaseServiceKey: 'tu-llave-de-servicio' };
  const r = puente.crearCliente(cfg, createClient, m => avisos.push(m));
  assert.equal(r.modo, 'servicio');
  assert.equal(llamadas.createClient[0][1], 'tu-llave-de-servicio');
  assert.equal(llamadas.createClient[0][2].db.schema, 'ayunka');
  assert.equal(avisos.length, 1);
  assert.match(avisos[0], /llave de servicio/);
  assert.match(avisos[0], /RLS/);
  assert.equal(llamadas.signIn.length, 0);
});

test('con una K2 inalcanzable reintenta con espera creciente y no se cae', async () => {
  // un puerto que seguro está cerrado: se abre uno, se anota y se cierra
  const srv = net.createServer();
  await new Promise(ok => srv.listen(0, '127.0.0.1', ok));
  const puerto = srv.address().port;
  await new Promise(ok => srv.close(ok));
  const ruta = escribirConfig(carpeta(), { ...BASE, impresoraIp: '127.0.0.1', impresoraPuerto: puerto });
  const salida = await new Promise((resolve, rechaza) => {
    const p = spawn(process.execPath, [PUENTE, '--debug', '--config', ruta]);
    let texto = '';
    const mirar = d => {
      texto += d;
      if ((texto.match(/Reintentando/g) || []).length >= 2) { p.kill('SIGKILL'); resolve({ texto, vivo: true }); }
    };
    p.stdout.on('data', mirar);
    p.stderr.on('data', mirar);
    p.on('close', (codigo, senal) => { if (senal !== 'SIGKILL') rechaza(new Error(`se cayó con código ${codigo}: ${texto}`)); });
    setTimeout(() => { p.kill('SIGKILL'); rechaza(new Error(`no reintentó a tiempo: ${texto}`)); }, 7000);
  });
  assert.ok(salida.vivo);
  assert.match(salida.texto, /Reintentando en 1s/);
  assert.match(salida.texto, /Reintentando en 2s/);
});

test('interpretar sigue leyendo el mensaje de la K2: estado numérico, capa y progreso', () => {
  assert.deepEqual(
    puente.interpretar({ state: 1, layer: 12, TotalLayer: 80, printProgress: 15 }),
    { estado: 'imprimiendo', capaActual: 12, capaTotal: 80, progreso: 15 });
  assert.equal(puente.interpretar({ nada: 'util' }), null);
});
