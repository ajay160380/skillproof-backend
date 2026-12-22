import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()

email = os.environ.get('DJANGO_SUPERUSER_EMAIL')
password = os.environ.get('DJANGO_SUPERUSER_PASSWORD')
username = os.environ.get('DJANGO_SUPERUSER_USERNAME', email)

if not email or not password:
    print("Error: DJANGO_SUPERUSER_EMAIL and DJANGO_SUPERUSER_PASSWORD must be set in the environment.", file=sys.stderr)
    sys.exit(1)

if not User.objects.filter(email=email.strip().lower()).exists():
    User.objects.create_superuser(username=username, email=email.strip().lower(), password=password)
    print(f"Superuser '{email}' created successfully.")
else:
    print(f"Superuser '{email}' already exists.")
