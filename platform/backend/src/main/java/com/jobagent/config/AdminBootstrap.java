package com.jobagent.config;

import com.jobagent.entity.UserAccount;
import com.jobagent.repository.UserAccountRepository;
import java.time.Instant;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

@Component
public class AdminBootstrap implements ApplicationRunner {
    private final UserAccountRepository users;
    private final PasswordEncoder encoder;
    private final String username;
    private final String password;

    public AdminBootstrap(
            UserAccountRepository users,
            PasswordEncoder encoder,
            @Value("${jobagent.admin.username}") String username,
            @Value("${jobagent.admin.password}") String password) {
        this.users = users;
        this.encoder = encoder;
        this.username = username;
        this.password = password;
    }

    @Override
    public void run(ApplicationArguments args) {
        if (users.findByUsername(username).isEmpty()) {
            UserAccount u = new UserAccount();
            u.setId(UUID.randomUUID());
            u.setUsername(username);
            u.setPasswordHash(encoder.encode(password));
            u.setRoles("ROLE_ADMIN");
            u.setCreatedAt(Instant.now());
            u.setUpdatedAt(Instant.now());
            users.save(u);
        }
    }
}
