package com.jobagent.controller;

import com.jobagent.entity.AgentExecution;
import com.jobagent.entity.ScheduledJob;
import com.jobagent.integration.python.WorkerClient;
import com.jobagent.repository.AgentExecutionRepository;
import com.jobagent.repository.ScheduledJobRepository;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/dashboard")
public class DashboardController {
    private final WorkerClient worker;
    private final AgentExecutionRepository executions;
    private final ScheduledJobRepository schedules;

    public DashboardController(
            WorkerClient worker,
            AgentExecutionRepository executions,
            ScheduledJobRepository schedules) {
        this.worker = worker;
        this.executions = executions;
        this.schedules = schedules;
    }

    @GetMapping("/stats")
    public Map<String, Object> stats() {
        Map<String, Object> out = new HashMap<>();
        try {
            out.putAll(worker.dashboardCounts());
        } catch (Exception e) {
            out.put("jobsTotal", 0);
            out.put("jobsToday", 0);
            out.put("error", e.getMessage());
        }
        List<AgentExecution> recent = executions.findAllByOrderByCreatedAtDesc();
        out.put("recentExecutions", recent.stream().limit(10).toList());
        out.put(
                "lastExecution",
                recent.isEmpty() ? null : recent.get(0));
        ScheduledJob morning = schedules.findByName("morning_full_pipeline").orElse(null);
        out.put("scheduler", morning);
        return out;
    }
}
