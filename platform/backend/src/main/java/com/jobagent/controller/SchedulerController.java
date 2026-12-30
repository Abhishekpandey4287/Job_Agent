package com.jobagent.controller;

import com.jobagent.entity.ScheduledJob;
import com.jobagent.repository.ScheduledJobRepository;
import java.time.Instant;
import java.util.Map;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/scheduler")
public class SchedulerController {
    private final ScheduledJobRepository repo;

    public SchedulerController(ScheduledJobRepository repo) {
        this.repo = repo;
    }

    @GetMapping
    public ScheduledJob get() {
        return repo.findByName("morning_full_pipeline").orElseThrow();
    }

    @PutMapping
    public ScheduledJob update(@RequestBody Map<String, Object> body) {
        ScheduledJob job = repo.findByName("morning_full_pipeline").orElseThrow();
        if (body.containsKey("enabled")) {
            job.setEnabled(Boolean.TRUE.equals(body.get("enabled")));
        }
        job.setUpdatedAt(Instant.now());
        return repo.save(job);
    }
}
