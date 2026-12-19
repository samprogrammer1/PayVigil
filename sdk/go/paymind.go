package paymind

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
	"time"
)

type Client struct {
	APIKey  string
	BaseURL string
	HTTP    *http.Client
}

type TrackPaymentInput struct {
	TransactionID string  `json:"external_transaction_id"`
	Gateway       string  `json:"gateway"`
	Status        string  `json:"internal_status"`
	GatewayStatus string  `json:"gateway_status"`
	Amount        float64 `json:"amount"`
	Currency      string  `json:"currency"`
}

func NewClient(apiKey, baseURL string) *Client {
	return &Client{
		APIKey:  apiKey,
		BaseURL: strings.TrimRight(baseURL, "/"),
		HTTP:    &http.Client{Timeout: 15 * time.Second},
	}
}

func (c *Client) TrackPayment(input TrackPaymentInput) (*http.Response, error) {
	if input.GatewayStatus == "" {
		input.GatewayStatus = input.Status
	}
	payload, err := json.Marshal(input)
	if err != nil {
		return nil, err
	}
	req, err := http.NewRequest("POST", fmt.Sprintf("%s/api/v1/transactions", c.BaseURL), bytes.NewReader(payload))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-API-Key", c.APIKey)
	return c.HTTP.Do(req)
}
