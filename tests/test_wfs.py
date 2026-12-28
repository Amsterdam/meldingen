from collections.abc import AsyncGenerator, AsyncIterator
from unittest.mock import patch

import httpx
import pytest
from meldingen_core.wfs import InvalidWfsProviderException

from meldingen.models import AssetType
from meldingen.wfs import ProxyWfsProvider, ProxyWfsProviderValidator, UrlProcessor


@pytest.mark.anyio
def test_get_url_from_parameters() -> None:
    processor = UrlProcessor()

    url = processor("https://example.com", "typename", filter="filtering")

    assert (
        url
        == "https://example.com?TYPENAMES=typename&SRSNAME=urn%3Aogc%3Adef%3Acrs%3AEPSG%3A%3A4326&OUTPUTFORMAT=application%2Fjson&SERVICE=WFS&REQUEST=GetFeature&VERSION=2.0.0&COUNT=1000&FILTER=filtering"
    )


def test_get_url_preserves_existing_query_without_filter() -> None:
    url = UrlProcessor()("https://example.com/wfs?api_key=test", "trees", count=2)
    parameters = httpx.URL(url).params

    assert parameters["api_key"] == "test"
    assert parameters["TYPENAMES"] == "trees"
    assert parameters["COUNT"] == "2"
    assert "FILTER" not in parameters


@pytest.mark.anyio
@pytest.mark.parametrize("close_early", [False, True])
async def test_wfs_provider_closes_streamed_response(close_early: bool) -> None:
    class Stream(httpx.AsyncByteStream):
        closed = False

        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield b"first"
            yield b"second"

        async def aclose(self) -> None:
            self.closed = True

    stream = Stream()
    response = httpx.Response(200, stream=stream)

    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.params["TYPENAMES"] == "trees"
        assert request.url.params["COUNT"] == "2"
        assert request.url.params["FILTER"] == "name=oak"
        return response

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        provider = ProxyWfsProvider("https://example.com/wfs", UrlProcessor(), client)
        iterator = await provider("trees", count=2, filter="name=oak")
        if close_early:
            assert isinstance(iterator, AsyncGenerator)
            assert await anext(iterator) == b"first"
            await iterator.aclose()
        else:
            assert [chunk async for chunk in iterator] == [b"first", b"second"]

    assert stream.closed
    assert response.is_closed


@pytest.mark.anyio
@pytest.mark.parametrize("status_code", [200, 503])
async def test_wfs_provider_validator_checks_capabilities(status_code: int) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/wfs"
        assert dict(request.url.params) == {"SERVICE": "WFS", "REQUEST": "GetCapabilities"}
        return httpx.Response(status_code)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    asset_type = AssetType("Trees", "meldingen.wfs.ProxyWfsProviderFactory", {"base_url": "https://example.com/wfs"}, 3)

    with patch("meldingen.wfs.AsyncClient", return_value=client):
        if status_code == 200:
            await ProxyWfsProviderValidator()(asset_type)
        else:
            with pytest.raises(InvalidWfsProviderException, match="WFS service validation failed") as error:
                await ProxyWfsProviderValidator()(asset_type)
            assert isinstance(error.value.__cause__, httpx.HTTPStatusError)

    assert client.is_closed
