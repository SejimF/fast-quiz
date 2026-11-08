from app.core.security import hash_password, verify_password


def test_hash_is_argon2id_and_not_plaintext() -> None:
    hashed = hash_password("correct horse")

    assert hashed.startswith("$argon2id$")
    assert "correct horse" not in hashed


def test_same_password_gets_different_salts() -> None:
    assert hash_password("correct horse") != hash_password("correct horse")


def test_verify_accepts_correct_password() -> None:
    assert verify_password("correct horse", hash_password("correct horse")) is True


def test_verify_rejects_wrong_password() -> None:
    assert verify_password("wrong horse", hash_password("correct horse")) is False


def test_verify_rejects_malformed_hash() -> None:
    assert verify_password("correct horse", "not-a-hash") is False
