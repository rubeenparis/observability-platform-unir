.DEFAULT_GOAL := up
.PHONY: up stop

up:
	docker compose up -d

view-logs:
	$(if $(strip $(SERVICE)),,$(error Uso: make view-logs <service>))
	docker compose logs -f -- "$(SERVICE)"

down:
	docker compose down
