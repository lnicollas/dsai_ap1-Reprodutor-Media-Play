"""Declarative provider catalog. No network, credentials or UI at import time.

Capabilities stay empty until an adapter is implemented and validated; `support`
records the highest level each platform allows, not a promise of current support.
"""

from core.providers.base import (
    AccessStatus,
    AuthMode,
    ProviderDescriptor,
    SupportLevel,
)

PROVIDERS = (
    ProviderDescriptor(
        id="spotify",
        name="Spotify",
        support=SupportLevel.USER_LIBRARY,
        access=AccessStatus.APP_REGISTRATION,
        auth_modes=(AuthMode.OAUTH_PKCE,),
        capabilities=(),
        api_hosts=("api.spotify.com",),
        auth_hosts=("accounts.spotify.com",),
        rate_per_minute=60,
        page_size=50,
        docs_url="https://developer.spotify.com/documentation/web-api",
    ),
    ProviderDescriptor(
        id="youtube",
        name="YouTube",
        support=SupportLevel.USER_LIBRARY,
        access=AccessStatus.APP_REGISTRATION,
        auth_modes=(AuthMode.OAUTH_PKCE,),
        capabilities=(),
        api_hosts=("www.googleapis.com", "youtube.googleapis.com"),
        auth_hosts=("accounts.google.com", "oauth2.googleapis.com"),
        rate_per_minute=30,
        page_size=25,
        docs_url="https://developers.google.com/youtube/v3",
    ),
    ProviderDescriptor(
        id="youtube_music",
        name="YouTube Music",
        support=SupportLevel.LINK_ONLY,
        access=AccessStatus.NO_PUBLIC_API,
        auth_modes=(AuthMode.NONE,),
        capabilities=(),
        api_hosts=(),
        auth_hosts=(),
        rate_per_minute=1,
        page_size=1,
        docs_url="https://music.youtube.com",
    ),
    ProviderDescriptor(
        id="apple_music",
        name="Apple Music",
        support=SupportLevel.USER_LIBRARY,
        access=AccessStatus.APP_REGISTRATION,
        auth_modes=(AuthMode.APP_CREDENTIALS,),
        capabilities=(),
        api_hosts=("api.music.apple.com",),
        auth_hosts=("appleid.apple.com",),
        rate_per_minute=30,
        page_size=25,
        docs_url="https://developer.apple.com/documentation/applemusicapi",
    ),
    ProviderDescriptor(
        id="deezer",
        name="Deezer",
        support=SupportLevel.USER_LIBRARY,
        access=AccessStatus.APP_REGISTRATION,
        auth_modes=(AuthMode.OAUTH_AUTHORIZATION_CODE,),
        capabilities=(),
        api_hosts=("api.deezer.com",),
        auth_hosts=("connect.deezer.com",),
        rate_per_minute=50,
        page_size=50,
        docs_url="https://developers.deezer.com/api",
    ),
    ProviderDescriptor(
        id="soundcloud",
        name="SoundCloud",
        support=SupportLevel.CATALOG,
        access=AccessStatus.APP_REGISTRATION,
        auth_modes=(AuthMode.OAUTH_AUTHORIZATION_CODE,),
        capabilities=(),
        api_hosts=("api.soundcloud.com",),
        auth_hosts=("secure.soundcloud.com",),
        rate_per_minute=30,
        page_size=50,
        docs_url="https://developers.soundcloud.com/docs/api/guide",
    ),
    ProviderDescriptor(
        id="tidal",
        name="Tidal",
        support=SupportLevel.LINK_ONLY,
        access=AccessStatus.PARTNER_APPROVAL,
        auth_modes=(AuthMode.NONE,),
        capabilities=(),
        api_hosts=("api.tidal.com",),
        auth_hosts=(),
        rate_per_minute=30,
        page_size=50,
        docs_url="https://developer.tidal.com/documentation",
    ),
    ProviderDescriptor(
        id="amazon_music",
        name="Amazon Music",
        support=SupportLevel.LINK_ONLY,
        access=AccessStatus.NO_PUBLIC_API,
        auth_modes=(AuthMode.NONE,),
        capabilities=(),
        api_hosts=(),
        auth_hosts=(),
        rate_per_minute=1,
        page_size=1,
        docs_url="https://developer.amazon.com/docs/music/overview.html",
    ),
)

_INDEX = {descriptor.id: descriptor for descriptor in PROVIDERS}
if len(_INDEX) != len(PROVIDERS):
    raise RuntimeError("duplicate provider id")


def get(provider_id):
    """Return one descriptor; unknown ids fail instead of inventing support."""
    return _INDEX[provider_id]


def ids():
    return tuple(descriptor.id for descriptor in PROVIDERS)
