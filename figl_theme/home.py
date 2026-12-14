"""Build the home page (launcher) from Alliance Auth's own side menu."""

# Standard Library
from dataclasses import dataclass, field

# Django
from django.http import HttpRequest
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _

# Alliance Auth
from allianceauth.hooks import get_hooks
from allianceauth.menu.constants import DEFAULT_FOLDER_ICON_CLASSES
from allianceauth.menu.core import menu_item_hooks, smart_sync
from allianceauth.menu.models import MenuItem

LAUNCHER_ITEM_TEMPLATE = "figl_theme/home/launcher_item.html"

SECTION_COLORS = ("teal", "info", "danger", "warning", "violet", "muted")


@dataclass
class LauncherSection:
    """A group of launcher cards: a menu folder, or the top-level items."""

    id: str
    name: str
    icon: str
    color: str = "teal"
    items: list = field(default_factory=list)


def _menu_hooks() -> dict:
    """Return the registered menu item hooks, keyed like AA's MenuItem.hook_hash."""
    hooks = {}
    for hook_fn in get_hooks("menu_item_hook"):
        hook = hook_fn()
        hooks[menu_item_hooks.generate_hash(hook)] = hook
    return hooks


def _user_has_access(item: MenuItem, user) -> bool:
    """
    Apply the per-item permissions an admin can set on menu links.

    Alliance Auth 5 added MenuItem.permissions / user_has_access(); the side menu
    checks it for link items. Older versions have no such restriction.
    """
    check = getattr(item, "user_has_access", None)
    return check(user) if check else True


def _render_item(request: HttpRequest, item: MenuItem, hooks: dict) -> str:
    """
    Render one menu item as a launcher card, or "" if the user can't see it.

    App items are rendered through their own MenuItemHook.render(), exactly like
    the side menu, so each app's permission check (returning "") is respected.
    Link items honour the permissions an admin set on them (Alliance Auth 5+).
    """
    if item.is_app_item:
        hook = hooks.get(item.hook_hash)
        if hook is None:
            return ""  # app was removed but its menu row hasn't been synced yet
    else:
        if not _user_has_access(item, request.user):
            return ""
        hook = item.to_hook_obj()

    hook.template = LAUNCHER_ITEM_TEMPLATE
    # render() returns template output (already escaped); strip() drops SafeString
    return mark_safe((hook.render(request) or "").strip())  # nosec B308 B703


def build_launcher(request: HttpRequest) -> list:
    """
    Return the launcher sections the current user may see.

    Mirrors allianceauth.menu.templatetags.menu_menu_items.render_menu:
    - hidden menu items are skipped,
    - app items the user has no permission for are skipped,
    - menu folders become sections, top-level items go in a "General" section,
    - empty sections are dropped.
    """
    smart_sync.sync_menu()
    hooks = _menu_hooks()

    general = LauncherSection(id="general", name=_("General"), icon="fa-solid fa-house")
    folders = {}
    order = []  # top-level order: folders by their position, general first

    menu_items = [
        item
        for item in MenuItem.objects.order_by("order", "text")
        if not item.is_hidden
    ]

    # Pass 1: top-level items and folders (in menu order)
    for item in menu_items:
        if item.is_child:
            continue
        if item.is_folder:
            folders[item.id] = LauncherSection(
                id=f"folder-{item.id}",
                name=item.text,
                icon=item.classes or DEFAULT_FOLDER_ICON_CLASSES,
            )
            order.append(folders[item.id])
            continue
        html = _render_item(request, item, hooks)
        if html:
            general.items.append(html)

    # Pass 2: items inside folders (children of hidden folders are skipped)
    for item in menu_items:
        if not item.is_child or item.is_folder:
            continue
        section = folders.get(item.parent_id)
        if section is None:
            continue
        html = _render_item(request, item, hooks)
        if html:
            section.items.append(html)

    sections = [s for s in [general, *order] if s.items]
    for index, section in enumerate(sections):
        section.color = SECTION_COLORS[index % len(SECTION_COLORS)]
    return sections
