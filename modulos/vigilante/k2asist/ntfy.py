"""Avisos al celular por ntfy. JSON al raíz del servidor: los acentos viajan bien."""
import base64
import logging

from .red import RedError, get_bytes, post_json, put_binario

log = logging.getLogger(__name__)


def payload(cfg, evento):
    datos = {"topic": cfg["ntfy_topic"], "title": evento.titulo, "message": evento.mensaje,
             "priority": evento.prioridad, "tags": list(evento.tags)}
    acciones = getattr(evento, "acciones", None)
    if acciones:
        datos["actions"] = [_accion(*a) for a in list(acciones)[:3]]
    return datos


def _accion(etiqueta, url, tipo="http"):
    """«http»: el celular hace un POST a la Pi. «view»: abre la URL en su navegador."""
    if tipo == "view":
        return {"action": "view", "label": etiqueta, "url": url}
    return {"action": "http", "label": etiqueta, "url": url, "method": "POST", "clear": True}


def _rfc2047(texto):
    """Cabecera HTTP con acentos: ntfy entiende «=?UTF-8?B?…?=»."""
    return "=?UTF-8?B?" + base64.b64encode(texto.encode("utf-8")).decode("ascii") + "?="


def _con_foto(cfg, evento):
    """PUT del JPEG como adjunto. True si salió; False si no hubo foto (y se manda sin ella)."""
    t = cfg.get("http_timeout", 8)
    try:
        foto = get_bytes(evento.foto, t * 2)
    except RedError as e:
        log.warning("sin foto para %r: %s", evento.titulo, e)
        return False
    cabeceras = {"Title": _rfc2047(evento.titulo), "Message": _rfc2047(evento.mensaje),
                 "Priority": str(evento.prioridad), "Tags": ",".join(evento.tags),
                 "Filename": f"{evento.impresora.lower().replace(' ', '_')}.jpg"}
    try:
        put_binario(f"{cfg['ntfy_server'].rstrip('/')}/{cfg['ntfy_topic']}", foto, cabeceras, t * 4)
    except RedError as e:
        log.warning("ntfy no aceptó la foto de %r (%s); va sin foto", evento.titulo, e)
        return False
    return True


def enviar(cfg, evento):
    if not cfg.get("ntfy_topic"):
        log.debug("sin ntfy_topic: no se manda %r", evento.titulo)
        return False
    try:
        if getattr(evento, "foto", None) and _con_foto(cfg, evento):
            log.info("aviso con foto enviado: %s | %s", evento.titulo, evento.mensaje)
            return True
        post_json(cfg["ntfy_server"].rstrip("/") + "/", payload(cfg, evento), cfg.get("http_timeout", 8) * 2)
        log.info("aviso enviado: %s | %s", evento.titulo, evento.mensaje)
        return True
    except RedError as e:
        log.error("no se pudo enviar el aviso %r: %s", evento.titulo, e)
        return False
