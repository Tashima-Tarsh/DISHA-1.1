from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from gl_engine.security_middleware import ContentSizeLimitMiddleware, IPRateLimiterMiddleware


def body_client():
    app = FastAPI()
    app.add_middleware(ContentSizeLimitMiddleware, max_bytes=5)
    @app.post('/echo')
    async def echo(request: Request):
        return {'length': len(await request.body())}
    return TestClient(app)


def test_actual_body_limit_without_content_length():
    client = body_client()
    assert client.post('/echo', content=iter([b'abc', b'def'])).status_code == 413
    assert client.post('/echo', content=iter([b'ab', b'cde'])).json() == {'length': 5}


def test_actual_body_limit_with_incorrect_content_length():
    client = body_client()
    assert client.post('/echo', content=b'123456', headers={'content-length': '2'}).status_code == 413
    assert client.post('/echo', content=b'abc', headers={'content-length': 'invalid'}).status_code == 400


def test_rate_limit_client_capacity_and_expiry(monkeypatch):
    from gl_engine import security_middleware
    clock = [100.0]
    monkeypatch.setattr(security_middleware, 'monotonic', lambda: clock[0])
    app = FastAPI()
    @app.get('/')
    def root(): return {'ok': True}
    limiter = IPRateLimiterMiddleware(app, requests_per_minute=2, max_clients=2)
    a = TestClient(limiter, client=('a', 1))
    b = TestClient(limiter, client=('b', 1))
    c = TestClient(limiter, client=('c', 1))
    assert a.get('/').status_code == 200
    assert a.get('/').status_code == 200
    assert a.get('/').status_code == 429
    assert b.get('/').status_code == 200
    assert c.get('/').status_code == 429
    assert len(limiter.requests) == 2
    clock[0] += 61
    assert c.get('/').status_code == 200
    assert len(limiter.requests) == 1
