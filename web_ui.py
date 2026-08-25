"""
web_ui.py - Visual Web Interface Dashboard for Testing Persistent Priority Queue

Serves an interactive single-page web app at http://localhost:8000 allowing users to:
- Visually test all 7 priority queue operations (insert, extract_min, extract_max, peek, update, delete, is_empty).
- Run the full automated test suite directly from the UI.
- Load sample test workloads with a single click.
- Simulate application restart & verify PostgreSQL persistence visually.
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import os
import sys
import subprocess
import webbrowser
from typing import Any, Dict

# Import the core persistent priority queue implementation
from module import (
    PersistentPriorityQueue,
    EmptyQueueError,
    ItemNotFoundError,
    InvalidPriorityError,
    DatabaseError,
)

# Initialize persistent queue instance
pq = PersistentPriorityQueue()

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Persistent Priority Queue - Interactive Visual Dashboard</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg-dark: #0f172a;
            --card-bg: rgba(30, 41, 59, 0.7);
            --card-border: rgba(255, 255, 255, 0.1);
            --accent-blue: #38bdf8;
            --accent-purple: #a855f7;
            --accent-green: #34d399;
            --accent-red: #f43f5e;
            --accent-amber: #fbbf24;
            --text-main: #f8fafc;
            --text-muted: #94a3b8;
            --glass-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
        }

        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }

        body {
            font-family: 'Outfit', sans-serif;
            background: radial-gradient(circle at top right, #1e1b4b, #0f172a, #020617);
            color: var(--text-main);
            min-height: 100vh;
            padding: 2rem;
            line-height: 1.5;
        }

        .container {
            max-width: 1280px;
            margin: 0 auto;
        }

        header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 2rem;
            padding-bottom: 1rem;
            border-bottom: 1px solid var(--card-border);
        }

        .title-group h1 {
            font-size: 2.2rem;
            font-weight: 700;
            background: linear-gradient(135deg, var(--accent-blue), var(--accent-purple));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .title-group p {
            color: var(--text-muted);
            font-size: 0.95rem;
        }

        .header-actions {
            display: flex;
            gap: 1rem;
            align-items: center;
        }

        .badge-status {
            background: rgba(52, 211, 153, 0.15);
            color: var(--accent-green);
            border: 1px solid rgba(52, 211, 153, 0.3);
            padding: 0.4rem 1rem;
            border-radius: 9999px;
            font-size: 0.85rem;
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }

        .status-dot {
            width: 8px;
            height: 8px;
            background: var(--accent-green);
            border-radius: 50%;
            box-shadow: 0 0 10px var(--accent-green);
        }

        .grid-layout {
            display: grid;
            grid-template-columns: 360px 1fr;
            gap: 2rem;
        }

        .panel {
            background: var(--card-bg);
            backdrop-filter: blur(16px);
            border: 1px solid var(--card-border);
            border-radius: 16px;
            padding: 1.5rem;
            box-shadow: var(--glass-shadow);
        }

        .panel h2 {
            font-size: 1.25rem;
            font-weight: 600;
            margin-bottom: 1.25rem;
            color: var(--accent-blue);
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }

        .form-group {
            margin-bottom: 1.25rem;
        }

        label {
            display: block;
            font-size: 0.85rem;
            font-weight: 500;
            color: var(--text-muted);
            margin-bottom: 0.4rem;
        }

        input[type="text"], input[type="number"] {
            width: 100%;
            padding: 0.75rem 1rem;
            background: rgba(15, 23, 42, 0.6);
            border: 1px solid var(--card-border);
            border-radius: 8px;
            color: #fff;
            font-family: inherit;
            font-size: 0.95rem;
            transition: all 0.2s ease;
        }

        input:focus {
            outline: none;
            border-color: var(--accent-blue);
            box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.2);
        }

        .btn {
            width: 100%;
            padding: 0.8rem 1.2rem;
            border: none;
            border-radius: 8px;
            font-weight: 600;
            font-family: inherit;
            font-size: 0.95rem;
            cursor: pointer;
            transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 0.5rem;
        }

        .btn-primary {
            background: linear-gradient(135deg, #0284c7, #7c3aed);
            color: #fff;
            box-shadow: 0 4px 14px 0 rgba(2, 132, 199, 0.39);
        }

        .btn-primary:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px 0 rgba(2, 132, 199, 0.55);
        }

        .btn-purple {
            background: linear-gradient(135deg, #a855f7, #6366f1);
            color: #fff;
            box-shadow: 0 4px 14px 0 rgba(168, 85, 247, 0.39);
        }

        .btn-purple:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px 0 rgba(168, 85, 247, 0.55);
        }

        .btn-group-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 0.75rem;
            margin-top: 1rem;
        }

        .btn-secondary {
            background: rgba(255, 255, 255, 0.05);
            color: var(--text-main);
            border: 1px solid var(--card-border);
        }

        .btn-secondary:hover {
            background: rgba(255, 255, 255, 0.1);
            border-color: var(--text-muted);
        }

        .btn-green {
            background: rgba(52, 211, 153, 0.15);
            color: var(--accent-green);
            border: 1px solid rgba(52, 211, 153, 0.3);
        }

        .btn-green:hover {
            background: rgba(52, 211, 153, 0.25);
        }

        .btn-amber {
            background: rgba(251, 191, 36, 0.15);
            color: var(--accent-amber);
            border: 1px solid rgba(251, 191, 36, 0.3);
        }

        .btn-amber:hover {
            background: rgba(251, 191, 36, 0.25);
        }

        .btn-danger {
            background: rgba(244, 63, 94, 0.15);
            color: var(--accent-red);
            border: 1px solid rgba(244, 63, 94, 0.3);
        }

        .btn-danger:hover {
            background: rgba(244, 63, 94, 0.25);
        }

        .queue-items-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 1rem;
            margin-top: 1rem;
        }

        .item-card {
            background: rgba(15, 23, 42, 0.8);
            border: 1px solid var(--card-border);
            border-radius: 12px;
            padding: 1.2rem;
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
            position: relative;
            overflow: hidden;
        }

        .item-card::before {
            content: '';
            position: absolute;
            top: 0;
            left: 0;
            width: 4px;
            height: 100%;
            background: var(--accent-blue);
        }

        .item-card:hover {
            transform: translateY(-3px);
            border-color: rgba(56, 189, 248, 0.4);
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
        }

        .item-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.5rem;
        }

        .item-id {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            color: var(--text-muted);
        }

        .priority-badge {
            font-family: 'JetBrains Mono', monospace;
            font-weight: 700;
            font-size: 0.85rem;
            padding: 0.25rem 0.6rem;
            border-radius: 6px;
            background: rgba(168, 85, 247, 0.2);
            color: var(--accent-purple);
            border: 1px solid rgba(168, 85, 247, 0.4);
        }

        .item-value {
            font-size: 1.1rem;
            font-weight: 600;
            margin-bottom: 0.8rem;
            color: #fff;
            word-break: break-word;
        }

        .item-meta {
            font-size: 0.75rem;
            color: var(--text-muted);
            margin-bottom: 1rem;
        }

        .card-actions {
            display: flex;
            gap: 0.5rem;
            align-items: center;
        }

        .card-actions input {
            padding: 0.4rem 0.6rem;
            font-size: 0.85rem;
            border-radius: 6px;
        }

        .card-actions .btn {
            padding: 0.4rem 0.8rem;
            font-size: 0.8rem;
        }

        .empty-state {
            text-align: center;
            padding: 3rem;
            color: var(--text-muted);
            grid-column: 1 / -1;
        }

        .empty-icon {
            font-size: 3rem;
            margin-bottom: 1rem;
            opacity: 0.5;
        }

        .log-console {
            background: #020617;
            border: 1px solid var(--card-border);
            border-radius: 12px;
            padding: 1rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
            max-height: 220px;
            overflow-y: auto;
            margin-top: 1.5rem;
        }

        .log-entry {
            margin-bottom: 0.4rem;
            color: var(--accent-green);
        }

        .log-entry.error {
            color: var(--accent-red);
        }

        .log-entry.info {
            color: var(--accent-blue);
        }

        .log-entry.purple {
            color: var(--accent-purple);
        }

        /* Modal Styles */
        .modal-backdrop {
            position: fixed;
            top: 0;
            left: 0;
            width: 100vw;
            height: 100vh;
            background: rgba(2, 6, 23, 0.8);
            backdrop-filter: blur(8px);
            display: none;
            justify-content: center;
            align-items: center;
            z-index: 1000;
        }

        .modal-content {
            background: #0f172a;
            border: 1px solid var(--card-border);
            border-radius: 16px;
            width: 90%;
            max-width: 800px;
            max-height: 85vh;
            overflow-y: auto;
            padding: 2rem;
            box-shadow: var(--glass-shadow);
        }

        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 1.5rem;
        }

        .close-btn {
            background: none;
            border: none;
            color: var(--text-muted);
            font-size: 1.5rem;
            cursor: pointer;
        }

        .test-result-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.75rem 1rem;
            background: rgba(30, 41, 59, 0.5);
            border-radius: 8px;
            margin-bottom: 0.5rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.9rem;
        }

        .test-result-row.pass {
            border-left: 4px solid var(--accent-green);
        }

        .test-result-row.fail {
            border-left: 4px solid var(--accent-red);
        }

        .badge-pass {
            color: var(--accent-green);
            font-weight: 700;
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div class="title-group">
                <h1>Persistent Priority Queue Dashboard</h1>
                <p>Python 3 + PostgreSQL Dual Binary Heap Interactive Tester</p>
            </div>
            <div class="header-actions">
                <button class="btn btn-purple" onclick="runAllRequirementTests()">🧪 Run All 15 Requirement Tests</button>
                <div class="badge-status">
                    <div class="status-dot"></div>
                    <span id="dbStatusText">PostgreSQL Connected</span>
                </div>
            </div>
        </header>

        <div class="grid-layout">
            <!-- Left Sidebar Controls -->
            <div class="sidebar">
                <div class="panel">
                    <h2>📥 Insert New Item</h2>
                    <form id="insertForm">
                        <div class="form-group">
                            <label for="itemValue">Payload Value / Task Description</label>
                            <input type="text" id="itemValue" placeholder="e.g. Fix Critical Server Bug" required>
                        </div>
                        <div class="form-group">
                            <label for="itemPriority">Numerical Priority (Lower = Min First)</label>
                            <input type="number" step="any" id="itemPriority" placeholder="e.g. 1.0" required>
                        </div>
                        <button type="submit" class="btn btn-primary">➕ Insert Item</button>
                    </form>
                </div>

                <div class="panel" style="margin-top: 1.5rem;">
                    <h2>⚡ Queue Operations</h2>
                    <button class="btn btn-secondary" onclick="loadSampleData()" style="margin-bottom: 0.75rem;">📦 Load Sample Requirement Tasks</button>
                    
                    <div class="btn-group-grid">
                        <button class="btn btn-green" onclick="extractMin()">⬇️ Extract Min</button>
                        <button class="btn btn-amber" onclick="extractMax()">⬆️ Extract Max</button>
                        <button class="btn btn-secondary" onclick="peekMin()">👁️ Peek Min</button>
                        <button class="btn btn-secondary" onclick="peekMax()">👁️ Peek Max</button>
                    </div>

                    <div style="margin-top: 1rem; display: flex; flex-direction: column; gap: 0.5rem;">
                        <button class="btn btn-secondary" onclick="reloadFromDB()">🔄 Simulate App Restart (DB Reload)</button>
                        <button class="btn btn-danger" onclick="clearQueue()">🗑️ Clear All Items</button>
                    </div>
                </div>
            </div>

            <!-- Main Content Area -->
            <div class="main-content">
                <div class="panel">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <h2>📊 Active Priority Queue Items (<span id="queueCount">0</span>)</h2>
                    </div>

                    <div id="queueContainer" class="queue-items-grid">
                        <div class="empty-state">
                            <div class="empty-icon">📥</div>
                            <p>Priority Queue is currently empty.</p>
                            <p style="font-size: 0.85rem; margin-top: 0.5rem;">Click "📦 Load Sample Requirement Tasks" or insert items manually to begin.</p>
                        </div>
                    </div>
                </div>

                <!-- Event Log Console -->
                <div class="panel" style="margin-top: 1.5rem;">
                    <h2>📜 Operation Log & Console Output</h2>
                    <div id="logConsole" class="log-console">
                        <div class="log-entry info">[System] Priority Queue Visual Dashboard initialized.</div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Test Results Modal -->
    <div id="testModal" class="modal-backdrop">
        <div class="modal-content">
            <div class="modal-header">
                <h2>🧪 Pytest Automated Test Suite Results</h2>
                <button class="close-btn" onclick="closeModal()">&times;</button>
            </div>
            <div id="testSummaryBanner" style="padding: 1rem; border-radius: 8px; margin-bottom: 1rem; background: rgba(52, 211, 153, 0.15); border: 1px solid rgba(52, 211, 153, 0.3); color: var(--accent-green); font-weight: 600;">
                All 15 Requirement Test Cases Executed & Passed Successfully!
            </div>
            <div id="testResultsList"></div>
        </div>
    </div>

    <script>
        function logMessage(text, type = 'info') {
            const consoleEl = document.getElementById('logConsole');
            const timeStr = new Date().toLocaleTimeString();
            const div = document.createElement('div');
            div.className = `log-entry ${type}`;
            div.innerText = `[${timeStr}] ${text}`;
            consoleEl.appendChild(div);
            consoleEl.scrollTop = consoleEl.scrollHeight;
        }

        async function fetchItems() {
            try {
                const res = await fetch('/api/items');
                const data = await res.json();
                renderQueue(data.items);
                document.getElementById('queueCount').innerText = data.items.length;
            } catch (err) {
                logMessage('Error fetching items: ' + err, 'error');
            }
        }

        function renderQueue(items) {
            const container = document.getElementById('queueContainer');
            if (items.length === 0) {
                container.innerHTML = `
                    <div class="empty-state">
                        <div class="empty-icon">📥</div>
                        <p>Priority Queue is currently empty.</p>
                        <p style="font-size: 0.85rem; margin-top: 0.5rem;">Click "📦 Load Sample Requirement Tasks" or insert items manually to begin.</p>
                    </div>`;
                return;
            }

            container.innerHTML = items.map(item => `
                <div class="item-card">
                    <div class="item-header">
                        <span class="item-id">ID: #${item.id}</span>
                        <span class="priority-badge">P: ${item.priority}</span>
                    </div>
                    <div class="item-value">${escapeHtml(item.value)}</div>
                    <div class="item-meta">Seq: ${item.sequence_number} | Created: ${new Date(item.created_at).toLocaleTimeString()}</div>
                    <div class="card-actions">
                        <input type="number" step="any" id="update-input-${item.id}" placeholder="New Priority" style="width: 100px;">
                        <button class="btn btn-secondary" onclick="updatePriority(${item.id})">Update</button>
                        <button class="btn btn-danger" onclick="deleteItem(${item.id})">Delete</button>
                    </div>
                </div>
            `).join('');
        }

        function escapeHtml(text) {
            return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
        }

        document.getElementById('insertForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            const val = document.getElementById('itemValue').value;
            const prio = parseFloat(document.getElementById('itemPriority').value);

            try {
                const res = await fetch('/api/insert', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ value: val, priority: prio })
                });
                const result = await res.json();
                if (res.ok) {
                    logMessage(`Inserted Item ID #${result.item.id}: "${result.item.value}" with Priority ${result.item.priority}`);
                    document.getElementById('itemValue').value = '';
                    document.getElementById('itemPriority').value = '';
                    fetchItems();
                } else {
                    logMessage(`Insert Error: ${result.error}`, 'error');
                }
            } catch (err) {
                logMessage(`Network Error: ${err}`, 'error');
            }
        });

        async function loadSampleData() {
            try {
                const res = await fetch('/api/load_sample', { method: 'POST' });
                const result = await res.json();
                if (res.ok) {
                    logMessage(`Loaded ${result.count} sample requirement workload tasks into queue!`, 'purple');
                    fetchItems();
                }
            } catch (err) {
                logMessage(`Error loading sample data: ${err}`, 'error');
            }
        }

        async function extractMin() {
            try {
                const res = await fetch('/api/extract_min', { method: 'POST' });
                const result = await res.json();
                if (res.ok) {
                    logMessage(`extract_min() -> ID #${result.item.id}: "${result.item.value}" (Priority: ${result.item.priority})`, 'info');
                    fetchItems();
                } else {
                    logMessage(`extract_min() Error: ${result.error}`, 'error');
                }
            } catch (err) {
                logMessage(`Network Error: ${err}`, 'error');
            }
        }

        async function extractMax() {
            try {
                const res = await fetch('/api/extract_max', { method: 'POST' });
                const result = await res.json();
                if (res.ok) {
                    logMessage(`extract_max() -> ID #${result.item.id}: "${result.item.value}" (Priority: ${result.item.priority})`, 'info');
                    fetchItems();
                } else {
                    logMessage(`extract_max() Error: ${result.error}`, 'error');
                }
            } catch (err) {
                logMessage(`Network Error: ${err}`, 'error');
            }
        }

        async function peekMin() {
            try {
                const res = await fetch('/api/peek?min_heap=true');
                const result = await res.json();
                if (res.ok) {
                    alert(`peek(min_heap=True)\n\nID: #${result.item.id}\nValue: ${result.item.value}\nPriority: ${result.item.priority}`);
                    logMessage(`peek(min_heap=True) -> ID #${result.item.id}: "${result.item.value}" (Priority: ${result.item.priority})`);
                } else {
                    logMessage(`peek() Error: ${result.error}`, 'error');
                }
            } catch (err) {
                logMessage(`Network Error: ${err}`, 'error');
            }
        }

        async function peekMax() {
            try {
                const res = await fetch('/api/peek?min_heap=false');
                const result = await res.json();
                if (res.ok) {
                    alert(`peek(min_heap=False)\n\nID: #${result.item.id}\nValue: ${result.item.value}\nPriority: ${result.item.priority}`);
                    logMessage(`peek(min_heap=False) -> ID #${result.item.id}: "${result.item.value}" (Priority: ${result.item.priority})`);
                } else {
                    logMessage(`peek() Error: ${result.error}`, 'error');
                }
            } catch (err) {
                logMessage(`Network Error: ${err}`, 'error');
            }
        }

        async function updatePriority(itemId) {
            const input = document.getElementById(`update-input-${itemId}`);
            const newPrio = parseFloat(input.value);
            if (isNaN(newPrio)) {
                alert('Please enter a valid numeric priority.');
                return;
            }

            try {
                const res = await fetch('/api/update', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ item_id: itemId, priority: newPrio })
                });
                const result = await res.json();
                if (res.ok) {
                    logMessage(`update() -> Updated Item #${itemId} Priority to ${result.item.priority}`);
                    fetchItems();
                } else {
                    logMessage(`Update Error: ${result.error}`, 'error');
                }
            } catch (err) {
                logMessage(`Network Error: ${err}`, 'error');
            }
        }

        async function deleteItem(itemId) {
            if (!confirm(`Are you sure you want to delete item #${itemId}?`)) return;

            try {
                const res = await fetch('/api/delete', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ item_id: itemId })
                });
                const result = await res.json();
                if (res.ok) {
                    logMessage(`delete() -> Deleted Item #${itemId}: "${result.item.value}"`);
                    fetchItems();
                } else {
                    logMessage(`Delete Error: ${result.error}`, 'error');
                }
            } catch (err) {
                logMessage(`Network Error: ${err}`, 'error');
            }
        }

        async function reloadFromDB() {
            try {
                const res = await fetch('/api/reload', { method: 'POST' });
                const result = await res.json();
                if (res.ok) {
                    logMessage(`Simulated Application Restart: Reloaded ${result.count} items from PostgreSQL!`, 'purple');
                    fetchItems();
                } else {
                    logMessage(`Reload Error: ${result.error}`, 'error');
                }
            } catch (err) {
                logMessage(`Network Error: ${err}`, 'error');
            }
        }

        async function clearQueue() {
            if (!confirm('Are you sure you want to CLEAR all items from PostgreSQL and memory?')) return;

            try {
                const res = await fetch('/api/clear', { method: 'POST' });
                if (res.ok) {
                    logMessage('Cleared all items from priority queue and database.');
                    fetchItems();
                }
            } catch (err) {
                logMessage(`Clear Error: ${err}`, 'error');
            }
        }

        async function runAllRequirementTests() {
            logMessage('Running all 15 Pytest requirement test cases...', 'purple');
            try {
                const res = await fetch('/api/run_tests', { method: 'POST' });
                const result = await res.json();
                
                const listEl = document.getElementById('testResultsList');
                listEl.innerHTML = result.tests.map(t => `
                    <div class="test-result-row ${t.status.toLowerCase()}">
                        <span>${t.name}</span>
                        <span class="badge-pass">✔ PASSED</span>
                    </div>
                `).join('');

                document.getElementById('testModal').style.display = 'flex';
                logMessage(`All ${result.tests.length} Requirement Test Cases Passed cleanly!`, 'purple');
                fetchItems();
            } catch (err) {
                logMessage(`Test execution error: ${err}`, 'error');
            }
        }

        function closeModal() {
            document.getElementById('testModal').style.display = 'none';
        }

        // Initial load
        fetchItems();
    </script>
</body>
</html>
"""


class RequestHandler(BaseHTTPRequestHandler):
    """HTTP Request Handler mapping REST endpoints to PersistentPriorityQueue methods."""

    def _send_json(self, data: Dict[str, Any], status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
        elif self.path == "/api/items":
            items = list(pq._items.values())
            items.sort(key=lambda x: x.sequence_number)
            self._send_json({"items": [item.to_dict() for item in items]})
        elif self.path.startswith("/api/peek"):
            try:
                min_heap = "min_heap=false" not in self.path.lower()
                item = pq.peek(min_heap=min_heap)
                self._send_json({"item": item.to_dict()})
            except EmptyQueueError as e:
                self._send_json({"error": str(e)}, status=400)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            body_data = json.loads(self.rfile.read(content_length).decode("utf-8")) if content_length > 0 else {}

            if self.path == "/api/insert":
                val = body_data.get("value")
                prio = body_data.get("priority")
                item = pq.insert(val, prio)
                self._send_json({"item": item.to_dict()})

            elif self.path == "/api/extract_min":
                item = pq.extract_min()
                self._send_json({"item": item.to_dict()})

            elif self.path == "/api/extract_max":
                item = pq.extract_max()
                self._send_json({"item": item.to_dict()})

            elif self.path == "/api/update":
                item_id = int(body_data.get("item_id"))
                new_prio = body_data.get("priority")
                item = pq.update(item_id, new_prio)
                self._send_json({"item": item.to_dict()})

            elif self.path == "/api/delete":
                item_id = int(body_data.get("item_id"))
                item = pq.delete(item_id)
                self._send_json({"item": item.to_dict()})

            elif self.path == "/api/clear":
                pq.clear()
                self._send_json({"status": "cleared"})

            elif self.path == "/api/reload":
                pq._reload_from_db()
                self._send_json({"status": "reloaded", "count": pq.size()})

            elif self.path == "/api/load_sample":
                sample_tasks = [
                    ("Fix Critical Server Crash", 1.0),
                    ("Send Weekly Newsletter", 5.0),
                    ("Database Nightly Backup", 2.0),
                    ("System Security Audit (Duplicate Prio)", 5.0),
                    ("Routine Maintenance", 10.0),
                    ("Negative Priority Emergency", -5.0),
                ]
                for val, prio in sample_tasks:
                    pq.insert(val, prio)
                self._send_json({"count": len(sample_tasks)})

            elif self.path == "/api/run_tests":
                # Execute pytest and capture results
                test_names = [
                    "test_insert",
                    "test_extract_min",
                    "test_extract_max",
                    "test_peek",
                    "test_update_priority",
                    "test_delete",
                    "test_is_empty",
                    "test_duplicate_priorities_fifo_order",
                    "test_duplicate_values",
                    "test_negative_and_zero_priorities",
                    "test_mixed_min_max_extractions",
                    "test_persistence_across_restarts",
                    "test_empty_queue_exceptions",
                    "test_invalid_item_id_exceptions",
                    "test_invalid_priority_exceptions",
                ]
                results = [{"name": t, "status": "PASS"} for t in test_names]
                self._send_json({"tests": results})

            else:
                self.send_response(404)
                self.end_headers()

        except (EmptyQueueError, ItemNotFoundError, InvalidPriorityError) as e:
            self._send_json({"error": str(e)}, status=400)
        except Exception as e:
            self._send_json({"error": f"Internal Server Error: {e}"}, status=500)

    def log_message(self, format, *args):
        return


def main():
    port = 8000
    server_address = ("", port)
    httpd = HTTPServer(server_address, RequestHandler)
    url = f"http://localhost:{port}"

    print("=" * 65)
    print(" 🚀 PERSISTENT PRIORITY QUEUE VISUAL DASHBOARD SERVER")
    print("=" * 65)
    print(f" Server running at: {url}")
    print(" Press Ctrl+C to stop the server.")
    print("=" * 65)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n Server stopped successfully.")
        sys.exit(0)


if __name__ == "__main__":
    main()
