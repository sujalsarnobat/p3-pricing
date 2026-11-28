.PHONY: up down test harness lint
up:
	docker compose up --build -d
down:
	docker compose down -v
test:
	python -m pytest -q
harness:
	python harness/run_all.py
lint:
	python -m compileall -q app
