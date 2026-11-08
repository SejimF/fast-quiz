from app.core import cache_keys


def test_lock_key_prefixes_original_key() -> None:
    assert cache_keys.lock("q:1:public") == "lock:q:1:public"


def test_library_version_key() -> None:
    assert cache_keys.library_version() == "lib:ver"


def test_user_questions_version_key() -> None:
    assert cache_keys.user_questions_version(42) == "user:42:questions:ver"


def test_user_profile_key() -> None:
    assert cache_keys.user_profile("0190-abc") == "user:0190-abc:profile"


def test_catalog_keys() -> None:
    assert cache_keys.categories_all() == "categories:all"
    assert cache_keys.category_autocomplete_version() == "cat:ac:ver"
    assert cache_keys.category_autocomplete(3, "баз") == "cat:ac:v3:баз"
    assert cache_keys.tag_autocomplete("sq") == "tag:ac:sq"


def test_question_keys() -> None:
    assert cache_keys.question_full("q1") == "q:q1:full"
    assert cache_keys.user_questions_list("u1", 2, "abc") == "user:u1:questions:v2:abc"


def test_quiz_keys() -> None:
    assert cache_keys.quiz("z1") == "quiz:z1"
    assert cache_keys.user_quizzes("u1") == "user:u1:quizzes"


def test_library_keys() -> None:
    assert cache_keys.question_public("q1") == "q:q1:public"
    assert cache_keys.library_page(3, "abc") == "lib:v3:abc"
