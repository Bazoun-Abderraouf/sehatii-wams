from . import api_client


def navigation(request):
    session = getattr(request, "session", None)
    if session is None or not session.get("access"):
        return {"nav_role": None}
    unread = None
    try:
        r = api_client.get(request, "/api/notifications/notifications/unread-count/", retry=False)
        if r.status_code == 200:
            unread = api_client.data(r).get("unread")
    except Exception:  # the badge must never break a page
        unread = None
    return {
        "nav_role": session.get("role"),
        "nav_name": session.get("full_name"),
        "nav_unread": unread,
    }
