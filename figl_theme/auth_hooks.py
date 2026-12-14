"""Hook into Alliance Auth"""

# Alliance Auth
from allianceauth import hooks
from allianceauth.theme.hooks import ThemeHook


class FiglThemeHook(ThemeHook):
    """Theme hook to load the Figl Theme styling."""

    def __init__(self):
        ThemeHook.__init__(
            self,
            "Figl Theme",
            "Sci-fi teal and red theme inspired by Flying Dangerous.",
            css=[],
            js=[],
            css_template="figl_theme/theme_css.html",
            js_template="figl_theme/theme_js.html",
            html_tags={"data-theme": "figl-theme", "data-bs-theme": "dark"},
            header_padding="5.5em",
        )


@hooks.register("theme_hook")
def register_figl_theme_hook():
    """Register theme hook."""

    return FiglThemeHook()
