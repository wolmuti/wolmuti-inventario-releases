FROM python:3.12-slim
# LibreOffice (solo Writer, senza interfaccia) serve per creare i PDF
RUN apt-get update && apt-get install -y --no-install-recommends \
      libreoffice-writer-nogui fonts-liberation fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DATA_DIR=/dati PORT=8080 IN_DOCKER=1 PYTHONUNBUFFERED=1
VOLUME /dati
EXPOSE 8080
CMD ["python", "app.py"]
