import http.server
import socketserver
import webbrowser
import os
import sys

# Configure stdout to support UTF-8 printing
try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

PORT = 8000
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

def start_server():
    global PORT
    while PORT < 8100:
        try:
            # Allow address reuse
            socketserver.TCPServer.allow_reuse_address = True
            with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
                url = f"http://localhost:{PORT}/驭灵师/第01话/index.html"
                print("\n" + "="*60)
                print(f"Serving local workspace static files on port {PORT}...")
                print(f"Access Chapter 1 directly at:")
                print(f"  {url}")
                print("="*60 + "\n")
                print("Press Ctrl+C to terminate the server.")
                
                if "--no-open" not in sys.argv:
                    print("Opening default browser...")
                    webbrowser.open(url)
                
                httpd.serve_forever()
                break
        except OSError as e:
            # Port already in use (winerror 10048 / errno 98)
            if e.errno == 10048 or e.errno == 98:
                print(f"Port {PORT} is occupied. Retrying on port {PORT + 1}...")
                PORT += 1
            else:
                print(f"Error starting server: {e}")
                sys.exit(1)

if __name__ == "__main__":
    start_server()
