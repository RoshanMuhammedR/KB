from app.config.settings import settings
from app.core.exceptions import ProviderError
from app.features.storage.base import ObjectStorage
from app.features.storage.mega_provider import MegaCmdStorage


def get_object_storage() -> ObjectStorage:
    if settings.storage_provider == "mega":
        return MegaCmdStorage()
    raise ProviderError(f"Unsupported storage provider: {settings.storage_provider}")

