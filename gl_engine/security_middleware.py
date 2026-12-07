"""HTTP security headers, actual request body limits and bounded IP throttling."""
from collections import OrderedDict, deque
from time import monotonic
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        return response


class ContentSizeLimitMiddleware:
    def __init__(self, app, max_bytes: int = 1_048_576):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        too_large = JSONResponse(status_code=413, content={
            "detail": f"Payload size exceeds maximum allowed limit of {self.max_bytes} bytes."
        })
        for name, value in scope.get("headers", []):
            if name == b"content-length":
                if not value.isdigit():
                    return await JSONResponse(status_code=400, content={"detail": "Invalid Content-Length"})(scope, receive, send)
                try:
                    length = int(value)
                except ValueError:
                    return await too_large(scope, receive, send)
                if length > self.max_bytes:
                    return await too_large(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > self.max_bytes:
                return await too_large(scope, receive, send)
            body.extend(chunk)
            if not message.get("more_body", False):
                break
        pending = True
        async def replay():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()
        return await self.app(scope, replay, send)


class IPRateLimiterMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, requests_per_minute: int = 180, max_clients: int = 4096):
        super().__init__(app)
        if requests_per_minute < 1 or max_clients < 1:
            raise ValueError("Rate limit and client capacity must be positive")
        self.rpm = requests_per_minute
        self.max_clients = max_clients
        self.requests = OrderedDict()

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/api/health", "/api/v1/readiness"):
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        now = monotonic()
        cutoff = now - 60.0
        while self.requests:
            oldest = next(iter(self.requests))
            if self.requests[oldest][-1] > cutoff:
                break
            self.requests.popitem(last=False)
        timestamps = self.requests.get(client_ip)
        if timestamps is None:
            if len(self.requests) >= self.max_clients:
                return JSONResponse(status_code=429, content={"detail": "Too many active clients. Please retry later."})
            timestamps = self.requests[client_ip] = deque()
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()
        if len(timestamps) >= self.rpm:
            return JSONResponse(status_code=429, content={"detail": "Too many requests. Please slow down."})
        timestamps.append(now)
        self.requests.move_to_end(client_ip)
        return await call_next(request)
