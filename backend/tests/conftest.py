import os

# Garantit que tous les tests utilisent SQLite local avant l'import d'app.config / app.database
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ.setdefault("SECRET_KEY", "test_secret_key_for_pytest_at_least_32_bytes_long")
