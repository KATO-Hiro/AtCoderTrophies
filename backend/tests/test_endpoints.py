"""HTTP-level tests for the API endpoints.

The crud functions are patched in the ``api.main`` namespace, so these tests do not
reach the AtCoder Problems API. They pin down status codes, response bodies and CORS
headers so that FastAPI / Starlette / Pydantic upgrades cannot change them silently.
"""

from collections.abc import Generator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import Any
from unittest.mock import patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from api.constants import API_V1

USER_NAME = "chokudai"

# Same value as NOT_AVAILABLE in api.main.read_atcoder_problems_statistics_api
NOT_AVAILABLE = -999_999_999

# Every number below is distinct, so a mix-up between statistics changes the response.
ACCEPTED_COUNT: dict[str, int] = {"count": 3000, "rank": 15}
RATED_POINT_SUM: dict[str, int] = {"count": 500000, "rank": 50}
LONGEST_STREAK: dict[str, int] = {"count": 365, "rank": 70}
ACCEPTED_COUNT_BY_LANGUAGE = [
    {"language": "C++", "count": 2500, "rank": 25},
    {"language": "Python", "count": 800, "rank": 900},
]

INTERNAL_SERVER_ERROR = {"detail": "Internal server error"}


def _patch_crud(name: str, **kwargs: Any) -> Any:
    """Patch a crud function where api.main looks it up."""

    return patch(f"api.main.{name}", **kwargs)


@dataclass(frozen=True)
class SingleStatEndpoint:
    """An endpoint that returns one {"count", "rank"} statistic from one crud function."""

    path: str
    crud_name: str
    payload: dict[str, int]
    not_found_detail: str

    @property
    def url(self) -> str:
        return f"{API_V1}/{self.path}/{USER_NAME}"


SINGLE_STAT_ENDPOINTS = [
    SingleStatEndpoint("ac_count", "read_accepted_count_by_user_name", ACCEPTED_COUNT, f"Not found {USER_NAME}."),
    SingleStatEndpoint("rated_point_sum", "read_rated_point_sum_by_user_name", RATED_POINT_SUM, f"{USER_NAME} was not found."),
    SingleStatEndpoint("longest_streak", "read_longest_streak_by_user_name", LONGEST_STREAK, f"Not found {USER_NAME}."),
]


@pytest.mark.parametrize("endpoint", SINGLE_STAT_ENDPOINTS, ids=lambda endpoint: endpoint.path)
class TestSingleStatEndpoints:
    def test_ok(self, client: TestClient, endpoint: SingleStatEndpoint) -> None:
        with _patch_crud(endpoint.crud_name, return_value=endpoint.payload) as mock:
            response = client.get(endpoint.url)

        assert response.status_code == status.HTTP_200_OK
        assert response.headers["content-type"] == "application/json"
        assert response.json() == endpoint.payload
        mock.assert_called_once_with(USER_NAME)

    def test_not_found(self, client: TestClient, endpoint: SingleStatEndpoint) -> None:
        with _patch_crud(endpoint.crud_name, return_value=None) as mock:
            response = client.get(endpoint.url)

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json() == {"detail": endpoint.not_found_detail}
        mock.assert_called_once_with(USER_NAME)

    def test_internal_error(self, client: TestClient, endpoint: SingleStatEndpoint) -> None:
        with _patch_crud(endpoint.crud_name, side_effect=RuntimeError("boom")) as mock:
            response = client.get(endpoint.url)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json() == INTERNAL_SERVER_ERROR
        mock.assert_called_once_with(USER_NAME)


class TestAcceptedCountByLanguageEndpoint:
    path = f"{API_V1}/ac_count_by_lang/{USER_NAME}"
    crud_name = "read_accepted_count_by_language_using_user_name"

    def test_ok(self, client: TestClient) -> None:
        with _patch_crud(self.crud_name, return_value=ACCEPTED_COUNT_BY_LANGUAGE) as mock:
            response = client.get(self.path)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"languages": ACCEPTED_COUNT_BY_LANGUAGE}
        mock.assert_called_once_with(USER_NAME)

    def test_empty_list(self, client: TestClient) -> None:
        """Only None means "not found"; an empty list is a valid user with no accepted submissions."""

        with _patch_crud(self.crud_name, return_value=[]) as mock:
            response = client.get(self.path)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"languages": []}
        mock.assert_called_once_with(USER_NAME)

    def test_not_found(self, client: TestClient) -> None:
        with _patch_crud(self.crud_name, return_value=None) as mock:
            response = client.get(self.path)

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json() == {"detail": f"Not found {USER_NAME}."}
        mock.assert_called_once_with(USER_NAME)

    def test_internal_error(self, client: TestClient) -> None:
        with _patch_crud(self.crud_name, side_effect=RuntimeError("boom")) as mock:
            response = client.get(self.path)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json() == INTERNAL_SERVER_ERROR
        mock.assert_called_once_with(USER_NAME)


# Every crud function problems_stat_api calls, with its normal payload.
STATISTICS_CRUD_PAYLOADS: dict[str, Any] = {
    "read_accepted_count_by_language_using_user_name": ACCEPTED_COUNT_BY_LANGUAGE,
    "read_accepted_count_by_user_name": ACCEPTED_COUNT,
    "read_rated_point_sum_by_user_name": RATED_POINT_SUM,
    "read_longest_streak_by_user_name": LONGEST_STREAK,
}

EXPECTED_STATISTICS: dict[str, Any] = {
    "accepted_count": ACCEPTED_COUNT,
    "accepted_count_by_language": {"languages": ACCEPTED_COUNT_BY_LANGUAGE},
    "rated_point_sum": RATED_POINT_SUM,
    "longest_streak": LONGEST_STREAK,
}

NOT_AVAILABLE_STAT: dict[str, int] = {"count": NOT_AVAILABLE, "rank": NOT_AVAILABLE}

# (crud function that returns None, response key, value expected for that key)
MISSING_STATISTICS = [
    pytest.param("read_accepted_count_by_user_name", "accepted_count", NOT_AVAILABLE_STAT, id="accepted_count"),
    pytest.param(
        "read_accepted_count_by_language_using_user_name",
        "accepted_count_by_language",
        {"languages": []},
        id="accepted_count_by_language",
    ),
    pytest.param("read_rated_point_sum_by_user_name", "rated_point_sum", NOT_AVAILABLE_STAT, id="rated_point_sum"),
    pytest.param("read_longest_streak_by_user_name", "longest_streak", NOT_AVAILABLE_STAT, id="longest_streak"),
]


@contextmanager
def _patch_all_statistics(overrides: dict[str, dict[str, Any]] | None = None) -> Generator[dict[str, Any]]:
    """Patch every crud function problems_stat_api calls, so no call can reach the real API.

    Each function returns its normal payload unless ``overrides[name]`` gives other patch kwargs.
    Yields the mocks keyed by function name.
    """

    overrides = overrides or {}
    unknown = overrides.keys() - STATISTICS_CRUD_PAYLOADS.keys()
    assert not unknown, f"Unknown crud function(s) in overrides: {sorted(unknown)}"

    with ExitStack() as stack:
        yield {
            name: stack.enter_context(_patch_crud(name, **overrides.get(name, {"return_value": payload})))
            for name, payload in STATISTICS_CRUD_PAYLOADS.items()
        }


class TestProblemsStatisticsEndpoint:
    path = f"{API_V1}/problems_stat_api/{USER_NAME}"

    def test_ok(self, client: TestClient) -> None:
        with _patch_all_statistics() as mocks:
            response = client.get(self.path)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == EXPECTED_STATISTICS

        for mock in mocks.values():
            mock.assert_called_once_with(USER_NAME)

    @pytest.mark.parametrize(("crud_name", "key", "expected"), MISSING_STATISTICS)
    def test_one_statistic_missing(self, client: TestClient, crud_name: str, key: str, expected: dict[str, Any]) -> None:
        """Only the missing statistic falls back; the others keep their values."""

        with _patch_all_statistics({crud_name: {"return_value": None}}):
            response = client.get(self.path)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {**EXPECTED_STATISTICS, key: expected}

    def test_all_statistics_missing(self, client: TestClient) -> None:
        """Missing statistics fall back to NOT_AVAILABLE instead of returning 404."""

        with _patch_all_statistics({name: {"return_value": None} for name in STATISTICS_CRUD_PAYLOADS}):
            response = client.get(self.path)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {
            "accepted_count": NOT_AVAILABLE_STAT,
            "accepted_count_by_language": {"languages": []},
            "rated_point_sum": NOT_AVAILABLE_STAT,
            "longest_streak": NOT_AVAILABLE_STAT,
        }

    @pytest.mark.parametrize("crud_name", list(STATISTICS_CRUD_PAYLOADS))
    def test_internal_error(self, client: TestClient, crud_name: str) -> None:
        with _patch_all_statistics({crud_name: {"side_effect": RuntimeError("boom")}}) as mocks:
            response = client.get(self.path)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json() == INTERNAL_SERVER_ERROR
        # The 500 must come from this mock, not from an unpatched call.
        mocks[crud_name].assert_called_once_with(USER_NAME)


class TestCors:
    origin = "https://example.com"

    def test_simple_request(self, client: TestClient) -> None:
        response = client.get("/", headers={"Origin": self.origin})

        assert response.status_code == status.HTTP_200_OK
        assert response.headers["access-control-allow-origin"] == "*"

    def test_preflight(self, client: TestClient) -> None:
        response = client.options(
            f"{API_V1}/problems_stat_api/{USER_NAME}",
            headers={"Origin": self.origin, "Access-Control-Request-Method": "GET"},
        )

        allowed_methods = {method.strip() for method in response.headers["access-control-allow-methods"].split(",")}

        assert response.status_code == status.HTTP_200_OK
        assert response.headers["access-control-allow-origin"] == "*"
        # Pin the HTTP contract (2 hours) instead of reusing TWO_HOURS_IN_SECONDS, which api.main also uses.
        assert response.headers["access-control-max-age"] == "7200"
        assert allowed_methods == {"GET"}


def test_unknown_route(client: TestClient) -> None:
    response = client.get("/no/such/route")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json() == {"detail": "Not Found"}
