.PHONY: up down test harness lint
up:
	docker compose up --build -d
down:
	docker compose down -v
test:
	python -m pytest -q
harness:
	python -m harness.run_all
lint:
	python -m compileall -q app
