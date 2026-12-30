package com.jobagent.integration.python;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class WorkerClient {
    private final RestClient client;

    public WorkerClient(
            @Value("${jobagent.worker.base-url}") String baseUrl,
            @Value("${jobagent.worker.shared-secret}") String secret) {
        // HttpURLConnection — avoid JDK HttpClient h2c Upgrade that uvicorn rejects
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(10_000);
        requestFactory.setReadTimeout(120_000);
        this.client = RestClient.builder()
                .baseUrl(baseUrl)
                .requestFactory(requestFactory)
                .defaultHeader("X-Worker-Token", secret)
                .build();
    }

    public Map<String, Object> health() {
        return client.get().uri("/health").retrieve().body(new ParameterizedTypeReference<>() {});
    }

    public boolean isHealthy() {
        try {
            Map<String, Object> h = health();
            return Boolean.TRUE.equals(h.get("ok"));
        } catch (Exception e) {
            return false;
        }
    }

    public List<Map<String, Object>> listAgents() {
        return client.get().uri("/agents").retrieve().body(new ParameterizedTypeReference<>() {});
    }

    public Map<String, Object> start(String agentId, UUID executionId) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("agentId", agentId);
        payload.put("executionId", executionId.toString());
        payload.put("args", Map.of());
        return client.post()
                .uri("/executions")
                .contentType(MediaType.APPLICATION_JSON)
                .body(payload)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public Map<String, Object> getExecution(UUID executionId) {
        return client.get()
                .uri("/executions/{id}", executionId)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public String logs(UUID executionId) {
        return client.get()
                .uri("/executions/{id}/logs", executionId)
                .retrieve()
                .body(String.class);
    }

    public Map<String, Object> cancel(UUID executionId) {
        return client.post()
                .uri("/executions/{id}/cancel", executionId)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public List<Map<String, Object>> jobs(Map<String, String> query) {
        return client.get()
                .uri(uriBuilder -> {
                    var b = uriBuilder.path("/jobs");
                    query.forEach(b::queryParam);
                    return b.build();
                })
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public Map<String, Object> job(String jobId) {
        return client.get().uri("/jobs/{id}", jobId).retrieve().body(new ParameterizedTypeReference<>() {});
    }

    public Map<String, Object> prepareApply(String jobId, Map<String, Object> body) {
        return client.post()
                .uri("/jobs/{id}/apply", jobId)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body == null ? Map.of() : body)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public Map<String, Object> updateJobStatus(String jobId, Map<String, Object> body) {
        return client.post()
                .uri("/jobs/{id}/status", jobId)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body == null ? Map.of() : body)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public Map<String, Object> dashboardCounts() {
        return client.get()
                .uri("/dashboard/counts")
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public List<Map<String, Object>> profiles() {
        return client.get().uri("/profiles").retrieve().body(new ParameterizedTypeReference<>() {});
    }

    public Map<String, Object> createProfile(Map<String, Object> body) {
        return client.post()
                .uri("/profiles")
                .contentType(MediaType.APPLICATION_JSON)
                .body(body)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public Map<String, Object> updateProfile(String folder, Map<String, Object> body) {
        return client.put()
                .uri("/profiles/{folder}", folder)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body)
                .retrieve()
                .body(new ParameterizedTypeReference<>() {});
    }

    public void deleteProfile(String folder, boolean confirm) {
        client.delete()
                .uri(uriBuilder -> uriBuilder
                        .path("/profiles/{folder}")
                        .queryParam("confirm", confirm)
                        .build(folder))
                .retrieve()
                .toBodilessEntity();
    }
}
