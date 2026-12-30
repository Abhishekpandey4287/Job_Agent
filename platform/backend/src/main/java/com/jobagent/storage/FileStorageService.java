package com.jobagent.storage;

import java.io.IOException;
import java.nio.file.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.core.io.UrlResource;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

@Service
public class FileStorageService {
    private static final Set<String> ALLOWED_EXT = Set.of(
            ".json", ".tex", ".pdf", ".xlsx", ".md", ".txt");
    private static final long MAX_BYTES = 10L * 1024 * 1024;

    private final Path dataDir;
    private final Path outputDir;

    public FileStorageService(
            @Value("${jobagent.storage.data-dir}") String dataDir,
            @Value("${jobagent.storage.output-dir}") String outputDir) {
        this.dataDir = Path.of(dataDir).toAbsolutePath().normalize();
        this.outputDir = Path.of(outputDir).toAbsolutePath().normalize();
    }

    public List<Map<String, Object>> list(String relative) throws IOException {
        Path root = resolveAllowlisted(relative);
        if (!Files.exists(root)) {
            return List.of();
        }
        List<Map<String, Object>> items = new ArrayList<>();
        try (DirectoryStream<Path> stream = Files.newDirectoryStream(root)) {
            for (Path p : stream) {
                items.add(Map.of(
                        "name", p.getFileName().toString(),
                        "directory", Files.isDirectory(p),
                        "size", Files.isDirectory(p) ? 0L : Files.size(p),
                        "path", relativizePublic(p)));
            }
        }
        return items;
    }

    public Resource download(String relative) throws IOException {
        Path path = resolveAllowlisted(relative);
        if (!Files.isRegularFile(path)) {
            throw new NoSuchFileException(relative);
        }
        // Refuse symlinks that escape allowlisted roots
        Path real = path.toRealPath();
        assertUnderAllowlist(real);
        return new UrlResource(real.toUri());
    }

    public String upload(String relativeDir, MultipartFile file) throws IOException {
        if (file == null || file.isEmpty()) {
            throw new IllegalArgumentException("Empty file rejected");
        }
        if (file.getSize() > MAX_BYTES) {
            throw new IllegalArgumentException("File too large (max 10MB)");
        }
        Path dir = resolveAllowlisted(relativeDir);
        Files.createDirectories(dir);
        String name = sanitizeFilename(file.getOriginalFilename());
        String lower = name.toLowerCase(Locale.ROOT);
        int dot = lower.lastIndexOf('.');
        String ext = dot >= 0 ? lower.substring(dot) : "";
        if (!ALLOWED_EXT.contains(ext)) {
            throw new IllegalArgumentException("Unsupported file type");
        }
        if (lower.contains(".tex.") && !lower.endsWith(".tex")) {
            throw new IllegalArgumentException("Suspicious double extension");
        }
        Path target = dir.resolve(name).normalize();
        if (!target.startsWith(dir)) {
            throw new SecurityException("Path traversal blocked");
        }
        if (".json".equals(ext)) {
            String text = new String(file.getBytes());
            if (text.isBlank()) {
                throw new IllegalArgumentException("Empty JSON rejected");
            }
            // Light validation — full schema checked by Python profile upload path
            if (!(text.trim().startsWith("{") || text.trim().startsWith("["))) {
                throw new IllegalArgumentException("JSON must be an object or array");
            }
        }
        if (".tex".equals(ext)) {
            String text = new String(file.getBytes());
            String low = text.toLowerCase(Locale.ROOT);
            if (low.contains("\\write18")
                    || low.contains("\\shellescape")
                    || low.contains("\\input{|")
                    || low.contains("\\immediate\\write18")) {
                throw new IllegalArgumentException("TeX contains disallowed shell constructs");
            }
        }
        Files.copy(file.getInputStream(), target, StandardCopyOption.REPLACE_EXISTING);
        return relativizePublic(target);
    }

    private String sanitizeFilename(String original) {
        if (original == null || original.isBlank() || original.contains("\0")) {
            throw new IllegalArgumentException("Invalid filename");
        }
        String name = Path.of(original).getFileName().toString();
        if (name.isBlank() || ".".equals(name) || "..".equals(name) || name.contains("..")) {
            throw new IllegalArgumentException("Invalid filename");
        }
        return name;
    }

    private void assertUnderAllowlist(Path real) {
        Path resumeRoot = dataDir.resolve("resume").normalize();
        if (!(real.startsWith(outputDir) || real.startsWith(resumeRoot))) {
            throw new SecurityException("Path not allowlisted");
        }
    }

    Path resolveAllowlisted(String relative) {
        if (relative != null && relative.contains("\0")) {
            throw new SecurityException("Path traversal blocked");
        }
        String rel = relative == null ? "" : relative.replace("\\", "/");
        while (rel.startsWith("/")) {
            rel = rel.substring(1);
        }
        if (rel.contains("..")) {
            throw new SecurityException("Path traversal blocked");
        }
        Path candidate;
        if (rel.isEmpty() || rel.equals("output") || rel.startsWith("output/")) {
            String sub = rel.startsWith("output/")
                    ? rel.substring("output/".length())
                    : (rel.equals("output") ? "" : rel);
            candidate = outputDir.resolve(sub).normalize();
            if (!candidate.startsWith(outputDir)) {
                throw new SecurityException("Path traversal blocked");
            }
            return candidate;
        }
        if (rel.equals("data/resume") || rel.startsWith("data/resume/") || rel.startsWith("resume/")) {
            Path resumeRoot = dataDir.resolve("resume").normalize();
            String sub = rel.startsWith("data/resume/")
                    ? rel.substring("data/resume/".length())
                    : rel.startsWith("resume/") ? rel.substring("resume/".length()) : "";
            candidate = resumeRoot.resolve(sub).normalize();
            if (!candidate.startsWith(resumeRoot)) {
                throw new SecurityException("Path traversal blocked");
            }
            return candidate;
        }
        // Explicitly block SQLite and other data paths
        if (rel.startsWith("data/") || rel.contains("job_agent.db")) {
            throw new SecurityException("Path not allowlisted: " + relative);
        }
        throw new SecurityException("Path not allowlisted: " + relative);
    }

    private String relativizePublic(Path absolute) {
        if (absolute.startsWith(outputDir)) {
            return "output/" + outputDir.relativize(absolute);
        }
        Path resumeRoot = dataDir.resolve("resume");
        if (absolute.startsWith(resumeRoot)) {
            return "data/resume/" + resumeRoot.relativize(absolute);
        }
        return absolute.toString();
    }
}
