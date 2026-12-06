"""The only place where Redis key strings are built (see docs/cache.md)."""


def lock(key: str) -> str:
    return f"lock:{key}"


def library_version() -> str:
    return "lib:ver"


def user_questions_version(user_id: object) -> str:
    return f"user:{user_id}:questions:ver"


def user_profile(user_id: object) -> str:
    return f"user:{user_id}:profile"


def categories_all() -> str:
    return "categories:all"


def category_autocomplete_version() -> str:
    return "cat:ac:ver"


def category_autocomplete(version: int, query: str) -> str:
    # Versioned so that creating a category resets autocomplete (decisions.md).
    return f"cat:ac:v{version}:{query}"


def tag_autocomplete(query: str) -> str:
    return f"tag:ac:{query}"


def question_full(question_id: object) -> str:
    """Author view with correct answers. Never use for public payloads."""
    return f"q:{question_id}:full"


def user_questions_list(user_id: object, version: int, filters_hash: str) -> str:
    return f"user:{user_id}:questions:v{version}:{filters_hash}"


def quiz(quiz_id: object) -> str:
    """Quiz settings and ordered question ids (no question data, no answers)."""
    return f"quiz:{quiz_id}"


def user_quizzes(user_id: object) -> str:
    return f"user:{user_id}:quizzes"


def question_public(question_id: object) -> str:
    """Library view (QuestionPublic): no correct answers."""
    return f"q:{question_id}:public"


def library_page(version: int, query_hash: str) -> str:
    return f"lib:v{version}:{query_hash}"


def room_state(room_id: object) -> str:
    return f"room:{room_id}:state"


def round_check(round_id: object) -> str:
    return f"round:{round_id}:check"


def room_results(room_id: object) -> str:
    return f"room:{room_id}:results"
