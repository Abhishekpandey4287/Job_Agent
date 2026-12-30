package com.jobagent.controller;

import com.jobagent.integration.python.WorkerClient;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/jobs")
public class JobController {
    private final WorkerClient worker;

    public JobController(WorkerClient worker) {
        this.worker = worker;
    }

    @GetMapping
    public List<Map<String, Object>> list(
            @RequestParam(required = false) Double minScore,
            @RequestParam(required = false) String status,
            @RequestParam(required = false) String company,
            @RequestParam(defaultValue = "100") String limit) {
        Map<String, String> q = new HashMap<>();
        if (minScore != null) q.put("minScore", String.valueOf(minScore));
        if (status != null) q.put("status", status);
        if (company != null) q.put("company", company);
        q.put("limit", limit);
        return worker.jobs(q);
    }

    @GetMapping("/{jobId}")
    public Map<String, Object> detail(@PathVariable String jobId) {
        return worker.job(jobId);
    }

    /** Manual apply workspace — does not submit to employer portals. */
    @PostMapping("/{jobId}/apply")
    public Map<String, Object> prepareApply(
            @PathVariable String jobId, @RequestBody(required = false) Map<String, Object> body) {
        return worker.prepareApply(jobId, body);
    }

    @PostMapping("/{jobId}/status")
    public Map<String, Object> updateStatus(
            @PathVariable String jobId, @RequestBody Map<String, Object> body) {
        return worker.updateJobStatus(jobId, body);
    }
}
