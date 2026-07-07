.PHONY: help up down logs build ingest seed test lint

help:
	@echo "Targets:"
	@echo "  make up          # start db + backend + frontend (docker compose)"
	@echo "  make down        # stop everything"
	@echo "  make logs        # tail all logs"
	@echo "  make ingest V=/samples/foo.mp4   # index one video (path inside backend container)"
	@echo "  make seed        # index every *.mp4 in ./samples"
	@echo "  make test        # backend unit tests"

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

build:
	docker compose build

# Index a single video by path (path is resolved inside the backend container).
ingest:
	docker compose exec backend python -m ingestion.run $(V) --wait

# Index all sample videos mounted at /samples.
seed:
	docker compose exec backend sh -c 'python -m ingestion.run /samples/*.mp4 --wait'

test:
	cd backend && python -m pytest -q
