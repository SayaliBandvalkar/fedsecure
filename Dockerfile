# FedSecure - production image (Django + gunicorn + WhiteNoise)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app

# Install Python packages first (cached until requirements.txt changes)
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy the project (.dockerignore keeps out .env, venv, caches, old databases)
COPY . .

# Fix Windows line endings in the start script, make it runnable,
# and collect static files into the image (no database needed for this step).
RUN sed -i 's/\r$//' docker-entrypoint.sh \
    && chmod +x docker-entrypoint.sh \
    && DATABASE_URL=postgres://build:build@localhost:5432/build \
       SECRET_KEY=build-only-not-used-at-runtime \
       python manage.py collectstatic --noinput

# Run as a normal user, not root
RUN useradd --create-home --uid 1000 fedsecure && chown -R fedsecure:fedsecure /app
USER fedsecure

EXPOSE 8000

# Waits for the database, migrates, creates users, then starts gunicorn on $PORT
CMD ["./docker-entrypoint.sh"]
