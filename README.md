# salixiowadatacenter.com

The Protect Salix website, published with GitHub Pages from the `main` branch.

## It updates itself

Two jobs find, check and publish everything. Nobody has to approve anything. Both are free: GitHub does not charge public repositories for them, and Ollama uses the owner's subscription.

| Every day | How it works |
|---|---|
| Headlines | Copied from local news feeds. No AI. |
| Timeline, council meetings, promises, "Current Phase" on the home page | Written by Ollama from new articles and the city's posted minutes. |
| Google's Salix website | Checked for changed wording. If a tracked promise disappears for two days, the Promise Tracker says so. An issue is opened as a heads-up. |
| Site health | If the site is down or its certificate is about to expire, an issue is opened. |

| Every Monday | How it works |
|---|---|
| Photo gallery | Searches the Library of Congress, Wikimedia Commons, Openverse and local news pages. Keeps links to the 100 best, with no copies saved. |

## What stops mistakes

An item Ollama writes is published only if all of these are true. Otherwise it is left out.

1. Its evidence is found word for word in the source.
2. Every number in it appears in the source.
3. A second, different model tries to disprove it and cannot.

If the second model cannot be reached, nothing is published and the same stories are tried again the next day.

A photo needs 75 out of 100 from two models, and local ones score higher. It must be in the public domain or openly licensed. Good photos on other public pages are linked to, not shown.

## Undoing something

Every automatic change is its own commit. On GitHub, open **Commits**, find the one named *Update timeline, meetings and promises* or *Update the photo gallery*, and revert it. To see what was published or left out and why, open **Actions** and choose the run.

To pause everything, open **Actions**, choose the job, then the **...** menu, then **Disable workflow**.

## Settings

- The `OLLAMA_API_KEY` secret is under Settings > Secrets and variables > Actions.
- News sources, search terms and models are at the top of `tools/update.py`. Photo settings are at the top of `tools/photos.py`.
- To run a job now: Actions > choose the job > Run workflow.

## Editing by hand

Edit any page as usual, but keep the `<!-- NAME:START -->` and `<!-- NAME:END -->` comments. Text between the `HEADLINES`, `PROMISES` and `PHOTOS` markers is replaced by the jobs. To change a promise, edit `data/promises.json`, then run `python tools/update.py promises`. To remove a photo, delete it from `photos` in `data/photos.json` but leave it in `seen`.

To add a council meeting video, put the `.mp4` in `assets/` (keep it under about 15 MB) and follow the note above the video list in `index.html`. The first video in the list is the one shown.

To test changes: `python -m unittest discover -s tools`
