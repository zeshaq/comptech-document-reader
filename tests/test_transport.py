"""Loopback wire tests for request framing, deadlines and cancellation."""
import http.client
import json
import select
import socket
import time
import unittest

from lab import fixture, gateway, running
from reader.server import make_server


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.fake = self.enterContext(running(gateway()))
        self.server = self.enterContext(running(make_server(self.fake.server_port)))
        self.body = json.dumps(fixture("request")).encode()

    def connect(self):
        return self.enterContext(socket.create_connection(self.server.server_address, timeout=1))

    def headers(self, length):
        return (f"POST /v1/read HTTP/1.1\r\nHost: localhost\r\nX-Test-Caller: lab-a\r\n"
                f"Content-Type: application/json\r\nContent-Length: {length}\r\n\r\n").encode()

    def test_lab_addresses(self):
        for host, port in [self.fake.server_address, self.server.server_address]:
            self.assertEqual(host, "127.0.0.1")
            self.assertIn(port, range(4010, 4020))
        with self.assertRaises(ValueError):
            make_server(self.fake.server_port, port=4020)

    def test_content_length_only_accepts_unsigned_decimal(self):
        size = str(len(self.body))
        for length in ["+" + size, "-" + size, "0_" + size, size + "\r\nContent-Length: " + size]:
            with self.subTest(length=length):
                client = self.connect()
                client.sendall(self.headers(length) + self.body)
                with http.client.HTTPResponse(client) as response:
                    response.begin()
                    self.assertEqual(response.status, 400)
                    self.assertEqual(json.load(response)["error"]["code"], "invalid_request")
        self.assertFalse(self.fake.calls)

    def drip(self, start, chunk):
        self.server.timeout_seconds = 0.2
        client = self.connect()
        limit = time.monotonic() + 1
        client.sendall(start)
        while not select.select([client], [], [], 0.06)[0]:
            self.assertLess(time.monotonic(), limit, "Dripping bytes extended the deadline")
            client.sendall(chunk)
        return client

    def test_slow_headers_expire(self):
        client = self.drip(b"POST /v1/read HTTP/1.1\r\nHost: localhost\r\nX-Pad: ", b"x")
        with http.client.HTTPResponse(client) as response:
            response.begin()
            self.assertEqual(response.status, 504)
        self.assertFalse(self.fake.calls)

    def test_slow_body_expires(self):
        client = self.drip(self.headers(len(self.body)), b" ")
        with http.client.HTTPResponse(client) as response:
            response.begin()
            self.assertEqual(response.status, 504)
            self.assertEqual(json.load(response)["error"]["code"], "timeout")
        self.assertFalse(self.fake.calls)

    def test_disconnect_closes_in_flight_gateway_socket(self):
        self.fake.wait_for_close = True
        client = self.connect()
        client.sendall(self.headers(len(self.body)) + self.body)
        self.assertTrue(self.fake.received.wait(1))
        client.close()
        self.assertTrue(self.fake.disconnected.wait(0.5))
        self.assertEqual(len(self.fake.calls), 1)

    def test_caller_deadline_closes_gateway_socket(self):
        self.fake.wait_for_close = True
        client = self.connect()
        body = json.dumps(dict(fixture("request"), timeout_ms=150)).encode()
        client.sendall(self.headers(len(body)) + body)
        with http.client.HTTPResponse(client) as response:
            response.begin()
            self.assertEqual(response.status, 504)
            self.assertEqual(json.load(response)["error"]["code"], "timeout")
        self.assertTrue(self.fake.disconnected.wait(0.5))
