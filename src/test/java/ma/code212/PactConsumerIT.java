package ma.code212;

import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.PactSpecVersion;
import au.com.dius.pact.core.model.annotations.Pact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "jenkins-result", pactVersion = PactSpecVersion.V3)
class PactConsumerIT {
    static final String SHA = "a".repeat(40);

    @Pact(consumer = "code212")
    public RequestResponsePact result(PactDslWithProvider builder) {
        return builder.uponReceiving("un résultat du build")
                .path("/build-result").method("GET").willRespondWith().status(200)
                .body(new PactDslJsonBody().stringMatcher("commit", "[a-f0-9]{40}", SHA)
                        .integerType("buildNumber", 42).booleanType("passed", true))
                .toPact();
    }

    @Test void readsAllFields(MockServer server) {
        assertEquals(new SubmissionApi.Build(SHA, 42, true), new BuildResultClient(server.getUrl()).fetch());
    }
}
