"""本機：python app.py → http://127.0.0.1:8000
雲端（Render 等）：自動讀取 PORT 環境變數；PythonAnywhere 等 WSGI 主機請用 wsgi.py"""
import json
import os
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from agent import parse, to_ics

ROOT = Path(__file__).parent


def route(method, path, body=b''):
    """回傳 (狀態碼, 內容 bytes, Content-Type, 額外標頭)。本機伺服器與 WSGI 共用。"""
    path = path.split('?')[0]
    try:
        if method == 'GET':
            if path in ('/', '/index.html'):
                return 200, (ROOT / 'index.html').read_bytes(), 'text/html; charset=utf-8', {}
            if path == '/health':
                return 200, b'ok', 'text/plain', {}
            return 404, b'not found', 'text/plain', {}
        data = json.loads(body or b'{}')
        if path == '/api/parse':
            out = parse(data.get('text', ''), data['today'], data.get('answers'))
            return 200, json.dumps(out, ensure_ascii=False).encode(), 'application/json; charset=utf-8', {}
        if path == '/api/ics':
            return (200, to_ics(data.get('events', [])).encode(), 'text/calendar; charset=utf-8',
                    {'Content-Disposition': 'attachment; filename="notices.ics"'})
        return 404, b'not found', 'text/plain', {}
    except Exception as e:  # 輸入錯誤時回報而不是當掉
        return 400, json.dumps({'error': str(e)}, ensure_ascii=False).encode(), 'application/json', {}


class Handler(BaseHTTPRequestHandler):
    def _go(self, method):
        n = int(self.headers.get('Content-Length', 0) or 0)
        code, body, ctype, extra = route(method, self.path, self.rfile.read(n) if n else b'')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._go('GET')

    def do_POST(self):
        self._go('POST')

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    cloud = 'PORT' in os.environ
    port = int(os.environ.get('PORT', 8000))
    host = '0.0.0.0' if cloud else '127.0.0.1'
    print(f'群組公告終結者已啟動：http://127.0.0.1:{port} （Ctrl+C 結束）')
    if not cloud:
        try:
            webbrowser.open(f'http://127.0.0.1:{port}')
        except Exception:
            pass
    HTTPServer((host, port), Handler).serve_forever()
