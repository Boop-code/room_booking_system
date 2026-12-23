"""Модульные тесты сетевого протокола (shared/protocol.py)."""

import json
import unittest

from shared.protocol import (
    ProtocolError,
    create_error_response,
    create_response,
    encode_message,
    parse_request,
)


class ParseRequestTests(unittest.TestCase):
    def test_valid_request(self):
        message = json.dumps(
            {"request_id": "1", "action": "ping", "data": {"a": 1}}
        )

        request = parse_request(message)

        self.assertEqual(request["action"], "ping")
        self.assertEqual(request["request_id"], "1")
        self.assertEqual(request["data"], {"a": 1})

    def test_data_defaults_to_empty_dict(self):
        request = parse_request('{"action": "ping"}')

        self.assertEqual(request["data"], {})
        self.assertIsNone(request["request_id"])

    def test_action_is_stripped(self):
        request = parse_request('{"action": "  ping  "}')

        self.assertEqual(request["action"], "ping")

    def test_integer_request_id_is_allowed(self):
        request = parse_request('{"action": "ping", "request_id": 5}')

        self.assertEqual(request["request_id"], 5)

    def test_invalid_json(self):
        with self.assertRaises(ProtocolError):
            parse_request("{not json")

    def test_request_must_be_object(self):
        with self.assertRaises(ProtocolError):
            parse_request("[1, 2, 3]")

    def test_missing_action(self):
        with self.assertRaises(ProtocolError):
            parse_request('{"data": {}}')

    def test_blank_action(self):
        with self.assertRaises(ProtocolError):
            parse_request('{"action": "   "}')

    def test_non_string_action(self):
        with self.assertRaises(ProtocolError):
            parse_request('{"action": 10}')

    def test_invalid_request_id(self):
        with self.assertRaises(ProtocolError):
            parse_request('{"action": "ping", "request_id": [1]}')

    def test_data_must_be_object(self):
        with self.assertRaises(ProtocolError):
            parse_request('{"action": "ping", "data": "text"}')


class ResponseTests(unittest.TestCase):
    def test_success_response(self):
        response = create_response("7", {"x": 1})

        self.assertTrue(response["success"])
        self.assertEqual(response["request_id"], "7")
        self.assertEqual(response["data"], {"x": 1})
        self.assertIsNone(response["error"])

    def test_success_response_without_data(self):
        self.assertEqual(create_response(None)["data"], {})

    def test_error_response(self):
        response = create_error_response("7", "Ошибка", "SOME_CODE")

        self.assertFalse(response["success"])
        self.assertEqual(response["error"]["code"], "SOME_CODE")
        self.assertEqual(response["error"]["message"], "Ошибка")

    def test_error_response_default_code(self):
        response = create_error_response(None, "Ошибка")

        self.assertEqual(response["error"]["code"], "REQUEST_ERROR")

    def test_encode_message_ends_with_newline_and_keeps_utf8(self):
        encoded = encode_message(create_response("1", {"text": "Привет"}))

        self.assertTrue(encoded.endswith(b"\n"))
        self.assertIn("Привет".encode("utf-8"), encoded)
        self.assertEqual(encoded.count(b"\n"), 1)

    def test_encoded_message_can_be_parsed_back(self):
        encoded = encode_message(create_response("1", {"n": 5}))

        self.assertEqual(json.loads(encoded)["data"], {"n": 5})


if __name__ == "__main__":
    unittest.main()
