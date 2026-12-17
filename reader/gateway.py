"""One page's loopback exchanges share a deadline, response budget and ID set."""
import http.client
import re
import socket
import threading
import time


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value)


class GatewayError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class Gateway:
    def __init__(self, port, deadline, disconnected, reply_budget):
        self.port = port
        self.deadline = deadline
        self.disconnected = disconnected
        self.remaining_bytes = reply_budget
        self.ids = set()

    def remaining_time(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0 or self.disconnected():
            raise GatewayError("timeout")
        return remaining

    def bind_id(self, receipt, value):
        """Claim an ID once and require agreement between header and body."""
        if not identifier(value):
            raise GatewayError("invalid_reply")
        if "gateway_call_id" in receipt:
            if value != receipt["gateway_call_id"]:
                raise GatewayError("invalid_reply")
        elif value in self.ids:
            raise GatewayError("invalid_reply")
        else:
            self.ids.add(value)
            receipt["gateway_call_id"] = value

    def _watch(self, sock, done):
        while time.monotonic() < self.deadline and not self.disconnected():
            if done.wait(min(0.02, self.deadline - time.monotonic())):
                return
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def post(self, body, receipt):
        timeout = self.remaining_time()
        if not self.remaining_bytes:
            raise GatewayError("invalid_reply")
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        done = threading.Event()
        try:
            conn.connect()
            watcher = threading.Thread(target=self._watch, args=(conn.sock, done))
            watcher.start()
            try:
                self.remaining_time()
                conn.request("POST", "/v1/chat/completions", body, {"Content-Type": "application/json"})
                with conn.getresponse() as response:
                    return self._receive(response, receipt)
            finally:
                done.set()
                watcher.join()
        except TimeoutError:
            raise GatewayError("timeout") from None
        except (OSError, http.client.HTTPException):
            self.remaining_time()
            raise GatewayError("gateway_unavailable") from None
        finally:
            conn.close()

    def _receive(self, response, receipt):
        request_id = response.getheader("x-request-id")
        if response.status != 200:
            if identifier(request_id) and request_id not in self.ids:
                self.bind_id(receipt, request_id)
            raise GatewayError("gateway_refused")
        if request_id is not None:
            self.bind_id(receipt, request_id)
        raw = response.read(self.remaining_bytes + 1)
        if len(raw) > self.remaining_bytes or response.length not in (None, 0):
            raise GatewayError("invalid_reply")
        self.remaining_bytes -= len(raw)
        return raw
