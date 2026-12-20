"""Static figures for the README (matplotlib)."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

CREDIT = "Map data © OpenStreetMap contributors (ODbL). Schools: NCES."
BLUE, ORANGE, GREY = "#1c7ed6", "#f08c00", "#868e96"


def _lines(geoms):
    segs = []
    for g in geoms:
        parts = getattr(g, "geoms", [g])
        segs += [np.asarray(p.coords) for p in parts if len(p.coords) > 1]
    return segs


def school_map(df, todo_sidewalks, path):
    fig, ax = plt.subplots(figsize=(9, 7.5))
    ax.add_collection(LineCollection(_lines([g for _, g in todo_sidewalks]), colors=ORANGE,
                                     linewidths=0.4, alpha=0.6, label="Street with no sidewalk info"))
    sc = ax.scatter(df["lon"], df["lat"], c=df["sidewalk_known_share"] * 100, cmap="RdYlGn",
                    vmin=0, vmax=100, s=22, edgecolors="black", linewidths=0.3, zorder=3)
    cb = fig.colorbar(sc, ax=ax, shrink=0.7, pad=0.02)
    cb.set_label("Streets near the school with sidewalk info (%)")
    ax.set_xlim(df["lon"].min() - 0.02, df["lon"].max() + 0.02)
    ax.set_ylim(df["lat"].min() - 0.02, df["lat"].max() + 0.02)
    ax.set_aspect(1 / np.cos(np.radians(37.3)))
    ax.set_xticks([]), ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("How well OpenStreetMap knows the sidewalks around each school", loc="left")
    from matplotlib.lines import Line2D
    ax.legend([Line2D([], [], color=ORANGE, lw=2.5)], ["Street with no sidewalk info"],
              loc="lower left", frameon=False, fontsize=9)
    fig.text(0.01, 0.01, CREDIT, fontsize=7, color=GREY)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _paired_bars(table, labels, title, xlabel, path, note=None):
    fig, ax = plt.subplots(figsize=(8, 4.2))
    x = np.arange(len(table))
    w = 0.38
    a = ax.bar(x - w / 2, table["sidewalk_known_share"] * 100, w, color=BLUE, label="Streets with sidewalk info")
    b = ax.bar(x + w / 2, table["crossing_share"] * 100, w, color=ORANGE,
               label="Busier intersections with a crossing mapped")
    for bars in (a, b):
        for r in bars:
            ax.annotate(f"{r.get_height():.0f}%", (r.get_x() + r.get_width() / 2, r.get_height()),
                        ha="center", va="bottom", fontsize=9, xytext=(0, 2), textcoords="offset points")
    ax.set_xticks(x, labels)
    ax.set_ylim(0, 100)
    ax.set_ylabel("%")
    ax.set_xlabel(xlabel)
    ax.set_title(title, loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=9)
    if note:
        fig.text(0.01, 0.01, note, fontsize=7, color=GREY)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def by_level(table, path):
    labels = [f"{lvl}\n({n} schools)" for lvl, n in zip(table.index, table["schools"])]
    _paired_bars(table, labels, "Mapping completeness around schools, by school level", "", path)


def by_frl(table, path, title):
    labels = [f"{lab}\n{rng}" for lab, rng in zip(table.index, table["frl_range"])]
    _paired_bars(table, labels, title,
                 "Schools grouped by share of students on free or reduced-price lunch", path,
                 note="Each group is a fifth of schools. Lunch data: NCES Common Core of Data.")


def priority(table, path, n=15):
    t = table.head(n).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.36 * n + 1.2))
    ax.barh([f"{s} ({c})" for s, c in zip(t["school"], t["city"])], t["sidewalk_missing_km"], color=ORANGE)
    for y, (km, cx) in enumerate(zip(t["sidewalk_missing_km"], t["crossings_missing"])):
        ax.annotate(f"{km:.1f} km, {cx} crossing{'s' if cx != 1 else ''}", (km, y), xytext=(3, 0), textcoords="offset points",
                    va="center", fontsize=8)
    ax.set_xlabel("Street length in the walk zone with no sidewalk information (km)")
    fig.suptitle("Elementary and middle schools with the most unmapped streets", x=0.01, ha="left", fontsize=12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, t["sidewalk_missing_km"].max() * 1.45)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def cities(table, path):
    t = table.sort_values("sidewalk_known_share")
    fig, ax = plt.subplots(figsize=(8, 0.38 * len(t) + 1.3))
    labels = [f"{c} ({n} schools)" for c, n in zip(t.index, t["schools"])]
    colors = [ORANGE if v < 0.6 else BLUE for v in t["sidewalk_known_share"]]
    ax.barh(labels, t["sidewalk_known_share"] * 100, color=colors)
    for y, v in enumerate(t["sidewalk_known_share"] * 100):
        ax.annotate(f"{v:.0f}%", (v, y), xytext=(3, 0), textcoords="offset points", va="center", fontsize=8)
    ax.set_xlim(0, 108)
    ax.set_xlabel("Streets within 800 m of schools that have sidewalk info (%)")
    ax.set_title("Sidewalk mapping depends on the city", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.text(0.01, 0.01, "Cities with at least 3 schools. " + CREDIT, fontsize=7, color=GREY)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
