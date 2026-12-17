"""Template context shared by every page (registered in settings.TEMPLATES)."""


def notifications(request):
    """Unread popup notifications for the signed-in user."""
    if not request.user.is_authenticated:
        return {"unread_notifications": []}
    unread = request.user.notifications.filter(is_read=False)[:10]
    return {"unread_notifications": unread}
