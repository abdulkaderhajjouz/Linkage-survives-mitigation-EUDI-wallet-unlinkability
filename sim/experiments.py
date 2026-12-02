#!/usr/bin/env python3
"""
Quantitative experiments for:
  "Linkage Survives Mitigation: A Formal and Quantitative Analysis of
   Unlinkability in the EU Digital Identity Wallet Presentation Stack"

Authors: Abdulkader Hajjouz, Manar Hajjouz, Elena Avksentieva

All experiments are deterministic (fixed seeds) and write CSV + PNG files to
../results and ../figs. Run:  python3 experiments.py

E1  Batch-wide timestamp residue: anonymity set vs. rounding granularity
E2  Co-revocation linkage through Token Status List updates (Monte Carlo)
E3  Refill-cadence side channel under once-only batches (Monte Carlo)
E4  Rotating-batch (Method C) reuse: probability of a cross-RP repeat
E5  Cost of the status-free short-lived profile (analytical)
"""
import os, csv, math, json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

__author__ = "Abdulkader Hajjouz, Manar Hajjouz, Elena Avksentieva"
PNG_META = {"Author": "Abdulkader Hajjouz, Manar Hajjouz, Elena Avksentieva"}

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results"); os.makedirs(RES, exist_ok=True)
FIG = os.path.join(HERE, "..", "figs"); os.makedirs(FIG, exist_ok=True)

# Categorical palette (fixed order, validated reference palette)
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
plt.rcParams.update({"font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e6e5e0", "grid.linewidth": 0.6,
                     "lines.linewidth": 2, "lines.markersize": 5,
                     "savefig.dpi": 300, "figure.dpi": 150})

DAY = 86400.0
YEAR = 365.0 * DAY


def write_csv(name, header, rows):
    with open(os.path.join(RES, name), "w", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(header); w.writerows(rows)


# ---------------------------------------------------------------------------
# E1. Batch-wide timestamp residue.
# Issuance (re-issuance) of batches follows a non-homogeneous Poisson process
# with the diurnal intensity
#   lambda(t) = lambda_bar * (0.55 + 0.45 cos(2 pi (t - 16 h) / 24 h)) / 0.55,
# i.e. peak 1.818 lambda_bar at 16:00, trough 0.182 lambda_bar at 04:00
# (trough = 10% of peak = 18.2% of the mean).
# A batch's copies share a rounded timestamp; colluding RPs that see two copies
# with equal rounded timestamps can only attribute them to one of the k batches
# issued in that granule. We report the size-biased anonymity set k of the
# target batch (k = 1 + #other batches in its granule) and the linkage
# probability E[1/k].
# ---------------------------------------------------------------------------
def diurnal_weights(n_bins_per_day):
    t = (np.arange(n_bins_per_day) + 0.5) / n_bins_per_day * 24.0
    w = 0.55 + 0.45 * np.cos(2 * np.pi * (t - 16.0) / 24.0)  # min 0.10, max 1.0
    return w / w.mean()


def e1():
    rng = np.random.default_rng(1)
    issuers = {"National PID (N=40M)": 40e6,
               "Regional EAA (N=500k)": 5e5,
               "Small EAA (N=5k)": 5e3}
    periods = {"7 d": 7, "30 d": 30, "90 d": 90}
    grans = {"1 s": 1, "1 min": 60, "1 h": 3600, "1 d": 86400}
    rows = []
    for iname, N in issuers.items():
        for pname, L in periods.items():
            lam = N / (L * DAY)  # batches per second (mean)
            for gname, g in grans.items():
                bins_per_day = max(1, int(DAY // g))
                w = diurnal_weights(bins_per_day) if bins_per_day > 1 else np.array([1.0])
                mu = lam * g * w  # expected batches per granule over a day
                # size-biased sampling: pick the target batch's granule with
                # probability proportional to mu, then k = 1 + Poisson(mu)
                p = mu / mu.sum()
                idx = rng.choice(len(mu), size=200000, p=p)
                k = 1 + rng.poisson(mu[idx])
                link = float(np.mean(1.0 / k))
                rows.append([iname, pname, gname, lam, float(np.median(k)),
                             float(np.percentile(k, 5)), link])
    write_csv("E1_timestamp_anonymity.csv",
              ["issuer", "reissue_period", "granularity", "batches_per_s",
               "k_median", "k_p05", "P_link"], rows)

    # Figure: P_link vs granularity, 30-day period, three issuers
    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    gl = list(grans.keys())
    for i, iname in enumerate(issuers):
        y = [r[6] for r in rows if r[0] == iname and r[1] == "30 d"]
        ax.plot(gl, y, marker="o", color=C[i], label=iname)
    ax.set_yscale("log"); ax.set_ylabel("Linkage probability E[1/k]")
    ax.set_xlabel("Timestamp rounding granularity")
    ax.set_title("E1: batch timestamp residue (30-day re-issuance)", fontsize=8.5)
    ax.legend(fontsize=7, frameon=False)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_e1_timestamps.png"), bbox_inches="tight", metadata=PNG_META); plt.close(fig)

    # Required granularity for target anonymity k*: g >= k*/lambda_min
    req = []
    for iname, N in issuers.items():
        for pname, L in periods.items():
            lam_min = (0.10 / 0.55) * N / (L * DAY)  # trough = 10% of peak = 0.182 x mean
            for kstar in (100, 1000):
                g = kstar / lam_min
                req.append([iname, pname, kstar, g, g / 3600.0, g / DAY, g / (L * DAY)])
    write_csv("E1b_required_granularity.csv",
              ["issuer", "reissue_period", "k_target", "g_seconds", "g_hours",
               "g_days", "g_over_validity"], req)
    return rows, req


# ---------------------------------------------------------------------------
# E2. Co-revocation linkage through status-list updates (targeted linking).
# RP1 and RP2 store (uri, idx) of the once-only copies they received (allowed
# by the TSL spec). A holder's logical attestation is revoked as a Poisson
# process with annual probability rho; every technical copy of the batch is
# flipped in the next status-list update (published every Delta seconds).
# Colluding RPs ask: "which RP2 record belongs to the same person as this
# revoked RP1 record?" Candidates are RP2 records whose index flipped in a
# window of w seconds around the target's flip (w = Delta without mitigation,
# w = D with a randomized per-copy flip delay uniform over D).
# Anonymity set k = 1 + #other RP2 records flipping in the window; we report
# median k and the linkage probability E[1/k] (Monte Carlo), and the analytic
# approximation k ~ 1 + S * (1 - exp(-r * w)), r = -ln(1-rho)/year.
# Note: list size (herd privacy) does not appear: herd privacy protects against
# the status provider, not against colluding RPs.
# ---------------------------------------------------------------------------
def e2():
    rng = np.random.default_rng(2)
    T = 365 * DAY
    rows = []
    for S in (10_000, 100_000, 1_000_000):
        for rho in (0.02, 0.05, 0.10):
            r = -math.log(1 - rho) / YEAR
            for lab, w in (("update 1 h", 3600), ("update 24 h", DAY),
                           ("delay D=7 d", 7 * DAY), ("delay D=30 d", 30 * DAY)):
                # other RP2 records: revocation times over the year
                trials = 4000
                ks = np.empty(trials)
                n_rev = rng.binomial(S - 1, 1 - math.exp(-r * T), trials)
                for j in range(trials):
                    t0 = rng.random() * T
                    if w <= DAY and lab.startswith("update"):
                        # epoch-aligned: same update bucket
                        b0 = math.floor(t0 / w)
                        tr = rng.random(n_rev[j]) * T
                        ks[j] = 1 + np.count_nonzero(np.floor(tr / w) == b0)
                    else:
                        # randomized flip delay U[0, D] for target and others;
                        # adversary window = D around target flip
                        f0 = t0 + rng.random() * w
                        tr = rng.random(n_rev[j]) * T + rng.random(n_rev[j]) * w
                        ks[j] = 1 + np.count_nonzero(np.abs(tr - f0) <= w)
                ana = 1 + (S - 1) * (1 - math.exp(-r * w)) * (2 if lab.startswith("delay") else 1)
                rows.append([S, rho, lab, w, float(np.median(ks)),
                             float(np.mean(1.0 / ks)), ana])
    write_csv("E2_corevocation.csv",
              ["rp2_records", "rho_per_year", "setting", "window_s", "k_median",
               "P_link", "k_analytic"], rows)

    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    labs = ["update 1 h", "update 24 h", "delay D=7 d", "delay D=30 d"]
    for i, S in enumerate((10_000, 100_000, 1_000_000)):
        y = [next(r[5] for r in rows if r[0] == S and r[1] == 0.05 and r[2] == l) for l in labs]
        ax.plot(range(len(labs)), y, marker="o", color=C[i], label=f"RP2 holds {S:,} records")
    ax.set_xticks(range(len(labs))); ax.set_xticklabels(["1 h\nupdate", "24 h\nupdate", "7 d\ndelay", "30 d\ndelay"])
    ax.set_yscale("log"); ax.set_ylabel("Linkage probability E[1/k]")
    ax.set_title("E2: co-revocation linkage (rho = 5%/yr)", fontsize=9)
    ax.legend(fontsize=7, frameon=False)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_e2_corevocation.png"), metadata=PNG_META); plt.close(fig)
    return rows



# ---------------------------------------------------------------------------
# Adversary's threshold for the refill side channel (shared by E3 and E3s).
# Account presentation rates at the RP are s * LogNormal(mu, sigma). An account
# with rate r appears in a refill window of length w with probability
# p(r) = 1 - exp(-r w), independently across windows, so its score over R
# refills is Binomial(R, p). The expected number of false accounts reaching
# score t is F_R(t) = n_acc * E_r[P(Bin(R, p(r)) >= t)], computed by
# deterministic quadrature over the log-normal (z in [-8, 8], 4001 nodes), which
# includes the far tail that a finite random sample would miss.
# The adversary commits to the top account only if its score is unique and
# >= tau_R = min{t : F_R(t) < 0.05}.
# ---------------------------------------------------------------------------
def make_threshold(n_acc, s, w, sigma=0.8):
    from scipy.stats import binom, norm
    mu = math.log(1.0 / DAY)
    z = np.linspace(-8, 8, 4001)
    wz = norm.pdf(z); wz /= wz.sum()
    p = 1 - np.exp(-s * np.exp(mu + sigma * z) * w)
    cache = {}

    def F(R, t):
        if R not in cache:
            ts_ = np.arange(R + 2)[:, None]
            cache[R] = n_acc * (binom.sf(ts_ - 1, R, p[None, :]) * wz[None, :]).sum(axis=1)
        return float(cache[R][t]) if t <= R + 1 else 0.0

    def tau(R):
        for t in range(1, R + 2):
            if F(R, t) < 0.05:
                return t
        return R + 1
    return F, tau

# ---------------------------------------------------------------------------
# E3. Refill-cadence side channel (Method A, once-only) with issuer-RP
# collusion. n holders; holder i presents at Poisson rate u_i (lognormal,
# median 1/day). A fraction f of holders has a (pseudonymous) account at a
# colluding RP and sends a share s of its presentations there; the RP sees
# account id + time but, thanks to once-only copies, no cryptographic handle.
# The wallet keeps b copies and requests a refill when the stock drops to
# theta (latency ~ Exp(mean delta)). The issuer sees (holder, refill time).
# Attack: for holder i, score each RP account by the number of i's refills
# that have a presentation of that account in [t - w, t]; commit to the top
# account if its score is unique and reaches the adaptive threshold tau_R
# (make_threshold), the same rule as in E3s. Mitigation: fixed daily refill at a random phase with full
# batch replacement (usage-independent).
# Usage-volume leakage: Spearman correlation of #refills with true u_i.
# ---------------------------------------------------------------------------
def e3_once(rng, n, f, s, b, theta, delta, horizon, schedule, w):
    from scipy.stats import spearmanr
    u = np.exp(rng.normal(math.log(1.0 / DAY), 0.8, n))
    at_rp = rng.random(n) < f
    pt, pa = [], []
    refills = [[] for _ in range(n)]
    for i in range(n):
        k = rng.poisson(u[i] * horizon)
        ts = np.sort(rng.random(k) * horizon)
        if at_rp[i]:
            m = rng.random(k) < s
            pt.append(ts[m]); pa.append(np.full(m.sum(), i))
        if schedule == "threshold":
            stock = b
            for t in ts:
                stock -= 1
                if stock <= theta:
                    refills[i].append(t + rng.exponential(delta)); stock = b
        else:
            ph = rng.random() * DAY
            refills[i] = [d * DAY + ph for d in range(int(horizon // DAY))]
    pt = np.concatenate(pt); pa = np.concatenate(pa)
    o = np.argsort(pt); pt = pt[o]; pa = pa[o]
    _, tau_of = make_threshold(int(at_rp.sum()), s, w)
    tp = fp = 0; targets = int(at_rp.sum())
    for i in range(n):
        R = len(refills[i])
        if R < 2: continue
        score = {}
        for t in refills[i]:
            lo = np.searchsorted(pt, t - w); hi = np.searchsorted(pt, t, side="right")
            for a in set(pa[lo:hi].tolist()):
                score[a] = score.get(a, 0) + 1
        if not score: continue
        ranked = sorted(score.values(), reverse=True)
        a, sc = max(score.items(), key=lambda x: x[1])
        second = ranked[1] if len(ranked) > 1 else 0
        if sc >= tau_of(R) and sc > second:          # same adaptive rule as E3s
            if a == i: tp += 1
            else: fp += 1
    prec = tp / (tp + fp) if (tp + fp) else float("nan")
    rec = tp / targets if targets else 0.0
    cnt = np.array([len(x) for x in refills])
    leak = spearmanr(cnt, u).correlation if cnt.std() > 0 else 0.0
    return prec, rec, tp, fp, float(leak)


def e3():
    rng = np.random.default_rng(3)
    n = 20000; f = 0.3; s = 0.3; b = 10; theta = 2; horizon = 180 * DAY
    rows = []
    for delta in (1, 10, 60, 600, 3600):
        w = max(10.0, 3 * delta)
        prec, rec, tp, fp, leak = e3_once(rng, n, f, s, b, theta, delta, horizon, "threshold", w)
        rows.append(["threshold", delta, w, prec, rec, tp, fp, leak])
    prec, rec, tp, fp, leak = e3_once(rng, n, f, s, b, theta, 60, horizon, "fixed", 180)
    rows.append(["fixed-schedule", "-", 180, prec, rec, tp, fp, leak])
    write_csv("E3_refill_side_channel.csv",
              ["refill_policy", "mean_latency_s", "window_s", "precision", "recall",
               "true_links", "false_links", "spearman_usage_leak"], rows)

    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    thr = [r for r in rows if r[0] == "threshold"]
    ax.plot([r[1] for r in thr], [0 if r[3] != r[3] else r[3] for r in thr], marker="o", color=C[0], label="precision")
    ax.plot([r[1] for r in thr], [r[4] for r in thr], marker="s", linestyle="--", color=C[1], label="recall")
    ax.set_xscale("log"); ax.set_ylim(0, 1.02)
    ax.set_xlabel("Mean refill latency after threshold (s)")
    ax.set_ylabel("Issuer+RP account linking rate")
    ax.set_title("E3: refill-cadence side channel (Method A)", fontsize=9)
    ax.legend(fontsize=7, frameon=False)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_e3_refill.png"), metadata=PNG_META); plt.close(fig)
    return rows



# ---------------------------------------------------------------------------
# E2b. Exposure window and all revocation rates.
# A copy is valid for L from issuance and is presented at a uniformly random
# point of its validity. Its bit flips on revocation only while it is
# unexpired (conservative: expired copies are not flipped). The probability
# that a given presentation becomes co-revocation linkable is
#   P_exp = 1 - (1 - exp(-r L)) / (r L),  r = -ln(1-rho)/year.
# The anonymity set uses S_active = records whose copies are still valid.
# Monte Carlo check of P_exp included.
# ---------------------------------------------------------------------------
def e2b():
    rng = np.random.default_rng(22)
    rows = []
    for rho in (0.02, 0.05, 0.10):
        r = -math.log(1 - rho) / YEAR
        for L_d in (1, 7, 30, 90, 365):
            L = L_d * DAY
            p_ana = 1 - (1 - math.exp(-r * L)) / (r * L)
            n = 400000
            rem = rng.random(n) * L                   # remaining validity at presentation
            trev = rng.exponential(1 / r, n)          # time to revocation
            p_mc = float(np.mean(trev < rem))
            rows.append([rho, L_d, p_ana, p_mc])
    write_csv("E2b_exposure.csv", ["rho_per_year", "validity_days", "P_exposed_analytic", "P_exposed_mc"], rows)
    return rows


# ---------------------------------------------------------------------------
# E2c. Why decoys do not help against colluding RPs (analytic).
# Decoy flips on unassigned indices never touch the S stored references, so k
# is unchanged. To enlarge k, decoys must flip *assigned* indices: if each
# assigned index is flipped with probability q per update, k ~ 1 + S (r w + q).
# Reaching k* requires q ~ (k* - 1)/S - r w, i.e. a fraction q of all valid
# copies in the ecosystem is invalidated (burned) at every update.
# ---------------------------------------------------------------------------
def e2c():
    rows = []
    rho = 0.05; r = -math.log(1 - rho) / YEAR; w = 3600
    for S in (10_000, 100_000, 1_000_000):
        for kstar in (10, 100, 1000):
            q = max(0.0, (kstar - 1) / S - r * w)
            burned_per_day = 1 - (1 - q) ** 24          # cumulative over 24 hourly updates
            rows.append([S, kstar, q, burned_per_day])
    write_csv("E2c_decoys.csv", ["rp_records", "k_target", "q_per_hourly_update", "fraction_of_copies_burned_per_day"], rows)
    return rows


# ---------------------------------------------------------------------------
# E3s. Refill side channel at national scale (target-sampled simulation).
# Population N; a fraction f of holders has an account at the colluding RP
# and sends a share s of presentations there. Instead of simulating all N
# holders, we simulate n_t target holders exactly and generate the RP's
# background presentation stream in each refill window as a Poisson process
# of rate Lambda = sum of account rates, with account identities drawn in
# proportion to their rates (12 M accounts at N = 40 M are materialised).
# Adversary (knows N, f, s and the usage distribution): for holder i it scores
# accounts by the number of i's refills preceded within w by a presentation of
# that account, and commits to the top account iff its score >= tau and it is
# unique, where tau is the smallest threshold with an expected number of
# false accounts reaching tau below 0.05 (computed from the rate distribution).
# Precision is computed over the whole population (holders without an
# account at the RP can only yield false links).
# Validated against the full simulation at N = 20,000 (E3).
# ---------------------------------------------------------------------------
def e3s_once(rng, N, f, s, b, theta, delta, horizon=180 * DAY, n_t=2000, sigma=0.8, explicit=False):
    """Target-sampled simulation. For each target holder we simulate its own
    presentations and refills exactly. The colluding RP's background accounts
    are handled in distribution: account a (rate r_a) appears in a refill window
    of length w with probability p_a = 1 - exp(-r_a w), independently across
    windows, so its score is Binomial(R, p_a). The number of false accounts with
    score >= t is Poisson with mean F(t) = n_acc * E_a[P(Bin(R, p_a) >= t)].
    explicit=True instead materialises every background event (slow; used to
    validate the distributional shortcut)."""
    from scipy.stats import binom
    w = max(10.0, 3 * delta)
    n_acc = int(N * f)
    mu = math.log(1.0 / DAY)
    F, tau_for = make_threshold(n_acc, s, w, sigma)

    if explicit:
        acc_rate = s * np.exp(rng.normal(mu, sigma, n_acc))
        Lam = float(acc_rate.sum()); cdf = np.cumsum(acc_rate); cdf /= cdf[-1]

    def run_target(has_acc):
        u = math.exp(rng.normal(mu, sigma))
        k = rng.poisson(u * horizon)
        ts = np.sort(rng.random(k) * horizon)
        own = ts[rng.random(k) < s] if has_acc else np.array([])
        refills = []; stock = b
        for t in ts:
            stock -= 1
            if stock <= theta:
                refills.append(t + rng.exponential(delta)); stock = b
        R = len(refills)
        if R < 2:
            return 0, 0
        tau = tau_for(R)
        true_score = 0
        if has_acc and len(own):
            rf = np.array(refills)
            lo = np.searchsorted(own, rf - w); hi = np.searchsorted(own, rf, side="right")
            true_score = int(np.sum(hi > lo))
        if explicit:
            ids_all = []
            for t in refills:
                ids = np.unique(np.searchsorted(cdf, rng.random(rng.poisson(Lam * w))))
                ids_all.append(ids)
            ids_all = np.concatenate(ids_all) if ids_all else np.array([], dtype=int)
            if len(ids_all):
                _, cnt = np.unique(ids_all, return_counts=True)
                M = int(cnt.max()); nM = int(np.sum(cnt == M))
            else:
                M, nM = 0, 0
        else:
            # sample the maximum false score M and the number of false accounts at M
            uu = rng.random(); M = 0
            for t in range(R, 0, -1):
                if uu < 1 - math.exp(-F(R, t)):      # P(max >= t)
                    M = t; break
            nM = 0
            if M > 0:
                lam_eq = F(R, M) - F(R, M + 1)
                nM = 1 + rng.poisson(max(lam_eq, 0.0)) if lam_eq > 0 else 1
        top = max(true_score, M)
        if top < tau:
            return 0, 0
        if true_score == top and (M < top):
            return 1, 0
        if M == top and true_score < top and nM == 1:
            return 0, 1
        return 0, 0                                   # tie: no commitment

    tp = fp_acc = 0
    for _ in range(n_t):
        a, b_ = run_target(True); tp += a; fp_acc += b_
    fp_non = 0
    for _ in range(n_t):
        a, b_ = run_target(False); fp_non += b_
    TP = f * tp / n_t; FP = f * fp_acc / n_t + (1 - f) * fp_non / n_t
    prec = TP / (TP + FP) if (TP + FP) > 0 else float("nan")
    return prec, tp / n_t, s * N * f * math.exp(mu + sigma ** 2 / 2)


def e3s():
    rng = np.random.default_rng(33)
    rows = []
    for N in (20_000, 1_000_000, 40_000_000):
        for f in (0.01, 0.05, 0.30):
            for delta in (1, 60, 600):
                prec, rec, Lam = e3s_once(rng, N, f, 0.3, 10, 2, delta, n_t=1000)
                rows.append([N, f, 0.3, 10, 2, delta, prec, rec, Lam])
    # sensitivity at national scale, delta = 60 s
    for (b, th) in ((5, 1), (20, 5), (50, 10)):
        prec, rec, Lam = e3s_once(rng, 40_000_000, 0.30, 0.3, b, th, 60, n_t=1000)
        rows.append([40_000_000, 0.30, 0.3, b, th, 60, prec, rec, Lam])
    for s_ in (0.05, 0.1):
        prec, rec, Lam = e3s_once(rng, 40_000_000, 0.30, s_, 10, 2, 60, n_t=1000)
        rows.append([40_000_000, 0.30, s_, 10, 2, 60, prec, rec, Lam])
    # validation of the distributional shortcut against explicit event sampling
    val = []
    for N in (20_000, 1_000_000):
        for delta in (1, 60):
            p1, r1, _ = e3s_once(np.random.default_rng(7), N, 0.30, 0.3, 10, 2, delta, n_t=400, explicit=True)
            p2, r2, _ = e3s_once(np.random.default_rng(7), N, 0.30, 0.3, 10, 2, delta, n_t=400)
            val.append([N, delta, p1, r1, p2, r2])
    write_csv("E3s_validation.csv", ["N", "latency_s", "precision_explicit", "recall_explicit",
                                     "precision_shortcut", "recall_shortcut"], val)
    write_csv("E3s_refill_scaled.csv", ["N", "rp_account_share_f", "rp_presentation_share_s", "batch_b",
                                        "threshold_theta", "latency_s", "precision", "recall",
                                        "rp_presentations_per_s"], rows)

    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    for i, f in enumerate((0.30, 0.05, 0.01)):
        sel = [r for r in rows if r[1] == f and r[5] == 60 and r[3] == 10 and r[2] == 0.3]
        xs = [r[0] for r in sel]
        ax.plot(xs, [r[6] for r in sel], marker="o", color=C[i], label=f"precision, f={int(f*100)}%")
        ax.plot(xs, [r[7] for r in sel], marker="s", linestyle="--", color=C[i], label=f"recall, f={int(f*100)}%")
    ax.set_xscale("log"); ax.set_ylim(0, 1.02)
    ax.set_xlabel("Population N (holders)"); ax.set_ylabel("Issuer+RP account linking")
    ax.set_title("E3 at scale (refill latency 60 s)", fontsize=9)
    ax.legend(fontsize=6, frameon=False, ncol=2, loc="lower left")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_e3_scale.png"), metadata=PNG_META); plt.close(fig)
    return rows

# ---------------------------------------------------------------------------
# E4. Rotating batch (Method C): a batch of b copies is presented in a random
# order, then the order is reshuffled and reused. A coalition of RPs that
# receives a fraction c of the holder's presentations links two presentations
# if they carry the same copy. Probability of at least one cross-presentation
# repeat inside the coalition within H days (usage 1/day, Poisson).
# ---------------------------------------------------------------------------
def e4():
    rng = np.random.default_rng(4)
    rows = []
    trials = 20000
    for b in (10, 30, 50):
        for c in (0.1, 0.3):
            for H in (30, 90, 365):
                hits = 0
                for _ in range(trials):
                    k = rng.poisson(H)  # presentations in horizon
                    if k < 2: continue
                    seq = []
                    while len(seq) < k:
                        seq.extend(rng.permutation(b).tolist())
                    seq = np.array(seq[:k])
                    seen = seq[rng.random(k) < c]
                    if len(seen) != len(np.unique(seen)): hits += 1
                rows.append([b, c, H, hits / trials])
    write_csv("E4_rotating_batch.csv", ["batch_size", "coalition_share", "horizon_days", "P_link"], rows)
    return rows


# ---------------------------------------------------------------------------
# E5. Cost of the Short-Lived Status-Free (SLSF) profile: issuance load.
# ---------------------------------------------------------------------------
def e5():
    rows = []
    for N in (5e3, 5e5, 40e6):
        for b in (5, 10, 20):
            for L_h in (24, 72):
                sig_per_s = N * b / (L_h * 3600)
                rows.append([N, b, L_h, sig_per_s])
    write_csv("E5_slsf_cost.csv", ["holders", "copies_per_period", "validity_h", "signatures_per_s"], rows)
    return rows


# ---------------------------------------------------------------------------
# E3d. Sensitivity of the refill side channel to synchronized diurnal traffic.
# Uses the same 10:1 peak-to-trough diurnal intensity curve as E1 for every
# holder in the population, with exact Poisson-Binomial tail evaluation across
# each holder's refill times t_1..t_R, validated against a full 20,000-holder
# simulation.
# ---------------------------------------------------------------------------
def e3d():
    from scipy.stats import norm
    rng = np.random.default_rng(34)
    horizon = 180 * DAY
    n_days = 180
    b = 10; theta = 2; f = 0.30; s = 0.30; delta = 60.0; w = 180.0
    mu = math.log(1.0 / DAY); sigma = 0.8

    grid = np.linspace(0.0, DAY, 86401)
    g_grid = (0.55 + 0.45 * np.cos(2 * np.pi * (grid / 3600.0 - 16.0) / 24.0)) / 0.55
    cdf_tod = np.cumsum(0.5 * (g_grid[:-1] + g_grid[1:]))
    cdf_tod = np.concatenate([[0.0], cdf_tod / cdf_tod[-1]])

    def sample_diurnal(k):
        if k == 0:
            return np.array([])
        days = rng.integers(0, n_days, size=k)
        tod = np.interp(rng.random(k), cdf_tod, grid)
        return np.sort(days * DAY + tod)

    def g_inst(t_arr):
        h = ((t_arr - 0.5 * w) % DAY) / 3600.0
        return (0.55 + 0.45 * np.cos(2 * np.pi * (h - 16.0) / 24.0)) / 0.55

    z = np.linspace(-7, 7, 501)
    wz = norm.pdf(z); wz /= wz.sum()
    base_rates = s * np.exp(mu + sigma * z)

    def F_vec_diurnal(n_acc, rf):
        R = len(rf)
        gm = g_inst(rf)
        p_mat = 1.0 - np.exp(-np.outer(gm, base_rates) * w)
        dp = np.zeros((R + 1, len(z)))
        dp[0] = 1.0
        for pm in p_mat:
            dp[1:] = dp[1:] * (1.0 - pm) + dp[:-1] * pm
        sf = np.cumsum(dp[::-1], axis=0)[::-1]
        F_r = n_acc * (sf * wz[None, :]).sum(axis=1)
        return np.concatenate([F_r, [0.0]])

    # 1. Full simulation at N = 20,000 under synchronized diurnal traffic
    n_full = 20_000
    u_all = np.exp(rng.normal(mu, sigma, n_full))
    at_rp = rng.random(n_full) < f
    pt, pa = [], []
    refills_all = [[] for _ in range(n_full)]
    for i in range(n_full):
        k = rng.poisson(u_all[i] * horizon)
        ts = sample_diurnal(k)
        if at_rp[i] and k > 0:
            m = rng.random(k) < s
            pt.append(ts[m]); pa.append(np.full(m.sum(), i))
        stock = b
        for t in ts:
            stock -= 1
            if stock <= theta:
                refills_all[i].append(t + rng.exponential(delta)); stock = b
    pt = np.concatenate(pt); pa = np.concatenate(pa)
    o = np.argsort(pt); pt = pt[o]; pa = pa[o]
    n_acc_full = int(at_rp.sum())
    tp_f = fp_f = 0
    for i in range(n_full):
        R = len(refills_all[i])
        if R < 2:
            continue
        score = {}
        for t in refills_all[i]:
            lo = np.searchsorted(pt, t - w); hi = np.searchsorted(pt, t, side="right")
            for a in set(pa[lo:hi].tolist()):
                score[a] = score.get(a, 0) + 1
        if not score:
            continue
        ranked = sorted(score.values(), reverse=True)
        a, sc = max(score.items(), key=lambda x: x[1])
        second = ranked[1] if len(ranked) > 1 else 0
        if sc <= second or sc < 2:
            continue
        Fv = F_vec_diurnal(n_acc_full, np.array(refills_all[i]))
        tau = R + 1
        for t_ in range(1, R + 2):
            if Fv[t_] < 0.05:
                tau = t_; break
        if sc >= tau:
            if a == i: tp_f += 1
            else: fp_f += 1
    rows = [["explicit_full", n_full, delta, tp_f / (tp_f + fp_f), tp_f / n_acc_full]]

    # 2. Target-sampled simulation across N = 20k, 1M, 40M
    n_t = 1000
    for N in (20_000, 1_000_000, 40_000_000):
        n_acc = int(N * f)
        tp = fp_acc = fp_non = 0
        for has_acc in (True, False):
            for _ in range(n_t):
                u_i = math.exp(rng.normal(mu, sigma))
                k = rng.poisson(u_i * horizon)
                ts = sample_diurnal(k)
                own = ts[rng.random(k) < s] if (has_acc and k > 0) else np.array([])
                rf_list = []; stock = b
                for t in ts:
                    stock -= 1
                    if stock <= theta:
                        rf_list.append(t + rng.exponential(delta)); stock = b
                R = len(rf_list)
                if R < 2:
                    continue
                rf = np.array(rf_list)
                Fv = F_vec_diurnal(n_acc, rf)
                tau = R + 1
                for t_ in range(1, R + 2):
                    if Fv[t_] < 0.05:
                        tau = t_; break
                true_score = 0
                if has_acc and len(own):
                    lo = np.searchsorted(own, rf - w); hi = np.searchsorted(own, rf, side="right")
                    true_score = int(np.sum(hi > lo))
                uu = rng.random(); M = 0
                for t_ in range(R, 0, -1):
                    if uu < 1.0 - math.exp(-float(Fv[t_])):
                        M = t_; break
                nM = 0
                if M > 0:
                    lam_eq = float(Fv[M] - Fv[M + 1])
                    nM = 1 + rng.poisson(max(lam_eq, 0.0)) if lam_eq > 0 else 1
                top = max(true_score, M)
                if top >= tau:
                    if true_score == top and M < top:
                        tp += 1
                    elif M == top and true_score < top and nM == 1:
                        if has_acc: fp_acc += 1
                        else: fp_non += 1
        TP = f * tp / n_t
        FP = f * fp_acc / n_t + (1 - f) * fp_non / n_t
        rows.append(["scaled_diurnal", N, delta, TP / (TP + FP), tp / n_t])

    write_csv("E3d_diurnal_sensitivity.csv", ["mode", "N", "latency_s", "precision", "recall"], rows)
    return rows


if __name__ == "__main__":
    out = {}
    out["E1"], out["E1b"] = e1()
    out["E2"] = e2()
    out["E3"] = e3()
    out["E4"] = e4()
    out["E5"] = e5()
    out["E2b"] = e2b()
    out["E2c"] = e2c()
    out["E3s"] = e3s()
    out["E3d"] = e3d()
    import make_diagrams
    make_diagrams.make_arch()
    make_diagrams.make_schedule()
    with open(os.path.join(RES, "all_results.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    print("done")
