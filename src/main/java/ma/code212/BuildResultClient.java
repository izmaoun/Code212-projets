package ma.code212;

import org.springframework.web.client.RestClient;

class BuildResultClient {
    private final RestClient client;

    BuildResultClient(String providerUrl) {
        client = RestClient.builder().baseUrl(providerUrl).build();
    }

    SubmissionApi.Build fetch() {
        return client.get().uri("/build-result").retrieve().body(SubmissionApi.Build.class);
    }
}
