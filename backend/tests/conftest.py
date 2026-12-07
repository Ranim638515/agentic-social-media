import os

# Garantit que tous les tests restent isoles (SQLite local, sans appels reseau LLM/Images/Meta)
os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["SECRET_KEY"] = "test_secret_key_for_pytest_at_least_32_bytes_long"
os.environ["LLM_PROVIDER"] = "openai"
os.environ["LLM_API_KEY"] = ""
os.environ["IMAGE_PROVIDER"] = "local"
os.environ["META_MOCK_MODE"] = "true"
