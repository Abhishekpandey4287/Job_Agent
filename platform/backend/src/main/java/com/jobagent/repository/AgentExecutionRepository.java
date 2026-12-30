package com.jobagent.repository;

import com.jobagent.entity.AgentExecution;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

public interface AgentExecutionRepository extends JpaRepository<AgentExecution, UUID> {
    List<AgentExecution> findByStatusIn(List<String> statuses);
    List<AgentExecution> findByAgentIdOrderByCreatedAtDesc(String agentId);
    List<AgentExecution> findAllByOrderByCreatedAtDesc();
    boolean existsByAgentIdAndStatusIn(String agentId, List<String> statuses);
}
