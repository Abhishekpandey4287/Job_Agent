package com.jobagent.controller;

import com.jobagent.integration.python.WorkerClient;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
public class HealthController {
    private final WorkerClient worker;

    public HealthController(WorkerClient worker) {
        this.worker = worker;
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        Map<String, Object> workerHealth;
        try {
            workerHealth = worker.health();
        } catch (Exception e) {
            workerHealth = Map.of("ok", false, "error", e.getMessage());
        }
        return Map.of(
                "status", "UP",
                "worker", workerHealth,
                "browser", workerHealth.getOrDefault("browserReachable", false),
                "postgres", "UP");
    }
}
