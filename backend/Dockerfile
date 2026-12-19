# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Only dependencies are installed; the app is imported from /app (bind-mounted in dev).
# INSTALL_DEV=true (dev compose) adds pytest/respx; the production image stays without them.
ARG INSTALL_DEV=false
COPY pyproject.toml ./
RUN INSTALL_DEV=$INSTALL_DEV python - <<'PY' > /tmp/requirements.txt
import os, tomllib
d = tomllib.load(open("pyproject.toml", "rb"))["project"]
deps = list(d["dependencies"])
if os.environ["INSTALL_DEV"] == "true":
    deps += d["optional-dependencies"]["dev"]
print("\n".join(deps))
PY
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY . .

EXPOSE 8000
ENTRYPOINT ["sh", "/app/entrypoint.sh"]
# Production command; --proxy-headers/--forwarded-allow-ips are set in docker-compose.yml.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
