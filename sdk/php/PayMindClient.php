<?php

namespace PayMind;

class PayMindClient
{
    private string $apiKey;
    private string $baseUrl;

    public function __construct(string $apiKey, string $baseUrl = 'http://localhost:8000')
    {
        $this->apiKey = $apiKey;
        $this->baseUrl = rtrim($baseUrl, '/');
    }

    public function trackPayment(
        string $transactionId,
        string $gateway,
        string $status,
        float $amount,
        string $currency = 'INR'
    ): array {
        $payload = json_encode([
            'external_transaction_id' => $transactionId,
            'gateway' => $gateway,
            'internal_status' => $status,
            'gateway_status' => $status,
            'amount' => $amount,
            'currency' => $currency,
        ]);

        $ch = curl_init($this->baseUrl . '/api/v1/transactions');
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => $payload,
            CURLOPT_HTTPHEADER => [
                'Content-Type: application/json',
                'X-API-Key: ' . $this->apiKey,
            ],
            CURLOPT_TIMEOUT => 15,
        ]);

        $response = curl_exec($ch);
        $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        return ['status' => $httpCode, 'body' => json_decode((string) $response, true)];
    }
}
