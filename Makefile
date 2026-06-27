.DEFAULT_GOAL := help
.PHONY: help install run up down restart logs ps shell build backup clean

help: ## Muestra esta ayuda
	@echo "Portal de Pacientes - comandos disponibles:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

# ---- local (sin Docker) ----
install: ## Instala dependencias (Flask) con pip
	pip install -r requirements.txt

run: ## Ejecuta la app localmente en http://localhost:5000
	python app.py

# ---- Docker ----
build: ## Construye la imagen de Docker
	docker compose build

up: ## Levanta el portal en Docker (segundo plano) en http://localhost:5000
	docker compose up -d --build
	@echo "Portal arriba en http://localhost:5000"

down: ## Detiene y elimina el contenedor
	docker compose down

restart: ## Reinicia el contenedor
	docker compose restart

logs: ## Muestra los logs del contenedor (Ctrl+C para salir)
	docker compose logs -f

ps: ## Estado del contenedor
	docker compose ps

shell: ## Abre una shell dentro del contenedor
	docker compose exec portal /bin/bash

# ---- utilidades ----
backup: ## Crea un respaldo con fecha de la base de datos
	cp pacientes.db pacientes_respaldo_$$(date +%Y%m%d_%H%M%S).db
	@echo "Respaldo creado."

clean: ## Borra archivos temporales de Python
	rm -rf __pycache__ *.pyc
