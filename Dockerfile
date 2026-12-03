# QFA-LTL Verification Console: one-command demo image.
#   docker compose up        (or: docker build -t qfa-ltl . && docker run -p 8001:8001 qfa-ltl)
# Then open http://localhost:8001
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    QFA_DATA_DIR=/data

# graphviz renders automaton diagrams; build-essential is not needed (all wheels).
RUN apt-get update \
 && apt-get install -y --no-install-recommends graphviz \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-dev.txt pyproject.toml ./
RUN pip install -r requirements-dev.txt

COPY . .
RUN mkdir -p /data && useradd --create-home --uid 1000 qfa && chown -R qfa /data /app
USER qfa

EXPOSE 8001
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8001/api/v1/health').status==200 else 1)"

CMD ["python", "-m", "uvicorn", "webapp.app:app", "--host", "0.0.0.0", "--port", "8001"]
