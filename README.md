<p align="center">
  <img src="docs/images/app-icon.png" width="128" alt="Maze Mullvad Browser Theme icon">
</p>

<h1 align="center">Maze Mullvad Browser Theme</h1>

<p align="center">The Maze Linux OLED look for Mullvad Browser.</p>

The sister package of `maze-mullvad-theme` (Mullvad VPN). It goes on top of the
stock `mullvad-browser` package and leaves the browser itself untouched.
(Formerly the all-in-one `maze-mullvad-browser` package; installing this one
replaces it.)

- **Interface:** tab strip and window background `#000000`; toolbar, menus and
  panels `#0b0b0b`; fields and hover in slightly lighter grays: the same grays
  as `maze-mullvad-theme`.
- **Accent:** Maze blue `#3c78ff` (from `MazeDark.colors`) for focus rings,
  the selected tab line and primary buttons.
- **Pages:** the start page, Settings, Add-ons, the About dialog and the other
  built-in pages get the same black background.
- **Logo:** Mullvad's M on a flat `#0b0b0b` badge instead of the navy one: app
  menu, window icon, tab, address bar, start page and About dialog.
- **Maze mark:** "Customized for Maze Linux" on the start page and in
  Help → About Mullvad Browser.

<p align="center"><img src="docs/images/start-page.png" alt="Start page: black background, Maze logo, Customized for Maze Linux"></p>

<p align="center"><img src="docs/images/settings.png" alt="Settings page in black with Maze blue buttons"></p>

<p align="center"><img src="docs/images/about.png" alt="About dialog: black, Maze logo, Customized for Maze Linux"></p>

## Install

```sh
./build-pkg.sh
sudo pacman -U dist-pkg/maze-mullvad-browser-theme-<version>-1-any.pkg.tar.zst
```

Then restart Mullvad Browser. The first start switches the profile to the
built-in Dark theme once; you can pick another theme in Settings afterwards.

To keep Mullvad's own logo and icons and only use the black interface, put
`LOGO=0` in `/etc/maze-mullvad-browser-theme.conf` and run
`sudo /usr/lib/maze-mullvad-browser-theme/apply`:

<p align="center"><img src="docs/images/start-page-logo-off.png" alt="Start page with LOGO=0: black interface, Mullvad's navy logo"></p>

Removing the package (`sudo pacman -R maze-mullvad-browser-theme`) puts
Mullvad's own look back.

## Privacy

The theme only touches the browser's own interface. Every rule in
`maze-chrome.css` and `maze-logo.css` is inside an `@-moz-document` block that
matches `chrome://browser/...` or a built-in `about:` page, so web pages are
never styled and see exactly what stock Mullvad Browser shows them. No extension
is installed and no fingerprinting-related pref is changed. The tests check the
scoping.

## How it works

Mullvad Browser is Firefox ESR, which reads an autoconfig file from its install
directory at startup. The package adds new files next to the browser and
changes none of `mullvad-browser`'s own files on its own:

| File | Installed as | What it does |
|---|---|---|
| `system/maze-theme.js` | `/opt/mullvad-browser/defaults/pref/` | Points autoconfig at `maze-theme.cfg` |
| `system/maze-theme.cfg` | `/opt/mullvad-browser/` | Registers the stylesheets as user sheets; turns on the built-in Dark theme once per profile |
| `system/maze-chrome.css` | `/opt/mullvad-browser/maze/` | The interface: Firefox design tokens set to the Maze palette |
| `system/maze-logo.css`, `maze-logo.svg` | `/opt/mullvad-browser/maze/` | The logo in the tab, address bar, start page and About dialog; loaded only while the logo is on |
| `system/apply`, `restore`, the hook | `/usr/lib/maze-mullvad-browser-theme/`, `/usr/share/libalpm/hooks/` | The app menu and window icons |

The app menu icons (`/usr/share/icons/hicolor/*/apps/mullvad-browser.png`) and
the window icons (`/opt/mullvad-browser/browser/chrome/icons/default/`) belong to
`mullvad-browser`, so they cannot be shipped by this package. `system/apply`
replaces them after installation, keeps a clean copy of Mullvad's in
`/var/lib/maze-mullvad-browser-theme` and leaves the `logo-on` marker that
`maze-theme.cfg` looks for. It runs when this package is installed or upgraded,
and from a pacman hook every time `mullvad-browser` is installed or upgraded.
`system/restore` puts Mullvad's icons back when this package is removed or the
logo is turned off.

`pacman -Qkk mullvad-browser` reports the icons as modified while the logo is on;
that is expected.

The start page's CSP only allows `chrome:` URLs, so the logo there is drawn with
CSS gradients and the M outline from Mullvad's `about-logo.svg` as `clip-path`.

## Development

| File | What it is |
|---|---|
| `system/` | What the package installs |
| `packaging/` | `PKGBUILD` and the `.install` script |
| `tests/` | `python3 -m unittest discover -s tests` |
| `build-pkg.sh` | Runs the tests, renders the icons (needs `rsvg-convert` from librsvg) and builds the package into `dist-pkg/` |

The tests check the apply/restore cycle (including a browser upgrade in between
and turning the logo off), that every stylesheet rule is scoped to the browser's
own pages, and, when Mullvad Browser is installed, that the design tokens, page
elements and icon sizes the theme relies on still exist. So a Mullvad Browser
release that renames them shows up at build time; anything renamed simply keeps
its stock color.

## Trademark

The M logo is Mullvad's and a trademark of Mullvad VPN AB. Check Mullvad's brand
guidelines before distributing this package beyond your own machines.

## License

GPL-3.0, see [LICENSE](LICENSE). `system/maze-logo.svg` and the icons rendered
from it are derived from Mullvad Browser's `about-logo.svg` and stay under
MPL-2.0, like the original.
