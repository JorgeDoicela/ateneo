from functools import lru_cache
from modules.anatomy.service import AnatomyTutorService


@lru_cache(maxsize=1)
def get_anatomy_tutor_service() -> AnatomyTutorService:
    return AnatomyTutorService()
