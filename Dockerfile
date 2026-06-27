# Portal de Registro de Pacientes Rescatados
FROM python:3.12-slim

WORKDIR /app

# dependencias primero (mejor cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# codigo
COPY app.py .

# la base de datos y las fotos se montan como volumenes (ver docker-compose.yml)
RUN mkdir -p /app/fotos

EXPOSE 5000

CMD ["python", "app.py"]
