# salixiowadatacenter.com

The Protect Salix website, published with GitHub Pages from the `main` branch.

## What updates itself

A job runs every morning (`.github/workflows/update.yml`). It is free: GitHub does not charge public repositories for it.

| Part of the site | What happens |
|---|---|
| Headlines on the News page | Published automatically from local news feeds. No AI. |
| Timeline, council meetings, promises, "Current Phase" on the home page | Ollama drafts changes from new articles and the city's posted minutes. A second model tries to disprove each one. They wait in a pull request until you merge it. |
| Google's Salix website | Checked for changed wording. You get an issue when something is added, removed or reworded. |
| Site health | If the site is down, or its security certificate is about to expire, an issue is opened. |

If Ollama is unavailable, headlines and the site check keep working and only the drafts stop.

## Approving a draft

Open **Pull requests** and read the draft. Each claim shows the source passage behind it.

- **Merge pull request** publishes it.
- **Close pull request** rejects it for good.
- To change the wording first, open **Files changed**, then the **...** menu, then **Edit file**.

New drafts wait until you have answered the current one.

## Settings

- The `OLLAMA_API_KEY` secret is under Settings > Secrets and variables > Actions.
- Settings > Actions > General > **Allow GitHub Actions to create and approve pull requests** should be on. If it is off, drafts arrive as an issue with a link instead.
- News sources, search terms and the Ollama models are at the top of `tools/update.py`.
- To change a promise by hand, edit `data/promises.json`, then run `python tools/update.py promises`.
- To run the job now: Actions > Keep the site current > Run workflow.

## Editing by hand

Edit any page as usual, but keep the `<!-- NAME:START -->` and `<!-- NAME:END -->` comments. Text between the `HEADLINES` markers is replaced by the job.

To test changes to the updater: `python -m unittest discover -s tools`
