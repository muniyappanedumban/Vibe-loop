"""The path the routes are chosen by. Never decide anything (a permission, a switch, a limit) by request.url or by scope["path"] alone: with a root_path neither need be the same."""

def route_path(scope) -> str:
    """Starlette's own rule (get_route_path), character for character: root_path is neither trimmed nor cleaned. Two differences, on purpose: the APP's root_path is taken (a mounted app adds
    its prefix to root_path and keeps the first one as app_root_path), so a mount never shortens the path here; and exactly the root is "/", not ""."""
    path = scope["path"]; root = scope["app_root_path"] if "app_root_path" in scope else scope.get("root_path", "")
    if not root or not path.startswith(root): return path
    if path == root: return "/"
    return path[len(root):] if path[len(root)] == "/" else path
