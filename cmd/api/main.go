package main

import (
	"log"
	"os"
	"os/signal"
	"syscall"

	"ssd-his-reconciliation-tool/src/api"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = ":8080"
	}

	server := api.NewServer(port)

	// Handle graceful shutdown
	sigChan := make(chan os.Signal, 1)
	signal.Notify(sigChan, syscall.SIGINT, syscall.SIGTERM)

	go func() {
		<-sigChan
		log.Println("Received shutdown signal")
		if err := server.Stop(); err != nil {
			log.Printf("Error stopping server: %v", err)
		}
	}()

	log.Printf("Starting SSD-HIS Reconciliation API server on %s", port)
	if err := server.Start(); err != nil {
		log.Fatalf("Server error: %v", err)
	}
}