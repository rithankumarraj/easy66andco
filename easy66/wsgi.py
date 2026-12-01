"""WSGI config for Easy 66 & Co project."""
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'easy66.settings')
application = get_wsgi_application()

# Auto-initialize Neon/Postgres schema and seed data once if database is empty
if os.environ.get('POSTGRES_URL') or os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL_NON_POOLING'):
    try:
        from django.contrib.auth.models import User
        from django.core.management import call_command
        from django.db import connection

        existing_tables = connection.introspection.table_names()
        if 'auth_user' not in existing_tables or 'tracker_userprofile' not in existing_tables:
            call_command('migrate', interactive=False, verbosity=0)

        if not User.objects.exists():
            call_command('seed_data', verbosity=0)
    except Exception as exc:
        print('WSGI DB init note:', exc, flush=True)

app = application
