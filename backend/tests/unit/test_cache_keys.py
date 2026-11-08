from app.core import cache_keys


def test_lock_key_prefixes_original_key() -> None:
    assert cache_keys.lock("q:1:public") == "lock:q:1:public"


def test_library_version_key() -> None:
    assert cache_keys.library_version() == "lib:ver"


def test_user_questions_version_key() -> None:
    assert cache_keys.user_questions_version(42) == "user:42:questions:ver"


def test_user_profile_key() -> None:
    assert cache_keys.user_profile("0190-abc") == "user:0190-abc:profile"
