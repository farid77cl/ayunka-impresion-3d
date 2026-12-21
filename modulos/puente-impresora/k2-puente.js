/* Puente de la impresora.
 *
 * Se conecta por WebSocket a la K2 (ws://<ip>:9999, subprotocolo "wsslicer") y escribe el
 * estado normalizado en Supabase, tabla ayunka.impresora_estado (una fila por espacio), que
 * es la que lee la vista Historial K2 de Studio.
 *
 * Entra a Supabase con la cuenta del taller (llave pública + correo y contraseña de
 * config.json), así que rigen las políticas de seguridad por fila. La llave de servicio
 * (supabaseServiceKey) sigue aceptándose como modo heredado, con un aviso al arrancar.
 *
 * La ruta de la configuración sale de --config <ruta>, de la variable AYUNKA_PUENTE_CONFIG
 * o, si no hay ninguna, de config.json al lado de este archivo. Sin configuración válida
 * sale con código 2.
 *
 * Corre con --debug para SOLO imprimir cada mensaje crudo por consola, sin escribir nada
 * a Supabase.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const WebSocket = require('ws');

const DEBUG = process.argv.includes('--debug');

function rutaConfig(argv, env) {
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--config' && argv[i + 1]) return argv[i + 1];
    if (argv[i].startsWith('--config=')) return argv[i].slice('--config='.length);
  }
  return env.AYUNKA_PUENTE_CONFIG || path.join(__dirname, 'config.json');
}

function terminar(mensaje) {
  console.error(mensaje);
  process.exit(2);
}

// 'cuenta': llave pública + correo y contraseña. 'servicio': llave de servicio (heredado). null: ninguna.
function modoDe(cfg) {
  if (cfg.supabaseKey && cfg.correo && cfg.contrasena) return 'cuenta';
  if (cfg.supabaseServiceKey) return 'servicio';
  return null;
}

function cargarConfig(ruta) {
  if (!fs.existsSync(ruta)) {
    terminar(`Falta ${ruta}: copia config.example.json a config.json y complétalo.`);
  }
  let cfg;
  try { cfg = JSON.parse(fs.readFileSync(ruta, 'utf8')); }
  catch (e) { terminar(`${ruta} no es un JSON válido: ${e.message}`); }
  if (!DEBUG && !modoDe(cfg)) {
    terminar(`${ruta} no trae con qué entrar a Supabase: pon supabaseKey, correo y contrasena (la cuenta del taller).`);
  }
  if (!DEBUG && !cfg.supabaseUrl) {
    terminar(`${ruta} no trae supabaseUrl: pon la dirección de tu proyecto de Supabase.`);
  }
  return cfg;
}

// Crea el cliente de Supabase. createClient se recibe como argumento para poder probarlo sin red.
function crearCliente(cfg, createClient, log) {
  const modo = modoDe(cfg);
  if (modo === 'servicio') {
    log('Aviso: se usa la llave de servicio, que se salta la seguridad por fila (RLS). Cámbiala por la cuenta del taller (correo y contrasena).');
    return { modo, db: createClient(cfg.supabaseUrl, cfg.supabaseServiceKey, { db: { schema: 'ayunka' } }) };
  }
  return {
    modo,
    db: createClient(cfg.supabaseUrl, cfg.supabaseKey, {
      db: { schema: 'ayunka' },
      auth: { persistSession: false, autoRefreshToken: true }
    })
  };
}

const esperarMs = ms => new Promise(r => setTimeout(r, ms));

// Entra con la cuenta del taller; si falla, lo cuenta y reintenta con espera creciente (hasta 30 s).
async function iniciarSesion(db, cfg, { log = console.log, esperar = esperarMs } = {}) {
  for (let intento = 0; ; intento++) {
    let motivo = null;
    try {
      const { error } = await db.auth.signInWithPassword({ email: cfg.correo, password: cfg.contrasena });
      if (error) motivo = error.message || String(error);
    } catch (e) { motivo = e.message || String(e); }
    if (!motivo) { log('Sesión iniciada con la cuenta del taller.'); return; }
    const espera = Math.min(30000, 1000 * Math.pow(2, intento));
    log(`No se pudo iniciar sesión en Supabase: ${motivo}. Reintentando en ${Math.round(espera / 1000)}s...`);
    await esperar(espera);
  }
}

function numero(v) { return (typeof v === 'number' && isFinite(v)) ? v : null; }
function texto(v) { return (typeof v === 'string' && v.trim()) ? v.trim() : null; }
function primero(...vals) { for (const v of vals) { if (v != null) return v; } return null; }

/* Forma del mensaje de la K2 (modelo F021, firmware DWIN 1.1.6.7), capturada en vivo con
 * npm run debug mientras imprimía: la capa viene en "layer", el total en "TotalLayer"
 * (con mayúscula, solo en el primer mensaje completo -- los mensajes siguientes son
 * deltas y no siempre lo traen) y el progreso en "printProgress" (0-100, no 0-1). El
 * estado es un CÓDIGO NUMÉRICO ("state": 1 mientras imprimía), no un texto -- el
 * mapeo de abajo sale del proyecto de referencia 3dg1luk43/ha_creality_ws
 * (custom_components/ha_creality_ws/sensor.py, clase PrintStatusSensor). Solo el
 * código 1 ("imprimiendo") está confirmado contra la K2 real hoy -- los códigos 0/4/5
 * salen de esa referencia externa, no de una prueba propia (no se puede pausar/detener
 * un trabajo real solo para confirmarlo). */
const MAPA_ESTADO = { 0: 'preparando', 1: 'imprimiendo', 4: 'detenida', 5: 'pausada' };

function interpretar(msg) {
  const p = msg.print || msg.data || msg;
  const codigoEstado = numero(p.state);
  const estado = codigoEstado != null ? (MAPA_ESTADO[codigoEstado] || `estado ${codigoEstado}`) : (texto(p.state) || texto(p.status) || texto(msg.state));
  const capaActual = primero(numero(p.layer), numero(p.curLayer), numero(p.layer_num), numero(p.mc_layer));
  const capaTotal = primero(numero(p.TotalLayer), numero(p.totalLayer), numero(p.total_layer_num), numero(p.layerCount));
  const progreso = primero(numero(p.printProgress), numero(p.dProgress), numero(p.percent), numero(p.progress), numero(p.mc_percent));
  const out = {};
  if (estado) out.estado = estado;
  if (capaActual != null) out.capaActual = capaActual;
  if (capaTotal != null) out.capaTotal = capaTotal;
  if (progreso != null) out.progreso = progreso;
  return Object.keys(out).length ? out : null;
}

async function main() {
  const cfg = cargarConfig(rutaConfig(process.argv.slice(2), process.env));
  let db = null;
  let modo = null;
  let sesionLista = DEBUG;
  let entrando = false;

  async function entrar() {
    if (entrando) return;
    entrando = true;
    try { await iniciarSesion(db, cfg); sesionLista = true; }
    finally { entrando = false; }
  }

  if (!DEBUG) {
    const { createClient } = require('@supabase/supabase-js');
    ({ db, modo } = crearCliente(cfg, createClient, console.error));
    if (modo === 'cuenta') { sesionLista = false; entrar(); } else { sesionLista = true; }
  }

  let ultimaEscritura = 0;
  const MIN_MS_ENTRE_ESCRITURAS = 3000;

  async function escribir(datos) {
    if (DEBUG || !sesionLista) return;
    const ahora = Date.now();
    if (ahora - ultimaEscritura < MIN_MS_ENTRE_ESCRITURAS) return;
    ultimaEscritura = ahora;
    const fila = {
      espacio: cfg.espacio || 'ayunka',
      estado: datos.estado, capa_actual: datos.capaActual, capa_total: datos.capaTotal,
      progreso: datos.progreso, actualizado: new Date(ahora).toISOString()
    };
    try {
      const { error } = await db.from('impresora_estado').upsert(fila);
      if (error) throw error;
    } catch (e) {
      const motivo = e.message || String(e);
      console.error('No se pudo escribir en Supabase:', motivo);
      // La sesión caducó y no se pudo renovar: se vuelve a entrar sin tumbar el proceso.
      if (modo === 'cuenta' && /jwt|token/i.test(motivo)) { sesionLista = false; entrar(); }
    }
  }

  function conectar(intentos) {
    const url = `ws://${cfg.impresoraIp}:${cfg.impresoraPuerto || 9999}`;
    console.log(`Conectando a ${url} (subprotocolo wsslicer)${DEBUG ? ' -- modo debug, sin escribir a Supabase' : ''}...`);
    const ws = new WebSocket(url, 'wsslicer');

    ws.on('open', () => { console.log('Conectado a la K2.'); intentos = 0; });

    ws.on('message', raw => {
      let msg;
      try { msg = JSON.parse(raw.toString()); }
      catch (e) { if (DEBUG) console.log('MENSAJE NO-JSON:', raw.toString()); return; }
      if (DEBUG) console.log('MENSAJE:', JSON.stringify(msg));
      const datos = interpretar(msg);
      if (datos) escribir(datos);
      else if (DEBUG) console.log('  (no se reconoció ningún campo útil en este mensaje)');
    });

    ws.on('close', () => {
      const espera = Math.min(30000, 1000 * Math.pow(2, intentos));
      console.log(`Conexión cerrada. Reintentando en ${Math.round(espera / 1000)}s...`);
      setTimeout(() => conectar(intentos + 1), espera);
    });

    ws.on('error', e => console.error('Error de WebSocket:', e.message || e));
  }

  conectar(0);
}

module.exports = { rutaConfig, modoDe, cargarConfig, crearCliente, iniciarSesion, interpretar };

if (require.main === module) main();
