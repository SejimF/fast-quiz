"""The only place where Redis key strings are built (see docs/cache.md)."""


def lock(key: str) -> str:
    return f"lock:{key}"


def library_version() -> str:
    return "lib:ver"


def user_questions_version(user_id: int) -> str:
    return f"user:{user_id}:questions:ver"


def user_profile(user_id: object) -> str:
    return f"user:{user_id}:profile"
