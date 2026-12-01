"""
Generate publication-ready figures for ICAIL 2026 paper.

Figures:
1. scope_lattice.pdf - Hasse diagram showing scope combinations
2. scope_timeline.pdf - Temporal evolution of scope expansion
3. scope_distribution.pdf - Distribution of scope types

Design considerations:
- Grayscale-friendly (readable in B&W)
- Vector PDF output
- ACM sigconf column width: ~3.33 inches (single) / ~7 inches (double)
"""

import json
from collections import defaultdict, Counter
from pathlib import Path
import re

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
import networkx as nx
import numpy as np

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
DATA_DIR = Path(__file__).parent.parent / "data" / "prepared"
OUTPUT_DIR = Path(__file__).parent / "results" / "figures"
PAPER_FIGURES_DIR = Path(__file__).parent.parent / "paper" / "figures"


def load_data():
    with open(DATA_DIR / "nls_analysis_data.json") as f:
        return json.load(f)


def normalize_scope(scope_str: str) -> frozenset:
    """Normalize scope string to standard categories."""
    terms = [t.strip().lower() for t in scope_str.split(",")]

    normalization_map = {
        "environmental": "env", "environment": "env",
        "labour": "labour", "labor": "labour", "employment": "labour",
        "work": "labour", "wages": "labour", "working hours": "labour",
        "hours of work": "labour", "minimum wages": "labour",
        "collective bargaining": "labour", "association": "labour",
        "child labor": "labour", "occupational safety": "labour",
        "health": "health", "public health": "health",
        "safety": "safety",
        "human rights": "human_rights",
        "corporate governance": "governance", "governance": "governance",
        "social responsibility": "governance", "anti-corruption": "governance",
        "community relations": "governance",
        "regulatory objectives": "regulatory",
        "commercial": "commercial", "industrial": "commercial",
    }

    normalized = set()
    for term in terms:
        if term:
            normalized.add(normalization_map.get(term, term))
    return frozenset(normalized)


def format_scope_label(scope: frozenset) -> str:
    if not scope:
        return "{}"
    short = {
        "env": "E", "labour": "L", "health": "H", "safety": "S",
        "human_rights": "HR", "governance": "G", "regulatory": "R", "commercial": "C",
    }
    parts = sorted([short.get(s, s[:3].upper()) for s in scope])
    return "{" + ",".join(parts) + "}"


def build_lattice(data: list) -> nx.DiGraph:
    """Build Hasse diagram from data."""
    scope_groups = defaultdict(list)
    for entry in data:
        scope = normalize_scope(entry.get("extracted_scope", ""))
        year = entry.get("year")
        scope_groups[scope].append({"doc": entry["doc_name"], "year": year})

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

    # Draw edges - grayscale friendly
    nx.draw_networkx_edges(G, pos, edge_color='#666666', alpha=0.6,
                          arrows=True, arrowsize=8, arrowstyle='-|>', width=1.0, ax=ax)

    # Draw nodes - use different hatching for grayscale
    for node in G.nodes():
        x, y = pos[node]
        count = G.nodes[node].get("count", 0)
        size = G.nodes[node].get("size", 0)
        radius = 0.25 + 0.15 * (count / max_count)

        # Use grayscale shades based on scope size
        gray = 0.95 - (size / 7) * 0.3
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
            'E=Environmental  L=Labour  H=Health  S=Safety\n'
            'HR=Human Rights  G=Governance  R=Regulatory  C=Commercial',
            transform=ax.transAxes, fontsize=7, verticalalignment='top',
            bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='#cccccc'))

    ax.set_title('NLS Clause Scope Lattice\n(node size proportional to article count)',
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


def plot_scope_timeline(data: list, output_path: Path):
    """Generate temporal evolution figure."""
    fig, ax = plt.subplots(figsize=(7, 4))

    # Group by year and scope complexity
    year_complexity = defaultdict(lambda: defaultdict(int))
    for item in data:
        year = item.get("year")
        scope = normalize_scope(item.get("extracted_scope", ""))
        complexity = len(scope)
        if year:
            year_complexity[year][complexity] += 1

    years = sorted(year_complexity.keys())

    # Stack data
    max_complexity = 7
    complexity_labels = {
        1: '1 domain',
        2: '2 domains',
        3: '3 domains',
        4: '4+ domains'
    }

    # Aggregate 4+ into one category
    stacked_data = {1: [], 2: [], 3: [], 4: []}
    for year in years:
        for c in [1, 2, 3]:
            stacked_data[c].append(year_complexity[year].get(c, 0))
        # 4+ combined
        stacked_data[4].append(sum(year_complexity[year].get(i, 0) for i in range(4, max_complexity + 1)))

    # Grayscale patterns
    colors = ['#dddddd', '#aaaaaa', '#666666', '#333333']
    hatches = ['', '//', '\\\\', 'xx']

    bottom = np.zeros(len(years))
    bars = []
    for i, c in enumerate([1, 2, 3, 4]):
        values = np.array(stacked_data[c])
        bar = ax.bar(years, values, bottom=bottom, color=colors[i],
                     edgecolor='#333333', linewidth=0.5, hatch=hatches[i],
                     label=complexity_labels[c])
        bars.append(bar)
        bottom += values

    ax.set_xlabel('Year')
    ax.set_ylabel('Number of NLS Articles')
    ax.set_title('Temporal Evolution of NLS Clause Scope Complexity', fontsize=10, fontweight='bold')
    ax.legend(loc='upper left', framealpha=0.9)
    ax.set_xticks(years[::2])  # Show every other year
    ax.set_xticklabels([str(y) for y in years[::2]], rotation=45)
    ax.grid(axis='y', alpha=0.3, linestyle='--')

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


def plot_scope_distribution(data: list, output_path: Path):
    """Generate scope distribution figure."""
    fig, ax = plt.subplots(figsize=(3.5, 3))

    # Count individual domain occurrences
    domain_counts = Counter()
    for item in data:
        scope = normalize_scope(item.get("extracted_scope", ""))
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
        'human_rights': 'Human Rights',
        'governance': 'Governance',
        'regulatory': 'Regulatory',
        'commercial': 'Commercial'
    }

    y_pos = np.arange(len(domains))
    bars = ax.barh(y_pos, counts, color='#777777', edgecolor='#333333')

    ax.set_yticks(y_pos)
    ax.set_yticklabels([labels.get(d, d) for d in domains])
    ax.invert_yaxis()
    ax.set_xlabel('Number of Articles')
    ax.set_title('Domain Frequency in NLS Clauses', fontsize=10, fontweight='bold')

    # Add count labels
    for i, v in enumerate(counts):
        ax.text(v + 1, i, str(v), va='center', fontsize=7)

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


def plot_first_appearance_timeline(G: nx.DiGraph, output_path: Path):
    """Generate timeline showing first appearance of each scope combination."""
    fig, ax = plt.subplots(figsize=(7, 5))

    # Collect data
    timeline_data = []
    for node in G.nodes():
        data = G.nodes[node]
        if data.get("first_year"):
            timeline_data.append({
                "label": node,
                "first_year": data["first_year"],
                "count": data["count"],
                "size": data["size"],
            })

    # Sort by first appearance year, then by scope size
    timeline_data.sort(key=lambda x: (x["first_year"], x["size"]))

    # Grayscale based on scope complexity
    max_size = max(d["size"] for d in timeline_data) if timeline_data else 1

    for i, d in enumerate(timeline_data):
        gray = 0.9 - (d["size"] / max_size) * 0.5
        color = (gray, gray, gray)

        ax.scatter(d["first_year"], i, s=80 + d["count"]*20, c=[color],
                  edgecolors='#333333', linewidths=1, zorder=3)
        ax.text(d["first_year"] + 0.3, i, f"{d['label']} (n={d['count']})",
               va='center', fontsize=7)

    ax.set_yticks([])
    ax.set_xlabel('Year of First Appearance')
    ax.set_title('First Appearance of NLS Scope Combinations\n(marker size proportional to total count)',
                fontsize=10, fontweight='bold')
    ax.grid(axis='x', alpha=0.3, linestyle='--')

    # Legend
    ax.text(0.02, 0.98,
            'E=Environmental  L=Labour  H=Health  S=Safety\n'
            'HR=Human Rights  G=Governance  R=Regulatory  C=Commercial',
            transform=ax.transAxes, fontsize=7, verticalalignment='top',
            bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='#cccccc'))

    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Saved: {output_path}")


def main():
    print("Loading data...")
    data = load_data()
    print(f"Loaded {len(data)} NLS articles")

    print("\nBuilding lattice...")
    G = build_lattice(data)
    print(f"Lattice: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")

    # Create output directories
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PAPER_FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    print("\nGenerating figures...")

    # Generate all figures (PDF for paper, PNG for preview)
    for output_dir in [OUTPUT_DIR, PAPER_FIGURES_DIR]:
        plot_scope_lattice(G, output_dir / "scope_lattice.pdf")
        plot_scope_timeline(data, output_dir / "scope_timeline.pdf")
        plot_scope_distribution(data, output_dir / "scope_distribution.pdf")
        plot_first_appearance_timeline(G, output_dir / "scope_first_appearance.pdf")

    # Also generate PNG versions for easy preview
    plot_scope_lattice(G, OUTPUT_DIR / "scope_lattice.png")
    plot_scope_timeline(data, OUTPUT_DIR / "scope_timeline.png")
    plot_scope_distribution(data, OUTPUT_DIR / "scope_distribution.png")
    plot_first_appearance_timeline(G, OUTPUT_DIR / "scope_first_appearance.png")

    print("\nDone! Figures saved to:")
    print(f"  - {OUTPUT_DIR}")
    print(f"  - {PAPER_FIGURES_DIR}")


if __name__ == "__main__":
    main()
