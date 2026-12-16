"""Lightweight provider transport shared by AWS and web adapters."""
import random
import time

class CircuitBreaker:
    def __init__(self, failure_threshold=5, recovery_timeout=60.0):
        self.failure_threshold, self.recovery_timeout = failure_threshold, recovery_timeout
        self.failure_count, self.state, self.last_failure_time = 0, "CLOSED", 0.0

    def record_success(self):
        self.failure_count, self.state = 0, "CLOSED"

    def record_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"

    def allow_request(self):
        if self.state == "OPEN" and time.time() - self.last_failure_time > self.recovery_timeout:
            self.state = "HALF_OPEN"
        return self.state != "OPEN"


class TokenBucketRateLimiter:
    def __init__(self, capacity=60, refill_rate_per_sec=1.0):
        self.capacity, self.tokens = capacity, float(capacity)
        self.refill_rate_per_sec, self.last_refill = refill_rate_per_sec, time.time()

    def acquire(self, tokens=1):
        now = time.time()
        self.tokens = min(self.capacity, self.tokens + (now - self.last_refill) * self.refill_rate_per_sec)
        self.last_refill = now
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False


class BaseCanonicalAdapter:
    def __init__(self, name, timeout_seconds=8.0, max_retries=3):
        self.name = name
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.is_configured = False
        self.circuit_breaker = CircuitBreaker()
        self.rate_limiter = TokenBucketRateLimiter()

    def load_credentials(self):
        raise NotImplementedError

    def execute_with_resilience(self, func):
        if not self.circuit_breaker.allow_request():
            return {"status": "CIRCUIT_OPEN", "error": "Provider circuit breaker active"}
        if not self.rate_limiter.acquire():
            return {"status": "RATE_LIMITED", "error": "Provider request budget exhausted"}
        last_err = None
        for attempt in range(self.max_retries):
            try:
                result = func()
                self.circuit_breaker.record_success()
                return result
            except Exception as exc:
                last_err = exc
                time.sleep((2 ** attempt) * .1 + random.uniform(.01, .05))
        self.circuit_breaker.record_failure()
        return {"status": "PROVIDER_ERROR", "error": str(last_err)}
