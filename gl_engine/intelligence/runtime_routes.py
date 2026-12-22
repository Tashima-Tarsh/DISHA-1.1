"""Normalize trusted REST API Gateway paths for the runtime."""
def route_from_event(event):
    proxy = (event.get("pathParameters") or {}).get("proxy")
    if isinstance(proxy, str) and proxy.strip("/"):
        return proxy.strip("/")
    # A literal API Gateway resource has no greedy path parameter.
    if event.get("resource") == "/app/fixtures":
        return "fixtures"
    return ""
