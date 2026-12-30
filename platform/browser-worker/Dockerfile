# Self-hosted Playwright browser server (free/OSS). No Browserless/Browserbase.
FROM mcr.microsoft.com/playwright:v1.49.1-jammy

USER root
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /home/pwuser
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

USER pwuser
ENV PLAYWRIGHT_PORT=3000
EXPOSE 3000

ENTRYPOINT ["/entrypoint.sh"]
