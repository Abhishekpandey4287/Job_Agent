package com.jobagent.scheduler;

import com.jobagent.entity.AgentExecution;
import com.jobagent.entity.ScheduledJob;
import com.jobagent.integration.python.WorkerClient;
import com.jobagent.repository.ScheduledJobRepository;
import com.jobagent.service.ExecutionService;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class MorningScheduler {
    private static final Logger log = LoggerFactory.getLogger(MorningScheduler.class);

    private final ExecutionService executions;
    private final WorkerClient worker;
    private final ScheduledJobRepository schedules;
    private final boolean enabledFlag;
    private final Path dataDir;
    private final Path outputDir;

    public MorningScheduler(
            ExecutionService executions,
            WorkerClient worker,
            ScheduledJobRepository schedules,
            @Value("${jobagent.scheduler.enabled:true}") boolean enabledFlag,
            @Value("${jobagent.storage.data-dir}") String dataDir,
            @Value("${jobagent.storage.output-dir}") String outputDir) {
        this.executions = executions;
        this.worker = worker;
        this.schedules = schedules;
        this.enabledFlag = enabledFlag;
        this.dataDir = Path.of(dataDir);
        this.outputDir = Path.of(outputDir);
    }

    @Scheduled(cron = "0 45 7 * * *", zone = "Asia/Kolkata")
    public void runMorningPipeline() {
        ScheduledJob job = schedules.findByName("morning_full_pipeline").orElse(null);
        if (!enabledFlag || job == null || !job.isEnabled()) {
            log.info("Morning schedule disabled — skipping");
            return;
        }
        if (!Files.isDirectory(dataDir) || !Files.isDirectory(outputDir)) {
            AgentExecution skipped =
                    executions.recordSkipped("full_pipeline", "Persistent storage directories missing");
            job.setLastExecutionId(skipped.getId());
            job.setUpdatedAt(Instant.now());
            schedules.save(job);
            log.error("Morning skipped: storage missing");
            return;
        }
        if (!worker.isHealthy()) {
            AgentExecution skipped =
                    executions.recordSkipped("full_pipeline", "Python worker unavailable");
            job.setLastExecutionId(skipped.getId());
            job.setUpdatedAt(Instant.now());
            schedules.save(job);
            log.error("Morning skipped: worker unhealthy");
            return;
        }
        try {
            AgentExecution exe = executions.start("full_pipeline");
            job.setLastExecutionId(exe.getId());
            job.setUpdatedAt(Instant.now());
            schedules.save(job);
            log.info("Morning full_pipeline started executionId={}", exe.getId());
        } catch (IllegalStateException e) {
            AgentExecution skipped = executions.recordSkipped("full_pipeline", e.getMessage());
            job.setLastExecutionId(skipped.getId());
            job.setUpdatedAt(Instant.now());
            schedules.save(job);
            log.warn("Morning skipped: {}", e.getMessage());
        }
    }
}
