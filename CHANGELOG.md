# Change Log

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](http://keepachangelog.com/)
and this project adheres to [Semantic Versioning](http://semver.org/).

## [Unreleased]

### Added

- Dashboard override (`authentication/dashboard.html`): a banner with the EVE clock and header links, and a searchable launcher above the usual dashboard panels
- The launcher is built from Alliance Auth's side menu: menu folders become sections, and items are shown or hidden by the same rules (hidden flag, each app's own permission check)
- `FIGL_HOME_TITLE` and `FIGL_HOME_TAGLINE` settings for the banner
- On Alliance Auth 5, menu links restricted to certain permissions in the admin are hidden from the launcher for users without them, as in the side menu
- Tests run on Alliance Auth 4 and 5 (tested with 4.13 and 5.7.1)

### Changed

- The launcher is a standard dashboard widget (card with AA's `framework/dashboard/widget-title.html` title) in the same row as the other dashboard panels, as recommended in the Alliance Auth framework docs. The dashboard no longer has a maximum width.

### Fixed

- On Alliance Auth 5, the theme's page template now shows AA's impersonation notice (top bar icon and "You are impersonating" banner with a Stop button) while an admin is impersonating a user

## [0.0.1] - 2026-2-8

### Added

- Initial version
