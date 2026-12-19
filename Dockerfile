# Build from the backend directory with the prebuilt course frontend as a named context.
FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 fonts-noto-cjk && rm -rf /var/lib/apt/lists/*
COPY requirements-tooling.txt requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt && useradd --create-home demo
COPY config.py ./
COPY core/ core/
COPY attacks/ attacks/
COPY metrics/ metrics/
COPY experiments/__init__.py experiments/temporal_decoder.py experiments/transcode.py experiments/extract_crop.py experiments/
COPY webapp/ webapp/
COPY --from=frontend / /app/site/
USER demo
EXPOSE 8765
ENTRYPOINT ["python","-m","webapp","--host","0.0.0.0","--frontend","/app/site"]
