package ma.code212;

import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.extension.ExtendWith;

@Provider("jenkins-result")
@PactFolder("target/pacts")
class PactProviderIT {
    private HttpServer server;

    @BeforeEach void start(PactVerificationContext context) throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/build-result", request -> {
            var result = ("{\"commit\":\"" + PactConsumerIT.SHA + "\",\"buildNumber\":42,\"passed\":true}")
                    .getBytes(StandardCharsets.UTF_8);
            request.getResponseHeaders().set("Content-Type", "application/json");
            request.sendResponseHeaders(200, result.length);
            try (var output = request.getResponseBody()) {
                output.write(result);
            }
        });
        server.start();
        context.setTarget(new HttpTestTarget("127.0.0.1", server.getAddress().getPort()));
    }

    @AfterEach void stop() {
        if (server != null) server.stop(0);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifies(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
