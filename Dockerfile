FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
# Playwright's bundled Node requires libatomic before dependency installation.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt && PLAYWRIGHT_BROWSERS_PATH=/ms-playwright playwright install --with-deps chromium && useradd --create-home app && mkdir -p /app/data && chown -R app:app /app/data /ms-playwright
COPY owe ./owe
COPY benchmarks ./benchmarks
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
USER app
EXPOSE 8000
CMD ["uvicorn","owe.api:app","--host","0.0.0.0","--port","8000"]
