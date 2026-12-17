.PHONY: build test lint install clean

BIN_EXT := $(if $(filter windows,$(shell go env GOOS)),.exe,)

build:
	go build -o bin/familysearch-pp-cli$(BIN_EXT) ./cmd/familysearch-pp-cli

test:
	go test ./...

lint:
	golangci-lint run

install:
	go install ./cmd/familysearch-pp-cli

clean:
	rm -rf bin/

build-mcp:
	go build -o bin/familysearch-pp-mcp$(BIN_EXT) ./cmd/familysearch-pp-mcp

install-mcp:
	go install ./cmd/familysearch-pp-mcp

build-all: build build-mcp
