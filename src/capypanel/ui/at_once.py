from capypanel.core.i18n import _

AT_ONCE = 10


def at_once_note(asked: int) -> str:
    if asked <= AT_ONCE:
        return ""
    return _("Only the first {n} open at once.").format(n=AT_ONCE)
