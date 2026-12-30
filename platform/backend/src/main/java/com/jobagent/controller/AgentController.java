package com.jobagent.controller;

import com.jobagent.entity.AgentExecution;
import com.jobagent.integration.python.WorkerClient;
import com.jobagent.service.ExecutionService;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
public class AgentController {
    private final ExecutionService executions;
    private final WorkerClient worker;

    public AgentController(ExecutionService executions, WorkerClient worker) {
        this.executions = executions;
        this.worker = worker;
    }

    @GetMapping("/agents")
    public List<Map<String, Object>> agents() {
        return worker.listAgents();
    }

    @PostMapping("/agents/{agentId}/start")
    public AgentExecution start(@PathVariable String agentId) {
        try {
            return executions.start(agentId);
        } catch (IllegalStateException e) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, e.getMessage());
        }
    }

    @GetMapping("/executions")
    public List<AgentExecution> history() {
        return executions.history();
    }

    @GetMapping("/executions/{id}")
    public AgentExecution get(@PathVariable UUID id) {
        return executions.get(id);
    }

    @GetMapping("/executions/{id}/logs")
    public String logs(@PathVariable UUID id) {
        return executions.logs(id);
    }

    @PostMapping("/executions/{id}/cancel")
    public AgentExecution cancel(@PathVariable UUID id) {
        return executions.cancel(id);
    }
}
