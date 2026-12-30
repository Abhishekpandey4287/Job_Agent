package com.jobagent.repository;

import com.jobagent.entity.ScheduledJob;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ScheduledJobRepository extends JpaRepository<ScheduledJob, Long> {
    Optional<ScheduledJob> findByName(String name);
}
