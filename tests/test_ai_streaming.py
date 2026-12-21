import io
import json
import threading
import unittest
from contextlib import redirect_stdout, redirect_stderr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from moxyshell import cli
from moxyshell.services import ai_gateway as gateway, ai_conversation as conv


def event(content=None, reason=None, **delta):
    if content is not None:
        delta["content"] = content
    return b"data: " + json.dumps({
        "choices": [{"index": 0, "delta": delta, "finish_reason": reason}]
    }).encode() + b"\n\n"


DONE = b"data: [DONE]\n\n"
MESSAGES = [{"role": "user", "content": "hi"}]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        self.server.requests.append((self.path, dict(self.headers),
                                     json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        if self.server.redirect:
            self.send_response(307)
            self.send_header("Location", "/redirected")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", self.server.content_type)
        self.send_header("Content-Length", str(sum(map(len, self.server.parts))))
        self.end_headers()
        try:
            for i, part in enumerate(self.server.parts):
                self.wfile.write(part)
                self.wfile.flush()
                if i == 0 and self.server.wait_for_chunk:
                    self.server.observed_live = self.server.wait_for_chunk.wait(3)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass


class StreamTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.requests = []
        self.server.redirect = False
        self.server.content_type = "text/event-stream; charset=utf-8"
        self.server.parts = [event("hello"), event(" world"), event(reason="stop"), DONE]
        self.server.wait_for_chunk = None
        self.server.observed_live = False
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def read(self, callback=lambda text: None):
        return gateway.stream_response("model", MESSAGES, on_text=callback, base_url=self.url)

    def test_stream_chunks_arrive_before_response_finishes(self):
        barrier = threading.Event()
        self.server.wait_for_chunk = barrier
        chunks = []
        def receive(text):
            chunks.append(text)
            barrier.set()
        self.assertEqual(self.read(receive), gateway.ChatResult("hello world"))
        self.assertEqual(chunks, ["hello", " world"])
        self.assertTrue(self.server.observed_live)
        path, headers, body = self.server.requests[0]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(headers["Accept"], "text/event-stream")
        self.assertTrue(body["stream"])
        self.assertEqual(body["messages"], MESSAGES)

    def test_role_comments_usage_and_crlf(self):
        self.server.parts = [b": keepalive\r\n\r\n", event(role="assistant"),
                             event("é\x1b[31m\n"), event(reason="stop"),
                             b'data: {"choices":[]}\n\n', DONE]
        self.assertEqual(self.read().text, "é[31m\n")

    def test_multiline_sse_data(self):
        self.server.parts = [b'data: {"choices": [\ndata: {"delta":{"content":"a"}}]}\n\n',
                             event(reason="stop"), DONE]
        self.assertEqual(self.read().text, "a")

    def test_length_finish(self):
        self.server.parts = [event("partial"), event(reason="length"), DONE]
        self.assertEqual(self.read(), gateway.ChatResult("partial", True))

    def test_disconnected_stream_is_not_success(self):
        self.server.parts = [event("partial"), event(reason="stop")]
        chunks = []
        with self.assertRaisesRegex(gateway.AIError, "disconnected"):
            self.read(chunks.append)
        self.assertEqual(chunks, ["partial"])

    def test_done_without_finish_rejected(self):
        self.server.parts = [event("partial"), DONE]
        with self.assertRaisesRegex(gateway.AIError, "finish reason"):
            self.read()

    def test_invalid_events_and_tool_calls(self):
        for data in (b"data: invalid\n\n", event(tool_calls=[{"id": "fake"}]),
                     event(reason="tool_calls"), b'data: {"choices":[{"delta":{"content":3}}]}\n\n'):
            self.server.parts = [data, DONE]
            with self.subTest(data=data), self.assertRaises(gateway.AIError):
                self.read()

    def _usage_trailer(self, reason, content=""):
        return b"data: " + json.dumps({
            "choices": [{"index": 0, "delta": {"role": "assistant", "content": content},
                         "finish_reason": reason}],
            "usage": {"total_tokens": 42}
        }).encode() + b"\n\n"

    def test_router_duplicate_terminal_usage_trailer(self):
        for reason in ("stop", "length"):
            with self.subTest(reason=reason):
                self.server.parts = [event("hello"), event("", reason=reason),
                                     self._usage_trailer(reason), DONE]
                chunks = []
                self.assertEqual(self.read(chunks.append), gateway.ChatResult("hello", reason == "length"))
                self.assertEqual(chunks, ["hello"])

    def test_repeated_finish_without_usage_rejected(self):
        self.server.parts = [event("hello"), event(reason="stop"), event(reason="stop"), DONE]
        with self.assertRaises(gateway.AIError):
            self.read()

    def test_conflicting_terminal_usage_rejected(self):
        self.server.parts = [event("hello"), event(reason="stop"), self._usage_trailer("length"), DONE]
        with self.assertRaises(gateway.AIError):
            self.read()

    def test_terminal_usage_with_extra_text_rejected(self):
        self.server.parts = [event("hello"), event(reason="stop"), self._usage_trailer("stop", "extra"), DONE]
        with self.assertRaises(gateway.AIError):
            self.read()

    def test_multiple_duplicate_usage_trailers_rejected(self):
        self.server.parts = [event("hello"), event(reason="stop"), self._usage_trailer("stop"),
                             self._usage_trailer("stop"), DONE]
        with self.assertRaises(gateway.AIError):
            self.read()

    def test_provider_error_events_never_treated_as_success(self):
        for data in (
            {"error": {"message": "private upstream details"}, "choices": []},
            {"choices": [{"error": {"message": "private upstream details"},
                          "delta": {}, "finish_reason": "stop"}]},
        ):
            self.server.parts = [event("partial"), event(reason="stop"),
                                 b"data: " + json.dumps(data).encode() + b"\n\n", DONE]
            with self.assertRaisesRegex(gateway.AIError, "provider reported a stream error") as error:
                self.read()
            self.assertNotIn("private upstream details", str(error.exception))

    def test_reject_content_after_finish(self):
        self.server.parts = [event("hello"), event(reason="stop"), event("extra"), DONE]
        with self.assertRaises(gateway.AIError):
            self.read()

    def test_total_wire_limit(self):
        with patch.object(gateway, "MAX_RESPONSE_BYTES", 30):
            with self.assertRaisesRegex(gateway.AIError, "size limit"):
                self.read()

    def test_line_limit(self):
        with patch.object(gateway, "MAX_SSE_LINE_BYTES", 10):
            with self.assertRaisesRegex(gateway.AIError, "line exceeded"):
                self.read()

    def test_event_limit(self):
        with patch.object(gateway, "MAX_SSE_EVENT_BYTES", 10):
            with self.assertRaisesRegex(gateway.AIError, "event exceeded"):
                self.read()

    def test_wrong_content_type(self):
        self.server.content_type = "application/json"
        with self.assertRaisesRegex(gateway.AIError, "SSE stream"):
            self.read()

    def test_redirect_rejected(self):
        self.server.redirect = True
        with self.assertRaisesRegex(gateway.AIError, "HTTP 307"):
            self.read()
        self.assertEqual(len(self.server.requests), 1)

    def test_callback_interrupt_propagates(self):
        def cancel(text):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.read(cancel)


class IntegrationTests(unittest.TestCase):
    def test_one_shot_stream_prints_text_once(self):
        def fake(*args, on_text, **kwargs):
            on_text("hello")
            on_text(" world")
            return gateway.ChatResult("hello world")
        with patch.object(gateway, "stream_response", side_effect=fake), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cli.main(["ai", "--model", "local", "--stream", "hi"]), 0)
        self.assertEqual(output.getvalue(), "hello world\n")

    def test_failed_stream_not_retained(self):
        c = conv.Conversation("local", stream=True)
        with patch.object(gateway, "stream_response", side_effect=[
            gateway.ChatResult("one"), gateway.AIError("disconnected"), gateway.ChatResult("two")
        ]) as stream:
            c.ask("first", on_text=lambda text: None)
            with self.assertRaises(gateway.AIError):
                c.ask("failed", on_text=lambda text: None)
            c.ask("second", on_text=lambda text: None)
        self.assertEqual([m["content"] for m in stream.call_args.args[1]], ["first", "one", "second"])

    def test_chat_stream_cancel_keeps_session_and_previous_turn(self):
        c = conv.Conversation("local", stream=True)
        def fake(*args, on_text, **kwargs):
            if args[1][-1]["content"] == "cancel":
                on_text("partial")
                raise KeyboardInterrupt
            on_text("answer")
            return gateway.ChatResult("answer")
        with patch("builtins.input", side_effect=["first", "cancel", "second", "/exit"]), \
                patch.object(gateway, "stream_response", side_effect=fake) as stream, \
                redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(conv.run(c), 0)
        self.assertIn("AI > partial\n", output.getvalue())
        self.assertIn("cancelled", errors.getvalue())
        self.assertEqual([m["content"] for m in stream.call_args.args[1]], ["first", "answer", "second"])
        self.assertEqual(c.turn_count, 0)
