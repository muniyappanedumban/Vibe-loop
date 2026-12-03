"""The path the routes are chosen by. Never decide anything (a permission, a switch, a limit) by request.url or by scope["path"] alone: with a root_path neither need be the same."""

def route_path(scope) -> str:
    """Starlette's own rule (get_route_path), character for character: root_path is neither trimmed nor cleaned. Two differences, on purpose: the APP's root_path is taken (a mounted app adds
    its prefix to root_path and keeps the first one as app_root_path), so a mount never shortens the path here; and exactly the root is "/", not ""."""
    path = scope["path"]; root = scope["app_root_path"] if "app_root_path" in scope else scope.get("root_path", "")
    if not root or not path.startswith(root): return path
    if path == root: return "/"
    return path[len(root):] if path[len(root)] == "/" else path


def without_prefix(scope, prefix: str):
    """The scope with `prefix` (e.g. "/v1") taken off the front of the ROUTE path, behind any root_path; None when the route path doesn't start
    with it. path and raw_path keep the root_path in front (as Starlette expects), so routing and every check see the plain route."""
    rp = route_path(scope)
    if not (rp == prefix or rp.startswith(prefix + "/")): return None
    path = scope["path"]; head = path[:len(path) - len(rp)] if rp != "/" else path
    new = head + (rp[len(prefix):] or "/")
    raw = scope.get("raw_path") or b""; rhead = head.encode()
    nraw = rhead + raw[len(rhead) + len(prefix):] if raw.startswith(rhead + prefix.encode()) else new.encode()
    return {**scope, "path": new, "raw_path": nraw or new.encode()}
