package com.jobagent.controller;

import com.jobagent.entity.UserAccount;
import com.jobagent.repository.UserAccountRepository;
import com.jobagent.security.JwtService;
import com.jobagent.security.LoginRateLimiter;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    private final UserAccountRepository users;
    private final PasswordEncoder encoder;
    private final JwtService jwt;
    private final LoginRateLimiter rateLimiter;

    public AuthController(
            UserAccountRepository users,
            PasswordEncoder encoder,
            JwtService jwt,
            LoginRateLimiter rateLimiter) {
        this.users = users;
        this.encoder = encoder;
        this.jwt = jwt;
        this.rateLimiter = rateLimiter;
    }

    @PostMapping("/login")
    public Map<String, Object> login(@RequestBody Map<String, String> body) {
        String username = body.getOrDefault("username", "").trim();
        String password = body.getOrDefault("password", "");
        if (username.isEmpty() || password.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Missing credentials");
        }
        String key = "login:" + username.toLowerCase();
        rateLimiter.check(key);
        UserAccount user = users.findByUsername(username).orElse(null);
        if (user == null || !encoder.matches(password, user.getPasswordHash())) {
            rateLimiter.recordFailure(key);
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid credentials");
        }
        rateLimiter.reset(key);
        String token = jwt.generate(user.getUsername(), user.getRoles());
        return Map.of("accessToken", token, "expiresIn", jwt.getExpirationMs());
    }

    @GetMapping("/me")
    public Map<String, Object> me(org.springframework.security.core.Authentication auth) {
        return Map.of("username", auth.getName(), "roles", auth.getAuthorities());
    }
}
