package com.jobagent.storage;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FileStorageServiceTest {
    @TempDir Path temp;
    FileStorageService storage;
    Path data;
    Path output;

    @BeforeEach
    void setUp() throws Exception {
        data = temp.resolve("data");
        output = temp.resolve("output");
        Files.createDirectories(data.resolve("resume/profiles"));
        Files.createDirectories(output);
        storage = new FileStorageService(data.toString(), output.toString());
    }

    @Test
    void blocksPathTraversal() {
        assertThrows(SecurityException.class, () -> storage.resolveAllowlisted("output/../../etc/passwd"));
        assertThrows(SecurityException.class, () -> storage.resolveAllowlisted("data/job_agent.db"));
        assertThrows(SecurityException.class, () -> storage.resolveAllowlisted("../secret"));
    }

    @Test
    void allowsOutputListing() throws Exception {
        Files.writeString(output.resolve("a.txt"), "x");
        var items = storage.list("output");
        assertTrue(items.stream().anyMatch(m -> "a.txt".equals(m.get("name"))));
    }
}
