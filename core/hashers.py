"""Password hasher with an iteration count that can be set per server."""

import os

from django.contrib.auth.hashers import PBKDF2PasswordHasher


class ConfigurablePBKDF2PasswordHasher(PBKDF2PasswordHasher):
    """PBKDF2-SHA256 whose iterations come from DJANGO_PBKDF2_ITERATIONS.

    Without the variable Django's default is used. The demo server has very
    little CPU time, where the default makes every login take many seconds.
    Existing hashes keep working and are updated on the next login.
    """

    iterations = int(
        os.environ.get(
            "DJANGO_PBKDF2_ITERATIONS", PBKDF2PasswordHasher.iterations
        )
    )
