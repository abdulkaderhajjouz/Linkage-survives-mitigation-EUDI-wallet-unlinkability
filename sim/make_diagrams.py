#!/usr/bin/env python3
"""Generates conceptual diagrams (fig_arch.png and fig_schedule.png) at 300 dpi.

Authors: Abdulkader Hajjouz, Manar Hajjouz, Elena Avksentieva
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

__author__ = "Abdulkader Hajjouz, Manar Hajjouz, Elena Avksentieva"
PNG_META = {"Author": "Abdulkader Hajjouz, Manar Hajjouz, Elena Avksentieva"}

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figs")
os.makedirs(FIG, exist_ok=True)


def draw_box(ax, x, y, w, h, title, subtitle="", fc="#f5f7fa", ec="#2b3a4a", lw=1.2, title_fs=8.3, sub_fs=7.0):
    box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                         facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3)
    ax.add_patch(box)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.68, title, ha="center", va="center",
                fontsize=title_fs, fontweight="bold", color="#1a2430", zorder=4)
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center",
                fontsize=sub_fs, color="#394654", zorder=4)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_fs, fontweight="bold", color="#1a2430", zorder=4)


def draw_arrow(ax, x1, y1, x2, y2, color="#2b3a4a", style="-|>", lw=1.15, ls="-", rad=0.0):
    arr = FancyArrowPatch((x1, y1), (x2, y2),
                          connectionstyle=f"arc3,rad={rad}",
                          arrowstyle=style, mutation_scale=11,
                          linewidth=lw, linestyle=ls, color=color, zorder=2)
    ax.add_patch(arr)


def make_arch():
    fig, ax = plt.subplots(figsize=(7.2, 3.7), dpi=300)
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0.0, 5.4)
    ax.axis("off")

    # Core entities with generous horizontal channels
    draw_box(ax, 0.20, 3.65, 2.45, 1.30, "PID / EAA Issuer",
             "Signs batches B = {c1..cn}\nLogs refill times (A2)",
             fc="#eef4fc", ec="#2a78d6")

    draw_box(ax, 4.25, 3.65, 2.55, 1.30, "Holder Wallet Unit",
             "Once-only stock (Method A)\nFresh key & salts per copy",
             fc="#eef9f4", ec="#1baf7a")

    draw_box(ax, 8.55, 3.85, 2.45, 1.20, "Relying Party RP1",
             "Archives vp_token & (uri, idx)\nColludes in A1 / A2",
             fc="#fdf2ec", ec="#eb6834")

    draw_box(ax, 8.55, 2.00, 2.45, 1.20, "Relying Party RP2",
             "Archives vp_token & (uri, idx)\nOver-asks in A4",
             fc="#fdf2ec", ec="#eb6834")

    draw_box(ax, 0.20, 0.45, 2.45, 1.25, "Token Status List (TSL)",
             "Public compressed bit array\nPublished every interval Delta",
             fc="#fff9eb", ec="#d48a00")

    draw_box(ax, 4.25, 1.85, 2.55, 1.15, "Access CA & Registrar",
             "Issues WRPAC & WRPRC\nUnique RP subject ID (R6)",
             fc="#f4f3f8", ec="#5c5470")

    # 1. Issuer <-> Wallet (OpenID4VCI)
    draw_arrow(ax, 2.68, 4.52, 4.22, 4.52, color="#2a78d6")
    ax.text(3.45, 4.82, "OpenID4VCI\nbatch issuance", ha="center", va="center", fontsize=6.8, color="#1d5aa6")

    draw_arrow(ax, 4.22, 3.98, 2.68, 3.98, color="#c0392b", ls="--")
    ax.text(3.45, 3.55, "Refill cadence\n[H9 -> A2]", ha="center", va="center",
            fontsize=6.8, fontweight="bold", color="#b02a1e")

    # 2. Wallet -> RP1 & RP2 (OpenID4VP)
    draw_arrow(ax, 6.83, 4.50, 8.52, 4.50, color="#1baf7a")
    ax.text(7.68, 4.84, "OpenID4VP (copy c1)\n[H1-H4, H6-H8]", ha="center", va="center", fontsize=6.7, color="#137a54")

    draw_arrow(ax, 6.83, 3.95, 8.52, 2.85, color="#1baf7a")
    ax.text(7.72, 3.60, "OpenID4VP (c2)", ha="center", va="center", fontsize=6.7, color="#137a54", rotation=-31)

    # 3. Access CA & Registrar -> Wallet / RP2
    draw_arrow(ax, 6.83, 2.42, 8.52, 2.42, color="#5c5470", ls=":")
    ax.text(7.68, 2.12, "WRPAC / WRPRC [G4]", ha="center", va="center", fontsize=6.6, color="#4a425c")
    draw_arrow(ax, 5.52, 3.03, 5.52, 3.62, color="#5c5470", ls=":")

    # 4. Issuer -> TSL (Revocation + chaining)
    draw_arrow(ax, 1.42, 3.62, 1.42, 1.73, color="#d48a00")
    ax.text(1.42, 2.68, "Batch bit flip &\nrevocation chaining", ha="center", va="center",
            fontsize=6.8, color="#9c6500",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.92))

    # 5. TSL -> RP1/RP2 (Unobstructed lower corridor y ~ 0.95 -> 1.97!)
    draw_arrow(ax, 2.68, 0.98, 9.78, 1.97, color="#c0392b", ls="--", rad=0.06)
    ax.text(6.25, 0.80, "Public bit-flip epoch links stored (uri, idx) across RP1 & RP2  [H5 -> A1, A3]",
            ha="center", va="center", fontsize=7.0, fontweight="bold", color="#b02a1e",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.90))

    # 6. RP1 <-> RP2 offline record join
    draw_arrow(ax, 10.65, 3.82, 10.65, 3.23, color="#eb6834", style="<->")
    ax.text(9.55, 3.52, "Offline record join (A1)", ha="center", va="center",
            fontsize=6.8, fontweight="bold", color="#b84718")

    fig.tight_layout(pad=0.2)
    fig.savefig(os.path.join(FIG, "fig_arch.png"), dpi=300, metadata=PNG_META)
    plt.close(fig)


def make_schedule():
    fig, ax = plt.subplots(figsize=(6.4, 2.75), dpi=300)
    ax.set_xlim(-0.2, 4.35)
    ax.set_ylim(0.15, 3.65)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.set_yticks([])
    ax.set_xticks([0, 1, 2, 3, 4])
    ax.set_xticklabels([r"$t_{j-1}$" + "\n" + r"$(j{-}1)E$",
                        r"$t_j$" + "\n" + r"$jE$",
                        r"$t_{j+1}$" + "\n" + r"$(j{+}1)E$",
                        r"$t_{j+2}$" + "\n" + r"$(j{+}2)E$",
                        r"$t_{j+3}$" + "\n" + r"$(j{+}3)E$"], fontsize=8)
    ax.set_xlabel("UTC epoch grid (step E, e.g. E = 12 h)", fontsize=8.5)

    for x in range(5):
        ax.axvline(x, color="#d0d5dd", linestyle="--", linewidth=0.8, zorder=0)

    # Epoch j-1 validity bar [t_{j-1}, t_{j+1})
    ax.barh(3.12, 2.0, left=0.0, height=0.34, color="#dceafa", edgecolor="#2a78d6", linewidth=1.1, zorder=2)
    ax.text(1.0, 3.12, r"Epoch $j{-}1$ batch validity $[t_{j-1},\, t_{j+1})$",
            ha="center", va="center", fontsize=7.4, color="#184a8c", zorder=3)

    # Epoch j validity bar [t_j, t_{j+2})
    ax.barh(2.05, 2.0, left=1.0, height=0.38, color="#d7f3e8", edgecolor="#1baf7a", linewidth=1.2, zorder=2)
    ax.text(2.0, 2.05, r"Epoch $j$ validity $[t_j,\, t_{j+2})$ (shared across all $N$ holders)",
            ha="center", va="center", fontsize=6.8, fontweight="bold", color="#0f6848", zorder=3)

    # Epoch j+1 validity bar [t_{j+1}, t_{j+3})
    ax.barh(1.22, 2.0, left=2.0, height=0.34, color="#fde6dc", edgecolor="#eb6834", linewidth=1.1, zorder=2)
    ax.text(3.0, 1.22, r"Epoch $j{+}1$ batch validity $[t_{j+1},\, t_{j+3})$",
            ha="center", va="center", fontsize=7.4, color="#9e3d12", zorder=3)

    # Holder i refill marker placed cleanly on TOP border of Epoch j bar (y = 2.25) + vertical guide
    phi_x = 1.68
    ax.plot([phi_x, phi_x], [0.62, 1.86], color="#6b7280", linestyle=":", linewidth=0.9, zorder=1)
    ax.annotate(r"Holder $i$ refills at $t_j + \varphi_i$",
                xy=(phi_x, 2.25), xytext=(1.68, 2.66),
                fontsize=7.3, ha="center", color="#111827", fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", lw=1.0, mutation_scale=10, color="#111827"))

    # Bracket showing guaranteed remaining validity >= E (from 1.68 to 3.0)
    ax.annotate("", xy=(phi_x, 0.62), xytext=(3.0, 0.62),
                arrowprops=dict(arrowstyle="<->", lw=1.15, color="#1baf7a"))
    ax.text((phi_x + 3.0) / 2, 0.36, r"Guaranteed usable life $\geq E$ ($1.32\,E$ remaining until $t_{j+2}$)",
            ha="center", va="center", fontsize=7.2, color="#0f6848", fontweight="bold")

    fig.tight_layout(pad=0.25)
    fig.savefig(os.path.join(FIG, "fig_schedule.png"), dpi=300, metadata=PNG_META)
    plt.close(fig)


if __name__ == "__main__":
    make_arch()
    make_schedule()
    print("Generated fig_arch.png and fig_schedule.png")
