import threading
from http.server import ThreadingHTTPServer


def servir(handler_o_servidor):
    """Levanta un servidor en un puerto libre de 127.0.0.1 y devuelve (servidor, url)."""
    srv = handler_o_servidor if hasattr(handler_o_servidor, "serve_forever") else \
        ThreadingHTTPServer(("127.0.0.1", 0), handler_o_servidor)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"
