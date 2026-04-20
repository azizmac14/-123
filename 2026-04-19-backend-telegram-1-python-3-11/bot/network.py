import os
from urllib.request import getproxies

from aiohttp import ClientSession
from aiogram import __version__
from aiogram.client.session.aiohttp import AiohttpSession, SERVER_SOFTWARE, USER_AGENT


def _set_env_proxy(key: str, value: str) -> None:
    """Set an environment proxy variable only when it is absent."""
    if not os.environ.get(key):
        os.environ[key] = value


def prepare_proxy_environment(explicit_proxy: str | None = None) -> None:
    """
    Sync Windows/system proxy settings with environment variables for aiohttp.

    urllib on Windows can discover proxy settings from the OS, but aiohttp
    mostly relies on environment variables together with trust_env=True.
    """
    if explicit_proxy:
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            _set_env_proxy(key, explicit_proxy)
        return

    proxies = getproxies()
    http_proxy = proxies.get("http")
    https_proxy = proxies.get("https") or http_proxy

    if http_proxy:
        _set_env_proxy("HTTP_PROXY", http_proxy)
        _set_env_proxy("http_proxy", http_proxy)

    if https_proxy:
        _set_env_proxy("HTTPS_PROXY", https_proxy)
        _set_env_proxy("https_proxy", https_proxy)


class SystemProxyAiohttpSession(AiohttpSession):
    """Aiogram session that respects Windows and environment proxy settings."""

    def __init__(self, proxy_url: str | None = None) -> None:
        super().__init__()
        self.proxy_url = proxy_url

    async def create_session(self) -> ClientSession:
        if self._should_reset_connector:
            await self.close()

        if self._session is None or self._session.closed:
            prepare_proxy_environment(self.proxy_url)
            self._session = ClientSession(
                connector=self._connector_type(**self._connector_init),
                headers={
                    USER_AGENT: f"{SERVER_SOFTWARE} aiogram/{__version__}",
                },
                trust_env=True,
            )
            self._should_reset_connector = False

        return self._session
