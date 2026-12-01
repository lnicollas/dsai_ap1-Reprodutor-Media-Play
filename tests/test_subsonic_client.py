from hashlib import md5
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from core import subsonic_client as sc

HOST = "music.example.org"
PUBLIC_IP = "93.184.216.34"


def resolver(host, port, **kwargs):
    address = "10.0.0.7" if host == "evil.example.org" else PUBLIC_IP
    return [(2, 1, 6, "", (address, port))]


def public_client(responses, **kwargs):
    return sc.SubsonicClient(
        f"https://{HOST}", "ana", "segredo-muito-forte",
        transport=FakeTransport(responses), resolver=resolver, **kwargs,
    )


def ok_response(body=b'{"subsonic-response":{"status":"ok"}}'):
    return sc._Response(200, {"Content-Type": "application/json"}, body)


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, url, headers, timeout, opener=None):
        self.calls.append((url, dict(headers), timeout))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class SubsonicClientTests(__import__("unittest").TestCase):
    def test_auth_params_are_tokenized_and_secrets_are_redacted(self):
        transport = FakeTransport([ok_response()])
        client = sc.SubsonicClient(
            f"https://{HOST}", "ana", "segredo-muito-forte",
            transport=transport, resolver=resolver,
        )
        with patch.object(sc.secrets, "token_hex", return_value="salt1234"):
            client.ping()
        query = parse_qs(urlsplit(transport.calls[0][0]).query)
        self.assertEqual(query["u"], ["ana"])
        self.assertEqual(query["s"], ["salt1234"])
        self.assertEqual(query["t"], [md5(b"segredo-muito-fortesalt1234").hexdigest()])
        self.assertEqual(query["v"], [sc.API_VERSION])
        self.assertEqual(query["c"], [sc.APP_CLIENT])
        self.assertEqual(query["f"], ["json"])
        self.assertNotIn("segredo-muito-forte", transport.calls[0][0])
        for secret in ("segredo-muito-forte", query["t"][0], query["s"][0]):
            self.assertNotIn(secret, repr(client))

    def test_server_validation_rejects_http_ports_literals_and_private_dns(self):
        for value, message in (
            (f"http://{HOST}", sc.MSG_INVALID_SERVER),
            (f"https://{HOST}:8443", sc.MSG_INVALID_SERVER),
            ("https://127.0.0.1", sc.MSG_UNSAFE_HOST),
        ):
            with self.subTest(value=value), self.assertRaises(sc.ConfigError) as error:
                sc.validate_server(value, resolver)
            self.assertEqual(str(error.exception), message)
        with self.assertRaises(sc.ConfigError) as private:
            sc.SubsonicClient("https://a.example.org", "ana", "segredo", resolver=lambda *a, **k: [(2, 1, 6, "", ("10.1.2.3", 443))])
        self.assertEqual(str(private.exception), sc.MSG_UNSAFE_HOST)

    def test_redirects_are_manual_and_revalidated(self):
        bad_dns = sc._Response(302, {"Location": "https://evil.example.org/rest/ping.view"}, b"")
        client = public_client([bad_dns])
        with self.assertRaises(sc.UnsafeURL) as unsafe:
            client.ping()
        self.assertEqual(str(unsafe.exception), sc.MSG_UNSAFE_URL)

        other_host = sc._Response(302, {"Location": "https://other.example.org/rest/ping.view"}, b"")
        client = public_client([other_host])
        with self.assertRaises(sc.UnsafeURL):
            client.ping()

        redirects = [sc._Response(302, {"Location": f"https://{HOST}/hop{i}"}, b"") for i in range(4)]
        client = public_client(redirects)
        with self.assertRaises(sc.UnsafeURL):
            client.ping()
        self.assertEqual(len(client._transport.calls), 4)

    def test_transport_failure_never_exposes_private_details(self):
        client = public_client([OSError(f"falha em https://user:pass@{HOST}")])
        with self.assertRaises(sc.NetworkError) as error:
            client.ping()
        self.assertEqual(str(error.exception), sc.MSG_UNAVAILABLE)

    def test_json_errors_and_limits_are_bounded(self):
        client = public_client([ok_response(b"nao-e-json")])
        with self.assertRaises(sc.ProtocolError) as bad:
            client.ping()
        self.assertEqual(str(bad.exception), sc.MSG_INVALID_JSON)

        client = public_client([ok_response(b"x" * (sc.MAX_JSON_BYTES + 1))])
        with self.assertRaises(sc.LimitError) as large:
            client.ping()
        self.assertEqual(str(large.exception), sc.MSG_TOO_LARGE)

        client = public_client([ok_response(b'{"subsonic-response":{"status":"failed","error":{"code":"40"}}}')])
        with self.assertRaises(sc.AuthError) as auth:
            client.ping()
        self.assertEqual(str(auth.exception), sc.MSG_AUTH)

        client = public_client([ok_response(b'{"subsonic-response":{"status":"failed","error":{"code":"72"}}}')])
        with self.assertRaises(sc.ProtocolError) as refused:
            client.ping()
        self.assertEqual(str(refused.exception), sc.MSG_API_ERROR.format(code="72"))

    def test_stream_range_audio_and_header_filtering(self):
        headers = {
            "Content-Type": "audio/mpeg; charset=binary", "Content-Range": "bytes 0-9/100",
            "Content-Length": "10", "Accept-Ranges": "bytes", "ETag": "abc",
            "X-Subsonic-Token": "nao-deve-sair",
        }
        client = public_client([sc._Response(206, headers, b"0123456789")])
        result = client.stream("faixa-1", range_header="bytes=0-9", max_bytes=64)
        self.assertEqual(result.body, b"0123456789")
        self.assertEqual(result.status, 206)
        self.assertEqual(result.content_type, "audio/mpeg")
        self.assertEqual(
            result.headers,
            {"content-type": "audio/mpeg; charset=binary", "content-range": "bytes 0-9/100",
             "content-length": "10", "accept-ranges": "bytes", "etag": "abc"},
        )
        self.assertNotIn("x-subsonic-token", result.headers)
        self.assertNotIn(b"0123456789", repr(result).encode())
        self.assertEqual(client._transport.calls[0][1]["Range"], "bytes=0-9")

        for bad in ("bytes=0-;rm -rf", "0-9", "bytes=abc"):
            with self.subTest(bad=bad), self.assertRaises(sc.ProtocolError) as error:
                public_client([]).stream("faixa-1", range_header=bad)
            self.assertEqual(str(error.exception), sc.MSG_BAD_RANGE)

    def test_stream_rejects_non_audio_and_oversized_responses(self):
        client = public_client([sc._Response(200, {"Content-Type": "text/html"}, b"erro")])
        with self.assertRaises(sc.ProtocolError) as bad:
            client.stream("faixa-1")
        self.assertEqual(str(bad.exception), sc.MSG_BAD_AUDIO)

        client = public_client([sc._Response(200, {"Content-Type": "audio/mpeg", "Content-Length": "100"}, b"x")])
        with self.assertRaises(sc.LimitError) as large:
            client.stream("faixa-1", max_bytes=10)
        self.assertEqual(str(large.exception), sc.MSG_TOO_LARGE)


if __name__ == "__main__":
    __import__("unittest").main()
