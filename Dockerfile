# Noesis — help desk and inventory. Two stages: build the CSS with Node, run with Python.

# ---- 1. Front-end assets (Tailwind CSS, the CodeMirror editor, HTMX, turndown) -------------------------------
FROM node:22-alpine AS assets
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
# Tailwind scans the templates, scripts and views for class names, so it needs the source.
COPY . .
RUN npm run build

# ---- 2. The app -----------------------------------------------------------------------
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    NOESIS_DATA_DIR=/data

# LibreOffice (without its windows) turns Word, Excel and PowerPoint files into PDFs for the in-app viewer
# (common/previews.py). The fonts stand in for Calibri, Cambria, Arial and Times, so pages keep their layout.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-writer-nogui libreoffice-calc-nogui libreoffice-impress-nogui \
      fonts-dejavu-core fonts-liberation2 fonts-crosextra-carlito fonts-crosextra-caladea \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
COPY --from=assets /src/static/build static/build
COPY --from=assets /src/static/vendor static/vendor

# Static files are collected at build time; SECRET_KEY is a throwaway just for this step.
RUN NOESIS_SECRET_KEY=build-only python manage.py collectstatic --noinput -v 0 \
 && useradd --system --uid 1000 --home /app noesis \
 && mkdir -p /data && chown noesis:noesis /data \
 && chmod +x docker/entrypoint.sh

USER noesis
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz').status==200 else 1)"
ENTRYPOINT ["docker/entrypoint.sh"]
# A long timeout: the first preview of a big presentation can take a while (common/previews.py).
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "150", "--access-logfile", "-"]
