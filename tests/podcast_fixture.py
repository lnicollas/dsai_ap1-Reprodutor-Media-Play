"""Fake network for podcast tests: maps URLs to (status, headers, body)."""

import io
from unittest.mock import patch

RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
<channel>
  <title>Conversas</title><itunes:author>Equipe</itunes:author>
  <description>&lt;p&gt;Um &lt;b&gt;podcast&lt;/b&gt;&lt;/p&gt;</description>
  <itunes:image href="https://cdn.example.com/capa.jpg"/>
  <item><title>Ep 1</title><guid>ep-1</guid><pubDate>Mon, 02 Nov 2026 10:00:00 GMT</pubDate>
    <itunes:duration>1:00:00</itunes:duration><description>Primeiro</description>
    <enclosure url="https://cdn.example.com/ep1.mp3" type="audio/mpeg" length="1000"/></item>
  <item><title>Ep 2</title><guid>ep-2</guid><pubDate>Tue, 03 Nov 2026 10:00:00 GMT</pubDate>
    <itunes:duration>59:30</itunes:duration>
    <enclosure url="https://cdn.example.com/ep2.m4a" type="audio/x-m4a"/></item>
  <item><title>Sem áudio</title><guid>ep-3</guid></item>
</channel></rss>""".encode("utf-8")


class FakeResponse(io.BytesIO):
    def __init__(self, status, headers, body):
        super().__init__(body)
        self.status = status
        self.headers = headers

    def getcode(self):
        return self.status


class FakeNetwork:
    def __init__(self, routes):
        self.routes = routes
        self.requested = []

    def __call__(self, url):
        self.requested.append(url)
        status, headers, body = self.routes[url]
        return FakeResponse(status, headers, body)

    def start(self, case, public=True):
        opener = patch("core.podcast_feed._open", self)
        opener.start()
        case.addCleanup(opener.stop)
        if public:
            host = patch("core.podcast_feed._public_host", lambda host: None)
            host.start()
            case.addCleanup(host.stop)
