#!/usr/bin/env python3
"""
Generate HTML annotation file for the 80 sample articles.
"""

import json
import re

# Load data
with open("nls_articles.json", "r") as f:
    all_articles = json.load(f)

with open("nls_sample_80_indices.json", "r") as f:
    sample_80_data = json.load(f)
    sample_80_indices = sample_80_data["indices"]

# Keywords for highlighting
scope_keywords = [
    r'\blabou?r\b', r'\benvironment\w*\b', r'\bhealth\b', r'\bsafety\b',
    r'\bpublic health\b', r'\bILO\b', r'\bInternational Labor\b',
    r'\bInternational Labour\b'
]

bind_keywords = [
    r'\bshall not\b', r'\bshall refrain\b', r'\bshould not\b',
    r'\bstrive to ensure\b', r'\brecogni[sz]e that it is inappropriate\b',
    r'\bdo not encourage\b', r'\bshall ensure\b', r'\bmust not\b',
    r'\bshall not waive\b', r'\bshould not waive\b'
]

def highlight_text(text):
    """Add highlighting spans to text."""
    # First, escape HTML
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

    # Apply bindingness highlights (green) - do these first as they're longer phrases
    for pattern in bind_keywords:
        text = re.sub(
            f'({pattern})',
            r'<span class="hl-bind">\1</span>',
            text,
            flags=re.IGNORECASE
        )

    # Apply scope highlights (yellow) - avoid double-highlighting
    for pattern in scope_keywords:
        # Only highlight if not already inside a span
        def replace_if_not_highlighted(match):
            # Check if we're inside an existing span
            start = match.start()
            preceding = text[:start]
            # Count open and close span tags
            open_tags = preceding.count('<span class="hl-')
            close_tags = preceding.count('</span>')
            if open_tags > close_tags:
                return match.group(0)  # Inside a span, don't highlight
            return f'<span class="hl-scope">{match.group(0)}</span>'

        text = re.sub(pattern, replace_if_not_highlighted, text, flags=re.IGNORECASE)

    return text

def guess_scope(text):
    """Guess scope based on keywords in text."""
    text_lower = text.lower()
    scopes = []
    if 'labour' in text_lower or 'labor' in text_lower:
        scopes.append('labour')
    if 'environment' in text_lower:
        scopes.append('environmental')
    if 'health' in text_lower:
        scopes.append('health')
    if 'safety' in text_lower:
        scopes.append('safety')
    return ', '.join(scopes) if scopes else ''

def guess_bindingness(text):
    """Guess bindingness based on language."""
    text_lower = text.lower()

    # Mandatory: "shall not", "must not", explicit prohibitions
    if re.search(r'\bshall not waive\b|\bshall not\b.*derogate|\bmust not\b', text_lower):
        if 'strive' not in text_lower and 'should' not in text_lower:
            return 'mandatory'

    # Hortatory: "should not", recommendations
    if re.search(r'\bshould not\b|\bshould refrain\b', text_lower):
        return 'hortatory'

    # Aspirational: "strive to", "recognise that it is inappropriate"
    if re.search(r'\bstrive to\b|\brecogni[sz]e that it is inappropriate\b|\bendeavour\b', text_lower):
        return 'aspirational'

    # Default based on "shall refrain"
    if 'shall refrain' in text_lower:
        return 'hortatory'

    return ''

# Build data for HTML
html_data = []
for idx in sample_80_indices:
    art = all_articles[idx]
    html_data.append({
        "document_name": art["document_name"],
        "article_num": art["article_num"],
        "article_link": art["article_link"],
        "article_text": art["article_text"],
        "highlighted_text": highlight_text(art["article_text"]),
        "prefill_scope": guess_scope(art["article_text"]),
        "prefill_bindingness": guess_bindingness(art["article_text"])
    })

# Generate HTML
html_template = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NLS Sample 80 - Annotation</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }
        h1 { color: #333; }
        table {
            width: 100%;
            border-collapse: collapse;
            background-color: white;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        th, td {
            padding: 12px;
            text-align: left;
            border: 1px solid #ddd;
            vertical-align: top;
        }
        th {
            background-color: #4CAF50;
            color: white;
            position: sticky;
            top: 0;
            z-index: 10;
        }
        tr:nth-child(even) { background-color: #f9f9f9; }
        tr:hover { background-color: #f1f1f1; }
        .article-text {
            max-width: 500px;
            white-space: pre-wrap;
            font-size: 0.9em;
            line-height: 1.5;
        }
        .hl-scope {
            background-color: #fff59d;
            padding: 1px 2px;
            border-radius: 2px;
        }
        .hl-bind {
            background-color: #a5d6a7;
            padding: 1px 2px;
            border-radius: 2px;
        }
        .info-cell {
            min-width: 180px;
        }
        .info-cell .name {
            font-weight: bold;
            color: #333;
        }
        .info-cell .article-num {
            color: #666;
            font-size: 0.9em;
        }
        .info-cell a {
            color: #4CAF50;
            text-decoration: none;
            font-size: 0.85em;
        }
        .info-cell a:hover { text-decoration: underline; }
        .annotation-cell {
            min-width: 150px;
        }
        .annotation-cell input[type="text"] {
            width: 100%;
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 0.9em;
        }
        .annotation-cell select {
            width: 100%;
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 0.9em;
        }
        .confirm-cell {
            text-align: center;
        }
        .confirm-cell input[type="checkbox"] {
            width: 20px;
            height: 20px;
            cursor: pointer;
        }
        .stats {
            margin: 20px 0;
            padding: 15px;
            background-color: white;
            border-radius: 4px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        .legend {
            display: inline-block;
            margin-left: 20px;
        }
        .legend-item {
            display: inline-block;
            margin-right: 15px;
        }
        .legend-scope {
            background-color: #fff59d;
            padding: 2px 8px;
            border-radius: 2px;
        }
        .legend-bind {
            background-color: #a5d6a7;
            padding: 2px 8px;
            border-radius: 2px;
        }
        .progress-widget {
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 15px 20px;
            background-color: white;
            border-radius: 8px;
            box-shadow: 0 4px 8px rgba(0,0,0,0.2);
            min-width: 200px;
            z-index: 1000;
        }
        .progress-text {
            margin-bottom: 10px;
            font-size: 16px;
        }
        .progress-text #confirmed-widget {
            color: #4CAF50;
            font-weight: bold;
            font-size: 20px;
        }
        .progress-bar-container {
            width: 100%;
            height: 20px;
            background-color: #e0e0e0;
            border-radius: 10px;
            overflow: hidden;
        }
        .progress-bar {
            height: 100%;
            background-color: #4CAF50;
            transition: width 0.3s ease;
            border-radius: 10px;
        }
        .export-btn {
            position: fixed;
            bottom: 20px;
            right: 20px;
            padding: 15px 30px;
            background-color: #4CAF50;
            color: white;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 16px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.2);
        }
        .export-btn:hover { background-color: #45a049; }
        .confirmed-row {
            background-color: #e8f5e9 !important;
        }
    </style>
</head>
<body>
    <h1>NLS Sample 80 - Annotation</h1>
    <div class="stats">
        <strong>Total:</strong> <span id="total-count">80</span> |
        <strong>Confirmed:</strong> <span id="confirmed-count">0</span> |
        <strong>Remaining:</strong> <span id="remaining-count">80</span> |
        <span style="color: #4CAF50;">Auto-save enabled</span>
        <button onclick="clearAutoSave()" style="margin-left: 10px; padding: 5px 10px; background-color: #f44336; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 12px;">Clear Auto-save</button>
        <div class="legend">
            <span class="legend-item"><span class="legend-scope">Scope</span></span>
            <span class="legend-item"><span class="legend-bind">Bindingness</span></span>
        </div>
    </div>
    <div class="progress-widget">
        <div class="progress-text">
            <strong>Confirmed:</strong> <span id="confirmed-widget">0</span>/<span id="total-widget">80</span>
        </div>
        <div class="progress-bar-container">
            <div class="progress-bar" id="progress-bar" style="width: 0%"></div>
        </div>
    </div>
    <table>
        <thead>
            <tr>
                <th>#</th>
                <th>Document Info</th>
                <th>Article Text</th>
                <th>Scope</th>
                <th>Bindingness</th>
                <th>Confirm</th>
            </tr>
        </thead>
        <tbody id="data-table">
        </tbody>
    </table>
    <button class="export-btn" onclick="exportData()">Export JSON</button>

    <script>
        const data = DATA_PLACEHOLDER;
        const labels = {};
        const STORAGE_KEY = 'nlsSample80Labels';

        function init() {
            const saved = localStorage.getItem(STORAGE_KEY);
            if (saved) {
                try {
                    Object.assign(labels, JSON.parse(saved));
                } catch (e) {
                    console.error('Error loading:', e);
                }
            }

            const tbody = document.getElementById('data-table');
            data.forEach((art, i) => {
                // Use saved label if exists, otherwise use prefill
                const label = labels[i] || {
                    scope: art.prefill_scope,
                    bindingness: art.prefill_bindingness,
                    confirmed: false
                };

                // Save prefill if no saved data
                if (!labels[i]) {
                    labels[i] = label;
                }

                const row = document.createElement('tr');
                row.id = 'row-' + i;
                row.innerHTML = `
                    <td>${i + 1}</td>
                    <td class="info-cell">
                        <div class="name">${art.document_name}</div>
                        <div class="article-num">Article ${art.article_num}</div>
                        <a href="${art.article_link}" target="_blank">View source</a>
                    </td>
                    <td class="article-text">${art.highlighted_text}</td>
                    <td class="annotation-cell">
                        <input type="text" id="scope-${i}" placeholder="e.g., environmental, labour"
                               value="${label.scope || ''}" onchange="saveInput(${i})">
                    </td>
                    <td class="annotation-cell">
                        <select id="bind-${i}" onchange="saveInput(${i})">
                            <option value="">-- Select --</option>
                            <option value="mandatory" ${label.bindingness === 'mandatory' ? 'selected' : ''}>mandatory</option>
                            <option value="hortatory" ${label.bindingness === 'hortatory' ? 'selected' : ''}>hortatory</option>
                            <option value="aspirational" ${label.bindingness === 'aspirational' ? 'selected' : ''}>aspirational</option>
                        </select>
                    </td>
                    <td class="confirm-cell">
                        <input type="checkbox" id="confirm-${i}"
                               ${label.confirmed ? 'checked' : ''}
                               onchange="toggleConfirm(${i})">
                    </td>
                `;
                tbody.appendChild(row);
            });

            localStorage.setItem(STORAGE_KEY, JSON.stringify(labels));
            updateProgress();
            updateRowStyles();
        }

        function saveInput(index) {
            const scope = document.getElementById('scope-' + index).value.trim();
            const bindingness = document.getElementById('bind-' + index).value;
            const confirmed = document.getElementById('confirm-' + index).checked;

            labels[index] = { scope, bindingness, confirmed };
            localStorage.setItem(STORAGE_KEY, JSON.stringify(labels));
        }

        function toggleConfirm(index) {
            const scope = document.getElementById('scope-' + index).value.trim();
            const bindingness = document.getElementById('bind-' + index).value;
            const confirmed = document.getElementById('confirm-' + index).checked;

            labels[index] = { scope, bindingness, confirmed };
            localStorage.setItem(STORAGE_KEY, JSON.stringify(labels));
            updateProgress();
            updateRowStyles();
        }

        function updateProgress() {
            const total = data.length;
            const confirmed = Object.values(labels).filter(l => l.confirmed).length;
            const remaining = total - confirmed;
            const pct = (confirmed / total) * 100;

            document.getElementById('total-count').textContent = total;
            document.getElementById('confirmed-count').textContent = confirmed;
            document.getElementById('remaining-count').textContent = remaining;
            document.getElementById('total-widget').textContent = total;
            document.getElementById('confirmed-widget').textContent = confirmed;
            document.getElementById('progress-bar').style.width = pct + '%';
        }

        function updateRowStyles() {
            data.forEach((_, i) => {
                const row = document.getElementById('row-' + i);
                if (labels[i]?.confirmed) {
                    row.classList.add('confirmed-row');
                } else {
                    row.classList.remove('confirmed-row');
                }
            });
        }

        function exportData() {
            const exportData = data.map((art, i) => ({
                document_name: art.document_name,
                article_num: art.article_num,
                article_link: art.article_link,
                article_text: art.article_text,
                scope: labels[i]?.scope || null,
                bindingness: labels[i]?.bindingness || null,
                confirmed: labels[i]?.confirmed || false
            }));

            const dataStr = JSON.stringify(exportData, null, 2);
            const blob = new Blob([dataStr], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'nls_annotations_80.json';
            a.click();
            URL.revokeObjectURL(url);
        }

        function clearAutoSave() {
            if (confirm('Clear all saved annotations and reset to prefilled values?')) {
                localStorage.removeItem(STORAGE_KEY);
                Object.keys(labels).forEach(k => delete labels[k]);

                data.forEach((art, i) => {
                    labels[i] = {
                        scope: art.prefill_scope,
                        bindingness: art.prefill_bindingness,
                        confirmed: false
                    };
                    document.getElementById('scope-' + i).value = art.prefill_scope;
                    document.getElementById('bind-' + i).value = art.prefill_bindingness;
                    document.getElementById('confirm-' + i).checked = false;
                });

                localStorage.setItem(STORAGE_KEY, JSON.stringify(labels));
                updateProgress();
                updateRowStyles();
            }
        }

        init();
    </script>
</body>
</html>'''

# Insert data into template
html_content = html_template.replace('DATA_PLACEHOLDER', json.dumps(html_data, ensure_ascii=False))

with open("nls_sample_80.html", "w", encoding="utf-8") as f:
    f.write(html_content)

print(f"Generated: nls_sample_80.html with {len(html_data)} articles")

# Print summary of prefills
scope_counts = {}
bind_counts = {}
for item in html_data:
    s = item['prefill_scope'] or 'empty'
    b = item['prefill_bindingness'] or 'empty'
    scope_counts[s] = scope_counts.get(s, 0) + 1
    bind_counts[b] = bind_counts.get(b, 0) + 1

print("\nPrefill scope distribution:")
for k, v in sorted(scope_counts.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")

print("\nPrefill bindingness distribution:")
for k, v in sorted(bind_counts.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")
