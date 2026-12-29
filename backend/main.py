"""RoadLens FastAPI application.

Local development (demo accounts allowed):
    ROADLENS_DEMO_MODE=1 python3 -m uvicorn backend.main:app --reload --port 8000

Production notes:
    - ROADLENS_ENV=production, ROADLENS_DEMO_MODE=0, ROADLENS_COOKIE_SECURE=1
    - create the first admin with python3 -m backend.create_admin, or set
      ROADLENS_ADMIN_EMAIL and ROADLENS_ADMIN_PASSWORD once at first start.
"""
from __future__ import annotations

import os
import json
import logging
from time import perf_counter
from secrets import token_urlsafe
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import settings
from .db import init_db
from .request_limits import RequestBodyLimit
from .routers import admin, auth, public

request_log = logging.getLogger('uvicorn.error').getChild('roadlens')

SWAGGER_ASSETS = 'https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.31.0'
SWAGGER_JS = SWAGGER_ASSETS + '/swagger-ui-bundle.js'
SWAGGER_CSS = SWAGGER_ASSETS + '/swagger-ui.css'
SWAGGER_ICON = SWAGGER_ASSETS + '/favicon-32x32.png'
SWAGGER_JS_INTEGRITY = 'sha384-cxafBeQ+zYROeFafGFxtFbnp1ICqeS9mG7+f0WWSHzhnrUvwg9Za5CCw6wgrHA7K'
SWAGGER_CSS_INTEGRITY = 'sha384-KX9Rx9vM1AmUNAn07bPAiZhFD4C8jdNgG6f5MRNvR+EfAxs2PmMFtUUazui7ryZQ'


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    admin.recover_interrupted_jobs()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title='RoadLens API', description='Road safety intelligence API for Karnataka and Bengaluru. Read-only analytics are public; administration needs a signed-in admin session.',
                  version='2.0.0', docs_url=None, redoc_url=None, openapi_url='/api/openapi.json', lifespan=lifespan)

    app.add_middleware(RequestBodyLimit)
    origins = settings.cors_origins
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True,
                           allow_methods=['GET', 'POST', 'PATCH', 'PUT', 'DELETE'],
                           allow_headers=['Content-Type', 'X-CSRF-Token'])

    @app.middleware('http')
    async def security_headers(request: Request, call_next):
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
        finally:
            if settings.production:
                route = request.scope.get('route')
                request_log.info('%s', json.dumps({
                    'event': 'http_request',
                    'method': request.method,
                    'route': getattr(route, 'path', None),
                    'status': status,
                    'duration_ms': round((perf_counter() - started) * 1000, 2),
                }))
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
        path = request.url.path
        if path.startswith('/api'):
            response.headers.setdefault('Cache-Control', 'no-store')
            if path.endswith('/reports/generate'):
                response.headers.setdefault('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            else:
                response.headers.setdefault('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")
        if settings.production:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        detail = exc.detail
        if isinstance(detail, dict):
            body = {'ok': False, 'error': detail.get('message', 'Request failed')}
            body.update({k: v for k, v in detail.items() if k != 'message'})
        else:
            body = {'ok': False, 'error': str(detail)}
        return JSONResponse(status_code=exc.status_code, content=jsonable_encoder(body), headers=getattr(exc, 'headers', None))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [{key: item[key] for key in ('loc', 'msg', 'type')} for item in exc.errors()]
        return JSONResponse(status_code=422, content={'ok': False, 'error': 'Validation failed', 'details': details})

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception):
        # Do not leak stack traces or secrets to clients.
        return JSONResponse(status_code=500, content={'ok': False, 'error': 'Internal server error'})

    app.include_router(public.router)
    app.include_router(auth.router)
    app.include_router(admin.router)

    @app.get('/api/docs', include_in_schema=False)
    def swagger_docs(request: Request):
        nonce = token_urlsafe(24)
        page = get_swagger_ui_html(
            openapi_url=request.url_for('openapi').path,
            title=f'{app.title} – Swagger UI',
            swagger_js_url=SWAGGER_JS,
            swagger_css_url=SWAGGER_CSS,
            swagger_favicon_url=SWAGGER_ICON,
            swagger_ui_parameters={'validatorUrl': None},
        )
        html = page.body.decode('utf-8').replace('<script>', f'<script nonce="{nonce}">', 1)
        html = html.replace(f'src="{SWAGGER_JS}"', f'src="{SWAGGER_JS}" integrity="{SWAGGER_JS_INTEGRITY}" crossorigin="anonymous"')
        html = html.replace(f'href="{SWAGGER_CSS}"', f'href="{SWAGGER_CSS}" integrity="{SWAGGER_CSS_INTEGRITY}" crossorigin="anonymous"')
        policy = (f"default-src 'none'; script-src 'nonce-{nonce}' {SWAGGER_JS}; "
                  f"style-src {SWAGGER_CSS}; style-src-attr 'unsafe-inline'; img-src data: {SWAGGER_ICON}; "
                  "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        return HTMLResponse(html, headers={'Content-Security-Policy': policy})

    @app.get('/site-config.js', include_in_schema=False)
    def site_config():
        js = ('window.ROADLENS_API_MODE = true;\n'
              'window.ROADLENS_API_BASE = "";\n'
              'window.ROADLENS_DEMO_MODE = false;\n')
        return Response(content=js, media_type='application/javascript', headers={'Cache-Control': 'no-store'})

    # Serve the existing static site from the same origin (offline pages still work).
    if os.path.isdir(settings.static_dir):
        site = StaticFiles(directory=settings.static_dir, html=True)
        app.mount('/', GZipMiddleware(site, minimum_size=1024, compresslevel=4), name='site')

    return app


app = create_app()
