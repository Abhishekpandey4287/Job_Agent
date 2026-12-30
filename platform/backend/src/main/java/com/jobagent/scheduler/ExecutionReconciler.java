package com.jobagent.scheduler;

import com.jobagent.service.ExecutionService;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ExecutionReconciler {
    private final ExecutionService executions;

    public ExecutionReconciler(ExecutionService executions) {
        this.executions = executions;
    }

    @Scheduled(fixedDelayString = "30000")
    public void reconcile() {
        executions.reconcileActive();
    }
}
