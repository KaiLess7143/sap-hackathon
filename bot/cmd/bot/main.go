// Command bot is the skeleton entrypoint for our SpiceRush bot: it connects,
// identifies the team and logs every event from the SSE stream. The actual
// auction/supply/pricing strategy lives in separate modules (see PLAN.md).
package main

import (
	"context"
	"flag"
	"log"
	"os/signal"
	"syscall"

	"github.com/KaiLess7143/sap-hackathon/bot/internal/client"
)

func main() {
	server := flag.String("server", "http://localhost:8080", "SpiceRush server base URL")
	apiKey := flag.String("api-key", "", "team API key (required)")
	flag.Parse()

	if *apiKey == "" {
		log.Fatal("missing required -api-key")
	}

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()

	c := client.New(*server, *apiKey)

	team, err := c.TeamInfo(ctx)
	if err != nil {
		log.Fatalf("teams/me: %v", err)
	}
	log.Printf("connected as team %q (id=%d, cash=%.2f)", team.Name, team.ID, team.Cash)

	events, err := c.Stream(ctx)
	if err != nil {
		log.Fatalf("stream: %v", err)
	}

	for ev := range events {
		log.Printf("[event] %s: %s", ev.Type, string(ev.Raw))
	}
}
