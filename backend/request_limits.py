"""Bound API bodies before JSON or multipart parsing."""
from starlette.responses import JSONResponse

from .config import settings


class RequestBodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '').rstrip('/')
        if (scope['type'] != 'http' or not path.startswith('/api/')
                or scope['method'] not in {'POST', 'PUT', 'PATCH', 'DELETE'}):
            await self.app(scope, receive, send)
            return

        limit = 64 * 1024
        if path == '/api/admin/datasets':
            limit += settings.max_upload_bytes

        body = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            chunk = message.get('body', b'')
            if len(body) + len(chunk) > limit:
                response = JSONResponse(
                    {'ok': False, 'error': 'Request body too large'},
                    status_code=413,
                )
                await response(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get('more_body', False):
                break

        delivered = False

        async def replay():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {'type': 'http.request', 'body': bytes(body), 'more_body': False}

        await self.app(scope, replay, send)
