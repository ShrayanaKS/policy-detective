// ==========================================================================
// POLICY DETECTIVE - FRONTEND LOGIC & BACKEND API CLIENT
// ============================================================================

document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const form = document.getElementById('investigate-form');
    const inputUrl = document.getElementById('website-url');
    const inputQuestion = document.getElementById('policy-question');
    const btnSubmit = document.getElementById('btn-submit');
    const btnLabel = document.getElementById('btn-label');
    const statusBadge = document.getElementById('status-badge');
    const statusText = document.getElementById('status-text');
    const presetChips = document.querySelectorAll('.chip');
    const btnResetMemory = document.getElementById('btn-reset-memory');

    // Agent State Elements
    const stepCounter = document.getElementById('step-counter');
    const currAction = document.getElementById('curr-action');
    const currTarget = document.getElementById('curr-target');
    const currReason = document.getElementById('curr-reason');

    // Trace Elements
    const traceContainer = document.getElementById('trace-container');
    const traceCount = document.getElementById('trace-count');

    // Recovery Elements
    const recoveryCard = document.getElementById('recovery-card');
    const recoveryLog = document.getElementById('recovery-log');

    // Verdict Elements
    const verdictBadge = document.getElementById('verdict-badge');
    const verdictExplanation = document.getElementById('verdict-explanation');
    const confidenceBadge = document.getElementById('confidence-badge');
    const conditionsPanel = document.getElementById('conditions-panel');
    const conditionsList = document.getElementById('conditions-list');
    const nextActionPanel = document.getElementById('next-action-panel');
    const nextActionText = document.getElementById('next-action-text');

    // Evidence Elements
    const evidenceContainer = document.getElementById('evidence-container');
    const evidenceCount = document.getElementById('evidence-count');

    // Memory Elements
    const memoryBadge = document.getElementById('memory-badge');
    const mDomain = document.getElementById('m-domain');
    const mCat = document.getElementById('m-cat');
    const mStatus = document.getElementById('m-status');
    const mReuses = document.getElementById('m-reuses');
    const mNote = document.getElementById('m-note');

    // Remove decorative emoji characters from the UI. This also protects
    // dynamically-rendered results from reintroducing them.
    stripEmojiFromDocument();

    // Load persisted workflow memory whenever the page opens/reloads.
    loadMemory();

    // Reset Memory Handler
    if (btnResetMemory) {
        btnResetMemory.addEventListener('click', async () => {
            btnResetMemory.disabled = true;
            try {
                const res = await fetch('/api/memory/reset', { method: 'POST' });
                const data = await res.json();
                if (!res.ok || !data.ok) {
                    throw new Error(data.error || 'Failed to reset memory');
                }
                updateMemoryPanel(null, true);
                alert('Application workflow memory has been reset successfully.');
            } catch (err) {
                console.error('Failed to reset memory:', err);
                alert(`Failed to reset memory: ${err.message}`);
            } finally {
                btnResetMemory.disabled = false;
            }
        });
    }

    // Preset Scenario Chips Handler
    presetChips.forEach(chip => {
        chip.addEventListener('click', () => {
            inputUrl.value = chip.getAttribute('data-url');
            inputQuestion.value = chip.getAttribute('data-q');
            inputQuestion.focus();
            loadMemory();
        });
    });

    // Form Submission Handler
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const url = inputUrl.value.trim();
        const question = inputQuestion.value.trim();

        if (!url || !question) return;

        setLoadingState(true);
        resetUI();

        try {
            const response = await fetch('/api/investigate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url, question, max_steps: 6 })
            });

            const data = await response.json();

            if (!response.ok || !data.ok) {
                throw new Error(data.error || 'Failed to complete investigation');
            }

            renderResults(data.result, url, question);
            // Reload from persistent storage so the UI reflects the actual
            // saved workflow rather than a hard-coded frontend value.
            await loadMemory();
            stripEmojiFromDocument();
            setStatus('COMPLETE');
        } catch (err) {
            console.error('Investigation error:', err);
            renderError(err.message);
            setStatus('ERROR');
        } finally {
            setLoadingState(false);
        }
    });

    async function loadMemory() {
        try {
            const response = await fetch('/api/memory', { cache: 'no-store' });
            if (!response.ok) {
                throw new Error(`Memory API returned ${response.status}`);
            }

            const memory = await response.json();
            const domain = extractDomain(inputUrl.value.trim());
            const category = guessCategory(inputQuestion.value.trim());
            const domainRecords = memory && memory[domain] ? memory[domain] : {};

            // Prefer the exact question category, then fall back to the most
            // recently verified workflow for the selected domain.
            let record = domainRecords[category] || null;
            if (!record) {
                record = Object.values(domainRecords)
                    .filter(item => item && item.status === 'verified')
                    .sort((a, b) => Number(b.last_verified || 0) - Number(a.last_verified || 0))[0] || null;
            }

            updateMemoryPanel(record, false);
            return memory;
        } catch (err) {
            console.error('Failed to load workflow memory:', err);
            memoryBadge.className = 'badge-memory memory-standby';
            memoryBadge.textContent = 'Unavailable';
            mStatus.textContent = 'Unavailable';
            mNote.textContent = 'Could not load persistent workflow memory from the server.';
            return null;
        }
    }

    function updateMemoryPanel(record, wasReset) {
        if (wasReset || !record) {
            memoryBadge.className = 'badge-memory memory-standby';
            memoryBadge.textContent = wasReset ? 'Reset' : 'No Saved Workflow';
            mDomain.textContent = wasReset ? '—' : extractDomain(inputUrl.value.trim());
            mCat.textContent = wasReset ? '—' : guessCategory(inputQuestion.value.trim());
            mStatus.textContent = wasReset ? 'Cleared' : 'No Match';
            mReuses.textContent = '0';
            mNote.textContent = wasReset
                ? 'Application workflow memory was reset. The next successful investigation can learn a new workflow.'
                : 'No verified workflow is stored for the selected domain and category.';
            return;
        }

        const successCount = Number(record.success_count || 1);
        const reuseCount = Math.max(0, successCount - 1);

        mDomain.textContent = record.domain || extractDomain(inputUrl.value.trim());
        mCat.textContent = record.question_category || guessCategory(inputQuestion.value.trim());
        mStatus.textContent = record.status || 'verified';
        mReuses.textContent = String(reuseCount);

        if (record.status === 'verified') {
            memoryBadge.className = 'badge-memory memory-learned';
            memoryBadge.textContent = 'Loaded';
            mNote.textContent = `Loaded workflow ${record.workflow_id || ''} from persistent memory. ${record.path?.length || 0} navigation step(s) are available for reuse.`.trim();
        } else {
            memoryBadge.className = 'badge-memory memory-standby';
            memoryBadge.textContent = 'Stale';
            mNote.textContent = 'A stored workflow exists, but it is stale and will require fresh exploration.';
        }
    }

    function setStatus(status) {
        statusBadge.className = 'status-indicator';
        if (status === 'READY') {
            statusBadge.classList.add('status-ready');
            statusText.textContent = 'AGENT READY';
        } else if (status === 'INVESTIGATING') {
            statusBadge.classList.add('status-investigating');
            statusText.textContent = 'INVESTIGATING...';
        } else if (status === 'COMPLETE') {
            statusBadge.classList.add('status-complete');
            statusText.textContent = 'INVESTIGATION COMPLETE';
        } else if (status === 'ERROR') {
            statusBadge.classList.add('status-error');
            statusText.textContent = 'INVESTIGATION ERROR';
        }
    }

    function setLoadingState(isLoading) {
        btnSubmit.disabled = isLoading;
        if (isLoading) {
            btnLabel.textContent = 'INVESTIGATING...';
            setStatus('INVESTIGATING');
            currAction.textContent = 'EXECUTING';
            currTarget.textContent = inputUrl.value;
            currReason.textContent = 'Browser agent navigating target domain and analyzing policy elements...';
            traceContainer.innerHTML = '<div class="empty-trace"><div class="empty-icon">Agent Active</div><p class="empty-title">Investigation in progress</p><p class="empty-desc">Webcmd browser session running...</p></div>';
        } else {
            btnLabel.textContent = 'START INVESTIGATION';
        }
    }

    function resetUI() {
        recoveryCard.classList.add('hidden');
        conditionsPanel.classList.add('hidden');
        conditionsList.innerHTML = '';
        nextActionPanel.classList.add('hidden');
        nextActionText.textContent = '';
        evidenceContainer.innerHTML = '';
        for (let i = 1; i <= 7; i++) {
            const stepEl = document.getElementById(`rec-${i}`);
            if (stepEl) stepEl.classList.remove('active');
        }
    }

    function renderResults(result, targetUrl, question) {
        const trace = result.trace || [];
        const evidence = result.evidence || [];
        const conditions = result.conditions || [];
        const recovery = result.recovery_state || {};
        const isReused = result.workflow_reused || false;

        // 1. Render Trace
        traceContainer.innerHTML = '';
        traceCount.textContent = `${trace.length} Steps`;
        stepCounter.textContent = `Step ${trace.length} / 6`;

        trace.forEach((step, idx) => {
            const item = document.createElement('div');
            item.className = 'trace-item';

            const actionName = step.llm_action ? step.llm_action.action : 'ACTION';
            const actionTarget = step.llm_action ? step.llm_action.target : '';
            const actionReason = step.result || (step.llm_action ? step.llm_action.reason : '');
            const isRecovery = step.observation_summary && step.observation_summary.includes('Failed');

            item.innerHTML = `
                <div class="trace-step-badge">${step.step || (idx + 1)}</div>
                <div class="trace-content">
                    <div class="trace-header">
                        <span class="trace-action-tag">${escapeHtml(actionName)}</span>
                        ${isRecovery ? '<span class="badge-recovery">Recovery</span>' : ''}
                    </div>
                    ${actionTarget ? `<div class="trace-target">${escapeHtml(actionTarget)}</div>` : ''}
                    <div class="trace-desc">${escapeHtml(actionReason)}</div>
                </div>
            `;
            traceContainer.appendChild(item);
        });

        // Update Agent State with Last Action
        if (trace.length > 0) {
            const lastStep = trace[trace.length - 1];
            currAction.textContent = lastStep.llm_action ? lastStep.llm_action.action : 'CONCLUDE';
            currTarget.textContent = lastStep.url_after || lastStep.url_before || '—';
            currReason.textContent = lastStep.result || 'Finished policy reasoning.';
        }

        // 2. Render Recovery Ladder (if any attempts)
        const attempts = recovery.attempts || [];
        if (attempts.length > 0) {
            recoveryCard.classList.remove('hidden');
            let logHtml = '';
            attempts.forEach(att => {
                const strat = att.strategy;
                logHtml += `<div>[Level ${att.level}] Strategy: <strong>${escapeHtml(strat)}</strong> -> ${escapeHtml(att.reason || '')}</div>`;
                const stepEl = document.getElementById(`rec-${att.level}`);
                if (stepEl) stepEl.classList.add('active');
            });
            recoveryLog.innerHTML = logHtml;
        }

        // 3. Render Verdict
        const verdict = (result.verdict || 'UNCLEAR').toUpperCase();
        verdictBadge.className = 'verdict-banner';
        if (verdict === 'YES') {
            verdictBadge.classList.add('verdict-yes');
            verdictBadge.textContent = 'YES — PERMITTED';
        } else if (verdict === 'NO') {
            verdictBadge.classList.add('verdict-no');
            verdictBadge.textContent = 'NO — PROHIBITED / NOT PERMITTED';
        } else if (verdict === 'CONDITIONAL') {
            verdictBadge.classList.add('verdict-conditional');
            verdictBadge.textContent = 'CONDITIONAL — SUBJECT TO TERMS';
        } else {
            verdictBadge.classList.add('verdict-unclear');
            verdictBadge.textContent = 'UNCLEAR — INSUFFICIENT DATA';
        }

        verdictExplanation.textContent = result.explanation || 'No detailed explanation provided.';

        // Confidence
        const conf = (result.confidence || 'medium').toLowerCase();
        confidenceBadge.className = `confidence-pill conf-${conf}`;
        confidenceBadge.textContent = `CONFIDENCE: ${conf.toUpperCase()}`;

        // Conditions
        if (conditions.length > 0) {
            conditionsPanel.classList.remove('hidden');
            conditionsList.innerHTML = conditions.map(c => `<li>${escapeHtml(c)}</li>`).join('');
        }

        // Next Action
        if (result.next_action) {
            nextActionPanel.classList.remove('hidden');
            nextActionText.textContent = result.next_action;
        }

        // 4. Render Evidence
        evidenceCount.textContent = `${evidence.length} Items`;
        if (evidence.length > 0) {
            evidenceContainer.innerHTML = '';
            evidence.forEach(ev => {
                const card = document.createElement('div');
                card.className = 'evidence-card-item';
                const sourceUrl = ev.source_url || '#';
                const sourceTitle = ev.source_title || 'Policy Source';

                card.innerHTML = `
                    <div class="evidence-claim">${escapeHtml(ev.claim || 'Policy Finding')}</div>
                    <div class="evidence-quote">"${escapeHtml(ev.evidence_text || '')}"</div>
                    <div class="evidence-footer">
                        <span>Source: <strong>${escapeHtml(sourceTitle)}</strong></span>
                        <a href="${escapeHtml(sourceUrl)}" target="_blank" rel="noopener" class="source-link">Open Source</a>
                    </div>
                `;
                evidenceContainer.appendChild(card);
            });
        } else {
            evidenceContainer.innerHTML = '<div class="empty-state-mini">No direct evidence quotes could be extracted from page DOM.</div>';
        }

        // 5. Render Memory from actual backend state.
        if (isReused) {
            memoryBadge.className = 'badge-memory memory-reused';
            memoryBadge.textContent = 'Reused';
            mNote.textContent = 'A verified navigation workflow was loaded from persistent memory and replayed before fresh policy verification.';
        } else {
            memoryBadge.className = 'badge-memory memory-learned';
            memoryBadge.textContent = 'Learned';
            mNote.textContent = 'A fresh navigation path was discovered and saved to persistent workflow memory.';
        }

        // Use the backend record after the investigation rather than guessing.
        loadMemory();
        stripEmojiFromDocument();
    }

    function renderError(errorMessage) {
        traceContainer.innerHTML = `
            <div class="empty-trace">
                <div class="empty-icon">Error</div>
                <p class="empty-title">Investigation Interrupted</p>
                <p class="empty-desc">${escapeHtml(errorMessage)}</p>
            </div>
        `;
        verdictBadge.className = 'verdict-banner verdict-standby';
        verdictBadge.textContent = 'ERROR';
        verdictExplanation.textContent = `Investigation failed: ${errorMessage}`;
    }

    function extractDomain(url) {
        try {
            const parsed = new URL(url.startsWith('http') ? url : 'https://' + url);
            return parsed.hostname.replace(/^www\./, '');
        } catch {
            return url;
        }
    }

    function guessCategory(question) {
        const q = question.toLowerCase();
        if (q.includes('refund') || q.includes('money')) return 'refund';
        if (q.includes('cancel')) return 'cancellation';
        if (q.includes('privacy') || q.includes('data')) return 'privacy';
        if (q.includes('eligible') || q.includes('requirement')) return 'eligibility';
        return 'policy';
    }

    function stripEmojiFromDocument() {
        // Remove common Unicode emoji/pictographic ranges while leaving normal
        // punctuation, symbols, arrows, and application text intact.
        const emojiPattern = /[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}\u{200D}]/gu;
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        const nodes = [];
        let node;
        while ((node = walker.nextNode())) nodes.push(node);
        nodes.forEach(textNode => {
            textNode.nodeValue = textNode.nodeValue.replace(emojiPattern, '').replace(/\s{2,}/g, ' ');
        });
    }

    function escapeHtml(str) {
        if (!str) return '';
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
    }
});
