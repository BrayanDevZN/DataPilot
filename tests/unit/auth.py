"""Run: python tests/unit/auth.py"""

import base64
import json
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import bcrypt
import jwt as pyjwt

from script.backend.auth.module import Hash, Jwt
from script.backend.exceptions import HashError, TokenError, TokenExpiredError, TokenInvalidError

SING = "a-test-sing-with-more-than-thirty-two-bytes"
LONG_KEY = "k" * 80


class HashTests(unittest.TestCase):
    def setUp(self) -> None:
        self.hash = Hash(rounds=4)

    # ----- hash_password -----

    def test_hash_is_a_bcrypt_string(self) -> None:
        hashed = self.hash.hash_password("secret123")

        self.assertIsInstance(hashed, str)
        self.assertTrue(hashed.startswith("$2b$04$"))
        self.assertEqual(len(hashed), 60)

    def test_hash_does_not_contain_the_password(self) -> None:
        self.assertNotIn("secret123", self.hash.hash_password("secret123"))

    def test_same_password_gets_a_different_hash_each_time(self) -> None:
        self.assertNotEqual(self.hash.hash_password("secret123"), self.hash.hash_password("secret123"))

    def test_rounds_set_the_cost(self) -> None:
        self.assertTrue(Hash(rounds=5).hash_password("x").startswith("$2b$05$"))

    def test_default_rounds_is_twelve(self) -> None:
        self.assertTrue(Hash().hash_password("x").startswith("$2b$12$"))

    def test_longest_valid_password_is_72_bytes(self) -> None:
        self.assertEqual(len(self.hash.hash_password("a" * 72)), 60)

    def test_password_longer_than_72_bytes_raises(self) -> None:
        with self.assertRaises(HashError) as context:
            self.hash.hash_password("a" * 73)

        self.assertEqual(context.exception.action, "hash")
        self.assertIn("72", context.exception.reason)

    def test_the_limit_counts_bytes_not_characters(self) -> None:
        self.assertEqual(len("ç" * 37), 37)
        with self.assertRaises(HashError):
            self.hash.hash_password("ç" * 37)

    def test_empty_or_non_string_password_raises_on_hash(self) -> None:
        for password in ("", None, 123, b"bytes", ["a"]):
            with self.subTest(password=password):
                with self.assertRaises(HashError) as context:
                    self.hash.hash_password(password)
                self.assertEqual(context.exception.action, "hash")

    # ----- verify_password -----

    def test_verify_accepts_the_right_password(self) -> None:
        hashed = self.hash.hash_password("secret123")

        self.assertTrue(self.hash.verify_password("secret123", hashed))

    def test_verify_rejects_a_wrong_password(self) -> None:
        hashed = self.hash.hash_password("secret123")

        for wrong in ("secret124", "Secret123", "secret123 ", " secret123", "secret12"):
            with self.subTest(password=wrong):
                self.assertFalse(self.hash.verify_password(wrong, hashed))

    def test_verify_works_with_every_hash_of_the_same_password(self) -> None:
        first = self.hash.hash_password("secret123")
        second = self.hash.hash_password("secret123")

        self.assertTrue(self.hash.verify_password("secret123", first))
        self.assertTrue(self.hash.verify_password("secret123", second))

    def test_verify_works_with_unicode(self) -> None:
        hashed = self.hash.hash_password("çãõ-😀-senha")

        self.assertTrue(self.hash.verify_password("çãõ-😀-senha", hashed))
        self.assertFalse(self.hash.verify_password("cao-😀-senha", hashed))

    def test_verify_works_across_different_rounds(self) -> None:
        hashed = Hash(rounds=5).hash_password("secret123")

        self.assertTrue(self.hash.verify_password("secret123", hashed))

    def test_verify_reads_hashes_made_by_bcrypt_itself(self) -> None:
        for prefix in (b"2a", b"2b"):
            with self.subTest(prefix=prefix):
                made = bcrypt.hashpw(b"secret123", bcrypt.gensalt(rounds=4, prefix=prefix)).decode()
                self.assertTrue(self.hash.verify_password("secret123", made))

    def test_empty_or_non_string_password_raises_on_verify(self) -> None:
        hashed = self.hash.hash_password("secret123")

        for password in ("", None, 123, b"bytes"):
            with self.subTest(password=password):
                with self.assertRaises(HashError) as context:
                    self.hash.verify_password(password, hashed)
                self.assertEqual(context.exception.action, "verify")

    def test_too_long_password_raises_on_verify(self) -> None:
        hashed = self.hash.hash_password("secret123")

        with self.assertRaises(HashError):
            self.hash.verify_password("a" * 73, hashed)

    def test_empty_or_non_string_hash_raises(self) -> None:
        for hashed in ("", None, 123, b"$2b$04$bytes"):
            with self.subTest(hashed=hashed):
                with self.assertRaises(HashError) as context:
                    self.hash.verify_password("secret123", hashed)
                self.assertEqual(context.exception.action, "verify")

    def test_invalid_hash_raises(self) -> None:
        good = self.hash.hash_password("secret123")

        for hashed in (
            "not-a-hash", "plain text password", good[:30], good[:-1], good + "x",
            good.replace("$2b$", "$3b$"), good.replace("$04$", "$4$"), "$2b$04$" + "!" * 53,
        ):
            with self.subTest(hashed=hashed):
                with self.assertRaises(HashError) as context:
                    self.hash.verify_password("secret123", hashed)
                self.assertEqual(context.exception.action, "verify")
                self.assertIn("bcrypt", context.exception.reason)

    def test_error_message_names_the_action_and_the_reason(self) -> None:
        with self.assertRaises(HashError) as context:
            self.hash.hash_password("")

        self.assertEqual(
            str(context.exception),
            "Could not hash the password: the password must be a non-empty string",
        )

    def test_error_never_contains_the_password(self) -> None:
        with self.assertRaises(HashError) as context:
            self.hash.hash_password("x" * 73)

        self.assertNotIn("x" * 10, str(context.exception))


class JwtTests(unittest.TestCase):
    def setUp(self) -> None:
        self.jwt = Jwt(SING)

    # ----- create_token / read_token -----

    def test_token_is_a_three_part_string(self) -> None:
        token = self.jwt.create_token({"sub": "1"})

        self.assertIsInstance(token, str)
        self.assertEqual(token.count("."), 2)

    def test_token_is_signed_with_hs256(self) -> None:
        header = pyjwt.get_unverified_header(self.jwt.create_token({"sub": "1"}))

        self.assertEqual(header["alg"], "HS256")

    def test_round_trip_keeps_the_payload(self) -> None:
        payload = {"sub": "1", "role": "admin", "age": 30, "tags": ["a", "b"], "nested": {"k": True}, "none": None}

        read = self.jwt.read_token(self.jwt.create_token(payload))

        for key, value in payload.items():
            with self.subTest(claim=key):
                self.assertEqual(read[key], value)

    def test_token_has_iat_and_exp(self) -> None:
        before = int(time.time())

        read = self.jwt.read_token(self.jwt.create_token({"sub": "1"}))

        self.assertTrue(before <= read["iat"] <= int(time.time()) + 1)
        self.assertEqual(read["exp"] - read["iat"], 3600)

    def test_expires_in_from_the_constructor(self) -> None:
        read = Jwt(SING, expires_in=120).read_token(Jwt(SING, expires_in=120).create_token({"a": 1}))

        self.assertEqual(read["exp"] - read["iat"], 120)

    def test_expires_in_per_token_wins(self) -> None:
        jwt = Jwt(SING, expires_in=120)

        read = jwt.read_token(jwt.create_token({"a": 1}, expires_in=60))

        self.assertEqual(read["exp"] - read["iat"], 60)

    def test_user_exp_and_iat_are_overwritten(self) -> None:
        read = self.jwt.read_token(self.jwt.create_token({"exp": 1, "iat": 1}))

        self.assertGreater(read["exp"], time.time())
        self.assertGreater(read["iat"], 1)

    def test_empty_payload_is_allowed(self) -> None:
        read = self.jwt.read_token(self.jwt.create_token({}))

        self.assertEqual(set(read), {"iat", "exp"})

    def test_create_does_not_change_the_given_payload(self) -> None:
        payload = {"sub": "1"}

        self.jwt.create_token(payload)

        self.assertEqual(payload, {"sub": "1"})

    # ----- the sing -----

    def test_token_can_be_verified_by_pyjwt_with_the_same_sing(self) -> None:
        token = self.jwt.create_token({"sub": "1"})

        self.assertEqual(pyjwt.decode(token, SING, algorithms=["HS256"])["sub"], "1")

    def test_reads_a_token_made_by_pyjwt_with_the_same_sing(self) -> None:
        now = int(time.time())
        token = pyjwt.encode({"sub": "7", "iat": now, "exp": now + 60}, SING, algorithm="HS256")

        self.assertEqual(self.jwt.read_token(token)["sub"], "7")

    def test_without_sing_a_random_one_is_used(self) -> None:
        jwt = Jwt()

        self.assertEqual(jwt.read_token(jwt.create_token({"sub": "1"}))["sub"], "1")

    def test_none_and_blank_sing_get_a_random_one(self) -> None:
        for sing in (None, "", "   "):
            with self.subTest(sing=sing):
                jwt = Jwt(sing)
                self.assertGreaterEqual(len(jwt._sing), 32)
                self.assertTrue(jwt._sing.strip())

    def test_random_sings_are_different_for_every_instance(self) -> None:
        sings = {Jwt()._sing for _ in range(20)}

        self.assertEqual(len(sings), 20)

    def test_random_sing_instances_cannot_read_each_other(self) -> None:
        token = Jwt().create_token({"sub": "1"})

        with self.assertRaises(TokenInvalidError):
            Jwt().read_token(token)

    def test_a_given_sing_is_kept(self) -> None:
        self.assertEqual(Jwt(SING)._sing, SING)

    def test_two_instances_with_the_same_sing_read_each_other(self) -> None:
        token = Jwt(SING).create_token({"sub": "1"})

        self.assertEqual(Jwt(SING).read_token(token)["sub"], "1")

    def test_token_from_another_sing_is_invalid(self) -> None:
        token = Jwt("another-sing-with-more-than-thirty-two-bytes").create_token({"sub": "1"})

        with self.assertRaises(TokenInvalidError):
            self.jwt.read_token(token)

    # ----- expiration -----

    def test_expired_token_raises_token_expired(self) -> None:
        token = self.jwt.create_token({"sub": "1"}, expires_in=-1)

        with self.assertRaises(TokenExpiredError) as context:
            self.jwt.read_token(token)

        self.assertIsNotNone(context.exception.__cause__)

    def test_token_expires_with_time(self) -> None:
        token = self.jwt.create_token({"sub": "1"}, expires_in=1)
        self.assertEqual(self.jwt.read_token(token)["sub"], "1")

        time.sleep(2.1)

        with self.assertRaises(TokenExpiredError):
            self.jwt.read_token(token)

    def test_expired_is_not_reported_as_invalid(self) -> None:
        token = self.jwt.create_token({"sub": "1"}, expires_in=-1)

        with self.assertRaises(TokenError) as context:
            self.jwt.read_token(token)

        self.assertIsInstance(context.exception, TokenExpiredError)
        self.assertNotIsInstance(context.exception, TokenInvalidError)

    # ----- invalid tokens -----

    def test_empty_or_non_string_token_is_invalid(self) -> None:
        for token in ("", None, 123, b"bytes", {"a": 1}):
            with self.subTest(token=token):
                with self.assertRaises(TokenInvalidError):
                    self.jwt.read_token(token)

    def test_garbage_is_invalid(self) -> None:
        for token in ("abc", "a.b.c", "....", "not a token", "Bearer xxx"):
            with self.subTest(token=token):
                with self.assertRaises(TokenInvalidError) as context:
                    self.jwt.read_token(token)
                self.assertIsNotNone(context.exception.__cause__)

    def test_tampered_signature_is_invalid(self) -> None:
        token = self.jwt.create_token({"sub": "1"})
        header, payload, signature = token.split(".")
        flipped = ("A" if signature[0] != "A" else "B") + signature[1:]

        with self.assertRaises(TokenInvalidError):
            self.jwt.read_token(".".join([header, payload, flipped]))

    def test_tampered_payload_is_invalid(self) -> None:
        token = self.jwt.create_token({"sub": "1", "role": "user"})
        header, payload, signature = token.split(".")
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        claims["role"] = "admin"
        forged = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()

        with self.assertRaises(TokenInvalidError):
            self.jwt.read_token(".".join([header, forged, signature]))

    def test_truncated_token_is_invalid(self) -> None:
        token = self.jwt.create_token({"sub": "1"})

        for cut in (token[:-5], token.rsplit(".", 1)[0], token.split(".")[0]):
            with self.subTest(length=len(cut)):
                with self.assertRaises(TokenInvalidError):
                    self.jwt.read_token(cut)

    def test_algorithm_none_is_rejected(self) -> None:
        now = int(time.time())
        token = pyjwt.encode({"sub": "1", "iat": now, "exp": now + 60}, None, algorithm="none")

        with self.assertRaises(TokenInvalidError):
            self.jwt.read_token(token)

    def test_other_algorithms_are_rejected(self) -> None:
        now = int(time.time())
        for algorithm in ("HS384", "HS512"):
            with self.subTest(algorithm=algorithm):
                token = pyjwt.encode({"sub": "1", "iat": now, "exp": now + 60}, LONG_KEY, algorithm=algorithm)
                with self.assertRaises(TokenInvalidError):
                    Jwt(LONG_KEY).read_token(token)

    def test_token_without_exp_is_invalid(self) -> None:
        token = pyjwt.encode({"sub": "1", "iat": int(time.time())}, SING, algorithm="HS256")

        with self.assertRaises(TokenInvalidError):
            self.jwt.read_token(token)

    def test_token_without_iat_is_invalid(self) -> None:
        token = pyjwt.encode({"sub": "1", "exp": int(time.time()) + 60}, SING, algorithm="HS256")

        with self.assertRaises(TokenInvalidError):
            self.jwt.read_token(token)

    # ----- create errors -----

    def test_payload_must_be_a_dict(self) -> None:
        for payload in ("text", None, 1, ["a"], ("a", 1)):
            with self.subTest(payload=payload):
                with self.assertRaises(TokenError):
                    self.jwt.create_token(payload)

    def test_payload_that_cannot_be_serialized_raises(self) -> None:
        with self.assertRaises(TokenError) as context:
            self.jwt.create_token({"value": object()})

        self.assertIsNotNone(context.exception.__cause__)

    # ----- errors -----

    def test_error_hierarchy(self) -> None:
        self.assertTrue(issubclass(TokenExpiredError, TokenError))
        self.assertTrue(issubclass(TokenInvalidError, TokenError))
        self.assertFalse(issubclass(TokenExpiredError, TokenInvalidError))

    def test_error_messages_do_not_leak_the_token_or_the_sing(self) -> None:
        token = self.jwt.create_token({"sub": "1"})
        tampered = token[:-4] + "AAAA"

        with self.assertRaises(TokenInvalidError) as context:
            self.jwt.read_token(tampered)

        self.assertNotIn(token, str(context.exception))
        self.assertNotIn(SING, str(context.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
