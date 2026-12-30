package com.jobagent.controller;

import com.jobagent.storage.FileStorageService;
import java.util.List;
import java.util.Map;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/files")
public class FileController {
    private final FileStorageService storage;

    public FileController(FileStorageService storage) {
        this.storage = storage;
    }

    @GetMapping
    public List<Map<String, Object>> list(@RequestParam(defaultValue = "output") String path)
            throws Exception {
        return storage.list(path);
    }

    @GetMapping("/download")
    public ResponseEntity<Resource> download(@RequestParam String path) throws Exception {
        Resource resource = storage.download(path);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        "attachment; filename=\"" + resource.getFilename() + "\"")
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(resource);
    }

    @PostMapping("/upload")
    public Map<String, Object> upload(
            @RequestParam String path, @RequestParam("file") MultipartFile file) throws Exception {
        String saved = storage.upload(path, file);
        return Map.of("path", saved);
    }
}
