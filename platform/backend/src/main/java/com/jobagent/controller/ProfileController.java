package com.jobagent.controller;

import com.jobagent.integration.python.WorkerClient;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/profiles")
public class ProfileController {
    private final WorkerClient worker;

    public ProfileController(WorkerClient worker) {
        this.worker = worker;
    }

    @GetMapping
    public List<Map<String, Object>> list() {
        return worker.profiles();
    }

    @PostMapping
    public Map<String, Object> create(@RequestBody Map<String, Object> body) {
        return worker.createProfile(body);
    }

    @PutMapping("/{folderName}")
    public Map<String, Object> update(@PathVariable String folderName, @RequestBody Map<String, Object> body) {
        return worker.updateProfile(folderName, body);
    }

    @DeleteMapping("/{folderName}")
    public Map<String, Object> delete(
            @PathVariable String folderName, @RequestParam(defaultValue = "false") boolean confirm) {
        if (!confirm) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "confirm=true required");
        }
        worker.deleteProfile(folderName, true);
        return Map.of("deleted", folderName);
    }
}
