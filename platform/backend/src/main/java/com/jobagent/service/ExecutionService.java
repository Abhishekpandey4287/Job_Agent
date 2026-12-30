package com.jobagent.service;

import com.jobagent.entity.AgentExecution;
import com.jobagent.integration.python.WorkerClient;
import com.jobagent.repository.AgentExecutionRepository;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ExecutionService {
    private static final List<String> ACTIVE = List.of("QUEUED", "RUNNING");

    private final AgentExecutionRepository repo;
    private final WorkerClient worker;
    private final long staleSeconds;
    private final long timeoutMinutes;

    public ExecutionService(
            AgentExecutionRepository repo,
            WorkerClient worker,
            @Value("${jobagent.worker.heartbeat-stale-seconds}") long staleSeconds,
            @Value("${jobagent.worker.execution-timeout-minutes}") long timeoutMinutes) {
        this.repo = repo;
        this.worker = worker;
        this.staleSeconds = staleSeconds;
        this.timeoutMinutes = timeoutMinutes;
    }

    @Transactional
    public AgentExecution start(String agentId) {
        if (repo.existsByAgentIdAndStatusIn(agentId, ACTIVE)) {
            throw new IllegalStateException("Agent already running: " + agentId);
        }
        if (!worker.isHealthy()) {
            throw new IllegalStateException("Python worker unhealthy");
        }
        UUID id = UUID.randomUUID();
        AgentExecution exe = new AgentExecution();
        exe.setId(id);
        exe.setAgentId(agentId);
        exe.setStatus("QUEUED");
        exe.setCreatedAt(Instant.now());
        exe.setUpdatedAt(Instant.now());
        repo.save(exe);

        Map<String, Object> remote = worker.start(agentId, id);
        applyRemote(exe, remote);
        return repo.save(exe);
    }

    @Transactional
    public AgentExecution recordSkipped(String agentId, String reason) {
        AgentExecution exe = new AgentExecution();
        exe.setId(UUID.randomUUID());
        exe.setAgentId(agentId);
        exe.setStatus("SKIPPED");
        exe.setSkipReason(reason);
        exe.setErrorMessage(reason);
        exe.setStartedAt(Instant.now());
        exe.setEndedAt(Instant.now());
        exe.setCreatedAt(Instant.now());
        exe.setUpdatedAt(Instant.now());
        return repo.save(exe);
    }

    public AgentExecution get(UUID id) {
        AgentExecution exe = repo.findById(id).orElseThrow();
        sync(exe);
        return exe;
    }

    public List<AgentExecution> history() {
        return repo.findAllByOrderByCreatedAtDesc();
    }

    @Transactional
    public AgentExecution cancel(UUID id) {
        AgentExecution exe = repo.findById(id).orElseThrow();
        Map<String, Object> remote = worker.cancel(id);
        applyRemote(exe, remote);
        return repo.save(exe);
    }

    public String logs(UUID id) {
        return worker.logs(id);
    }

    @Transactional
    public void reconcileActive() {
        Instant now = Instant.now();
        for (AgentExecution exe : repo.findByStatusIn(ACTIVE)) {
            try {
                Map<String, Object> remote = worker.getExecution(exe.getId());
                applyRemote(exe, remote);
            } catch (Exception e) {
                Instant hb = exe.getHeartbeatAt() != null ? exe.getHeartbeatAt() : exe.getUpdatedAt();
                if (hb != null && Duration.between(hb, now).getSeconds() > staleSeconds) {
                    exe.setStatus("INTERRUPTED");
                    exe.setErrorMessage("Worker heartbeat lost / unreachable");
                    exe.setEndedAt(now);
                }
            }
            if ("RUNNING".equals(exe.getStatus()) && exe.getStartedAt() != null) {
                if (Duration.between(exe.getStartedAt(), now).toMinutes() > timeoutMinutes) {
                    try {
                        worker.cancel(exe.getId());
                    } catch (Exception ignored) {
                    }
                    exe.setStatus("TIMED_OUT");
                    exe.setErrorMessage("Exceeded execution timeout");
                    exe.setEndedAt(now);
                }
            }
            exe.setUpdatedAt(now);
            repo.save(exe);
        }
    }

    private void sync(AgentExecution exe) {
        if (!ACTIVE.contains(exe.getStatus())) {
            return;
        }
        try {
            Map<String, Object> remote = worker.getExecution(exe.getId());
            applyRemote(exe, remote);
            exe.setUpdatedAt(Instant.now());
            repo.save(exe);
        } catch (Exception ignored) {
            // leave local state; reconciler will mark interrupted if stale
        }
    }

    private void applyRemote(AgentExecution exe, Map<String, Object> remote) {
        if (remote == null) {
            return;
        }
        if (remote.get("status") != null) {
            exe.setStatus(String.valueOf(remote.get("status")));
        }
        if (remote.get("workerId") != null) {
            exe.setWorkerId(String.valueOf(remote.get("workerId")));
        }
        if (remote.get("logPath") != null) {
            exe.setLogPath(String.valueOf(remote.get("logPath")));
        }
        if (remote.get("errorMessage") != null) {
            exe.setErrorMessage(String.valueOf(remote.get("errorMessage")));
        }
        if (remote.get("durationMs") instanceof Number n) {
            exe.setDurationMs(n.longValue());
        }
        exe.setStartedAt(parseInstant(remote.get("startedAt")));
        exe.setEndedAt(parseInstant(remote.get("endedAt")));
        exe.setHeartbeatAt(parseInstant(remote.get("heartbeatAt")));
        exe.setUpdatedAt(Instant.now());
    }

    private Instant parseInstant(Object value) {
        if (value == null) {
            return null;
        }
        try {
            return Instant.parse(String.valueOf(value));
        } catch (Exception e) {
            return null;
        }
    }
}
