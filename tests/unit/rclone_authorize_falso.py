"""Se porta como «rclone authorize»: enlace local, redirección y permiso impreso."""

import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

PERMISO = '{"access_token":"a","refresh_token":"r","token_type":"bearer"}'


class Atender(BaseHTTPRequestHandler):
    def log_message(self, *_: object) -> None:
        return

    def do_GET(self) -> None:
        pedido = urlsplit(self.path)
        datos = parse_qs(pedido.query)
        puerto = self.headers["Host"].rsplit(":", 1)[1]
        if pedido.path == "/auth":
            self.send_response(307)
            self.send_header(
                "Location",
                "https://app.box.com/api/oauth2/authorize?client_id=de-rclone&state=S1"
                f"&redirect_uri=http%3A%2F%2F127.0.0.1%3A{puerto}%2F",
            )
            self.end_headers()
            return
        bien = datos.get("code") == ["bueno"] and datos.get("state") == ["S1"]
        self.send_response(200 if bien else 400)
        self.end_headers()
        if not bien:
            sys.exit(1)
        print(f"Paste the following --->\n{PERMISO}\n<---End paste", flush=True)
        sys.exit(0)


servidor = HTTPServer(("127.0.0.1", 0), Atender)
print(f"go to the following link: http://127.0.0.1:{servidor.server_address[1]}/auth?state=S1")
sys.stdout.flush()
while True:
    servidor.handle_request()
