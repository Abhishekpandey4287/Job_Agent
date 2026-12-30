package com.jobagent.config;

import java.util.Set;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class SecurityStartupValidator implements ApplicationRunner {
    private static final Logger log = LoggerFactory.getLogger(SecurityStartupValidator.class);
    private static final Set<String> WEAK = Set.of(
            "change-me-jwt-secret-before-deployment",
            "change-me-worker-shared-secret-before-deployment",
            "change-me-admin-password-before-deployment",
            "change-me-postgres-password-before-deployment",
            "secret",
            "password",
            "changeme");

    private final Environment env;
    private final String jwtSecret;
    private final String workerSecret;
    private final String adminPassword;
    private final boolean enforce;

    public SecurityStartupValidator(
            Environment env,
            @Value("${jobagent.jwt.secret}") String jwtSecret,
            @Value("${jobagent.worker.shared-secret}") String workerSecret,
            @Value("${jobagent.admin.password}") String adminPassword,
            @Value("${jobagent.security.enforce-strong-secrets:false}") boolean enforce) {
        this.env = env;
        this.jwtSecret = jwtSecret;
        this.workerSecret = workerSecret;
        this.adminPassword = adminPassword;
        this.enforce = enforce;
    }

    private static boolean isPlaceholder(String value) {
        return WEAK.contains(value) || value.replace("-", "").replace("_", "")
                .toLowerCase(java.util.Locale.ROOT).contains("changeme");
    }

    @Override
    public void run(ApplicationArguments args) {
        boolean prod = false;
        for (String p : env.getActiveProfiles()) {
            if ("prod".equalsIgnoreCase(p) || "production".equalsIgnoreCase(p)) {
                prod = true;
            }
        }
        boolean weakJwt = jwtSecret == null || jwtSecret.length() < 32 || isPlaceholder(jwtSecret);
        boolean weakWorker = workerSecret == null || workerSecret.length() < 24 || isPlaceholder(workerSecret);
        boolean weakAdmin = adminPassword == null || isPlaceholder(adminPassword) || adminPassword.length() < 10;
        if (weakJwt || weakWorker || weakAdmin) {
            String msg = "Weak platform secrets detected (JWT/worker/admin). "
                    + "Set strong values in .env.platform before production use.";
            if (enforce || prod) {
                throw new IllegalStateException(msg);
            }
            log.warn(msg);
        }
    }
}
