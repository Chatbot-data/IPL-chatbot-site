# IPL Data-Query Chatbot: Project Website

Personal project website for my MSc Computer Science project, the **IPL Data-Query Chatbot**. It's a natural-language interface that answers IPL cricket statistics questions using validated, read-only SQL.

Built with **Tailwind CSS** and deployed on **GitHub Pages**.

**Live site:** https://YOUR-USERNAME.github.io/ipl-chatbot-site/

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

```
├── index.html, architecture.html, build.html, testing.html, journey.html, about.html
├── src/input.css        Tailwind source (directives + custom components)
├── dist/output.css      Compiled, minified Tailwind CSS (used by the pages)
├── tailwind.config.js   Theme: colours, fonts, content paths
├── assets/img/          Figures from the project report
├── assets/js/main.js    Mobile menu, figure lightbox, table-of-contents highlight
├── package.json         Build scripts
└── .nojekyll            Tells GitHub Pages to serve files as-is
```

## Working on the styles

```bash
npm install
npm run dev     # rebuilds dist/output.css on every change
npm run build   # minified production build
```

`dist/output.css` is committed so GitHub Pages can serve the site without a build step. Run `npm run build` before you push style changes.

## Deploying to GitHub Pages

1. Create a new **public** repository on GitHub named `ipl-chatbot-site`.
2. Push this folder (don't push `node_modules`, which `.gitignore` already excludes):
   ```bash
   git init
   git add .
   git commit -m "Personal project website (Tailwind CSS)"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/ipl-chatbot-site.git
   git push -u origin main
   ```
   Or, without the command line, go to **Add file → Upload files** on the repo page, drag in everything except `node_modules`, and commit.
3. In the repo, go to **Settings → Pages**. Under *Build and deployment*, set **Source: Deploy from a branch**, **Branch: `main` / `(root)`**, then **Save**.
4. Wait 1–2 minutes and refresh. The live URL appears at the top of the Pages settings:
   `https://YOUR-USERNAME.github.io/ipl-chatbot-site/`
5. Submit that URL.

## Before submitting

- [ ] Replace `YOUR-USERNAME` with your GitHub username in this README, and swap the chatbot source-code link (`https://github.com/YOUR-USERNAME/ipl-chatbot`) for your real repo. To do it in every page at once:
  `sed -i 's#https://github.com/YOUR-USERNAME/ipl-chatbot#https://github.com/<you>/<repo>#g' *.html`
- [ ] Open the live URL on a phone and a laptop and check every page in the nav.
- [ ] Add the live URL to the repo's *About* section (the gear icon on the repo page).

---
Mahanandi Reddy · MSc Computer Science · University of East London · 2026
