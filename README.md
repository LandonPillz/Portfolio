# Landon Pillar — Portfolio

A responsive, static portfolio for GitHub Pages. Built with HTML, CSS, and a small amount of JavaScript. No build step, framework, package installation, external fonts, or tracking scripts are required.

## Preview

Open `index.html` in your browser. All styling, images, navigation, and dashboard previews work locally.

For an optional local web server, run `python -m http.server 8000` in this directory, then open `http://localhost:8000`.

## Files

- `index.html`: introduction, projects, biography, education, toolkit, contact links, and metadata.
- `style.css`: colors, typography, layout, mobile styles, print styles, and reduced-motion support.
- `script.js`: mobile navigation, accessible dashboard previews, section indicators, and the copyright year.
- `favicon.svg`: the LP browser icon.
- `portrait.png` and the four dashboard PNGs: the existing portfolio assets.

The newer MySQL/Excel project and portrait were retained from the existing GitHub portfolio. The other three projects and original contact information are also preserved. Dashboard previews are images; the Tableau project's Live dashboard link opens the interactive report.

## Editing

Edit the text and links in `index.html`. Colors are defined in `:root` at the start of `style.css`. Each project preview uses a normal image link with `data-title` and `data-tool` attributes. Update these alongside the preview image and its alternative text when adding a project.

## GitHub Pages

The site is hosted at `https://landonpillz.github.io/Portfolio/`. Every local asset uses a relative path, so it works under `/Portfolio/` and directly from a local folder.

The `main` branch of `LandonPillz/Portfolio` is the publishing source. Push changes to that branch and GitHub's existing Pages build and deployment workflow publishes them. Check the repository's Actions tab for the deployment result. Keep the current publishing settings, and pull the latest repository changes before making future updates.

## Verification

- Rendered and reviewed in Chrome on desktop and mobile layouts.
- Checked widths from 320 to 1920 pixels for horizontal overflow.
- Exercised all four dashboard previews, Escape-to-close, focus restoration, and mobile menu navigation.
- Checked all local images and section links.
- Automated WCAG A/AA checks found no violations in the desktop, mobile, and open-preview states. Automated checks do not replace a complete manual accessibility audit.
- Verified navigation remains available without JavaScript and reduced-motion preferences are respected.
