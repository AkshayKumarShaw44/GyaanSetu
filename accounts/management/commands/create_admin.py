import getpass
import os
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model

User = get_user_model()


class Command(BaseCommand):
    help = "Securely provisions an initial GyaanSetu Administrator account without hardcoded credentials."

    def add_arguments(self, parser):
        parser.add_argument('--username', type=str, help='Administrator username')
        parser.add_argument('--email', type=str, help='Administrator university email')
        parser.add_argument('--first-name', type=str, default='University', help='First name')
        parser.add_argument('--last-name', type=str, default='Administrator', help='Last name')
        parser.add_argument('--non-interactive', action='store_true', help='Read credentials from GYAANSETU_ADMIN_PASSWORD env var')

    def handle(self, *args, **options):
        username = options['username']
        email = options['email']

        if options['non_interactive']:
            password = os.environ.get('GYAANSETU_ADMIN_PASSWORD')
            if not username or not email or not password:
                raise CommandError("Non-interactive mode requires --username, --email, and GYAANSETU_ADMIN_PASSWORD environment variable.")
        else:
            if not username:
                username = input("Administrator Username: ").strip()
            if not email:
                email = input("Administrator Email: ").strip()
            password = getpass.getpass("Password (min 8 chars): ")
            confirm = getpass.getpass("Password (again): ")
            if password != confirm:
                raise CommandError("Passwords do not match.")

        if len(password) < 8:
            raise CommandError("Password must be at least 8 characters.")

        if User.objects.filter(username=username).exists():
            raise CommandError(f"User '{username}' already exists.")

        admin_user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
            first_name=options['first_name'],
            last_name=options['last_name'],
        )
        self.stdout.write(self.style.SUCCESS(f"Successfully created Administrator account: {admin_user.username} ({admin_user.email})"))
