"""WSGI 入口（PythonAnywhere 等主機使用）"""
from app import route


def application(environ, start_response):
    n = int(environ.get('CONTENT_LENGTH') or 0)
    body = environ['wsgi.input'].read(n) if n else b''
    code, data, ctype, extra = route(environ['REQUEST_METHOD'], environ['PATH_INFO'], body)
    headers = [('Content-Type', ctype), ('Content-Length', str(len(data)))] + list(extra.items())
    start_response(f'{code} OK', headers)
    return [data]
