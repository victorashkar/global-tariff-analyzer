# The browser tests of the map (Playwright, Chromium), run against the app container on the compose network.
#
#     docker compose run --rm browser-tests
#
# The base image is pinned by digest: Microsoft's Playwright image for Python with the browsers of Playwright
# 1.66.0. Only the build downloads anything (the two packages of requirements.txt); the tests themselves run on a
# network with no way out (`tests`, internal, in docker-compose.yml) and reach only the app.
FROM mcr.microsoft.com/playwright/python:v1.66.0-noble@sha256:3bf4f79ee1a783259b966e0b6f5ec2275c50090afdcb08b12bb4cc03d53396d0

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /tests
COPY browser_tests/requirements.txt .
RUN pip install --break-system-packages -r requirements.txt
COPY browser_tests/ .
USER pwuser
ENV APP_URL=http://atlas:5000
CMD ["python3", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
