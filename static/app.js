/**
 * AI Token Tracker — Scorecard Dashboard Logic (20 Providers)
 *
 * Flow:
 *   1. User picks a provider from the 20 available (with search)
 *   2. User enters API key → we validate + store
 *   3. Dashboard shows a scorecard per registered provider
 *   4. Each scorecard has token metrics with loading animations
 *   5. On page refresh, scorecards reload from the backend
 */

const API = '';

// ─── Provider Display Data (20 providers) ────────────────────────────────────

const PROVIDERS = {
    openai:      { emoji: '🟢', name: 'ChatGPT',     sub: 'OpenAI',       color: '#10a37f' },
    anthropic:   { emoji: '🟠', name: 'Claude',       sub: 'Anthropic',    color: '#d97757' },
    gemini:      { emoji: '🔵', name: 'Gemini',       sub: 'Google',       color: '#4285f4' },
    xai:         { emoji: '✖️', name: 'Grok',         sub: 'xAI',          color: '#1da1f2' },
    mistral:     { emoji: '🟧', name: 'Mistral',      sub: 'Mistral AI',   color: '#ff7000' },
    deepseek:    { emoji: '🐋', name: 'DeepSeek',     sub: 'DeepSeek',     color: '#4d6bfe' },
    perplexity:  { emoji: '🔍', name: 'Perplexity',   sub: 'Perplexity AI',color: '#20b2aa' },
    cohere:      { emoji: '🟤', name: 'Cohere',       sub: 'Cohere',       color: '#39594d' },
    groq:        { emoji: '🔴', name: 'Groq',         sub: 'Groq Cloud',   color: '#f55036' },
    together:    { emoji: '🤝', name: 'Together',     sub: 'Together AI',  color: '#0f6fff' },
    fireworks:   { emoji: '🎆', name: 'Fireworks',    sub: 'Fireworks AI', color: '#ff4500' },
    cerebras:    { emoji: '🧠', name: 'Cerebras',     sub: 'Cerebras',     color: '#e63946' },
    ai21:        { emoji: '🟣', name: 'AI21',         sub: 'AI21 Labs',    color: '#9b59b6' },
    huggingface: { emoji: '🤗', name: 'HuggingFace',  sub: 'Hugging Face', color: '#ffcc00' },
    replicate:   { emoji: '🔁', name: 'Replicate',    sub: 'Replicate',    color: '#3d5afe' },
    deepinfra:   { emoji: '⚙️', name: 'Deepinfra',    sub: 'Deepinfra',    color: '#2196f3' },
    sambanova:   { emoji: '💚', name: 'SambaNova',    sub: 'SambaNova',    color: '#00c853' },
    lepton:      { emoji: '⚡', name: 'Lepton',       sub: 'Lepton AI',    color: '#7c3aed' },
    bedrock:     { emoji: '☁️', name: 'Bedrock',      sub: 'Amazon AWS',   color: '#ff9900' },
    ollama:      { emoji: '🦙', name: 'Ollama',       sub: 'Local',        color: '#888888' },
};

const KEY_HINTS = {
    openai:      'Get key → <a href="https://platform.openai.com/api-keys" target="_blank">platform.openai.com</a> &nbsp; Format: <code>sk-proj-...</code>',
    anthropic:   'Get key → <a href="https://console.anthropic.com/settings/keys" target="_blank">console.anthropic.com</a> &nbsp; Format: <code>sk-ant-...</code>',
    gemini:      'Get key → <a href="https://aistudio.google.com/apikey" target="_blank">aistudio.google.com</a> &nbsp; Format: <code>AIza...</code>',
    xai:         'Get key → <a href="https://console.x.ai" target="_blank">console.x.ai</a> &nbsp; Format: <code>xai-...</code>',
    mistral:     'Get key → <a href="https://console.mistral.ai/api-keys" target="_blank">console.mistral.ai</a>',
    deepseek:    'Get key → <a href="https://platform.deepseek.com/api_keys" target="_blank">platform.deepseek.com</a> &nbsp; Format: <code>sk-...</code>',
    perplexity:  'Get key → <a href="https://www.perplexity.ai/settings/api" target="_blank">perplexity.ai/settings</a> &nbsp; Format: <code>pplx-...</code>',
    cohere:      'Get key → <a href="https://dashboard.cohere.com/api-keys" target="_blank">dashboard.cohere.com</a>',
    groq:        'Get key → <a href="https://console.groq.com/keys" target="_blank">console.groq.com</a> &nbsp; Format: <code>gsk_...</code>',
    together:    'Get key → <a href="https://api.together.xyz/settings/api-keys" target="_blank">api.together.xyz</a>',
    fireworks:   'Get key → <a href="https://fireworks.ai/account/api-keys" target="_blank">fireworks.ai/account</a>',
    cerebras:    'Get key → <a href="https://cloud.cerebras.ai/platform" target="_blank">cloud.cerebras.ai</a>',
    ai21:        'Get key → <a href="https://studio.ai21.com/account/api-key" target="_blank">studio.ai21.com</a>',
    huggingface: 'Get token → <a href="https://huggingface.co/settings/tokens" target="_blank">huggingface.co/settings</a> &nbsp; Format: <code>hf_...</code>',
    replicate:   'Get token → <a href="https://replicate.com/account/api-tokens" target="_blank">replicate.com/account</a> &nbsp; Format: <code>r8_...</code>',
    deepinfra:   'Get key → <a href="https://deepinfra.com/dash/api_keys" target="_blank">deepinfra.com/dash</a>',
    sambanova:   'Get key → <a href="https://cloud.sambanova.ai/apis" target="_blank">cloud.sambanova.ai</a>',
    lepton:      'Get key → <a href="https://dashboard.lepton.ai/credentials" target="_blank">dashboard.lepton.ai</a>',
    bedrock:     'Enter as: <code>ACCESS_KEY_ID:SECRET_ACCESS_KEY</code> &nbsp; Optionally: <code>:REGION</code> &nbsp; <a href="https://console.aws.amazon.com/iam" target="_blank">AWS IAM Console</a>',
    ollama:      'Enter URL or type <code>local</code> for default (localhost:11434). No API key needed. &nbsp; <a href="https://ollama.com/download" target="_blank">Download Ollama</a>',
};

// ─── State ────────────────────────────────────────────────────────────────────

let allKeys = [];
let ollamaOptions = { available: false, models: [], message: '' };
let selectedProvider = null;

// ─── Init ─────────────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
    loadAll();
});

async function loadAll() {
    await Promise.all([loadDashboard(), loadKeys(), loadOllamaOptions(), loadAssistantHistory()]);
}

// ─── API ──────────────────────────────────────────────────────────────────────

async function apiFetch(url, opts = {}) {
    const resp = await fetch(`${API}${url}`, {
        headers: { 'Content-Type': 'application/json', ...opts.headers },
        ...opts
    });
    if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: resp.statusText }));
        throw new Error(err.detail || `HTTP ${resp.status}`);
    }
    return resp.json();
}

// ─── Dashboard Stats ─────────────────────────────────────────────────────────

async function loadDashboard() {
    try {
        const s = await apiFetch('/api/monitor/dashboard');
        document.getElementById('sum-total').textContent = s.total_keys || 0;
        document.getElementById('sum-valid').textContent = s.valid_keys || 0;
        document.getElementById('sum-invalid').textContent = s.invalid_keys || 0;
        document.getElementById('sum-models').textContent = s.total_models || 0;
    } catch (e) {
        console.error('Dashboard load error:', e);
    }
}

// ─── Load & Render Keys ──────────────────────────────────────────────────────

async function loadKeys() {
    try {
        const data = await apiFetch('/api/keys');
        allKeys = data.keys || [];
        renderScorecards(allKeys);
        renderAgentKeyOptions(allKeys);
    } catch (e) {
        console.error('Keys load error:', e);
    }
}

async function loadOllamaOptions() {
    try {
        ollamaOptions = await apiFetch('/api/agents/ollama');
    } catch (e) {
        ollamaOptions = { available: false, models: [], message: '' };
    }
    renderAgentKeyOptions(allKeys);
}

function renderAgentKeyOptions(keys) {
    const keySelect = document.getElementById('agent-key');
    if (!keySelect) return;
    const previousKey = keySelect.value;
    keySelect.replaceChildren();

    const validKeys = keys.filter(key => key.status === 'valid' && key.models && key.models.length);
    const hasSavedOllama = validKeys.some(key => key.provider === 'ollama');
    const ollamaModels = Array.isArray(ollamaOptions.models) ? ollamaOptions.models : [];
    const hasDirectOllama = !hasSavedOllama && ollamaOptions.available && ollamaModels.length > 0;

    if (!validKeys.length && !hasDirectOllama) {
        keySelect.add(new Option('Connect a provider or start Ollama with a model', ''));
        if (!hasSavedOllama) {
            const disabledOpt = new Option(
                `🦙 Ollama (Local) — ${ollamaOptions.available ? 'no models installed' : 'not running'}`,
                'ollama'
            );
            disabledOpt.disabled = true;
            keySelect.add(disabledOpt);
        }
        keySelect.disabled = true;
        updateAgentModels();
        return;
    }

    keySelect.disabled = false;
    keySelect.add(new Option('Select provider / Ollama', ''));

    if (hasDirectOllama) {
        keySelect.add(new Option(`🦙 Ollama (Local) — ${ollamaModels.length} model(s)`, 'ollama'));
    }

    validKeys.forEach(key => {
        keySelect.add(new Option(`${key.label} — ${key.provider}`, String(key.id)));
    });

    if (!hasSavedOllama && !hasDirectOllama) {
        const disabledOpt = new Option(
            `🦙 Ollama (Local) — ${ollamaOptions.available ? 'no models installed' : 'not running'}`,
            'ollama'
        );
        disabledOpt.disabled = true;
        keySelect.add(disabledOpt);
    }

    const selectableValues = [
        ...(hasDirectOllama ? ['ollama'] : []),
        ...validKeys.map(key => String(key.id)),
    ];

    if (selectableValues.includes(previousKey)) {
        keySelect.value = previousKey;
    } else if (hasDirectOllama && !validKeys.length) {
        keySelect.value = 'ollama';
    } else {
        keySelect.value = '';
    }
    updateAgentModels();
}

function updateAgentModels() {
    const keySelect = document.getElementById('agent-key');
    const modelSelect = document.getElementById('agent-model');
    if (!keySelect || !modelSelect) return;

    const selectedValue = keySelect.value;
    const previousModel = modelSelect.value;
    modelSelect.replaceChildren();

    let models = [];
    if (selectedValue === 'ollama') {
        models = Array.isArray(ollamaOptions.models) ? ollamaOptions.models : [];
    } else {
        const keyId = Number(selectedValue);
        const key = allKeys.find(item => item.id === keyId);
        models = key && Array.isArray(key.models) ? key.models : [];
    }

    if (!models.length) {
        modelSelect.add(new Option('Select a provider or Ollama first', ''));
        modelSelect.disabled = true;
        return;
    }

    modelSelect.disabled = false;
    modelSelect.add(new Option('Select model', ''));
    models.forEach(model => modelSelect.add(new Option(model, model)));

    if (models.includes(previousModel)) {
        modelSelect.value = previousModel;
    } else if (models.length === 1) {
        modelSelect.value = models[0];
    }
}

async function runAssistant(event) {
    event.preventDefault();
    const selectedValue = document.getElementById('agent-key').value;
    const model = document.getElementById('agent-model').value;
    const prompt = document.getElementById('agent-prompt').value.trim();
    const button = document.getElementById('agent-submit');
    const status = document.getElementById('assistant-status');
    const results = document.getElementById('assistant-results');

    const payload = selectedValue === 'ollama'
        ? { provider: 'ollama', model, prompt }
        : { key_id: Number(selectedValue), model, prompt };

    button.disabled = true;
    status.textContent = 'Running three specialists in parallel, then synthesizing their findings…';
    results.replaceChildren();

    try {
        const run = await apiFetch('/api/agents/run', {
            method: 'POST',
            body: JSON.stringify(payload)
        });
        status.textContent = `Run ${run.status} · ${run.total_tokens} tokens used`;
        renderAssistantRun(results, run, true);
        await loadAssistantHistory();
    } catch (error) {
        status.textContent = `Assistant error: ${error.message}`;
    } finally {
        button.disabled = false;
    }
}

async function loadAssistantHistory() {
    const container = document.getElementById('assistant-history-list');
    if (!container) return;
    try {
        const data = await apiFetch('/api/agents/runs?limit=10');
        container.replaceChildren();
        if (!data.runs.length) {
            const empty = document.createElement('p');
            empty.className = 'assistant-muted';
            empty.textContent = 'No assistant runs yet.';
            container.appendChild(empty);
            return;
        }
        data.runs.forEach(run => {
            const item = document.createElement('details');
            item.className = 'assistant-history-item';
            const summary = document.createElement('summary');
            summary.textContent = `${run.status.toUpperCase()} · ${run.provider} / ${run.model} · ${run.total_tokens} tokens · ${timeAgo(new Date(run.created_at))}`;
            item.append(summary);
            renderAssistantRun(item, run, false);
            container.appendChild(item);
        });
    } catch (error) {
        container.textContent = `Could not load run history: ${error.message}`;
    }
}

function renderAssistantRun(container, run, includePrompt) {
    if (includePrompt) {
        const task = document.createElement('p');
        task.className = 'assistant-task';
        task.textContent = `Task: ${run.prompt}`;
        container.appendChild(task);
    }

    run.agent_results.forEach(result => {
        const card = document.createElement('article');
        card.className = `agent-result ${result.success ? 'agent-success' : 'agent-error'}`;
        const heading = document.createElement('h4');
        heading.textContent = `${result.role} · ${result.status} · ${result.total_tokens} tokens`;
        const body = document.createElement('p');
        body.textContent = result.success ? result.response_text : (result.error || 'Agent failed without an error message.');
        card.append(heading, body);
        container.appendChild(card);
    });

    if (run.assistant_response) {
        const answer = document.createElement('section');
        answer.className = 'assistant-final-answer';
        const heading = document.createElement('h3');
        heading.textContent = 'Assistant response';
        const body = document.createElement('p');
        body.textContent = run.assistant_response;
        answer.append(heading, body);
        container.appendChild(answer);
    }
}

function renderScorecards(keys) {
    const grid = document.getElementById('scorecard-grid');
    const empty = document.getElementById('empty-state');

    if (keys.length === 0) {
        empty.style.display = 'flex';
        grid.innerHTML = '';
        return;
    }

    empty.style.display = 'none';
    grid.innerHTML = keys.map(k => buildScorecard(k)).join('');
}

function buildScorecard(key) {
    const p = PROVIDERS[key.provider] || { emoji: '⚪', name: key.provider, sub: '', color: '#666' };
    const isValid = key.status === 'valid';
    const isInvalid = key.status === 'invalid';
    const isPending = key.status === 'pending';

    const modelsCount = (key.models || []).length;
    const lastVal = key.last_validated
        ? timeAgo(new Date(key.last_validated))
        : 'Never';

    // Status badge
    let statusBadge;
    if (isPending) {
        statusBadge = `<span class="scorecard-status status-loading"><span class="loading-ring"></span> Checking</span>`;
    } else if (isValid) {
        statusBadge = `<span class="scorecard-status status-valid">✦ Active</span>`;
    } else {
        statusBadge = `<span class="scorecard-status status-invalid">✕ Inactive</span>`;
    }

    // Token metrics body
    let metricsBody;
    if (isPending) {
        metricsBody = `
            <div class="token-loader">
                <div class="loader-orbit">
                    <div class="loader-orbit-ring"></div>
                    <div class="loader-orbit-ring"></div>
                    <div class="loader-orbit-ring"></div>
                    <div class="loader-orbit-dot"></div>
                </div>
                <span class="loader-text">Validating token...</span>
            </div>
        `;
    } else if (isValid) {
        const usagePct = Math.min((modelsCount / 50) * 100, 100);
        const barClass = usagePct > 70 ? 'bar-warm' : '';

        metricsBody = `
            <div class="token-metrics">
                <div class="metric-box">
                    <div class="metric-label">Status</div>
                    <div class="metric-value text-success">● Connected</div>
                </div>
                <div class="metric-box">
                    <div class="metric-label">Models</div>
                    <div class="metric-value text-info">${modelsCount}</div>
                </div>
                <div class="metric-box">
                    <div class="metric-label">Provider</div>
                    <div class="metric-value text-primary">${p.name}</div>
                </div>
                <div class="metric-box">
                    <div class="metric-label">Validated</div>
                    <div class="metric-value text-warning">${lastVal}</div>
                </div>
            </div>
            <div class="usage-bar-section" style="margin-top: 14px;">
                <div class="usage-bar-label">
                    <span>Model Availability</span>
                    <span>${modelsCount} models loaded</span>
                </div>
                <div class="usage-bar-track">
                    <div class="usage-bar-fill ${barClass}" style="width: 0%;" data-target="${usagePct}"></div>
                </div>
            </div>
        `;
    } else {
        metricsBody = `
            <div class="token-metrics">
                <div class="metric-box" style="grid-column: span 2;">
                    <div class="metric-label">Error</div>
                    <div class="metric-value text-danger" style="font-size: 0.85rem;">
                        ${key.status_message || 'API key is invalid or expired'}
                    </div>
                </div>
                <div class="metric-box">
                    <div class="metric-label">Status</div>
                    <div class="metric-value text-danger">✕ Failed</div>
                </div>
                <div class="metric-box">
                    <div class="metric-label">Action</div>
                    <div class="metric-value" style="font-size: 0.82rem;">
                        <button class="btn btn-ghost" style="padding:4px 10px;font-size:0.7rem;" onclick="revalidate(${key.id})">Retry</button>
                    </div>
                </div>
            </div>
        `;
    }

    return `
        <div class="scorecard" id="sc-${key.id}" style="--provider-color: ${p.color};">
            <div class="scorecard-accent"></div>
            <div class="scorecard-header">
                <div class="scorecard-provider">
                    <div class="scorecard-icon">${p.emoji}</div>
                    <div class="scorecard-info">
                        <h3>${p.name}</h3>
                        <span class="scorecard-label">${key.label || p.sub}</span>
                    </div>
                </div>
                ${statusBadge}
            </div>
            <div class="scorecard-body">
                ${metricsBody}
            </div>
            <div class="scorecard-footer">
                <div class="scorecard-meta">
                    <code>${key.key_masked}</code>
                </div>
                <div class="scorecard-actions">
                    <button class="btn btn-ghost" style="padding:5px 10px;font-size:0.68rem;" onclick="revalidate(${key.id})" title="Re-validate">
                        ↻ Refresh
                    </button>
                    <button class="btn btn-danger-sm" onclick="removeKey(${key.id})" title="Remove provider">
                        ✕
                    </button>
                </div>
            </div>
        </div>
    `;
}

// Animate usage bars after render
function animateUsageBars() {
    requestAnimationFrame(() => {
        document.querySelectorAll('.usage-bar-fill[data-target]').forEach(bar => {
            const target = bar.getAttribute('data-target');
            setTimeout(() => {
                bar.style.width = target + '%';
            }, 200);
        });
    });
}

// Call after every render
const _origRender = renderScorecards;
renderScorecards = function(keys) {
    _origRender(keys);
    animateUsageBars();
};

// ─── Key Actions ──────────────────────────────────────────────────────────────

async function revalidate(id) {
    const card = document.getElementById(`sc-${id}`);
    if (card) {
        const body = card.querySelector('.scorecard-body');
        const badge = card.querySelector('.scorecard-status');
        if (badge) {
            badge.className = 'scorecard-status status-loading';
            badge.innerHTML = '<span class="loading-ring"></span> Checking';
        }
        if (body) {
            body.innerHTML = `
                <div class="token-loader">
                    <div class="loader-orbit">
                        <div class="loader-orbit-ring"></div>
                        <div class="loader-orbit-ring"></div>
                        <div class="loader-orbit-ring"></div>
                        <div class="loader-orbit-dot"></div>
                    </div>
                    <span class="loader-text">Re-validating token...</span>
                </div>
            `;
        }
    }

    try {
        const result = await apiFetch(`/api/keys/${id}/validate`, { method: 'POST' });
        if (result.status === 'valid') {
            showToast(`✅ Token validated successfully`, 'success');
        } else {
            showToast(`❌ Token validation failed`, 'error');
        }
    } catch (e) {
        showToast(`Error: ${e.message}`, 'error');
    }

    await loadAll();
}

async function removeKey(id) {
    if (!confirm('Remove this provider? The API key will be permanently deleted.')) return;
    try {
        await apiFetch(`/api/keys/${id}`, { method: 'DELETE' });
        showToast('Provider removed', 'info');
    } catch (e) {
        showToast(`Error: ${e.message}`, 'error');
    }
    await loadAll();
}

// ─── Add Provider Modal ───────────────────────────────────────────────────────

function openAddModal() {
    selectedProvider = null;
    document.getElementById('modal-overlay').classList.add('active');
    document.getElementById('key-input-section').style.display = 'none';
    document.getElementById('modal-footer').style.display = 'none';
    document.getElementById('add-label').value = '';
    document.getElementById('add-api-key').value = '';
    document.getElementById('key-hint').innerHTML = '';
    document.getElementById('provider-search').value = '';
    // Reset picker selection and visibility
    document.querySelectorAll('.provider-pick-btn').forEach(b => {
        b.classList.remove('selected');
        b.classList.remove('hidden');
    });
}

function closeAddModal() {
    document.getElementById('modal-overlay').classList.remove('active');
}

function filterProviders(query) {
    const q = query.toLowerCase().trim();
    document.querySelectorAll('.provider-pick-btn').forEach(btn => {
        const provider = btn.getAttribute('data-provider');
        const p = PROVIDERS[provider];
        if (!p) return;
        const searchText = `${provider} ${p.name} ${p.sub}`.toLowerCase();
        if (!q || searchText.includes(q)) {
            btn.classList.remove('hidden');
        } else {
            btn.classList.add('hidden');
        }
    });
}

function pickProvider(name) {
    selectedProvider = name;
    const p = PROVIDERS[name];

    // Highlight selected
    document.querySelectorAll('.provider-pick-btn').forEach(b => b.classList.remove('selected'));
    document.querySelector(`.provider-pick-btn[data-provider="${name}"]`).classList.add('selected');

    // Show key input
    document.getElementById('key-input-section').style.display = 'block';
    document.getElementById('modal-footer').style.display = 'flex';
    document.getElementById('selected-provider-banner').innerHTML =
        `<span style="font-size:1.2rem;">${p.emoji}</span> <span><strong>${p.name}</strong> <span style="color:var(--text-muted);font-size:0.76rem;">— ${p.sub}</span></span>`;
    document.getElementById('add-label').placeholder = `e.g., ${p.name} Production`;
    document.getElementById('key-hint').innerHTML = KEY_HINTS[name] || '';

    // Custom placeholder for special providers
    const keyInput = document.getElementById('add-api-key');
    if (name === 'ollama') {
        keyInput.placeholder = 'Enter URL (or type "local" for localhost:11434)';
        keyInput.type = 'text';
    } else if (name === 'bedrock') {
        keyInput.placeholder = 'ACCESS_KEY_ID:SECRET_ACCESS_KEY[:REGION]';
        keyInput.type = 'password';
    } else {
        keyInput.placeholder = 'Paste your API key here...';
        keyInput.type = 'password';
    }
}

function toggleKeyVis() {
    const input = document.getElementById('add-api-key');
    input.type = input.type === 'password' ? 'text' : 'password';
}

async function submitProvider() {
    if (!selectedProvider) { showToast('Select a provider first', 'error'); return; }
    const apiKey = document.getElementById('add-api-key').value.trim();
    if (!apiKey) { showToast('Enter your API key', 'error'); return; }

    const label = document.getElementById('add-label').value.trim() || PROVIDERS[selectedProvider].name;

    const btn = document.getElementById('btn-submit');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Connecting...';

    try {
        const result = await apiFetch('/api/keys', {
            method: 'POST',
            body: JSON.stringify({
                provider: selectedProvider,
                label: label,
                api_key: apiKey,
                auto_validate: true
            })
        });

        closeAddModal();

        if (result.status === 'valid') {
            showToast(`✅ ${PROVIDERS[selectedProvider].name} connected successfully!`, 'success');
        } else if (result.status === 'invalid') {
            showToast(`⚠️ Connected but token is invalid: ${result.status_message}`, 'error');
        } else {
            showToast(`Provider added (validation pending)`, 'info');
        }

        await loadAll();
    } catch (e) {
        showToast(`Failed: ${e.message}`, 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>
            </svg>
            Connect & Validate
        `;
    }
}

// ─── Toast ────────────────────────────────────────────────────────────────────

function showToast(msg, type = 'info') {
    const c = document.getElementById('toast-container');
    const t = document.createElement('div');
    t.className = `toast toast-${type}`;
    t.textContent = msg;
    c.appendChild(t);
    setTimeout(() => {
        t.style.transition = 'all 0.3s ease-out';
        t.style.opacity = '0';
        t.style.transform = 'translateX(100%)';
        setTimeout(() => t.remove(), 300);
    }, 4000);
}

// ─── Utility ──────────────────────────────────────────────────────────────────

function timeAgo(date) {
    const s = Math.floor((Date.now() - date.getTime()) / 1000);
    if (s < 60) return 'Just now';
    if (s < 3600) return Math.floor(s / 60) + 'm ago';
    if (s < 86400) return Math.floor(s / 3600) + 'h ago';
    return Math.floor(s / 86400) + 'd ago';
}

// ─── Auto-refresh every 60s ───────────────────────────────────────────────────

setInterval(loadAll, 60000);
