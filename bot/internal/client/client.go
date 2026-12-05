// Package client is a minimal REST + SSE client for the SpiceRush game server.
package client

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
)

type Client struct {
	BaseURL string
	APIKey  string
	HTTP    *http.Client
}

func New(baseURL, apiKey string) *Client {
	return &Client{
		BaseURL: baseURL,
		APIKey:  apiKey,
		HTTP:    &http.Client{},
	}
}

func (c *Client) do(ctx context.Context, method, path string, body any, out any) error {
	var reader io.Reader
	if body != nil {
		b, err := json.Marshal(body)
		if err != nil {
			return fmt.Errorf("marshal request: %w", err)
		}
		reader = bytes.NewReader(b)
	}

	req, err := http.NewRequestWithContext(ctx, method, c.BaseURL+path, reader)
	if err != nil {
		return fmt.Errorf("build request: %w", err)
	}
	req.Header.Set("X-Api-Key", c.APIKey)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}

	resp, err := c.HTTP.Do(req)
	if err != nil {
		return fmt.Errorf("%s %s: %w", method, path, err)
	}
	defer resp.Body.Close()

	respBody, err := io.ReadAll(resp.Body)
	if err != nil {
		return fmt.Errorf("read response: %w", err)
	}

	if resp.StatusCode >= 300 {
		return fmt.Errorf("%s %s: status %d: %s", method, path, resp.StatusCode, string(respBody))
	}

	if out != nil && len(respBody) > 0 {
		if err := json.Unmarshal(respBody, out); err != nil {
			return fmt.Errorf("decode response: %w", err)
		}
	}
	return nil
}

func (c *Client) TeamInfo(ctx context.Context) (*TeamInfo, error) {
	var out TeamInfo
	if err := c.do(ctx, http.MethodGet, "/teams/me", nil, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

func (c *Client) GameState(ctx context.Context) (*GameState, error) {
	var out GameState
	if err := c.do(ctx, http.MethodGet, "/game/state", nil, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

func (c *Client) Suppliers(ctx context.Context) ([]Supplier, error) {
	var out []Supplier
	if err := c.do(ctx, http.MethodGet, "/suppliers", nil, &out); err != nil {
		return nil, err
	}
	return out, nil
}

func (c *Client) Store(ctx context.Context, storeID int64) (*Store, error) {
	var out Store
	if err := c.do(ctx, http.MethodGet, fmt.Sprintf("/stores/%d", storeID), nil, &out); err != nil {
		return nil, err
	}
	return &out, nil
}

func (c *Client) Bid(ctx context.Context, req BidRequest) error {
	return c.do(ctx, http.MethodPost, "/auction/bid", req, nil)
}

func (c *Client) SignContract(ctx context.Context, req ContractRequest) error {
	return c.do(ctx, http.MethodPost, "/contracts", req, nil)
}

func (c *Client) CancelContract(ctx context.Context, contractID int64) error {
	return c.do(ctx, http.MethodDelete, fmt.Sprintf("/contracts/%d", contractID), nil, nil)
}

func (c *Client) SetPricing(ctx context.Context, storeID int64, req PricingRequest) error {
	return c.do(ctx, http.MethodPut, fmt.Sprintf("/stores/%d/pricing", storeID), req, nil)
}

func (c *Client) Leaderboard(ctx context.Context) ([]LeaderboardEntry, error) {
	var out []LeaderboardEntry
	if err := c.do(ctx, http.MethodGet, "/leaderboard", nil, &out); err != nil {
		return nil, err
	}
	return out, nil
}
