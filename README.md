# Policy Detective

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
[![Unit tests](https://github.com/ShrayanaKS/policy-detective/actions/workflows/tests.yml/badge.svg)](https://github.com/ShrayanaKS/policy-detective/actions/workflows/tests.yml)

Ask a question about a public website and inspect the evidence behind the answer. Policy Detective uses Webcmd to navigate pages and presents the browser trace, source quotes and a verdict in a local Flask console.

**Can I request a refund?** A policy saying “You may request a refund within 14 days of purchase” makes the answer conditional. Without relevant evidence, the answer should stay unclear.

![Console with the example.com documentation question and investigation trace](docs/console.jpg)

## Try the verdict engine offline

From a checkout, use Python 3.10+ and run the following commands in a POSIX shell.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
python -m unittest discover -s tests
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. The [demo](demo.py) evaluates the same refund question twice using synthetic data. Look for **CONDITIONAL** with the 14-day quote and **UNCLEAR** with no evidence. It skips navigation and extraction and needs no API key.

## Investigate a live page

1. Install Node.js and npm, then install the Webcmd CLI with `npm install -g @agentr/webcmd`. Check `webcmd daemon status` and ensure its browser runtime is ready.
2. Optionally set `GROQ_API_KEY` in the server environment to enable cloud reasoning. Set `GROQ_MODEL` to override the default model. The server reads environment variables directly. Without a key it uses rules.
3. Run `python check_env.py`, then `python server.py`. Open [the local console](http://127.0.0.1:5000).
4. Leave the prefilled example.com question in place and select **Start Investigation**. Compare the quoted text against the linked page. Repeat the question to check whether a saved path is reused. Page content and results can change.

Use public pages you have permission to access. Keep the server local. URLs and questions can appear in logs, and cloud reasoning can send questions and page content to Groq. **Reset Memory** clears saved workflows. Verify important decisions against the original policy.

## How an investigation works

```mermaid
flowchart TD
    UI[Flask console] --> Loop[Agent loop]
    Loop <--> Memory[Saved navigation paths]
    Loop --> Decision[Groq or rules] --> Validator[Action validator]
    Validator --> Browser[Webcmd] --> Observation[Page observation]
    Observation --> Evidence[Evidence extraction] --> Verdict[Verdict engine]
    Observation --> Recovery[Recovery on failure] --> Loop
    Verdict --> UI
```

The [agent](agent/loop.py) coordinates navigation. The [recovery manager](recovery/manager.py) handles failed actions. The [verdict engine](verdict/engine.py) evaluates evidence for **YES**, **NO**, **CONDITIONAL** or **UNCLEAR**. Keyword rules can miss exceptions and negation. A saved route can also become stale.

## Proposed roadmap

- Add offline fixtures for policies that combine a refund deadline with excluded items.
- Test route recovery when a policy link moves between visits.
- Measure quote accuracy on a documented set of public policies and publish the evaluation method.

See [contributing](CONTRIBUTING.md) and the [code of conduct](CODE_OF_CONDUCT.md). This repository currently has no license file. Please obtain permission from the rights holders before reusing or distributing the code.
