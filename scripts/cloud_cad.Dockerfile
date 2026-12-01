# Native CPU CadQuery boundary tested on existing Linux; no GPU dependencies.
FROM python:3.11.11-slim-bookworm@sha256:081075da77b2b55c23c088251026fb69a7b2bf92471e491ff5fd75c192fd38e5 AS cadquery_252
LABEL org.photogrammetry.goal54.role=cadquery-runtime
ENV PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 HOME=/tmp
RUN pip install --no-cache-dir --only-binary=:all: cadquery==2.5.2 cadquery-ocp==7.7.2
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 && rm -rf /var/lib/apt/lists/*

# The CAD-Recode author's Dockerfile pins this exact CadQuery commit.
# Actual validation used this native no-deps install over the same 2.5.2 layers.
FROM cadquery_252 AS cadquery_author
RUN pip install --no-cache-dir --no-deps --force-reinstall https://github.com/CadQuery/cadquery/archive/e99a15df3cf6a88b69101c405326305b5db8ed94.tar.gz
