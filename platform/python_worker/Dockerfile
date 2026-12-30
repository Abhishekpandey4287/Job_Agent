FROM python:3.11-slim-bookworm

USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    texlive-latex-base \
    texlive-latex-recommended \
    texlive-fonts-recommended \
    texlive-latex-extra \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md ./
COPY job_agent ./job_agent
COPY scripts ./scripts
COPY job_platform ./job_platform

RUN pip install --no-cache-dir -e . \
    && pip install --no-cache-dir "fastapi>=0.115.0" "uvicorn[standard]>=0.32.0" \
    && playwright install chromium || true

ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    LATEX_COMPILER=pdflatex \
    COMPILE_PDF=true

EXPOSE 8090
CMD ["uvicorn", "job_platform.app:app", "--host", "0.0.0.0", "--port", "8090"]
