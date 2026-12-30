package com.jobagent.security;

import java.time.Instant;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

/** Simple in-memory login throttling for single-user private deployments. */
@Component
public class LoginRateLimiter {
    private static final int MAX_ATTEMPTS = 8;
    private static final long WINDOW_SECONDS = 300;

    private final Map<String, Attempt> attempts = new ConcurrentHashMap<>();

    public void check(String key) {
        Attempt a = attempts.get(key);
        if (a == null) {
            return;
        }
        if (Instant.now().isAfter(a.windowStart.plusSeconds(WINDOW_SECONDS))) {
            attempts.remove(key);
            return;
        }
        if (a.count >= MAX_ATTEMPTS) {
            throw new ResponseStatusException(
                    HttpStatus.TOO_MANY_REQUESTS, "Too many login attempts; try later");
        }
    }

    public void recordFailure(String key) {
        attempts.compute(key, (k, prev) -> {
            Instant now = Instant.now();
            if (prev == null || now.isAfter(prev.windowStart.plusSeconds(WINDOW_SECONDS))) {
                return new Attempt(1, now);
            }
            return new Attempt(prev.count + 1, prev.windowStart);
        });
    }

    public void reset(String key) {
        attempts.remove(key);
    }

    private record Attempt(int count, Instant windowStart) {}
}
