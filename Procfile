web: python manage.py migrate && python manage.py collectstatic --noinput && python manage.py create_default_users && gunicorn fedsecure.wsgi:application
