"""HTTP API server for remote browser control."""

import json
import logging
from threading import Thread
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional

logger = logging.getLogger(__name__)

# Global reference to browser instance
_shared_browser = None


class APIHandler(BaseHTTPRequestHandler):
    """HTTP request handler for browser API."""

    def do_POST(self):
        """Handle POST requests."""
        try:
            # Read request body
            content_len = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_len)
            request = json.loads(post_data.decode())

            # Extract action and args
            action = self.path.strip('/').replace('api/', '')
            args = request.get('args', [])
            kwargs = request.get('kwargs', {})

            logger.debug(f"API request: {action} with args={args}")

            # Execute action
            if not _shared_browser:
                raise RuntimeError("Browser not initialized")

            method = getattr(_shared_browser, action, None)
            if not method:
                raise AttributeError(f"Unknown action: {action}")

            result = method(*args, **kwargs)

            # Send response
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            response = json.dumps({"success": True, "result": result})
            self.wfile.write(response.encode())

            logger.info(f"✓ API {action} succeeded")

        except Exception as e:
            logger.error(f"API error: {e}")
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            response = json.dumps({"success": False, "error": str(e)})
            self.wfile.write(response.encode())

    def do_GET(self):
        """Handle GET requests."""
        if self.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            response = json.dumps({"status": "ok", "browser_alive": _shared_browser.is_alive() if _shared_browser else False})
            self.wfile.write(response.encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        """Suppress default logging."""
        logger.debug(f"API: {format % args}")


class APIServer:
    """HTTP API server wrapper."""

    def __init__(self, host: str = "localhost", port: int = 8080):
        self.host = host
        self.port = port
        self.server: Optional[HTTPServer] = None
        self.thread: Optional[Thread] = None

    def start(self):
        """Start the server in a background thread."""
        try:
            self.server = HTTPServer((self.host, self.port), APIHandler)
            self.thread = Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
            logger.info(f"API server started on {self.host}:{self.port}")
        except Exception as e:
            logger.error(f"Failed to start API server: {e}")
            raise

    def stop(self):
        """Stop the server."""
        if self.server:
            self.server.shutdown()
            logger.info("API server stopped")


def start_api_server(browser, host: str = "localhost", port: int = 8080) -> APIServer:
    """Start API server with shared browser instance."""
    global _shared_browser
    _shared_browser = browser
    server = APIServer(host=host, port=port)
    server.start()
    return server
