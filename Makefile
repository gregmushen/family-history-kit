# Convenience targets for working on the kit itself.
.PHONY: install test check check-live cli cli-test sample clean

install:         ## put fhk on your PATH and build the exporter
	bash ./install.sh


test:            ## run the end-to-end tests on the fictional sample tree
	python3 -m unittest discover tests -v

check:           ## the full end-to-end test (sandboxed; no FamilySearch account needed)
	bash tests/e2e.sh

check-live:      ## the same, plus signing in and a small real sync (you must be signed in in your browser)
	bash tests/e2e.sh --live

cli:             ## build the FamilySearch exporter into bin/
	cd cli && GOTOOLCHAIN=auto go build -o ../bin/familysearch-pp-cli ./cmd/familysearch-pp-cli

cli-test:
	cd cli && GOTOOLCHAIN=auto go test ./...

sample:          ## make a demo project from the sample tree in ./sample (try: make sample && cd sample && ../fhk serve)
	./fhk init sample --title "The Lockridge Family History"
	python3 tests/sample_tree.py sample/data/data.db
	cd sample && ../fhk research init && ../fhk build && ../fhk candidates

clean:
	rm -rf bin sample .tools
