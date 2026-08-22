# 🕵️ Policy Detective

> **Autonomous Browser Agent for Policy, Eligibility & Refund Investigation**
> Built with Webcmd + Groq API runtime + Application Workflow Memory

---

## ⚡ 10-Second Executive Summary

**Policy Detective** investigates real websites to answer complex, natural-language policy questions (refunds, cancellations, eligibility, documentation permissions, and fee structures).

Instead of scraping statically or hallucinating text, Policy Detective:
1. **Navigates Real Websites** using **Webcmd** and Playwright browser sessions.
2. **Reasons Autonomously** with the **Groq API** (`llama-3.3-70b-versatile`) while passing all actions through a strict **Action Validator**.
3. **Extracts Grounded Evidence** with verifiable quotes, source URLs, and trace step references.
4. **Delivers Explainable Verdicts** (`YES`, `NO`, `CONDITIONAL`, `UNCLEAR`) with mandatory conditions and actionable next steps.
5. **Self-Heals via 7-Level Recovery** (Retry $\rightarrow$ Browser Escalation $\rightarrow$ Site Search $\rightarrow$ Related Links $\rightarrow$ PDF $\rightarrow$ Re-plan $\rightarrow$ Unclear).
6. **Remembers Navigation Paths** with **Explore $\rightarrow$ Learn $\rightarrow$ Reuse** application workflow memory.

---

## 🏗️ System Architecture

```
                                USER / BROWSER UI
                                        ↓
                         [Flask REST API / Console UI]
                                        ↓
                        POLICY DETECTIVE ORCHESTRATOR
                                        ↓
                      [Explore → Learn → Reuse Memory]
                                        ↓
                   GROQ LLM DECISION LAYER (Free Tier API)
                                        ↓
                           STRICT ACTION VALIDATOR
                                        ↓
                           WEBCMD BROWSER RUNTIME
                                        ↓
                             LIVE TARGET WEBSITE
                                        ↓
                            ACCESSIBILITY SNAPSHOT
                                        ↓
                            EVIDENCE EXTRACTION
                                        ↓
                           POLICY VERDICT EVALUATION
                                        ↓
                        [7-LEVEL RECOVERY MANAGER]
```

---

## 🚀 Quickstart & Setup

### 1. Prerequisites
- **Python 3.10+** (Tested on 3.13)
- **Node.js 18+** & npm
- **Webcmd CLI** (`npm install -g @agentr/webcmd` or verified local installation)
- **Webcmd Daemon**: Running locally (`webcmd daemon status`)

### 2. Environment Configuration
Create a `.env` file or export the following:
```bash
# Optional for live cloud reasoning (built-in anti-hallucination fallback engine active when unset)
export GROQ_API_KEY="gsk_..."
export GROQ_MODEL="llama-3.3-70b-versatile"
```

### 3. Verify Environment Health
```bash
python check_env.py
```

### 4. Launch Application Server
```bash
python server.py
```
Open your browser to: **`http://127.0.0.1:5000`**

---

## 🧪 Comprehensive Test Suites

```bash
# Run all 47 unit tests across all 6 phases
python -m unittest discover -s tests

# Run all 5 live end-to-end demo scenarios
python -m unittest test_phase7_e2e_scenarios.py
```

---

## 🎬 Live Hackathon Demo Scenarios (Ordered by Reliability)

### Scenario 1: Normal Investigation (Fast & 100% Deterministic)
- **Website URL**: `https://example.com`
- **Question**: `Can I use this domain in documentation examples without permission?`
- **What Happens**:
  1. Agent creates Webcmd browser session.
  2. Inspects homepage $\rightarrow$ clicks `Learn more` to visit IANA policy docs.
  3. Extracts grounded sentence: *"This domain is for use in documentation examples without needing permission."*
  4. Delivers **YES / PERMITTED** verdict with **HIGH** confidence.
  5. Learns the navigation workflow into `memory.json`.

---

### Scenario 2: Explore $\rightarrow$ Learn $\rightarrow$ Reuse (Memory in Action)
- **Website URL**: `https://example.com`
- **Question 1**: `Can I use this domain in documentation examples without asking for permission?`
  - *Result*: 🧭 **EXPLORE & LEARN** (Agent navigates $\rightarrow$ records 2-step workflow to `memory.json`).
- **Question 2**: `What are the documentation rules for example domains?`
  - *Result*: ♻ **REUSE** (Agent finds verified workflow $\rightarrow$ immediately replays path $\rightarrow$ freshly verifies live DOM $\rightarrow$ increments `success_count`).

---

### Scenario 3: Stale Workflow Recovery & Update
- **Website URL**: `https://example.com`
- **Question**: `What is the privacy and data protection policy?`
- **What Happens**:
  1. Replays remembered step $\rightarrow$ detects outdated/broken locator.
  2. Escalates to **Recovery Manager Level 4 (Related Links)**.
  3. Discovers `Privacy Policy` link $\rightarrow$ navigates to ICANN Data Protection.
  4. Updates `memory.json` with the new working path.

---

### Scenario 4: Anti-Hallucination / UNCLEAR Handling
- **Website URL**: `https://example.com`
- **Question**: `What is the baggage weight allowance for international flights?`
- **What Happens**:
  1. Agent searches page for flight baggage rules.
  2. Finds no valid flight policies on `example.com`.
  3. Strictly outputs **UNCLEAR — INSUFFICIENT DATA** (zero hallucinations).

---

## ⏱️ 60–90 Second Hackathon Pitch Flow

1. **(0:00 - 0:15) The Problem & Proposition**:
   - *"Policy pages, refund terms, and fine print are long and buried behind complex navigation. Policy Detective is an autonomous browser agent that navigates real sites to find grounded policy truths."*
2. **(0:15 - 0:45) Live Investigation & Evidence**:
   - Click **`Start Investigation`** on `https://example.com`.
   - Point out the **Live Trace Feed**: *"Notice each step is executed through Webcmd with strict safety validation."*
   - Point out the **Grounded Evidence**: *"It quotes the exact clause from the live DOM with a verifiable source link."*
3. **(0:45 - 1:15) Recovery & Memory Differentiators**:
   - Run a related question on the same domain: *"Watch the workflow memory badge turn to '♻ Reused' — it remembers verified pathways while ensuring fresh verification."*
   - Highlight the **7-Level Recovery Ladder**: *"If a link breaks or navigation fails, the agent heals itself rather than quitting."*
4. **(1:15 - 1:30) Closing & Trust**:
   - *"Policy Detective produces grounded verdicts with verifiable evidence, explainable conditions, and zero hallucinations."*
