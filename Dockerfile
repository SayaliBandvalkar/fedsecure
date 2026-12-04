FROM python:3.11

WORKDIR /app

# Install dependencies first (better caching)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt

# Copy project
COPY . .

# Environment
ENV PYTHONUNBUFFERED=1

# Use Render dynamic port
CMD ["bash", "-c", "python manage.py migrate && python manage.py collectstatic --noinput && python manage.py create_default_users && gunicorn fedsecure.wsgi:application --bind 0.0.0.0:$PORT"]
