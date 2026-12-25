# Contributing to Policy Detective

Start with the [offline setup](README.md#try-the-verdict-engine-offline). For a first change, try adding a synthetic policy to the verdict tests under `tests/`. Include the question, a short policy excerpt and the expected verdict. Explain which words change the outcome.

1. Check existing issues. Discuss changes to browser actions, external services or stored data before implementing them.
2. Work on a focused branch. Use temporary files for memory tests and mock browser and model calls in unit tests.
3. Run `python -m unittest discover -s tests` and `python demo.py`. Include the results and any skipped checks in your pull request.
4. For UI changes, attach a screenshot using public or synthetic data. Remove tokens, personal details, session data and private URLs from reports.

## Optional live checks

After [setting up Webcmd](README.md#investigate-a-live-page), use a disposable checkout and run `python -m unittest test_phase7_e2e_scenarios.py`. These scenarios exercise navigation, workflow reuse, missing evidence, stale paths and memory reset. They can change local state and contact external services. Record the date and Webcmd version when reporting a difference.

Follow the [code of conduct](CODE_OF_CONDUCT.md). Only submit work you have permission to share.
