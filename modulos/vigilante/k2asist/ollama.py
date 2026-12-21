"""Pregunta a Gemma con la hoja de hechos. Hechos primero, pregunta al final (Ollama reutiliza el prefijo)."""
from .red import post_json

SISTEMA = (
    "Eres el asistente del taller de impresión 3D Ayünka. Respondes en español, breve: una a tres frases. "
    "Usa SOLO los hechos que te entregan; no inventes números ni nombres. "
    "En «Últimos trabajos» la duración es cuánto duró cada trabajo y la fecha es cuándo terminó. "
    "Las temperaturas son de la boquilla y la cama, no del taller. "
    "Si el dato que te preguntan no está en los hechos, responde exactamente: no sé."
)


def cuerpo(cfg, hechos, pregunta):
    return {
        "model": cfg["ollama_model"],
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.2, "num_predict": 160},
        "messages": [
            {"role": "system", "content": SISTEMA},
            {"role": "user", "content": f"Hechos:\n{hechos}\n\nPregunta: {pregunta}"},
        ],
    }


def preguntar(cfg, hechos, pregunta, timeout=180):
    r = post_json(cfg["ollama_url"].rstrip("/") + "/api/chat", cuerpo(cfg, hechos, pregunta), timeout)
    return ((r or {}).get("message") or {}).get("content", "").strip()
