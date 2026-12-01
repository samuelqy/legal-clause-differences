"""
Generate publication-ready figures for ICAIL 2026 paper.
Uses the labeled dataset (nls_merged_132.json).

Figures:
1. scope_distribution.pdf - Distribution of scope domains (bar chart)
2. bindingness_distribution.pdf - Distribution of bindingness classes
3. scope_bubble_matrix.pdf - Scope combinations over time (bubble matrix)
4. bindingness_timeline.pdf - Temporal evolution of bindingness
5. scope_bindingness_heatmap.pdf - Scope breadth vs bindingness correlation

Run:
    python analysis/generate_figures_v2.py
"""

import json
import re
from collections import defaultdict, Counter
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import networkx as nx

# Style settings for publication
plt.rcParams.update({
    'font.family': 'serif',
    'font.size': 9,
    'axes.titlesize': 10,
    'axes.labelsize': 9,
    'xtick.labelsize': 8,
    'ytick.labelsize': 8,
    'legend.fontsize': 8,
    'figure.dpi': 300,
})

# Paths
BASE_DIR = Path(__file__).parent.parent
DATA_PATH = BASE_DIR / "data" / "labeled" / "nls_merged_132.json"
OUTPUT_DIR = BASE_DIR / "analysis" / "results" / "figures"
PAPER_FIGURES_DIR = BASE_DIR / "paper" / "figures"


def load_data():
    """Load labeled dataset."""
    with open(DATA_PATH) as f:
        data = json.load(f)
    return data


def extract_year(document_name: str) -> int:
    """Extract year from document name like 'Japan - Morocco BIT (2020)'."""
    match = re.search(r'\((\d{4})\)', document_name)
    if match:
        return int(match.group(1))
    return None


def normalize_scope(scope_str: str) -> frozenset:
    """Normalize scope string to standard categories."""
    if not scope_str:
        return frozenset()

    terms = [t.strip().lower() for t in scope_str.split(",")]

    normalization_map = {
        "environmental": "env", "environment": "env",
        "labour": "labour", "labor": "labour",
        "health": "health",
        "safety": "safety",
    }

    normalized = set()
    for term in terms:
        if term:
            normalized.add(normalization_map.get(term, term))
    return frozenset(normalized)


def format_scope_label(scope: frozenset) -> str:
    """Format scope as short label."""
    if not scope:
        return "{}"
    short = {
        "env": "E", "labour": "L", "health": "H", "safety": "S",
    }
    parts = sorted([short.get(s, s[:3].upper()) for s in scope])
    return "{" + ",".join(parts) + "}"


# ============================================================================
# Figure 1: Scope Timeline (Temporal Evolution)
# ============================================================================

def plot_scope_timeline(data: list, output_path: Path):
    """Generate temporal evolution figure showing scope complexity over time."""
    fig, ax = plt.subplots(figsize=(7, 4))

    # Group by year and scope complexity
    year_complexity = defaultdict(lambda: defaultdict(int))
    for item in data:
        year = extract_year(item.get("document_name", ""))
        scope = normalize_scope(item.get("scope", ""))
        complexity = len(scope)
        if year:
            year_complexity[year][complexity] += 1

    years = sorted(year_complexity.keys())

    # Stack data - aggregate 4+ into one category
    complexity_labels = {
        1: '1 domain',
        2: '2 domains',
        3: '3 domains',
        4: '4 domains'
    }

    stacked_data = {1: [], 2: [], 3: [], 4: []}
    for year in years:
        for c in [1, 2, 3]:
            stacked_data[c].append(year_complexity[year].get(c, 0))
        stacked_data[4].append(sum(year_complexity[year].get(i, 0) for i in range(4, 8)))

    # Grayscale patterns
    colors = ['#dddddd', '#aaaaaa', '#666666', '#333333']
    hatches = ['', '//', '\\\\', 'xx']

    bottom = np.zeros(len(years))
    for i, c in enumerate([1, 2, 3, 4]):
        values = np.array(stacked_data[c])
        ax.bar(years, values, bottom=bottom, color=colors[i],
               edgecolor='#333333', linewidth=0.5, hatch=hatches[i],
               label=complexity_labels[c])
        bottom += values

    ax.set_xlabel('Year')
    ax.set_ylabel('Number of NLS Articles')
    ax.set_title('Temporal Evolution of NLS Clause Scope Complexity', fontsize=10, fontweight='bold')
    ax.legend(loc='upper left', framealpha=0.9)
    ax.set_xticks(years[::2])
    ax.set_xticklabels([str(y) for y in years[::2]], rotation=45)
    ax.grid(axis='y', alpha=0.3, linestyle='--')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 2: Scope Distribution (Domain Frequency)
# ============================================================================

def plot_scope_distribution(data: list, output_path: Path):
    """Generate scope distribution figure showing frequency of each domain."""
    fig, ax = plt.subplots(figsize=(3.5, 3))

    # Count individual domain occurrences
    domain_counts = Counter()
    for item in data:
        scope = normalize_scope(item.get("scope", ""))
        for domain in scope:
            domain_counts[domain] += 1

    # Sort by count
    domains = sorted(domain_counts.keys(), key=lambda x: -domain_counts[x])
    counts = [domain_counts[d] for d in domains]

    # Nice labels
    labels = {
        'env': 'Environmental',
        'labour': 'Labour',
        'health': 'Health',
        'safety': 'Safety',
    }

    y_pos = np.arange(len(domains))
    bars = ax.barh(y_pos, counts, color='#777777', edgecolor='#333333')

    ax.set_yticks(y_pos)
    ax.set_yticklabels([labels.get(d, d.title()) for d in domains])
    ax.invert_yaxis()
    ax.set_xlabel('Number of Articles')
    ax.set_title('Domain Frequency in NLS Clauses', fontsize=10, fontweight='bold')

    # Add count labels inside bars (white text)
    for i, v in enumerate(counts):
        ax.text(v - 2, i, str(v), va='center', ha='right', fontsize=8, color='white', fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 3: Bindingness Distribution (NEW)
# ============================================================================

def plot_bindingness_distribution(data: list, output_path: Path):
    """Generate bindingness distribution figure."""
    fig, ax = plt.subplots(figsize=(4, 3))

    # Count bindingness classes
    bind_counts = Counter(item.get("bindingness", "unknown") for item in data)

    # Order: mandatory, hortatory, aspirational
    classes = ["mandatory", "hortatory", "aspirational"]
    counts = [bind_counts.get(c, 0) for c in classes]
    total = sum(counts)
    percentages = [c / total * 100 for c in counts]

    # Nice labels with counts and percentages
    labels = [f"{c.title()}\n({cnt}, {pct:.0f}%)" for c, cnt, pct in zip(classes, counts, percentages)]

    # Grayscale colors
    colors = ['#444444', '#888888', '#cccccc']

    x_pos = np.arange(len(classes))
    bars = ax.bar(x_pos, counts, color=colors, edgecolor='#333333', linewidth=1)

    ax.set_xticks(x_pos)
    ax.set_xticklabels([c.title() for c in classes])
    ax.set_ylabel('Number of Articles')
    ax.set_title('Distribution of Bindingness in NLS Clauses', fontsize=10, fontweight='bold')

    # Add count labels on bars
    for i, (cnt, pct) in enumerate(zip(counts, percentages)):
        ax.text(i, cnt + 1, f'{cnt}\n({pct:.0f}%)', ha='center', va='bottom', fontsize=8)

    ax.set_ylim(0, max(counts) * 1.2)
    ax.grid(axis='y', alpha=0.3, linestyle='--')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 4: Scope Bubble Matrix (Combinations x Years)
# ============================================================================

def plot_scope_bubble_matrix(data: list, output_path: Path, sort_by: str = "first_year"):
    """
    Generate bubble matrix: Y-axis = scope combinations, X-axis = years.
    Dot size proportional to article count for that combination in that year.

    Args:
        sort_by: "first_year" or "num_domains"
    """
    fig, ax = plt.subplots(figsize=(8, 5))

    # Build data structure: {scope_combo: {year: count}}
    combo_year_counts = defaultdict(lambda: defaultdict(int))
    combo_first_year = {}
    combo_total = Counter()

    for item in data:
        year = extract_year(item.get("document_name", ""))
        scope = normalize_scope(item.get("scope", ""))
        label = format_scope_label(scope)

        if year:
            combo_year_counts[label][year] += 1
            combo_total[label] += 1
            if label not in combo_first_year or year < combo_first_year[label]:
                combo_first_year[label] = year

    # Get all years and combos
    all_years = sorted(set(y for yc in combo_year_counts.values() for y in yc.keys()))

    # Sort combinations
    if sort_by == "first_year":
        # Sort by first appearance year, then by total count (descending)
        combos = sorted(combo_year_counts.keys(),
                       key=lambda x: (combo_first_year.get(x, 9999), -combo_total[x]))
    else:  # num_domains
        # Sort by number of domains (count '{' and ',' to estimate), then first year
        def domain_count(label):
            if label == "{}":
                return 0
            return label.count(',') + 1
        combos = sorted(combo_year_counts.keys(),
                       key=lambda x: (domain_count(x), combo_first_year.get(x, 9999)))

    # Create mapping for y positions
    combo_to_y = {combo: i for i, combo in enumerate(combos)}

    # Find max count for scaling
    max_count = max(count for yc in combo_year_counts.values() for count in yc.values())

    # Plot bubbles
    for combo, year_counts in combo_year_counts.items():
        y = combo_to_y[combo]
        for year, count in year_counts.items():
            # Scale size: min 30, max 400
            size = 30 + (count / max_count) * 370
            ax.scatter(year, y, s=size, c='#555555', alpha=0.7, edgecolors='#333333', linewidths=0.5)
            # Add count label on all dots
            ax.text(year, y, str(count), ha='center', va='center',
                   fontsize=6, color='white', fontweight='bold')

    # Formatting
    ax.set_yticks(range(len(combos)))
    ax.set_yticklabels([f"{c} (n={combo_total[c]})" for c in combos], fontsize=8)
    ax.set_xlabel('Year')
    ax.set_ylabel('Scope Combination')

    # X-axis: show all years but rotated
    ax.set_xticks(all_years)
    ax.set_xticklabels([str(y) for y in all_years], rotation=45, ha='right', fontsize=7)

    # Grid
    ax.set_axisbelow(True)
    ax.grid(True, axis='both', alpha=0.3, linestyle='--')

    # Title
    sort_label = "first appearance" if sort_by == "first_year" else "number of domains"
    ax.set_title(f'NLS Scope Combinations Over Time\n(sorted by {sort_label})',
                 fontsize=10, fontweight='bold')


    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 5: Bindingness Over Time
# ============================================================================

def plot_bindingness_timeline(data: list, output_path: Path):
    """Generate temporal evolution of bindingness (stacked bar by year)."""
    fig, ax = plt.subplots(figsize=(7, 4))

    # Group by year and bindingness
    year_bind = defaultdict(lambda: defaultdict(int))
    for item in data:
        year = extract_year(item.get("document_name", ""))
        bind = item.get("bindingness", "unknown")
        if year:
            year_bind[year][bind] += 1

    years = sorted(year_bind.keys())

    # Order: mandatory, hortatory, aspirational
    classes = ["mandatory", "hortatory", "aspirational"]
    class_labels = ["Mandatory", "Hortatory", "Aspirational"]

    stacked_data = {c: [year_bind[y].get(c, 0) for y in years] for c in classes}

    # Grayscale colors (darker = stronger obligation)
    colors = ['#333333', '#777777', '#bbbbbb']
    hatches = ['', '//', '\\\\']

    bottom = np.zeros(len(years))
    for i, c in enumerate(classes):
        values = np.array(stacked_data[c])
        ax.bar(years, values, bottom=bottom, color=colors[i],
               edgecolor='#333333', linewidth=0.5, hatch=hatches[i],
               label=class_labels[i])
        bottom += values

    ax.set_xlabel('Year')
    ax.set_ylabel('Number of NLS Articles')
    ax.set_title('Temporal Evolution of Bindingness in NLS Clauses', fontsize=10, fontweight='bold')
    ax.legend(loc='upper left', framealpha=0.9)
    ax.set_xticks(years[::2])
    ax.set_xticklabels([str(y) for y in years[::2]], rotation=45)
    ax.grid(axis='y', alpha=0.3, linestyle='--')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 6: Scope Breadth × Bindingness Heatmap
# ============================================================================

def plot_scope_bindingness_heatmap(data: list, output_path: Path):
    """Generate heatmap showing relationship between scope breadth and bindingness."""
    fig, ax = plt.subplots(figsize=(5, 4))

    # Count by (num_domains, bindingness)
    counts = defaultdict(int)
    for item in data:
        scope = normalize_scope(item.get("scope", ""))
        num_domains = len(scope)
        bind = item.get("bindingness", "unknown")
        counts[(num_domains, bind)] += 1

    # Build matrix
    classes = ["mandatory", "hortatory", "aspirational"]
    max_domains = max(k[0] for k in counts.keys())
    domain_range = range(1, max_domains + 1)

    matrix = np.zeros((len(domain_range), len(classes)))
    for i, nd in enumerate(domain_range):
        for j, c in enumerate(classes):
            matrix[i, j] = counts.get((nd, c), 0)

    # Plot heatmap
    im = ax.imshow(matrix, cmap='Greys', aspect='auto')

    # Labels
    ax.set_xticks(range(len(classes)))
    ax.set_xticklabels(["Mandatory", "Hortatory", "Aspirational"])
    ax.set_yticks(range(len(domain_range)))
    ax.set_yticklabels([f"{nd} domain{'s' if nd > 1 else ''}" for nd in domain_range])

    ax.set_xlabel('Bindingness')
    ax.set_ylabel('Number of Scope Domains')
    ax.set_title('Scope Breadth vs. Bindingness', fontsize=10, fontweight='bold')

    # Add count annotations
    for i in range(len(domain_range)):
        for j in range(len(classes)):
            val = int(matrix[i, j])
            if val > 0:
                color = 'white' if val > matrix.max() / 2 else 'black'
                ax.text(j, i, str(val), ha='center', va='center', fontsize=10, color=color, fontweight='bold')

    # Colorbar
    cbar = plt.colorbar(im, ax=ax, shrink=0.8)
    cbar.set_label('Number of Articles', fontsize=8)

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 7: Bindingness by Scope Combination
# ============================================================================

def plot_bindingness_by_combination(data: list, output_path: Path):
    """Generate stacked bar chart showing bindingness distribution per scope combination."""
    fig, ax = plt.subplots(figsize=(7, 4))

    # Count by (scope_combo, bindingness)
    combo_bind = defaultdict(lambda: defaultdict(int))
    combo_total = Counter()
    combo_first_year = {}

    for item in data:
        scope = normalize_scope(item.get("scope", ""))
        label = format_scope_label(scope)
        bind = item.get("bindingness", "unknown")
        year = extract_year(item.get("document_name", ""))

        combo_bind[label][bind] += 1
        combo_total[label] += 1
        if label not in combo_first_year or (year and year < combo_first_year[label]):
            combo_first_year[label] = year

    # Sort combinations by first appearance
    combos = sorted(combo_bind.keys(), key=lambda x: (combo_first_year.get(x, 9999), -combo_total[x]))

    # Order: mandatory, hortatory, aspirational
    classes = ["mandatory", "hortatory", "aspirational"]
    class_labels = ["Mandatory", "Hortatory", "Aspirational"]

    x_pos = np.arange(len(combos))

    # Grayscale colors
    colors = ['#333333', '#777777', '#bbbbbb']
    hatches = ['', '//', '\\\\']

    bottom = np.zeros(len(combos))
    for i, c in enumerate(classes):
        values = np.array([combo_bind[combo].get(c, 0) for combo in combos])
        ax.bar(x_pos, values, bottom=bottom, color=colors[i],
               edgecolor='#333333', linewidth=0.5, hatch=hatches[i],
               label=class_labels[i])
        bottom += values

    ax.set_xticks(x_pos)
    ax.set_xticklabels([f"{c}\n(n={combo_total[c]})" for c in combos], fontsize=7, rotation=45, ha='right')
    ax.set_xlabel('Scope Combination')
    ax.set_ylabel('Number of Articles')
    ax.set_title('Bindingness Distribution by Scope Combination', fontsize=10, fontweight='bold')
    ax.legend(loc='upper right', framealpha=0.9)
    ax.grid(axis='y', alpha=0.3, linestyle='--')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 8: Scope Co-occurrence Matrix
# ============================================================================

def plot_scope_cooccurrence(data: list, output_path: Path):
    """Generate heatmap showing how often scope domains appear together."""
    fig, ax = plt.subplots(figsize=(4, 4))

    domains = ["env", "labour", "health", "safety"]
    domain_labels = ["Environmental", "Labour", "Health", "Safety"]

    # Count co-occurrences
    cooccur = np.zeros((len(domains), len(domains)))
    for item in data:
        scope = normalize_scope(item.get("scope", ""))
        for i, d1 in enumerate(domains):
            for j, d2 in enumerate(domains):
                if d1 in scope and d2 in scope:
                    cooccur[i, j] += 1

    # Plot heatmap
    im = ax.imshow(cooccur, cmap='Greys', aspect='equal')

    # Labels
    ax.set_xticks(range(len(domains)))
    ax.set_xticklabels(domain_labels, rotation=45, ha='right')
    ax.set_yticks(range(len(domains)))
    ax.set_yticklabels(domain_labels)

    ax.set_title('Scope Domain Co-occurrence', fontsize=10, fontweight='bold')

    # Add count annotations
    for i in range(len(domains)):
        for j in range(len(domains)):
            val = int(cooccur[i, j])
            color = 'white' if val > cooccur.max() / 2 else 'black'
            ax.text(j, i, str(val), ha='center', va='center', fontsize=10, color=color, fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 9: Bindingness Strength Trend
# ============================================================================

def plot_bindingness_trend(data: list, output_path: Path):
    """Generate line chart showing average bindingness strength over time."""
    fig, ax = plt.subplots(figsize=(7, 4))

    # Assign scores: mandatory=3, hortatory=2, aspirational=1
    strength_map = {"mandatory": 3, "hortatory": 2, "aspirational": 1}

    # Group by year
    year_strengths = defaultdict(list)
    for item in data:
        year = extract_year(item.get("document_name", ""))
        bind = item.get("bindingness", "")
        if year and bind in strength_map:
            year_strengths[year].append(strength_map[bind])

    years = sorted(year_strengths.keys())
    avg_strengths = [np.mean(year_strengths[y]) for y in years]
    counts = [len(year_strengths[y]) for y in years]

    # Plot line with markers sized by count
    ax.plot(years, avg_strengths, 'o-', color='#444444', linewidth=2, markersize=8)

    # Add count annotations
    for y, s, c in zip(years, avg_strengths, counts):
        ax.annotate(f'n={c}', (y, s), textcoords="offset points", xytext=(0, 10),
                   ha='center', fontsize=6, color='#666666')

    ax.set_xlabel('Year')
    ax.set_ylabel('Average Bindingness Strength')
    ax.set_title('Bindingness Strength Over Time\n(3=Mandatory, 2=Hortatory, 1=Aspirational)',
                fontsize=10, fontweight='bold')

    ax.set_ylim(1, 3)
    ax.set_yticks([1, 2, 3])
    ax.set_yticklabels(['Aspirational', 'Hortatory', 'Mandatory'])
    ax.set_xticks(years[::2])
    ax.set_xticklabels([str(y) for y in years[::2]], rotation=45)
    ax.grid(axis='y', alpha=0.3, linestyle='--')

    # Add trend line
    z = np.polyfit(years, avg_strengths, 1)
    p = np.poly1d(z)
    ax.plot(years, p(years), '--', color='#999999', linewidth=1, label=f'Trend')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 10: First Movers (Who Introduced Each Scope Combination)
# ============================================================================

def plot_first_movers(data: list, output_path: Path):
    """Generate figure showing which treaty first introduced each scope combination."""
    fig, ax = plt.subplots(figsize=(8, 5))

    # Find first appearance of each combination
    first_appearances = {}
    for item in data:
        scope = normalize_scope(item.get("scope", ""))
        label = format_scope_label(scope)
        year = extract_year(item.get("document_name", ""))
        doc = item.get("document_name", "")

        if year:
            if label not in first_appearances or year < first_appearances[label]["year"]:
                first_appearances[label] = {"year": year, "doc": doc}

    # Sort by year
    sorted_combos = sorted(first_appearances.items(), key=lambda x: x[1]["year"])

    # Plot
    y_positions = range(len(sorted_combos))
    years = [v["year"] for _, v in sorted_combos]
    labels = [k for k, _ in sorted_combos]
    docs = [v["doc"] for _, v in sorted_combos]

    # Horizontal bar-like scatter
    ax.scatter(years, y_positions, s=100, c='#555555', zorder=3)

    # Add labels
    ax.set_yticks(y_positions)
    ax.set_yticklabels(labels, fontsize=9)

    # Add treaty names as annotations
    for i, (y, doc) in enumerate(zip(years, docs)):
        # Truncate long names
        short_doc = doc[:40] + "..." if len(doc) > 40 else doc
        ax.annotate(short_doc, (y, i), textcoords="offset points", xytext=(8, 0),
                   ha='left', va='center', fontsize=7, color='#666666')

    ax.set_xlabel('Year of First Appearance')
    ax.set_title('First Treaty to Use Each Scope Combination', fontsize=10, fontweight='bold')
    ax.grid(axis='x', alpha=0.3, linestyle='--')

    # Extend x-axis for annotations
    ax.set_xlim(min(years) - 1, max(years) + 8)

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Figure 11: Scope Lattice (Hasse Diagram) - DEPRECATED
# ============================================================================

def build_lattice(data: list) -> nx.DiGraph:
    """Build Hasse diagram from data."""
    scope_groups = defaultdict(list)
    for entry in data:
        scope = normalize_scope(entry.get("scope", ""))
        year = extract_year(entry.get("document_name", ""))
        scope_groups[scope].append({"doc": entry["document_name"], "year": year})

    G = nx.DiGraph()

    for scope, articles in scope_groups.items():
        years = [a["year"] for a in articles if a["year"]]
        label = format_scope_label(scope)
        G.add_node(label, scope=scope, count=len(articles),
                   first_year=min(years) if years else None,
                   size=len(scope))

    # Find cover relations (direct subset edges)
    nodes = list(G.nodes(data=True))
    for label_a, data_a in nodes:
        scope_a = data_a["scope"]
        for label_b, data_b in nodes:
            scope_b = data_b["scope"]
            if scope_a < scope_b:
                is_cover = True
                for label_c, data_c in nodes:
                    scope_c = data_c["scope"]
                    if scope_c != scope_a and scope_c != scope_b:
                        if scope_a < scope_c < scope_b:
                            is_cover = False
                            break
                if is_cover:
                    G.add_edge(label_a, label_b)

    return G


def compute_layout(G: nx.DiGraph) -> dict:
    """Compute hierarchical layout for lattice."""
    pos = {}
    level_nodes = defaultdict(list)

    for node in G.nodes():
        level = G.nodes[node].get("size", 0)
        level_nodes[level].append(node)

    levels = sorted(level_nodes.keys())
    level_to_y = {level: i * 1.5 for i, level in enumerate(levels)}

    for level in levels:
        nodes = sorted(level_nodes[level], key=lambda x: -G.nodes[x].get("count", 0))
        n = len(nodes)
        for i, node in enumerate(nodes):
            x = (i - (n - 1) / 2) * 2.0
            pos[node] = (x, level_to_y[level])

    # Barycenter optimization
    for _ in range(8):
        for level in levels:
            for node in level_nodes[level]:
                neighbors = list(G.predecessors(node)) + list(G.successors(node))
                if neighbors:
                    xs = [pos[n][0] for n in neighbors if n in pos]
                    if xs:
                        pos[node] = (pos[node][0] * 0.3 + sum(xs)/len(xs) * 0.7, pos[node][1])

        for level in levels:
            nodes = level_nodes[level]
            if len(nodes) > 1:
                nodes_by_x = sorted(nodes, key=lambda n: pos[n][0])
                for i in range(1, len(nodes_by_x)):
                    if pos[nodes_by_x[i]][0] - pos[nodes_by_x[i-1]][0] < 1.8:
                        pos[nodes_by_x[i]] = (pos[nodes_by_x[i-1]][0] + 1.8, pos[nodes_by_x[i]][1])

    # Center
    if pos:
        all_x = [p[0] for p in pos.values()]
        center = (max(all_x) + min(all_x)) / 2
        pos = {n: (x - center, y) for n, (x, y) in pos.items()}

    return pos


def plot_scope_lattice(G: nx.DiGraph, output_path: Path):
    """Generate publication-quality lattice figure."""
    fig, ax = plt.subplots(figsize=(7, 5))

    pos = compute_layout(G)

    counts = [G.nodes[n].get("count", 1) for n in G.nodes()]
    max_count = max(counts) if counts else 1

    # Draw edges
    nx.draw_networkx_edges(G, pos, edge_color='#666666', alpha=0.6,
                           arrows=True, arrowsize=8, arrowstyle='-|>', width=1.0, ax=ax)

    # Draw nodes
    for node in G.nodes():
        x, y = pos[node]
        count = G.nodes[node].get("count", 0)
        size = G.nodes[node].get("size", 0)
        radius = 0.25 + 0.15 * (count / max_count)

        gray = 0.95 - (size / 5) * 0.3
        color = (gray, gray, gray)

        circle = plt.Circle((x, y), radius=radius, facecolor=color,
                             edgecolor='#333333', linewidth=1.5)
        ax.add_patch(circle)
        ax.text(x, y + 0.05, node, ha='center', va='center', fontsize=7,
                fontweight='bold', color='#222222')
        ax.text(x, y - 0.18, f'n={count}', ha='center', va='center',
                fontsize=6, color='#555555')

    # Legend
    ax.text(0.02, 0.98,
            'E=Environmental  L=Labour  H=Health  S=Safety',
            transform=ax.transAxes, fontsize=7, verticalalignment='top',
            bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='#cccccc'))

    ax.set_title('NLS Clause Scope Combinations\n(node size proportional to article count)',
                 fontsize=10, fontweight='bold')

    ax.set_xlim(-8, 8)
    y_vals = [p[1] for p in pos.values()]
    ax.set_ylim(-0.5, max(y_vals) + 1 if y_vals else 8)
    ax.set_aspect('equal')
    ax.axis('off')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


# ============================================================================
# Main
# ============================================================================

def main():
    print("Loading data...")
    data = load_data()
    print(f"Loaded {len(data)} NLS articles")

    # Quick stats
    years = [extract_year(d.get("document_name", "")) for d in data]
    years = [y for y in years if y]
    print(f"Year range: {min(years)}-{max(years)}")

    bind_counts = Counter(d.get("bindingness") for d in data)
    print(f"Bindingness: {dict(bind_counts)}")

    # Create output directories
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PAPER_FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    print("\nGenerating figures...")

    # Generate all figures
    for output_dir in [OUTPUT_DIR, PAPER_FIGURES_DIR]:
        plot_scope_distribution(data, output_dir / "scope_distribution.pdf")
        plot_bindingness_distribution(data, output_dir / "bindingness_distribution.pdf")
        plot_scope_bubble_matrix(data, output_dir / "scope_bubble_matrix.pdf", sort_by="first_year")
        plot_bindingness_timeline(data, output_dir / "bindingness_timeline.pdf")
        plot_scope_bindingness_heatmap(data, output_dir / "scope_bindingness_heatmap.pdf")
        plot_scope_cooccurrence(data, output_dir / "scope_cooccurrence.pdf")
        plot_bindingness_trend(data, output_dir / "bindingness_trend.pdf")
        plot_first_movers(data, output_dir / "first_movers.pdf")

    # Also generate PNG for preview
    plot_scope_distribution(data, OUTPUT_DIR / "scope_distribution.png")
    plot_bindingness_distribution(data, OUTPUT_DIR / "bindingness_distribution.png")
    plot_scope_bubble_matrix(data, OUTPUT_DIR / "scope_bubble_matrix.png", sort_by="first_year")
    plot_bindingness_timeline(data, OUTPUT_DIR / "bindingness_timeline.png")
    plot_scope_bindingness_heatmap(data, OUTPUT_DIR / "scope_bindingness_heatmap.png")
    plot_scope_cooccurrence(data, OUTPUT_DIR / "scope_cooccurrence.png")
    plot_bindingness_trend(data, OUTPUT_DIR / "bindingness_trend.png")
    plot_first_movers(data, OUTPUT_DIR / "first_movers.png")

    print("\nDone! Figures saved to:")
    print(f"  - {OUTPUT_DIR}")
    print(f"  - {PAPER_FIGURES_DIR}")


if __name__ == "__main__":
    main()
