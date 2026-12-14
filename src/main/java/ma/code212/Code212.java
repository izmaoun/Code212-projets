package ma.code212;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.actuate.health.HealthEndpoint;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class Code212 {
    private final HealthEndpoint health;
    private final long delay;

    Code212(HealthEndpoint health, @Value("${code212.delay-ms}") long delay) {
        this.health = health;
        this.delay = delay;
    }

    public static void main(String[] args) {
        SpringApplication.run(Code212.class, args);
    }

    @GetMapping("/health")
    ResponseEntity<?> health() {
        var result = health.health();
        String status = result.getStatus().getCode();
        return ResponseEntity.status("UP".equals(status) ? 200 : 503).body(java.util.Map.of("status", status));
    }

    @GetMapping("/probe")
    java.util.Map<String, String> probe() throws InterruptedException {
        Thread.sleep(delay);
        return java.util.Map.of("status", "UP");
    }
}
