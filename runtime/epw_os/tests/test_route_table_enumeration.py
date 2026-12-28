"""Punkt 0: reading the route table must not depend on FastAPI's internals.

The security test that walks every route demanding a login used to ask
`app.routes` and filter by `isinstance(route, APIRoute)`. That works on
the pinned FastAPI 0.111.0, where include_router flattens, and quietly
stops working on 0.170.0, where `app.routes` holds one `_IncludedRouter`
per include and the isinstance matches none of its routes.

Measured on the same three-route app:

    0.111.0   old method 3 routes     new method 3 routes
    0.170.0   old method 1 route      new method 3 routes

Nothing breaks on 0.170 - the test simply runs against a third of the
table and reports success. That is the failure these tests exist to make
impossible: an unreadable or partially-read table must be an error, not
a shorter list.

Only the version pin holds the old shape today, and nobody installs what
is pinned (see test_pinned_versions_are_what_is_installed.py), so the
newer shape is a thing that happens, not a thing that might.
"""
import pytest
from fastapi import APIRouter, FastAPI
from fastapi.responses import HTMLResponse

from epw_os.tests._route_table import ApiRoute, RouteTableError, api_paths, api_routes


def _app_with_an_included_router(include_prefix: str = ""):
    app = FastAPI()

    @app.get("/api/v1/tags")
    def tags():                                      # noqa: ANN202
        return []

    router = APIRouter(prefix="/api/v1")

    @router.get("/connect")
    def connect():                                   # noqa: ANN202
        return {}

    @router.post("/connect/{device_id}/command")
    def command(device_id: str):                     # noqa: ANN202
        return {}

    app.include_router(router, prefix=include_prefix)

    @app.get("/", include_in_schema=False)
    def root():                                      # noqa: ANN202
        return HTMLResponse("x")

    return app


# --- both shapes, whichever one this FastAPI uses ----------------------------

def test_a_routers_routes_are_found_not_only_the_apps_own():
    """The one that matters. On the shape where include_router does not
    flatten, the naive filter sees only /api/v1/tags."""
    paths = api_paths(_app_with_an_included_router())

    assert "/api/v1/tags" in paths, "the app's own route"
    assert "/api/v1/connect" in paths, "the INCLUDED router's route - the regression"
    assert "/api/v1/connect/{device_id}/command" in paths


def test_the_include_prefix_is_applied_to_what_it_includes():
    """The effective path is what a client calls. A router included
    under a prefix whose routes were reported without it would send the
    security walk to URLs that do not exist - every one answering 404,
    every one looking like it needed no login."""
    paths = api_paths(_app_with_an_included_router(include_prefix="/extra"))

    assert "/extra/api/v1/connect" in paths, sorted(paths)
    assert "/api/v1/connect" not in paths


def test_the_panel_is_returned_too_and_the_caller_decides_what_is_api():
    """"/" comes back like any other route, because it IS an APIRoute -
    FastAPI makes every @app.get one, include_in_schema or not, so no
    classification by type can tell the panel's redirect from the API.

    Which paths count as API is the caller's question and the security
    walk already answers it (`path.startswith("/api/")`). Teaching this
    function to guess would move that decision out of sight of the test
    that depends on it."""
    paths = api_paths(_app_with_an_included_router())

    assert "/" in paths
    assert {p for p in paths if p.startswith("/api/")} == {
        "/api/v1/tags", "/api/v1/connect", "/api/v1/connect/{device_id}/command"}


def test_each_route_carries_what_the_walk_needs():
    routes = {r.path: r for r in api_routes(_app_with_an_included_router())}

    assert "GET" in routes["/api/v1/connect"].methods
    assert routes["/api/v1/connect/{device_id}/command"].param_names == ("device_id",)
    assert isinstance(routes["/api/v1/tags"], ApiRoute)


def test_a_path_registered_twice_is_reported_twice():
    """Not deduplicated, deliberately. Two handlers on one path is a
    defect - the second can never be reached - and an enumerator that
    quietly folded them into one would be the reason nobody noticed.

    (The `_seen` guard inside api_routes is for the same CONTAINER being
    reached twice, which is bookkeeping, not duplication.)"""
    app = _app_with_an_included_router()
    extra = APIRouter(prefix="/api/v1")

    @extra.get("/twice")
    def twice():                                     # noqa: ANN202
        return {}

    app.include_router(extra)
    app.include_router(extra)

    paths = [r.path for r in api_routes(app)]
    assert paths.count("/api/v1/twice") == 2, paths


# --- "I cannot read this" is a failure, not a smaller answer -----------------

class _SomethingNew:
    """A future route kind: not an APIRoute, not an included router, no
    `.routes`, not a starlette leaf. Exactly the situation that made the
    old filter silently cover less."""


def test_an_unrecognised_entry_raises_instead_of_being_skipped():
    app = _app_with_an_included_router()
    app.routes.append(_SomethingNew())

    with pytest.raises(RouteTableError) as caught:
        api_routes(app)

    message = str(caught.value)
    assert "cannot enumerate routes" in message
    assert "_SomethingNew" in message, "the message must name what it could not read"
    assert "shorter list" in message, "and say why a shorter list would be the wrong answer"


def test_the_failure_is_not_swallowed_into_a_partial_result():
    """The subject is a security walk: a partial table is the one answer
    that must never be returned quietly."""
    app = _app_with_an_included_router()
    before = len(api_routes(app))
    app.routes.append(_SomethingNew())

    with pytest.raises(RouteTableError):
        api_routes(app)

    app.routes.pop()
    assert len(api_routes(app)) == before, "removing the unknown entry restores the full table"
