package ai.paymind.sdk;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

/**
 * Lightweight zero-dependency Java 11+ client for PayMind AI REST API.
 */
public class PayMindClient {
    private final String apiKey;
    private final String baseUrl;
    private final HttpClient http;

    public PayMindClient(String apiKey, String baseUrl) {
        this.apiKey = apiKey;
        this.baseUrl = baseUrl.replaceAll("/+$", "");
        this.http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .build();
    }

    public HttpResponse<String> trackPayment(
            String transactionId,
            String gateway,
            String status,
            double amount,
            String currency
    ) throws Exception {
        String body = String.format(
                "{\"external_transaction_id\":\"%s\",\"gateway\":\"%s\",\"internal_status\":\"%s\",\"gateway_status\":\"%s\",\"amount\":%.2f,\"currency\":\"%s\"}",
                transactionId, gateway, status, status, amount, currency
        );

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(baseUrl + "/api/v1/transactions"))
                .header("Content-Type", "application/json")
                .header("X-API-Key", apiKey)
                .timeout(Duration.ofSeconds(15))
                .POST(HttpRequest.BodyPublishers.ofString(body))
                .build();

        return http.send(request, HttpResponse.BodyHandlers.ofString());
    }
}
