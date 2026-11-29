# ODAR Pages

Build the static site with Python 3.10 or later. The build produces a static site for GitHub Pages.

```sh
python -m pip install markdown-it-py==4.3.0 mdurl==0.1.2
python -B pilot/build_site.py --output pilot/output/pages
```

Publish the contents of the output directory as the site root. `index.html` is the introduction. Its links point to `comparisons/index.html` and `comparisons/<validator>.html`. They also resolve under a project path such as `/ODAR/`. The output bundles the reviewed pilot fixtures, the mapping tables and the read-only Swagger interface. Navigation uses relative links so the same build works at the site root and under a project path.

The footer links to the pilot and the data model on the same site. It shows the report profile implemented by the pilot and, for a published build, the Git commit used to generate the pages. The full commit ID is available on hover and in the page metadata.

## GitHub Pages

Choose **GitHub Actions** as the publishing source under **Settings → Pages** in the public repository. Each push to `main` builds and deploys the site at https://valitoolorg.github.io/ODAR/. Run **Deploy ODAR Pages** from the Actions tab if the publishing source was configured after the first push. Verify that the landing page, a direct comparison and the legal information open without signing in. [GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
