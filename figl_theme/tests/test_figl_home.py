"""
Figl Theme home page tests: the launcher on Alliance Auth's dashboard
"""

# Standard Library
from unittest.mock import patch

# Django
from django.contrib.auth.models import Permission, User
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

# Alliance Auth
from allianceauth import hooks
from allianceauth.menu.core import menu_item_hooks, smart_sync
from allianceauth.menu.hooks import MenuItemHook
from allianceauth.menu.models import MenuItem
from allianceauth.tests.auth_utils import AuthUtils

# AA Figl Theme
from figl_theme.home import build_launcher

GATED_PERM = "auth.view_user"
ADMIN_STATUS = "allianceauth.templatetags.admin_status"


class GatedMenuItem(MenuItemHook):
    """A test app menu item that, like real apps, hides itself without a permission."""

    def __init__(self):
        MenuItemHook.__init__(
            self, "Secret Ops", "fa-solid fa-user-secret", "authentication:dashboard"
        )

    def render(self, request):
        if request.user.has_perm(GATED_PERM):
            return MenuItemHook.render(self, request)
        return ""


def _register_gated_hook():
    return GatedMenuItem()


def _labels(sections) -> str:
    return " ".join(str(item) for section in sections for item in section.items)


class LauncherTestCase(TestCase):
    """Registers the gated test hook for the duration of the test class."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        hooks.get_hooks("menu_item_hook")  # make sure the registry is loaded
        hooks.register("menu_item_hook", _register_gated_hook)

    @classmethod
    def tearDownClass(cls):
        hooks._hooks["menu_item_hook"].remove(_register_gated_hook)
        smart_sync.reset_menu_items_sync()
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        cls.member = AuthUtils.create_member("pilot")
        AuthUtils.add_main_character_2(cls.member, "Pilot One", 1001, corp_name="FIGL")
        cls.officer = AuthUtils.create_member("officer")
        AuthUtils.add_main_character_2(cls.officer, "Officer", 1002, corp_name="FIGL")
        app_label, codename = GATED_PERM.split(".")
        cls.officer.user_permissions.add(
            Permission.objects.get(content_type__app_label=app_label, codename=codename)
        )
        cls.admin = User.objects.create_superuser("boss", "boss@example.com", "x")
        AuthUtils.add_main_character_2(cls.admin, "Boss", 1003, corp_name="FIGL")

    def setUp(self):
        smart_sync.reset_menu_items_sync()
        smart_sync.sync_menu()
        self.gated_row = MenuItem.objects.get(
            hook_hash=menu_item_hooks.generate_hash(GatedMenuItem())
        )

    def launcher_for(self, user):
        request = RequestFactory().get("/dashboard/")
        request.user = User.objects.get(pk=user.pk)  # fresh permission cache
        return build_launcher(request)


class TestBuildLauncher(LauncherTestCase):
    """Sections and items come from AA's menu, filtered like the side menu."""

    def test_app_item_follows_app_permission_check(self):
        self.assertNotIn("Secret Ops", _labels(self.launcher_for(self.member)))
        self.assertIn("Secret Ops", _labels(self.launcher_for(self.officer)))

    def test_top_level_items_go_in_general_section(self):
        sections = self.launcher_for(self.officer)
        self.assertEqual(sections[0].id, "general")
        self.assertIn("Secret Ops", _labels(sections[:1]))

    def test_folder_becomes_section(self):
        folder = MenuItem.objects.create(text="Ops", classes="fa-solid fa-bolt")
        self.gated_row.parent = folder
        self.gated_row.save()

        sections = self.launcher_for(self.officer)
        ops = [s for s in sections if s.name == "Ops"]
        self.assertEqual(len(ops), 1)
        self.assertEqual(ops[0].icon, "fa-solid fa-bolt")
        self.assertIn("Secret Ops", _labels(ops))
        self.assertNotIn("Secret Ops", _labels(s for s in sections if s is not ops[0]))

    def test_folder_with_nothing_visible_is_dropped(self):
        folder = MenuItem.objects.create(text="Ops")
        self.gated_row.parent = folder
        self.gated_row.save()

        names = [s.name for s in self.launcher_for(self.member)]
        self.assertNotIn("Ops", names)

    def test_hidden_items_and_hidden_folders_skipped(self):
        MenuItem.objects.create(
            text="Old Wiki", url="https://old.example.com/", is_hidden=True
        )
        folder = MenuItem.objects.create(text="Ops", is_hidden=True)
        self.gated_row.parent = folder
        self.gated_row.save()

        sections = self.launcher_for(self.officer)
        self.assertNotIn("Old Wiki", _labels(sections))
        self.assertNotIn("Secret Ops", _labels(sections))
        self.assertNotIn("Ops", [s.name for s in sections])

    def test_link_item_shown_as_external(self):
        MenuItem.objects.create(text="Wiki", url="https://wiki.example.com/")
        html = _labels(self.launcher_for(self.member))
        self.assertIn('href="https://wiki.example.com/"', html)
        self.assertIn('target="_blank"', html)


class TestDashboardOverride(LauncherTestCase):
    """The launcher replaces nothing: it sits on AA's own dashboard."""

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("authentication:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    @override_settings(
        FIGL_HOME_TITLE="Test Alliance", FIGL_HOME_TAGLINE="Test tagline"
    )
    def test_dashboard_shows_banner_and_launcher(self):
        self.client.force_login(self.officer)
        response = self.client.get(reverse("authentication:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "authentication/dashboard.html")
        content = response.content.decode()
        self.assertIn("Test Alliance", content)
        self.assertIn("Test tagline", content)
        self.assertIn('id="figl-home-q"', content)
        self.assertIn('id="figl-home-general"', content)
        self.assertIn("Secret Ops", content)
        self.assertIn("figl_theme/css/figl-home.css", content)

    def test_dashboard_hooks_still_rendered_for_members(self):
        self.client.force_login(self.member)
        response = self.client.get(reverse("authentication:dashboard"))
        self.assertTemplateUsed(response, "authentication/dashboard_characters.html")
        self.assertTemplateUsed(response, "authentication/dashboard_groups.html")
        self.assertTemplateNotUsed(response, "allianceauth/admin-status/include.html")
        self.assertNotIn("Secret Ops", response.content.decode())

    # The admin panel calls GitLab (releases, announcements) and Redis (task stats)
    @patch(ADMIN_STATUS + "._current_notifications", return_value={})
    @patch(ADMIN_STATUS + "._current_version_summary", return_value={})
    @patch(ADMIN_STATUS + "._celery_stats", return_value={})
    def test_admin_dashboard_hooks_shown_to_superusers(self, *_mocks):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("authentication:dashboard"))
        self.assertTemplateUsed(response, "allianceauth/admin-status/include.html")
        self.assertTemplateUsed(response, "allianceauth/admin-status/esi_check.html")

    @override_settings(FIGL_ENABLE_EVE_TIME=False)
    def test_clock_hidden_when_disabled(self):
        self.client.force_login(self.member)
        response = self.client.get(reverse("authentication:dashboard"))
        self.assertNotIn('id="figl-home-et"', response.content.decode())

    def test_old_home_page_removed(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.get("/figl_theme/").status_code, 404)
        texts = [fn().text for fn in hooks.get_hooks("menu_item_hook")]
        self.assertNotIn("Home", texts)
