"""Every API route reachable from the app - or a loud failure.

WHY THIS EXISTS. The security test that walks the route table demanding a
login on each one asked FastAPI for `app.routes` and kept the entries
that were `isinstance(route, APIRoute)`. That is an implementation
detail, and it has already changed:

  FastAPI 0.111.0   include_router FLATTENS the router's routes into
                    app.routes, so each one is an APIRoute there
  FastAPI 0.170.0   app.routes holds one `_IncludedRouter` per
                    include_router call, whose routes live on
                    `.original_router` with the prefix on
                    `.include_context`; isinstance(r, APIRoute) matches
                    NONE of them

Measured, both versions, with the same three-route app:

  0.111.0   old method: 3 routes       new method: 3 routes
  0.170.0   old method: 1 route        new method: 3 routes

The 0.170 line is the whole point. Nothing breaks, nothing warns - the
security test simply runs against a third of the table and passes. A
test that quietly verifies less is worse than one that fails, because
its green reports work it never did.

Only the pin (FastAPI==0.111.0) keeps the old shape today, and nobody
installs what is pinned: this repository has already produced one
machine on SQLAlchemy 2.0.52 against a pinned 2.0.30 and another on
FastAPI 0.169.1 against a pinned 0.111.0.

SO: enumeration understands both shapes, descends through anything that
carries routes, applies the prefixes it collects on the way down, and
RAISES on an entry it cannot classify. For a test whose subject is
"nothing is reachable without a login", an unreadable table is a
negative result, never a shorter list.
"""
from dataclasses import dataclass

from fastapi.routing import APIRoute, APIWebSocketRoute
from starlette.routing import Mount, Route, WebSocketRoute


class RouteTableError(RuntimeError):
    """The route table has a shape this code cannot read.

    Deliberately not a warning and not a shorter list: the caller is
    asking "is every route behind a login", and a table that cannot be
    read means nobody knows.
    """


@dataclass(frozen=True)
class ApiRoute:
    """One route, as the caller needs it - independent of how this
    FastAPI version happens to store it.

    `path` is the EFFECTIVE path, with every prefix collected on the way
    down already applied, so it is what a client would actually call.
    """
    path: str
    methods: frozenset
    param_names: tuple
    endpoint_name: str


# Leaf entries that are NOT API routes and are correctly skipped: the
# panel's "/" redirect and its static pages. Listed by type so that
# something NEW appearing here is a failure rather than a silent
# omission.
_NON_API_LEAVES = (Route, WebSocketRoute)


def _as_record(route, prefix: str) -> ApiRoute:
    return ApiRoute(
        path=prefix + route.path,
        methods=frozenset(route.methods or ()) if getattr(route, "methods", None) else frozenset(),
        param_names=tuple(getattr(route, "param_convertors", {}) or ()),
        endpoint_name=getattr(route, "name", "") or "",
    )


def api_routes(app, prefix: str = "", _seen=None) -> list:
    """Every API route reachable from `app`, whatever shape this FastAPI
    version stores them in, as ApiRoute records.

    Raises RouteTableError on an entry that is neither a route nor a
    container this code recognises.
    """
    found = []
    _seen = _seen if _seen is not None else set()

    for entry in getattr(app, "routes", []):
        key = (id(entry), prefix)
        if key in _seen:
            continue                        # a router included twice is still one table
        _seen.add(key)

        # 1. A route, flattened into the table (FastAPI <= ~0.112).
        if isinstance(entry, (APIRoute, APIWebSocketRoute)):
            found.append(_as_record(entry, prefix))
            continue

        # 2. An included router kept whole (FastAPI >= ~0.113). Matched
        #    STRUCTURALLY, not by the private class name, which has been
        #    renamed once already: it is the thing that remembers both
        #    the router it included and the context it included it with.
        original = getattr(entry, "original_router", None)
        context = getattr(entry, "include_context", None)
        if original is not None and context is not None:
            found.extend(api_routes(original, prefix + (getattr(context, "prefix", "") or ""), _seen))
            continue

        # 3. Anything else that carries routes: Mount, APIRouter, and
        #    whatever shape comes next. A Mount's own path prefixes what
        #    is inside it.
        if hasattr(entry, "routes"):
            found.extend(api_routes(entry, prefix + (getattr(entry, "path", "") or ""), _seen))
            continue

        # 4. A leaf that is deliberately not part of the API.
        if isinstance(entry, _NON_API_LEAVES):
            continue

        raise RouteTableError(
            f"cannot enumerate routes: {type(entry).__module__}.{type(entry).__name__} "
            f"is neither an API route, nor an included router, nor a container with "
            f".routes, nor a known non-API leaf. The route table cannot be read, so "
            f"NOTHING that walks it has been verified - treat this as a failure, not "
            f"as a shorter list."
        )
    return found


def api_paths(app) -> set:
    """Just the effective paths - what a "is this router mounted" check
    needs."""
    return {route.path for route in api_routes(app)}
