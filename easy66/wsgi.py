"""WSGI config for Easy 66 & Co project."""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'easy66.settings')
application = get_wsgi_application()

# Auto-initialize Neon/Postgres schema and seed data once if database is empty
if any(k == 'POSTGRES_URL' or k == 'DATABASE_URL' or k.endswith('_POSTGRES_URL') for k in os.environ):
    try:
        from django.contrib.auth.models import User
        from django.core.management import call_command

        try:
            has_users = User.objects.exists()
        except Exception:
            call_command('migrate', interactive=False, verbosity=0)
            has_users = User.objects.exists()

        if not has_users:
            call_command('seed_data', verbosity=0)
    except Exception as exc:
        print('WSGI DB init note:', exc, flush=True)

app = application
