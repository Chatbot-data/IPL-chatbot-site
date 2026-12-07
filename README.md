# IPL Data-Query Chatbot: Project Website

Personal project website for my MSc Computer Science project, the **IPL Data-Query Chatbot**. It's a natural-language interface that answers IPL cricket statistics questions using validated, read-only SQL.

Built with **Tailwind CSS** and deployed on **GitHub Pages**.

**Live site:** https://chatbot-data.github.io/IPL-chatbot-site/

## Pages

| Page | File | Content |
|---|---|---|
| Home | `index.html` | Overview, problem, aim, objectives, key results, architecture |
| Design | `architecture.html` | Components, data model, workflow, defence-in-depth safety |
| Build | `build.html` | Tech stack, project structure, each module, data prep, app screenshots |
| Testing & Results | `testing.html` | Test matrix TC01–TC10, 36 automated tests, evaluation, logging |
| Journey | `journey.html` | Progress, research, skills, challenges, problem-solving, teamwork, growth |
| Run & About | `about.html` | How to run, demo script, limitations, future work, conclusion |

## Project structure

All files sit in the repository root so the site can be uploaded through the GitHub website in one step.

```
index.html, architecture.html, build.html, testing.html, journey.html, about.html   Pages
input.css            Tailwind source (directives + custom components)
output.css           Compiled, minified Tailwind CSS used by the pages
tailwind.config.js   Theme: colours, fonts, content paths
main.js              Mobile menu, figure lightbox, table-of-contents highlight
fig-*.png            Figures from the project report
favicon.svg          Site icon
package.json         Build scripts
.nojekyll            Tells GitHub Pages to serve files as-is
```

## Working on the styles

```bash
npm install
npm run dev     # rebuilds dist/output.css on every change
npm run build   # minified production build
```

`output.css` is committed so GitHub Pages can serve the site without a build step. Run `npm run build` before you push style changes.

## Deployment

Hosted on GitHub Pages from the `main` branch, root folder (Settings → Pages → Deploy from a branch).

Repository: https://github.com/Chatbot-data/IPL-chatbot-site

---
Mahanandi Reddy · MSc Computer Science · University of East London · 2026
