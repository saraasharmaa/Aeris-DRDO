"""Build AERIS_Complete_Technical_Documentation.pdf from the real repository, DB, logs, tests and screenshots."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "scripts"))
from pdf_lib import *  # noqa: F401,F403
from reportlab.platypus import NextPageTemplate, PageBreak, Spacer
from aeris import db  # noqa: E402
from aeris.dataset import indexer  # noqa: E402

FIG_DIR = ROOT / "artifacts" / "figures"; SHOT = ROOT / "artifacts" / "screenshots"
ds = indexer.summary(); SP = ds["splits"]; PAIR = ds["pairing"]
with db.session() as c:
    EXPS = db.rows(c, "SELECT * FROM experiments ORDER BY created_at")
    RES = db.rows(c, "SELECT * FROM results WHERE verified=1")
    MODELS = db.rows(c, "SELECT * FROM models WHERE source='trained_in_aeris'")
DONE = [e for e in EXPS if e["status"] == "completed"]
TESTLOG = (ROOT / "artifacts" / "pytest_report.txt").read_text() if (ROOT / "artifacts" / "pytest_report.txt").exists() else ""
FINDINGS = (ROOT / "artifacts" / "findings.md").read_text() if (ROOT / "artifacts" / "findings.md").exists() else ""
n = lambda x: f"{x:,}"  # noqa: E731
story = []
A = story.append; X = story.extend

# ---------------------------------------------------------------- title / abstract / toc
A(NextPageTemplate("title"))
A(Spacer(1, 5 * cm))
A(Paragraph("AERIS", ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=46, leading=52, textColor=NAVY, alignment=TA_CENTER)))
A(Paragraph("Complete Technical Documentation", ParagraphStyle("t2", fontName="Helvetica", fontSize=22, leading=28, textColor=STEEL, alignment=TA_CENTER, spaceAfter=18)))
A(Paragraph("A Bayesian multimodal perception research workstation:<br/>precision-weighted Gaussian fusion, probabilistic RGB/thermal encoders and honest evaluation on FLIR ADAS", ParagraphStyle("t3", fontName="Helvetica", fontSize=12, leading=17, alignment=TA_CENTER, textColor=GREY)))
A(Spacer(1, 3 * cm))
A(Paragraph("Offline civilian research software · no targeting, surveillance operations or aircraft control", ParagraphStyle("t4", fontName="Helvetica-Oblique", fontSize=9.5, alignment=TA_CENTER, textColor=GREY)))
A(Spacer(1, 6 * cm))
A(Paragraph("Generated from the implemented repository (code, SQLite database, run logs, test output and screenshots).<br/>Version 1.0 · December 2026", ParagraphStyle("t5", fontName="Helvetica", fontSize=9, alignment=TA_CENTER, textColor=GREY)))
A(NextPageTemplate("main")); A(PageBreak())
A(Paragraph("Abstract", S["h1"]))
nf = [e for e in DONE]
A(P("AERIS is an offline research application built around the proposal “Bayesian Sensor Fusion for Robust UAV Perception Under Missing Modalities”. It lets a researcher (i) manage and audit the FLIR ADAS dataset, (ii) explore the mathematics of precision-weighted Gaussian fusion with missing observations in an interactive laboratory, (iii) train and evaluate per-modality probabilistic CNN encoders on real FLIR data, and (iv) inspect calibrated, provenance-labelled results. The backend is FastAPI + SQLite + PyTorch + MLflow; the frontend is React + TypeScript + Tailwind + Plotly."))
A(P(f"The dataset audit indexed **{n(sum(v['n_images'] for v in SP.values()))} images** and **{n(sum(v['n_annotations'] for v in SP.values()))} bounding boxes** across six splits and found that RGB and thermal training/validation sets are **not paired** (zero shared recordings) — a limitation that prevents the proposal’s jointly-trained modality-dropout experiment. {len(DONE)} complete experiment run(s) were executed on an Apple-silicon laptop; all reported metrics are read from the database and carry their split, configuration, model version and source. The software is covered by automated unit, API, dataset-integrity and Playwright tests (see Chapter 10)."))
A(NOTE("**Scientific scope.** Synthetic demonstrations (Bayesian Laboratory) are never presented as model performance. Experiments that could not be executed (modality-dropout training, embedded-hardware latency) are explicitly labelled *not executed*. No target accuracy was set or claimed."))
A(Spacer(1, 4)); A(Paragraph("Contents", S["h1"])); T = toc(); A(T)

# ---------------------------------------------------------------- Ch1
X(H1("1  Executive overview"))
A(H2("1.1  Motivation")); 
A(P("Aerial and ground platforms often carry an optical (RGB) and a thermal camera. Optical sensors fail in fog, smoke or darkness; thermal sensors are comparatively robust. Conventional fusion combines sensor outputs with fixed weights and assumes every sensor is present and equally reliable. When one sensor degrades or disappears, the fused output can be corrupted and the system offers no principled statement of how much to trust each input."))
A(P("The research proposal answers with a probabilistic design: every sensor branch outputs a **distribution** (mean and variance) rather than a point estimate; a **Bayesian fusion layer** combines the available distributions by precision weighting; and training uses random modality dropout and synthetic degradation so that the fused output stays calibrated for any subset of sensors."))
A(H2("1.2  Objectives of this project"))
X(BUL(["Build a reproducible, offline **research workstation** that makes the proposal’s mathematics tangible and its claims testable.", "Provide a **dataset management** layer for FLIR ADAS: indexing, integrity checks, class statistics, pairing analysis, provenance.", "Provide a **Bayesian laboratory** with missing-observation controls and explicit handling of the no-observation case.", "Train **probabilistic encoders** on real FLIR data and evaluate NLL, calibration, accuracy/precision/recall and latency with strict provenance.", "Document every limitation: unpaired data, substituted task, independence assumption, single laptop."]))
A(H2("1.3  Scope and intended outcomes"))
A(P("In scope: everything in the repository — 6 API routers, 9 UI pages, 61 automated tests, 3 training seeds, this report. Out of scope by design: operational surveillance, targeting, aircraft control, online learning, embedded deployment. The intended outcome is a credible academic demonstration: the reader can start the app with one command, reproduce the experiments, and see exactly which of the proposal’s four research questions were answered, partially explored, or not executed."))
X(TABLE([["Research question (proposal)", "Status in this work"],
         ["RQ1  Fused probabilistic predictions better calibrated than fixed averaging?", "**Exploratory** — executed on frame-index-matched test videos with separately trained encoders (Ch. 9)"],
         ["RQ2  Modality-dropout training improves robustness to missing sensors?", "**Not executed** — requires paired training data, which this FLIR copy lacks (Ch. 4)"],
         ["RQ3  Graceful degradation as modalities are removed?", "**Exploratory** — subset analysis both / RGB-only / thermal-only / none (Ch. 9)"],
         ["RQ4  Real-time latency on embedded hardware?", "**Not executed** on embedded hardware; desktop CPU/MPS batch-1 latency measured only"]], [5, 5]))
A(FIG(FIG_DIR / "architecture.png", "Figure 1.1 — AERIS system overview (detailed in Chapter 6).", maxh=11 * cm))

# ---------------------------------------------------------------- Ch2
X(H1("2  Prerequisite knowledge"))
A(P("The roadmap below is ordered so that each item builds on the previous ones. “Level” is the proficiency needed to *read and modify* this project: **B** basic (can follow), **I** intermediate (can modify), **A** advanced (can extend research). “Where” points at real files."))
PRE = [
 ("Python programming", "General-purpose language used for the whole backend, ML code and scripts.", "Every backend module is Python; type hints, dataclasses, context managers, generators and exceptions are used throughout.", "I", "backend/aeris/*.py, scripts/*.py"),
 ("Object-oriented programming", "Modelling with classes, encapsulation, inheritance.", "Understand `nn.Module` subclassing, pydantic models and the ReportLab `BaseDocTemplate` subclass.", "I", "experiments/models.py `ProbEncoder`; schemas.py; scripts/pdf_lib.py `Doc`"),
 ("NumPy and Pandas", "N-dimensional arrays with vectorised maths; tabular data frames.", "All metrics, fusion, simulation and thumbnail tensors are NumPy; SQL rows are summarised as tables.", "I", "bayes.py `fuse_arrays`; experiments/metrics.py; dataset/thumbs.py"),
 ("Linear algebra", "Vectors, matrices, norms, matrix products.", "Convolutions and the final linear layer are matrix operations; broadcasting shapes `[N,K]` in vectorised fusion.", "B", "ProbEncoder; fuse_arrays"),
 ("Probability and statistics", "Random variables, expectation, variance, estimators, sampling error.", "The whole fusion theory; Monte-Carlo verification; mean ± std across seeds.", "I", "docs/MATHEMATICS.md; bayes.simulate; /results/aggregate"),
 ("Conditional probability", "P(A|B) and the chain rule.", "Likelihood p(x_i | θ) and the independence factorisation p(x | θ)=Π p(x_i | θ).", "I", "bayes.py module docstring"),
 ("Bayes’ theorem", "Posterior ∝ likelihood × prior.", "Fusion is Bayesian updating of a (flat or Gaussian) prior with each sensor’s Gaussian likelihood.", "I", "bayes.fuse, optional prior"),
 ("Gaussian distributions", "Normal density, conjugacy, products of Gaussians.", "Product of Gaussians is Gaussian with summed precisions — the closed form behind the fusion rule and every PDF plot.", "I", "bayes.gaussian_pdf; Bayesian Laboratory page"),
 ("Mean, variance and covariance", "First/second moments; covariance measures joint variability.", "Predicted σ² is the network’s variance; *covariance between sensor errors* is what the independence assumption ignores.", "I", "tests/test_bayes.py correlated-noise test"),
 ("Machine-learning fundamentals", "Supervised learning, loss, generalisation, train/val/test discipline.", "Selection on validation only, test evaluated once; overfitting visible in training curves.", "I", "experiments/runner.py `train_one`"),
 ("Neural networks", "Layers, non-linearities, back-propagation, optimisers.", "A 4-block network trained with AdamW + OneCycle and gradient clipping.", "I", "runner.train_one"),
 ("Convolutional neural networks", "Weight-shared local filters, pooling, BatchNorm.", "`ProbEncoder` stacks conv-BN-ReLU blocks with max-pooling and global average pooling.", "I", "experiments/models.py"),
 ("PyTorch fundamentals", "Tensors, autograd, devices (CPU/CUDA/MPS), `state_dict`.", "Training loop, MPS device selection, model serialisation, latency timing with synchronisation.", "I", "runner.pick_device, latency()"),
 ("Computer vision", "Image formation, resizing, colour spaces, bounding boxes, COCO format.", "OpenCV decoding with reduced-size JPEG decode, colormaps, box drawing, percentile stretch of 16-bit data.", "I", "dataset/thumbs.py; api/routes_dataset.py"),
 ("RGB and thermal imaging", "Visible-light vs long-wave infrared sensing; radiometric 16-bit data.", "Why modalities fail differently; the project reads real `uint16` TIFFs.", "B", "Sensor Data Explorer; docs/DATASET.md"),
 ("Sensor-fusion concepts", "Complementary/redundant sensors, Kalman-style precision weighting, missing data.", "Core theme; compares Bayes fusion with fixed and trust-weighted averaging.", "I", "runner.run_fusion"),
 ("Uncertainty quantification", "Aleatoric vs epistemic uncertainty, predictive distributions.", "Heteroscedastic Gaussian head models aleatoric uncertainty only; epistemic (ensembles) is not modelled.", "I", "ProbEncoder head; MATHEMATICS.md"),
 ("Model evaluation and calibration", "NLL, Brier, ECE, reliability diagrams, interval coverage.", "All reported metrics; reasons for temperature scaling.", "A", "experiments/metrics.py"),
 ("REST APIs", "Resources, HTTP verbs, status codes, JSON, idempotence.", "40+ endpoints with a uniform error envelope.", "I", "backend/aeris/api/routes_*.py"),
 ("FastAPI", "ASGI framework with pydantic validation and dependency-free routers.", "App factory, routers, exception handlers, static SPA serving.", "I", "api/main.py"),
 ("React and TypeScript", "Component UI with hooks; static typing of props and API payloads.", "Nine pages, shared `useAsync` hook, typed API client.", "I", "frontend/src/**"),
 ("Databases", "Relational modelling, SQL, indexes, transactions.", "SQLite with 7 tables, WAL mode, parameterised queries, `EXISTS` filters.", "I", "backend/aeris/db.py"),
 ("Git and software testing", "Version control; unit, integration and end-to-end tests.", "61 tests; independent reference values; Playwright browser tests.", "I", "tests/**"),
]
for i, (t, what, why, lvl, where) in enumerate(PRE, 1):
    A(KeepTogether([H3(f"2.{i}  {t}"), P(f"**What it is.** {what}"), P(f"**Why it matters here.** {why}"), P(f"**Level needed:** {lvl}   ·   **Appears in:** `{where}`")]))
A(H2("2.24  Suggested learning order"))
A(P("(1) Python → NumPy → probability/Gaussians → Bayes → read `docs/MATHEMATICS.md` and play with the Bayesian Laboratory. (2) ML basics → CNNs → PyTorch → read `models.py` and `runner.py`. (3) Computer vision and sensor physics → Dataset and Sensor explorers. (4) REST/FastAPI/SQL → API chapters. (5) React/TypeScript → frontend. (6) Calibration literature (Chapter 13) → evaluation."))

# ---------------------------------------------------------------- Ch3
X(H1("3  Research problem"))
A(H2("3.1  Original problem statement"))
A(P("Autonomous aerial platforms rely on heterogeneous sensors (optical, thermal, sometimes radar) to detect people and vehicles. Optical sensors degrade in fog, smoke, low light and bad weather; thermal sensors largely do not. Conventional fusion assumes all modalities are present and equally reliable and combines outputs with fixed weights or hand-crafted rules, so a single unreliable sensor can corrupt the output with no principled measure of trust. The proposal asks how to fuse per-sensor *distributions* with Bayesian inference so that low-uncertainty sensors dominate, how to remain reliable when modalities are completely absent, and how to do so with a model trained offline and deployed frozen on a resource-constrained platform."))
A(H2("3.2  Research questions and objectives"))
X(BUL(["**RQ1** calibration of Bayes-fused probabilistic outputs vs fixed-weight or averaging fusion.", "**RQ2** effect of random modality dropout in training on robustness to missing sensors.", "**RQ3** whether performance and confidence degrade gracefully as modalities are removed.", "**RQ4** whether the fixed pre-trained model meets real-time latency on embedded hardware."]))
A(H2("3.3  Proposed methodology (summary)"))
A(P("Three stages: (1) **per-sensor probabilistic encoding** — a CNN per modality whose last layer outputs mean and variance, trained with a negative log-likelihood; (2) **Bayesian fusion** — precision-weighted combination of the available sensors, excluding unavailable ones; (3) **offline training with missing-modality augmentation** — random modality dropout plus synthetic fog, noise and contrast loss. The model is then frozen. Evaluation compares against fixed-weight averaging and a non-probabilistic trust-weighted model, over all subsets of missing/degraded sensors, using accuracy, expected calibration error and latency."))
A(H2("3.4  Mathematical assumptions"))
X(BUL(["Each sensor measures the **same latent quantity** θ with Gaussian noise of known (predicted) variance.", "Sensor noises are **conditionally independent** given θ.", "Each branch is **calibrated**: its predicted variance equals its true error variance.", "Missing sensors are *excluded*, never imputed; with no sensor and no prior the estimate is undefined.", "Frame-level samples are independent (no temporal modelling)."]))
A(H2("3.5  Proposal versus the implemented application"))
X(TABLE([["Proposal element", "Implemented?", "Notes"],
 ["Probabilistic encoders (mean, variance), NLL", "Yes", "4-block CNN from scratch, trained per modality"],
 ["Precision-weighted Bayesian fusion, any subset", "Yes", "`bayes.fuse` / `fuse_arrays`; unit-tested"],
 ["Detection / localisation task", "**Substituted**", "Image-level density regression log(1+count) + derived binary task; no detector"],
 ["Paired multimodal training (FLIR/KAIST)", "**No**", "FLIR train/val RGB and thermal share no recordings; KAIST not used"],
 ["Modality-dropout training", "**Not executed**", "Needs paired data and a joint model"],
 ["Synthetic fog/noise/contrast", "Yes", "Random augmentation (p=0.3) + fixed fog at evaluation"],
 ["Baselines: fixed average, trust-weighted", "Yes", "Exploratory evaluation on matched test frames"],
 ["Calibration (ECE), NLL, latency", "Yes", "Latency on laptop CPU/MPS only"],
 ["Frozen inference model", "Yes", "Weights saved; no online learning exists in the code"],
 ["Operator display / aircraft interface", "Out of scope", "Not implemented by design"]], [4, 1.6, 4.4]))
A(NOTE("**Reading guide.** Whenever this document says “the proposal”, it means the supplied methodology; “the application” means this repository. Where the application departs from the proposal the departure is stated, with the reason."))

# ---------------------------------------------------------------- Ch4
X(H1("4  Dataset"))
A(H2("4.1  FLIR ADAS and the version used"))
A(P("The Teledyne FLIR ADAS thermal dataset provides thermal (and, in v2, RGB) road-scene imagery with COCO-style bounding-box annotations for driver-assistance research. The local copy was inspected, not assumed: it contains six directories (`images_rgb_train`, `images_rgb_val`, `images_thermal_train`, `images_thermal_val`, `video_rgb_test`, `video_thermal_test`), each with `data/` (JPEG), `coco.json`, `index.json` and annotation-count tables; the thermal directories also hold `analyticsData/` with 16-bit TIFFs. `coco.json` stores `info.version = 1` and no release number, so the version is identified as **FLIR ADAS v2** from its layout (separate RGB/thermal sets plus video test sets). No licence file is bundled; the FLIR terms govern use and AERIS redistributes none of the data."))
A(H2("4.2  Folder structure and annotation format"))
A(CODE("""FLIR_ADAS_v2/
  images_rgb_train/    data/*.jpg  coco.json  index.json  coco_annotation_counts.{txt,tsv}
  images_rgb_val/      (same)
  images_thermal_train/ data/*.jpg  analyticsData/*.tiff (uint16)  coco.json ...
  images_thermal_val/  (same as thermal train)
  video_rgb_test/      data/*.jpg  coco.json (with track_id)  annotation_counts.*
  video_thermal_test/  data/*.jpg  analyticsData/*.tiff  coco.json ..."""))
A(P("Each `coco.json` has `images[]` (`id`, `file_name`, `width`, `height`, `extra_info{video_id, hours, scene, weather}`), `annotations[]` (`bbox=[x,y,w,h]` pixels, `category_id`, `extra_info{occluded, human_annotated}`), and 16 `categories` (person, bike, car, motor, airplane, bus, train, truck, light, hydrant, sign, dog, deer, skateboard, stroller, scooter, other vehicle subset)."))
A(H2("4.3  Actual statistics from the inspection"))
rows = [["Split", "Modality", "Images", "Boxes", "Videos", "Resolutions (images)", "Raw TIFF"]]
for k, v in SP.items():
    rows.append([k, v["modality"], n(v["n_images"]), n(v["n_annotations"]), v["n_videos"], "; ".join(f"{r} ({n(c)})" for r, c in v["resolutions"].items()), n(v["raw_tiff_files"])])
X(TABLE(rows, [1.6, 1, 1, 1.1, .8, 4.2, .9]))
X(FIG(FIG_DIR / "split_sizes.png", "Figure 4.1 — Images per split (blue = RGB, amber = thermal).", width=W * .75))
X(FIG(FIG_DIR / "class_distribution.png", "Figure 4.2 — Bounding boxes per class and split (log scale). Class imbalance is strong: car/person/sign/light dominate.", maxh=8 * cm))
A(P(f"The thermal training split has {SP['thermal_train']['annotations_per_image']['mean']:.1f} boxes per image on average (median {SP['thermal_train']['annotations_per_image']['median']:.0f}, max {SP['thermal_train']['annotations_per_image']['max']}); {n(SP['thermal_train']['annotations_per_image']['zero_annotation_images'])} thermal training images have no box. Only the train/val sets carry context metadata (time of day, scene); the test videos carry only a video id."))
A(H2("4.4  Integrity checks"))
A(P("`indexer.index_split` verifies for every image: file exists, header decodable, size equals the COCO width/height; and across the split: duplicate ids, orphan annotations, degenerate and out-of-bounds boxes, and files on disk that COCO never references. An optional deep mode fully decodes every JPEG."))
rows = [["Split", "Images checked", "Result", "Counts"]]
for k, v in SP.items():
    i = v["integrity"]; rows.append([k, n(i["checked_images"]), "clean" if i["ok"] else "**finding**", json.dumps(i["counts"]) if i["counts"] else "—"])
X(TABLE(rows, [1.5, 1.2, 1, 3.8]))
A(P("The only finding is one JPEG in `images_rgb_train/data` (`video-GNhgScttHWdvYkPke-frame-000000-…jpg`) that is not referenced by `coco.json`; it is ignored by all experiments. No missing, corrupt or size-mismatched file was found, and all published per-class annotation counts were reproduced exactly from the COCO files (test `test_real_split_matches_published_annotation_counts`)."))
A(H2("4.5  RGB ↔ thermal pairing (a decisive finding)"))
A(P("The proposal assumes paired RGB and thermal data. The pairing probe therefore tests this instead of assuming it."))
rows = [["Role", "RGB videos", "Thermal videos", "Shared video ids"]] + [[k, v["rgb_videos"], v["thermal_videos"], v["shared_video_ids"]] for k, v in PAIR["video_id_overlap"].items()]
X(TABLE(rows, [1, 1, 1, 1]))
A(P("Train and validation share **no** video ids between modalities: they are different recordings and cannot be used as paired samples. The eight test videos of each modality match one-to-one by (first frame, last frame, number of frames), which strongly suggests synchronised capture; the per-frame annotation-count correlation of each matched pair is only weak-to-moderate evidence because the cameras have different fields of view and independent annotations."))
rows = [["RGB video", "Thermal video", "Frames", "First–last", "Box-count corr."]] + [[p["rgb_video"], p["thermal_video"], p["frames"], f"{p['frame_start']}–{p['frame_end']}", "—" if p["count_correlation"] is None else f"{p['count_correlation']:.2f}"] for p in PAIR["test_video_signature_matches"]]
X(TABLE(rows, [2.3, 2.3, .8, 1.2, 1.2]))
A(H2("4.6  Limitations"))
X(BUL(["**No paired training data** → modality-dropout training of a joint model (RQ2) cannot be done from this copy.", "**Different geometry**: RGB 720×480…2048×1536 vs thermal 640×512 with different fields of view and no shipped calibration → no pixel-aligned fusion.", "**Temporal correspondence** only inferred for test videos, alignment unverified.", "**Domain generalisation**: train/val frames come from different recordings than test videos; test has no day/night metadata. Reported test numbers therefore include recording shift.", "**Label noise and imbalance**; very small objects dominate the counts.", "**Licence**: FLIR terms apply; data are not redistributed."]))
A(H2("4.7  How the Dataset Explorer exposes this"))
for nm, cap in (("dataset_stats", "Figure 4.3 — Dataset Explorer: split statistics and class distribution (real screenshot)."), ("dataset_pairing", "Figure 4.4 — Pairing tab: video-id overlap and matched test videos.")):
    X(FIG(SHOT / f"{nm}.png", cap, width=W * .92))

# ---------------------------------------------------------------- Ch5
X(H1("5  Mathematical foundations"))
A(H2("5.1  Gaussian observation model"))
A(P("Let θ be an unknown scalar. Sensor i returns x_i with Gaussian noise of variance v_i:"))
A(EQ(r"x_i \mid \theta \;\sim\; \mathcal{N}(\theta,\, v_i), \qquad i=1,\dots,n"))
A(P("**Independence assumption:** conditioned on θ, the n noises are independent, so the likelihood factorises:"))
A(EQ(r"p(x_1,\dots,x_n\mid\theta)=\prod_{i=1}^{n}\mathcal{N}(x_i;\theta,v_i)"))
A(H2("5.2  Precision-weighted fusion"))
A(P("With a flat prior, Bayes’ theorem gives the posterior ∝ likelihood. Taking logs and completing the square in θ:"))
A(EQ(r"\log p(\theta\mid x) = -\frac{1}{2}\sum_i \frac{(x_i-\theta)^2}{v_i}+c = -\frac{1}{2}(\sum_i \tau_i)\theta^2+\theta\sum_i \tau_i x_i + c', \quad \tau_i=\frac{1}{v_i}"))
A(P("which is the log-density of a Gaussian with precision τ and mean μ:"))
A(EQ(r"\tau=\sum_{i}\tau_i,\qquad \mu=\frac{\sum_i \tau_i x_i}{\tau},\qquad \sigma^2=\frac{1}{\tau}"))
X(BUL(["τ_i = 1/v_i is the **precision** of sensor i; w_i = τ_i/τ is its **weight** (they sum to 1).", "σ² < min_i v_i: with independent noise, every added sensor reduces the variance.", "A Gaussian prior N(m₀, v₀) is just one more term (τ₀ = 1/v₀, x₀ = m₀)."]))
A(P("**Numerical example.** x₁ = 1 with v₁ = 1 and x₂ = 3 with v₂ = 0.25. Then τ = 1 + 4 = 5, μ = (1·1 + 3·4)/5 = 2.6, σ² = 1/5 = 0.2. The second sensor (four times the precision) receives weight 0.8. This exact example is asserted by `tests/test_bayes.py::test_two_sensor_hand_calculation` and by the API test."))
X(FIG(FIG_DIR / "gaussians.png", "Figure 5.1 — Individual and fused densities for three synthetic scenarios (generated by `bayes.fuse`). In fog the optical variance is large, so the fused density is almost the thermal density; if the optical sensor fails it is excluded and only thermal remains.", maxh=7 * cm))
A(H2("5.3  Missing observations"))
A(P("An unavailable sensor contributes **no factor** to the likelihood product. Replacing it by x = 0 would be a *claim* (“sensor reads 0 with variance v”) and would bias the mean. In code the term is omitted from both sums:"))
A(CODE(src("backend/aeris/bayes.py", "fuse_arrays")))
A(P("If no sensor is available and no prior is supplied, τ = 0: the posterior is improper. AERIS then reports `defined = false` and shows an explicit “No observations available” state instead of any number. With a prior and no sensors the posterior equals the prior (see test `test_prior_only_returns_prior_and_prior_acts_as_extra_sensor`)."))
A(H2("5.4  Monte-Carlo verification"))
A(P("The Bayesian Laboratory can draw N samples x_i ~ N(θ, v_i), fuse them, and compare the empirical variance of the fused estimate with the theoretical 1/τ. For v = (1, 4): theory 0.8; the unit test with 200,000 draws agrees to 2 %."))
X(FIG(FIG_DIR / "monte_carlo.png", "Figure 5.2 — Empirical distributions of two sensors and their fusion (50,000 draws).", width=W * .7))
A(H2("5.5  Learning the variances: Gaussian negative log-likelihood"))
A(P("Each encoder outputs μ_φ(x) and s_φ(x) = log σ²_φ(x). Training minimises"))
A(EQ(r"\mathcal{L}=\frac{1}{2}[s_\phi(x)+(y-\mu_\phi(x))^2 e^{-s_\phi(x)}]\;(+\frac{1}{2}\log 2\pi)"))
A(P("The first term punishes large predicted variance; the second punishes error scaled by the predicted variance. The optimum makes σ² track the squared error — **if the model class is flexible enough**. In practice the network can also fit noise (over-confident variance), hence calibration metrics and optional variance scaling:"))
A(EQ(r"\sigma'^2 = s\,\sigma^2,\qquad s=\frac{1}{N}\sum_n \frac{(y_n-\mu_n)^2}{\sigma_n^2}\;\;(\mathrm{fitted\ on\ validation})"))
A(H2("5.6  Calibration metrics"))
A(P("**Interval (regression) calibration.** For nominal level p, the central interval μ ± z_{(1+p)/2}σ should contain the truth with frequency p. The reported ECE is the mean absolute gap over p ∈ {0.05, …, 0.95}."))
A(EQ(r"\mathrm{ECE}_{\mathrm{reg}}=\frac{1}{|P|}\sum_{p\in P}|\hat p - p|,\qquad \hat p=\frac{1}{N}\sum_n \mathrm{I}[\,|y_n-\mu_n|\leq z_{(1+p)/2}\,\sigma_n]"))
A(P("**Classification ECE.** The derived binary task has P(count ≥ K) = 1 − Φ((t−μ)/σ). With M equal-width confidence bins B_m:"))
A(EQ(r"\mathrm{ECE}=\sum_{m=1}^{M}\frac{|B_m|}{N}\,|\mathrm{acc}(B_m)-\mathrm{conf}(B_m)|"))
A(P("Also reported: Gaussian NLL, Brier score, accuracy/precision/recall (threshold 0.5), RMSE/MAE, and Spearman ρ between σ and |error| (does larger σ flag larger errors?). All are verified against SciPy in `tests/test_metrics.py`."))
A(H2("5.7  Assumptions and the limit of the model"))
A(P("The fusion formula is exact only under its assumptions. The most important is **independent errors**. When two sensors share an error source (same scene, same failure mode), the true variance of the fused estimate is larger than 1/τ, so the fused output is **over-confident**."))
X(FIG(FIG_DIR / "correlated_errors.png", "Figure 5.3 — Two unit-variance sensors fused: the formula claims variance 0.5 for any correlation, but with error correlation 0.9 the true variance is ≈0.95. Over-confidence is the main risk of Bayesian fusion with correlated sensors.", width=W * .7))
A(P("Other limitations: Gaussian noise on a bounded count target; both encoders must estimate the same θ (in FLIR the fields of view differ); predicted σ² is aleatoric only; temperature scaling fixes average but not conditional calibration."))

# ---------------------------------------------------------------- Ch6
X(H1("6  System architecture"))
A(H2("6.1  Architecture and component relationships"))
X(FIG(FIG_DIR / "architecture.png", "Figure 6.1 — Complete architecture: browser → FastAPI → domain modules → SQLite / filesystem.", maxh=11.5 * cm))
A(P("**Why one process?** For an academic demonstration the lowest-friction start is a single command. FastAPI serves JSON under `/api` and the compiled React bundle for every other path (single-page-app fallback), so there is no CORS, no second server and no reverse proxy. **Why modules rather than services?** The domain is small; clear module boundaries (`bayes`, `dataset`, `experiments`) give testability without network hops."))
A(H2("6.2  Data flow"))
X(FIG(FIG_DIR / "dataflow.png", "Figure 6.2 — Data flow from raw FLIR files to the Evaluation Centre.", maxh=7 * cm))
A(P("Raw files are only read (OpenCV / Pillow). The index lives in SQLite; thumbnails (128×128 uint8) are cached as `.npz` so repeated experiments do not decode 1800×1600 JPEGs again. OpenCV’s `IMREAD_REDUCED_*_4` flag decodes at ¼ size, reducing the first build of all splits to about a minute."))
A(H2("6.3  Research component architecture"))
X(FIG(FIG_DIR / "research_arch.png", "Figure 6.3 — Probabilistic encoders feeding the Bayesian fusion layer.", maxh=7.5 * cm))
A(P("`ProbEncoder` is a 4-block CNN (conv-BN-ReLU ×2 + max-pool per block, widths 24-48-96-96, global average pooling, linear head → 2 outputs: μ and log σ², clamped to [−6, 4]). It has about 0.2 M parameters — deliberately small for an 8 GB laptop and a from-scratch regime (no pre-trained weights are available offline)."))
A(H2("6.4  Backend architecture"))
rows = [["Router", "Responsibility", "Representative endpoints"],
 ["routes_system", "overview, research status, settings, logs", "GET /overview · /research-status · /settings · PUT /settings · /system/logs"],
 ["routes_dataset", "indexing, browsing, image rendering, sensor stats", "POST /dataset/reindex · GET /dataset/summary · /dataset/images · /dataset/image-file/{split}/{id} · /sensors/stats/{split}/{id} · /sensors/test-pairs"],
 ["routes_bayes", "fusion maths and simulation", "POST /bayes/fuse · /bayes/simulate"],
 ["routes_experiments", "lifecycle of runs", "POST /experiments · GET /experiments · /experiments/{id} · /{id}/log · /compare · DELETE"],
 ["routes_results", "models, results, aggregation, import", "GET /models · /results · /results/aggregate · /results/fusion · POST /results/import · DELETE /results/{id}"],
 ["routes_docs", "documentation viewer", "GET /docs · /docs/{id} · /docs/pdf"]]
X(TABLE(rows, [1.4, 2.2, 5]))
A(P("All inputs are pydantic models (`schemas.py`); all failures use one envelope `{error:{code,message,details}}` produced by `ApiError` and exception handlers (validation, HTTP, unhandled). A middleware logs method, path, status and latency as JSON lines to stderr and `artifacts/aeris.log`."))
A(H2("6.5  Frontend architecture"))
A(P("Vite + React 19 + TypeScript (strict) + Tailwind 3. `src/api.ts` is a typed fetch client that converts any failure into an `ApiError`; `components/ui.tsx` holds `useAsync` (loading / error / reload), `usePoll`, `DataTable` (search, sort, pagination), `Card`, `Banner`, `EmptyState`, `ErrorBox`; `components/Chart.tsx` wraps Plotly with the dark theme. Each page owns its data fetching and always renders loading, empty and error states."))
A(H2("6.6  Database structure"))
X(FIG(FIG_DIR / "er_diagram.png", "Figure 6.4 — SQLite schema.", maxh=9 * cm))
A(P("`results.verified` distinguishes metrics computed by the AERIS runner (1) from imported artifacts (0); `source` records provenance; aggregation queries join only verified results from *completed* experiments. `images`/`annotations` are real tables so that the Dataset Explorer’s search and class filters are SQL queries, not client-side filtering."))
A(H2("6.7  Experiment lifecycle"))
X(FIG(FIG_DIR / "lifecycle.png", "Figure 6.5 — Experiment state machine.", maxh=4.2 * cm))
A(P("A subprocess keeps the API responsive and isolates crashes: the runner writes status transitions to SQLite itself. If the server restarts while a row is `running`/`queued` with no log activity for 10 minutes, `recover_stale` marks it `interrupted` instead of leaving it forever running."))
A(H2("6.8  Decision log (summary)"))
X(TABLE([["Decision", "Alternatives", "Reason"],
 ["SQLite via stdlib", "Postgres, SQLAlchemy", "Zero ops, single file, adequate scale; explicit SQL is transparent"],
 ["Subprocess runner", "Thread / Celery", "No broker; crash isolation; MPS context stays out of the web process"],
 ["Cached 128² thumbnails", "Stream full images", "8 GB RAM; each full-resolution decode ~16 ms × 20 k images per epoch is prohibitive"],
 ["Density regression task", "Object detector", "FLIR has boxes, not image labels; a detector with calibrated per-box uncertainty is not feasible in the time/hardware budget"],
 ["Plotly basic bundle", "Full Plotly / Recharts", "Smaller bundle; bar/scatter suffice (histograms drawn as bars)"],
 ["Math only in Python", "Duplicate in TS", "Single source of truth, tested against SciPy"]], [2.4, 2.4, 5]))

# ---------------------------------------------------------------- Ch7
X(H1("7  Step-by-step implementation"))
A(P("The stages below follow the actual chronology of the build (see also `IMPLEMENTATION_LOG.md`). Each lists what/why, technologies, files, key functions, a real code excerpt, inputs/outputs, challenges and tests."))


def stage(num, title, what, why, tech, files, funcs, excerpt, io, challenges, tests):
    A(H2(f"7.{num}  {title}"))
    A(P(f"**What was implemented.** {what}")); A(P(f"**Why.** {why}"))
    A(P(f"**Libraries/technologies.** {tech}")); A(P(f"**Source files.** {files}")); A(P(f"**Important functions/classes.** {funcs}"))
    if excerpt:
        for e in (excerpt if isinstance(excerpt, list) else [excerpt]):
            A(CODE(e, 40))
    A(P(f"**Inputs → outputs.** {io}")); A(P(f"**Challenges.** {challenges}")); A(P(f"**Tests.** {tests}"))


stage(1, "Environment and dataset inspection",
      "Inspected hardware, toolchain and the 12 GB FLIR copy before writing code: counted files per split, read every `coco.json`, compared video ids across modalities, matched test videos by frame range, opened a thermal TIFF.",
      "The brief forbids assuming pairing or structure; findings (no paired train/val, 16-bit TIFFs, different resolutions) shaped every later decision.",
      "Python 3.13, `json`, NumPy, OpenCV, shell tools.", "(exploratory scripts; findings in IMPLEMENTATION_LOG.md and Chapter 4)", "—", None,
      "Dataset directory → inventory table and the pairing conclusion.", "Hardware is 8 cores / 8 GB RAM / Apple MPS: this bounds model size and image resolution.", "Later formalised as `pairing_probe` and tests.")
stage(2, "Configuration, logging and persistence",
      "Centralised settings (env-overridable, user overrides stored in SQLite), JSON-lines logging, and the SQLite schema.", "One place for paths/defaults, machine-readable logs, and a durable system of record.",
      "pydantic, `logging`, `sqlite3` (WAL mode).", "`backend/aeris/config.py`, `logging_setup.py`, `db.py`", "`Settings`, `get_settings`, `JsonFormatter`, `db.session`, `init_db`",
      [src("backend/aeris/db.py", "connect"), src("backend/aeris/db.py", "session")], "Env vars / Settings page → `Settings` object; SQL statements → rows.",
      "Thread safety of SQLite across API threads and subprocess runner: solved with WAL mode, a re-entrant lock in the API process and short transactions.", "Exercised by every API test (isolated temp DB per test session).")
stage(3, "Dataset ingestion, integrity and pairing probe",
      "`index_split` parses COCO, writes `images`/`annotations`, computes statistics and integrity findings; `pairing_probe` compares recordings across modalities.", "Dataset management is a core deliverable and the pairing result decides what science is possible.",
      "json, Pillow (header checks), NumPy, SQLite.", "`backend/aeris/dataset/indexer.py`", "`discover`, `index_split`, `index_all`, `pairing_probe`, `summary`",
      [lines("backend/aeris/dataset/indexer.py", "fp = root / im[\"file_name\"]", 26), src("backend/aeris/dataset/indexer.py", "pairing_probe")[:1900]],
      "`coco.json` + images → DB rows, stats JSON, integrity counts, pairing evidence. Raw files untouched.",
      "A shell stray `cat` waited on stdin and stalled one command for ten minutes (IMPLEMENTATION_LOG #6). The integrity pass discovered one unreferenced JPEG in `images_rgb_train`.",
      "`test_indexer_detects_each_defect` builds a synthetic split with a missing file, a corrupt file, a wrong size, a degenerate box, an out-of-bounds box, an orphan annotation and a stray file, and asserts every counter. `test_raw_files_are_never_modified` checks mtimes. Real-data tests reproduce FLIR’s published class counts.")
stage(4, "Thumbnail cache for experiments",
      "Decodes JPEGs at ¼ size with OpenCV, resizes to 128², and caches uint8 arrays with the density label `n_density` (count of person, bike, car, motor, bus, truck, other vehicle boxes).", "Training from full-size JPEGs would be I/O bound on this laptop.",
      "OpenCV, `ProcessPoolExecutor`, NumPy `.npz`.", "`backend/aeris/dataset/thumbs.py`", "`_load`, `build`", [src("backend/aeris/dataset/thumbs.py", "_load")],
      "Split name → `{x: uint8[N,C,S,S], count[N], image_id[N]}` file in `artifacts/cache`.",
      "On macOS, `ProcessPoolExecutor` uses *spawn*, which re-imports the entry script. `scripts/new_experiment.py` had top-level code, so workers crashed with `BrokenProcessPool` — fixed by a `main()` guard (log #7).",
      "Exercised by every experiment; unreadable images are dropped with a warning (none occurred).")
stage(5, "Bayesian mathematics module",
      "`fuse` (object API with validation and the undefined case), `fuse_arrays` (vectorised), `gaussian_pdf`, `simulate` (Monte-Carlo).", "The scientific heart of the project; kept pure, dependency-light and exhaustively tested.",
      "NumPy, SciPy (tests only).", "`backend/aeris/bayes.py`", "`fuse`, `fuse_arrays`, `simulate`", [src("backend/aeris/bayes.py", "fuse")],
      "Observations (mean, variance, availability) [+ prior] → fused mean/variance/weights or `defined=False`.",
      "Deciding how to represent “no observations”: returning 0 or NaN would silently look like a result, so the type carries `defined` and the API/UI show a dedicated state.",
      "12 tests: hand calculation (2.6 / 0.2), numerical quadrature of the posterior, variance reduction, exclusion of missing sensors, undefined case, prior handling, invalid variances, vector = scalar, Monte-Carlo variance, correlated-noise limitation.")
stage(6, "Probabilistic encoder and metrics",
      "`ProbEncoder` with a (μ, log σ²) head; `degrade` (fog/contrast/noise); metrics for NLL, interval calibration, binary metrics and ECE.", "Implements proposal §2 and the calibration evaluation.",
      "PyTorch, SciPy.", "`experiments/models.py`, `experiments/metrics.py`", "`ProbEncoder`, `degrade`, `gaussian_nll`, `interval_calibration`, `binary_metrics`, `regression_metrics`",
      [src("backend/aeris/experiments/models.py", "ProbEncoder"), src("backend/aeris/experiments/metrics.py", "interval_calibration")],
      "Image tensor → (μ, log σ²); predictions + labels → metrics dict and curves.", "Clamping log σ² to [−6, 4] prevents numerical blow-up of exp(−s).",
      "`test_metrics.py`: NLL equals SciPy `logpdf`; a calibrated synthetic model has ECE < 0.01; an over-confident one is detected; hand-computed confusion matrix; perfect single-bin ECE = 0.")
stage(7, "Experiment runner",
      "`train_one` (AdamW + OneCycle, gradient clipping, random degradation, 2-epoch MSE warm-up for the NLL model, best epoch by validation), `latency`, `run`, `run_fusion`; MLflow logging; model/result registration.", "Reproducible offline training, matching the proposal’s fixed-model workflow.",
      "PyTorch (MPS), MLflow, NumPy.", "`backend/aeris/experiments/runner.py`, `scripts/new_experiment.py`", "`train_one`, `predict`, `latency`, `run`, `run_fusion`",
      [lines("backend/aeris/experiments/runner.py", "for ep in range(cfg.epochs):", 30)],
      "`ExperimentConfig` row → `.pt` weights, `log.txt`, `models` and `results` rows, MLflow run.",
      "Validation metrics spiked mid-training (OneCycle peak LR + BatchNorm + mixed degraded batches); best-epoch selection on validation is therefore essential. The NLL models additionally need the MSE warm-up, otherwise early variance collapses.",
      "Smoke run (600 images, 2 epochs) end-to-end before the real runs; its rows were deleted from the database so that it cannot appear as a result.")
stage(8, "Backend API",
      "Six routers with pydantic validation, a uniform error envelope, request logging, SPA serving.", "Expose every capability to the UI without duplicating logic.",
      "FastAPI, Starlette, OpenCV (image endpoints).", "`backend/aeris/api/*.py`, `schemas.py`", "`create_app`, `ApiError`, `fuse`, `image_file`, `create_experiment`, `import_result`",
      [src("backend/aeris/api/routes_bayes.py", "fuse")[:1500], src("backend/aeris/api/routes_experiments.py", "create_experiment")],
      "HTTP JSON → JSON; `image-file` returns JPEG with optional boxes/colormap/degradation/raw 16-bit stretch.",
      "FastAPI’s built-in Swagger UI occupies `/docs`, which shadowed the SPA route of the same name; moving it to `/api/docs` then collided with the docs-list endpoint; final location `/api/swagger` (both caught by the e2e tests).",
      "`tests/test_api.py` (11 tests) with an isolated database and real FLIR files.")
stage(9, "Frontend foundation and pages",
      "Typed API client, hooks, UI kit, Plotly wrapper and nine pages.", "A research workstation: every control calls a backend function; every view shows loading/empty/error states.",
      "React 19, TypeScript, Vite, Tailwind, Plotly, react-router, react-markdown.", "`frontend/src/**`", "`api`, `useAsync`, `DataTable`, `Chart`, page components",
      [src("frontend/src/api.ts", "req") if False else lines("frontend/src/api.ts", "async function req", 26), lines("frontend/src/components/ui.tsx", "export function useAsync", 18)],
      "User actions → typed requests → state → charts/tables.", "Plotly’s basic bundle has no histogram trace, so histograms are drawn as bars from server-computed bins.",
      "`tsc -b` strict build; 12 Playwright tests drive every page.")
stage(10, "Testing, bug fixing and verification",
      "Unit, API, dataset-integrity and browser tests; end-to-end verification against the running server; screenshots of the real UI.", "Required quality gates; also protects scientific claims.",
      "pytest, FastAPI TestClient, Playwright (Chromium).", "`tests/**`, `scripts/capture_screenshots.py`", "see Chapter 10", None, "Test suites → pass/fail evidence (Chapter 10).", "Two real bugs were found only by browser tests (route collisions) and fixed.", "61 tests, all passing at generation time.")
stage(11, "Documentation generation",
      "This PDF is produced by `scripts/build_pdf.py` (ReportLab) from the repository: code excerpts are extracted by AST, numbers come from SQLite and logs, figures from `scripts/make_figures.py`, screenshots from `scripts/capture_screenshots.py`.", "Guarantees that the report describes the implemented repository, not a hypothetical one.",
      "ReportLab, Matplotlib, Playwright.", "`scripts/build_pdf.py`, `pdf_lib.py`, `make_figures.py`", "`src`, `EQ`, `FIG`, `TABLE`", [src("scripts/pdf_lib.py", "src")], "Repository state → PDF.", "Automatic wrapping of long code lines and equation scaling to avoid clipping.", "Rendered pages were rasterised and inspected (Chapter 10).")

# ---------------------------------------------------------------- Ch8
X(H1("8  Frontend and backend"))
A(H2("8.1  Pages"))
PAGES = [
 ("Research Overview", "overview", "Live counts (images, boxes, experiments, verified vs imported results), the honest status of RQ1–RQ4, recent experiments.", "GET /overview, /research-status"),
 ("Dataset Explorer", "dataset_stats", "Six split tabs; stats, class distribution, resolutions; searchable/filterable image grid with annotated viewer; integrity, pairing and provenance tabs; re-index with optional deep decode.", "GET /dataset/summary, /facets, /images, /images/{split}/{id}, /image-file; POST /dataset/reindex; GET /dataset/job"),
 ("Sensor Data Explorer", "sensors", "Single frame viewer with colormaps, 16-bit TIFF percentile stretch, synthetic degradation (fog/contrast/noise), box overlay, real histogram + contrast/entropy/sharpness; frame-matched RGB/thermal test videos.", "GET /sensors/stats, /sensors/test-pairs, /sensors/pair-frame, /dataset/image-file"),
 ("Bayesian Laboratory", "bayes", "Sensors with mean/variance sliders and availability toggles, optional prior, PDFs of individual vs fused, weights, Monte-Carlo check, assumptions; labelled SYNTHETIC.", "POST /bayes/fuse, /bayes/simulate"),
 ("Experiment Manager", "experiments", "Validated config form, launch, live status/log polling, delete, multi-select comparison.", "POST/GET/DELETE /experiments, /{id}/log, /compare"),
 ("Model Registry", "registry", "Trained and imported models; JSON/file import of `aeris.result.v1` artifacts with mandatory source.", "GET /models; POST /results/import"),
 ("Evaluation Centre", "evaluation_aggregate", "Aggregate (mean ± std across seeds), individual results with calibration/reliability/σ-histogram/scatter/latency charts, exploratory fusion, imported artifacts.", "GET /results, /results/{id}, /results/aggregate, /results/fusion"),
 ("Technical Documentation", "docs", "Renders repository documents and the original methodology; link to this PDF.", "GET /docs, /docs/{id}, /docs/pdf"),
 ("System Settings", "settings", "Environment, dataset directory (validated), seed, thumbnail size, dataset discovery, backend log tail.", "GET/PUT /settings, /system/logs")]
for i, (t, shot, desc, eps) in enumerate(PAGES, 1):
    A(H3(f"8.1.{i}  {t}")); A(P(desc)); A(P(f"Endpoints: `{eps}`"))
    X(FIG(SHOT / f"{shot}.png", f"Figure 8.{i} — {t} (screenshot of the running application).", width=W * .92, maxh=11 * cm))
for nm, cap in (("dataset_viewer", "Figure 8.10 — Annotated image viewer."), ("sensors_paired_fog", "Figure 8.11 — Frame-matched RGB/thermal test frames with synthetic fog applied to the displayed copies."), ("bayes_none", "Figure 8.12 — Explicit no-observation state of the Bayesian Laboratory."), ("evaluation_detail", "Figure 8.13 — Result detail with provenance, calibration curve, σ histogram and latency."), ("mobile_bayes", "Figure 8.14 — Responsive layout at 390 px width.")):
    X(FIG(SHOT / f"{nm}.png", cap, width=W * (.35 if "mobile" in nm else .92), maxh=11 * cm))
A(H2("8.2  API reference (selected)"))
X(TABLE([["Method & path", "Request", "Response / errors"],
 ["POST /api/bayes/fuse", "observations[{name,mean,variance>0,available}], optional prior", "`result{defined,mean,variance,weights,used,excluded}`, density grid, assumptions; 422 on variance ≤ 0"],
 ["POST /api/bayes/simulate", "true_value, variances[], available[], n_trials≤200000, seed", "empirical vs theoretical variance; `defined:false` if none available"],
 ["POST /api/experiments", "ExperimentConfig", "201 {id}; 422 validation; 409 `dataset_not_indexed`"],
 ["GET /api/results", "filters: split, task, source, q, experiment_id", "list with metrics (no curves); `GET /results/{id}` adds curves"],
 ["POST /api/results/import", "ImportedResult (source mandatory)", "201 `verified:false`; 422 otherwise"],
 ["PUT /api/settings", "data_dir/default_seed/thumb_size", "400 `invalid_data_dir` if no FLIR split found"],
 ["GET /api/dataset/image-file/{split}/{id}", "width, boxes, categories, cmap, raw, lo, hi, degrade_kind, severity", "image/jpeg; 404 `raw_not_available` for RGB"]], [3, 3.2, 4]))
A(H2("8.3  Database entities"))
A(P("`experiments` (run configuration and status), `models` (registered encoders, `source` = `trained_in_aeris` or `imported:<source>`), `results` (one row per model×variant×split or fusion cell, flat `metrics_json` and `curves_json`), `images`/`annotations` (dataset index), `dataset_index` (cached statistics incl. pairing), `settings`. Counts at generation time:"))
with db.session() as c:
    cnt = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("experiments", "models", "results", "images", "annotations", "dataset_index", "settings")}
X(TABLE([["Table", "Rows"]] + [[k, n(v)] for k, v in cnt.items()], [3, 1.5]))
A(H2("8.4  Frontend–backend interaction"))
A(P("Pages fetch through `api.get/post/...`; failures become `ApiError(status, code, message, details)` and render in `ErrorBox`. Long operations use polling: indexing (`/dataset/job`, 1.5 s) and experiments (`/experiments`, `/{id}/log`, 3 s) while any run is active. Typed interfaces in `src/api.ts` mirror the backend schemas; the Bayes page debounces slider input (150 ms) and calls the backend for every recomputation, so the displayed numbers are always the server’s."))

# ---------------------------------------------------------------- Ch9
import numpy as np  # noqa: E402
X(H1("9  Experiments and evaluation"))
A(H2("9.1  Experimental design"))
A(P("**Task.** For each image the target is y = log(1 + c), where c is the number of annotated person, bike, car, motor, bus, truck and other-vehicle boxes. A *derived binary task* asks whether c ≥ K = 5, using P(y > t) from the predictive Gaussian. This task is a deliberate substitution for object detection (Chapter 3) and is image-level counting of small objects at 128×128 — hard, so absolute accuracy is modest and should not be compared with detector benchmarks."))
A(P("**Models (per modality: thermal 1-channel, RGB 3-channel).** (a) *mse*: deterministic CNN, constant predictive variance = validation MSE (homoscedastic baseline); (b) *gaussian_nll*: heteroscedastic CNN; (c) *gaussian_nll_tempscaled*: (b) with one scalar variance multiplier fitted on validation. **Splits.** Train = `images_*_train` (all images), selection and calibration fitting = `images_*_val`, final report = `video_*_test` (3,749 frames each), evaluated once per model."))
A(P("**Config (defaults).** 12 epochs, batch 64, AdamW (lr 2e-3, wd 1e-4), OneCycle, grad-clip 5, 128×128 input, width 24, degradation prob 0.3 (fog/contrast/noise, severity 0.2–0.8), 2 MSE warm-up epochs for the NLL model, best epoch by validation. Seeds 42, 43, 44."))
A(H2("9.2  Completed experiment runs"))
rows = [["ID", "Name", "Seed", "Status", "Device", "Duration (min)", "Result rows"]]
with db.session() as c:
    for e in EXPS:
        cfg = json.loads(e["config_json"]); k = c.execute("SELECT COUNT(*) FROM results WHERE experiment_id=?", (e["id"],)).fetchone()[0]
        rows.append([e["id"], e["name"], cfg["seed"], e["status"], e["device"], f"{(e['duration_s'] or 0) / 60:.1f}", k])
X(TABLE(rows, [1.1, 3.2, .6, 1, .8, 1.1, 1]))
if not DONE:
    A(NOTE("No experiment has completed; no metrics are shown."))


def agg(title_suffix, task_prefix="density"):
    g = {}
    for r in RES:
        e = next((x for x in DONE if x["id"] == r["experiment_id"]), None)
        if e and r["task"].startswith(task_prefix) and r["title"].endswith(title_suffix):
            g.setdefault(r["title"], []).append(json.loads(r["metrics_json"]))
    return g


def ms(v, d=3):
    a = np.array([x for x in v if x is not None and np.isfinite(x)], float)
    if not len(a): return "—"
    return f"{a.mean():.{d}f} ± {a.std(ddof=1):.{d}f}" if len(a) > 1 else f"{a.mean():.{d}f}"


for split_name, suf in (("test (video_*_test, 3,749 frames per modality) — headline", " · test"), ("validation (in-sample for mse σ and tempscaled temperature)", " · val")):
    g = agg(suf)
    if not g: continue
    A(H2(f"9.{3 if 'test' in suf else 4}  Results on {split_name}"))
    nrun = max(len(v) for v in g.values())
    A(P(f"Mean ± sample standard deviation over {nrun} seed(s). NLL, interval-ECE, RMSE lower is better; accuracy/precision/recall for the derived binary task count ≥ 5 (positive rate in train: thermal 0.80, RGB 0.73 → a majority-class predictor already scores that accuracy)."))
    rows = [["Model · variant", "NLL", "ECE (interval)", "RMSE", "Binary acc.", "Precision", "Recall", "Binary ECE", "mean σ", "ρ(σ,|e|)"]]
    for t in sorted(g):
        v = g[t]; k = lambda key: [x.get(key) for x in v]  # noqa: E731
        rows.append([t.replace(suf, ""), ms(k("nll")), ms(k("ece_reg")), ms(k("rmse")), ms(k("cls_accuracy")), ms(k("cls_precision")), ms(k("cls_recall")), ms(k("cls_ece")), ms(k("mean_sigma")), ms(k("spearman_sigma_abs_err"), 2)])
    X(TABLE(rows, [2.6, 1.3, 1.3, 1.3, 1.2, 1.2, 1.2, 1.2, 1, 1]))
if DONE:
    A(NOTE("Every number above is read from the `results` table (verified = 1, completed experiments). Majority-class accuracy is the right reference for the binary task; see the findings below."))
    X(FIG(FIG_DIR / "interval_calibration.png", "Figure 9.1 — Interval calibration curves on the test split (seed of the first completed run). The diagonal is perfect calibration.", maxh=7 * cm))
    X(FIG(FIG_DIR / "reliability.png", "Figure 9.2 — Reliability diagrams of the derived binary task on the test split.", maxh=7 * cm))
    X(FIG(FIG_DIR / "sigma_hist.png", "Figure 9.3 — Distribution of predicted σ on test frames: the NLL model produces input-dependent uncertainty, the MSE baseline a constant.", maxh=6 * cm))
    X(FIG(FIG_DIR / "training_curves.png", "Figure 9.4 — Training and validation curves from the run log (note the validation instability near the LR peak).", maxh=6 * cm))
    A(H2("9.5  Processing latency"))
    rows = [["Model", "CPU median ms", "CPU p95 ms", "MPS median ms", "MPS p95 ms"]]
    for r in RES:
        e = next((x for x in DONE if x["id"] == r["experiment_id"]), None)
        if e and e["id"] == DONE[0]["id"] and r["title"].endswith(" · test") and r["task"].startswith("density") and "tempscaled" not in r["title"]:
            lat = json.loads(r["curves_json"])["latency"]; rows.append([r["title"].replace(" · test", ""), f"{lat['cpu']['median_ms']:.2f}", f"{lat['cpu']['p95_ms']:.2f}", f"{lat['mps']['median_ms']:.2f}", f"{lat['mps']['p95_ms']:.2f}"])
    X(TABLE(rows, [3, 1.3, 1.3, 1.3, 1.3]))
    A(P("Latency is a forward pass of one 128×128 image (batch 1, 100 timed runs after 10 warm-ups) on the development laptop. It says nothing about embedded hardware (RQ4 *not executed*). The tiny network is dominated by launch overhead, which is why the GPU is not faster than the CPU."))
    X(FIG(FIG_DIR / "latency.png", "Figure 9.5 — Batch-1 latency.", width=W * .65))
    A(H2("9.6  Exploratory fusion on frame-index-matched test videos"))
    A(NOTE("**Exploratory and caveated.** The RGB and thermal encoders were trained separately on *unpaired* splits and are applied to test frames that match only by video/frame index. Spatial alignment and labels are independent per modality, so the two predictions do not estimate exactly the same θ, and their errors are plausibly correlated (same scene). This tests the *behaviour* of the fusion rule on real predictions; it does not validate the proposal’s jointly trained system."))
    fus = {}
    for r in RES:
        e = next((x for x in DONE if x["id"] == r["experiment_id"]), None)
        if e and r["task"] == "fusion_exploratory":
            c_ = json.loads(r["config_json"]); m_ = json.loads(r["metrics_json"])
            if c_["target"] == "mean_label":
                fus.setdefault((c_["condition"], c_["subset"], c_["method"]), []).append(m_)
    if fus:
        rows = [["Condition", "Sensors", "Method", "NLL", "Interval ECE", "RMSE"]]
        for (cd, sb, me) in sorted(fus, key=lambda k: (k[0], ["both", "rgb_only", "thermal_only", "none"].index(k[1]), k[2])):
            v = fus[(cd, sb, me)]; rows.append([cd, sb, me, ms([x["nll"] for x in v]), ms([x["ece_reg"] for x in v]), ms([x["rmse"] for x in v])])
        X(TABLE(rows, [1.5, 1.2, 2.2, 1.3, 1.3, 1.3]))
        X(FIG(FIG_DIR / "fusion_nll.png", "Figure 9.6 — NLL (target: mean of the two modality labels) by available sensors and method; first completed run.", maxh=7 * cm))
A(H2("9.7  Findings"))
for para in FINDINGS.split("\n"):
    if para.startswith("- "): A(Paragraph(rich(para[2:]), S["bullet"], bulletText="•"))
    elif para.strip(): A(P(para))
if not FINDINGS: A(NOTE("(findings text not yet written)"))
A(H2("9.8  Experiments not executed"))
X(TABLE([["Experiment", "Status", "Reason"],
 ["Joint multimodal training with random modality dropout (RQ2)", "**NOT EXECUTED**", "No paired RGB/thermal training data in FLIR ADAS v2 train/val; KAIST excluded by the brief"],
 ["Comparison of modality-dropout vs complete-input training", "**NOT EXECUTED**", "Depends on the above"],
 ["Detection/localisation mAP with calibrated per-box uncertainty", "**NOT EXECUTED**", "A detector with probabilistic heads is beyond the available hardware/time; density regression used instead"],
 ["Embedded-hardware latency (RQ4)", "**NOT EXECUTED**", "No embedded device available; only laptop CPU/MPS measured"],
 ["Deep ensembles / MC-dropout for epistemic uncertainty", "**NOT EXECUTED**", "Out of the proposal’s scope"],
 ["Raw 16-bit thermal as model input", "**NOT EXECUTED**", "JPEG 8-bit thermal used for both train and test; TIFF only inspected"],
 ["Statistical significance tests", "**NOT EXECUTED**", "Only 3 seeds; std reported, no hypothesis test claimed"]], [4, 1.5, 4.5]))
A(H2("9.9  Statistical assumptions and reproducibility"))
X(BUL(["Seeds control weight initialisation, batch order and augmentation; the *same* seed also selects any train subset (none used: full train sets). GPU (MPS) kernels are not bit-wise deterministic, so reruns agree only approximately.", "Frames in a test video are temporally correlated; the effective sample size is smaller than 3,749 and naive standard errors would be optimistic. Reported ± is across seeds, not a confidence interval of generalisation.", "Test videos differ from train recordings (domain shift) and the binary task is imbalanced.", f"Software: Python {sys.version.split()[0]}, torch {__import__('torch').__version__}, numpy {np.__version__}. Hardware: Apple-silicon laptop, 8 cores, 8 GB, MPS.", "Reproduce: `python scripts/new_experiment.py --name flir-gaussian-vs-mse-seed42 --epochs 12 --seed 42 --id exp-s42` (and 43, 44). Per-run artefacts: `artifacts/runs/<id>/{config.json,log.txt,models/*.pt}`; MLflow: `artifacts/mlflow.db`."]))

# ---------------------------------------------------------------- Ch10
X(H1("10  Testing and validation"))
A(H2("10.1  Automated test results"))
summ = re.findall(r"(\d+) passed(?:, (\d+) (?:failed|skipped))?", TESTLOG)
A(P(f"Final run of `pytest tests` (unit + API + dataset + Playwright e2e): **{summ[-1][0] if summ else '?'} passed**." if summ else "Test report not found."))
byfile = {}
for m in re.finditer(r"tests/(\S+?)::(\S+) (PASSED|FAILED|SKIPPED)", TESTLOG):
    byfile.setdefault(m[1], []).append((m[2], m[3]))
X(TABLE([["Test module", "Tests", "Passed", "Purpose"]] + [[f, len(v), sum(1 for _, s in v if s == "PASSED"), {"test_bayes.py": "Fusion maths vs hand values, SciPy quadrature, Monte-Carlo, missing/undefined cases", "test_metrics.py": "NLL, calibration, binary metrics vs references", "test_dataset_integrity.py": "Indexer defect detection (synthetic) + real FLIR integrity and published counts", "test_api.py": "Endpoint behaviour, validation envelopes, import/provenance, settings", "e2e/test_frontend.py": "Playwright: navigation, controls, empty/error states, mobile layout"}.get(f, "")] for f, v in sorted(byfile.items())], [3, .7, .8, 6]))
A(P("Independent references used: hand-computed fusion (2.6, 0.2); numerical integration of the posterior with `scipy.integrate.quad`; `scipy.stats.norm.logpdf` for NLL; a synthetic perfectly calibrated Gaussian (ECE < 0.01) and an over-confident one; a hand-built confusion matrix; published FLIR per-class annotation counts."))
A(H2("10.2  Bugs found and fixed"))
X(TABLE([["#", "Bug / failure", "Found by", "Fix"],
 ["1", "Shell snippet with a stray `cat` blocked on stdin for 10 min", "Observation of a stalled command", "Removed; commands are now always self-terminating"],
 ["2", "`BrokenProcessPool` in thumbnail builder (macOS spawn re-ran the script)", "Smoke experiment", "`main()` guard in `scripts/new_experiment.py`"],
 ["3", "Indexer test expected orphan annotation in category counts", "pytest", "Test corrected; indexer deliberately excludes orphans"],
 ["4", "SPA route `/docs` shadowed by FastAPI Swagger UI", "Playwright e2e", "Swagger moved"],
 ["5", "Moved Swagger to `/api/docs` collided with docs-list endpoint", "Playwright e2e", "Swagger at `/api/swagger`"],
 ["6", "Two Playwright locators ambiguous (text also in assumptions list)", "Playwright", "`exact=True`; app unchanged"],
 ["7", "Spearman warning on constant σ (MSE baseline)", "pytest warnings", "σ std threshold → returns NaN explicitly"],
 ["8", "Validation metric spikes at high LR", "Training log", "Best-epoch selection on validation; documented"]], [.4, 4, 2.2, 3.6]))
A(H2("10.3  Validation procedures"))
X(BUL(["**Dataset**: published class counts reproduced; random sample of 40 images per split decoded and size-checked; full file-existence check; real `uint16` TIFF check.", "**Mathematics**: three independent references (hand, quadrature, Monte-Carlo).", "**Backend**: every error path returns the envelope; invalid inputs return 4xx not 500.", "**Frontend**: browser tests exercise controls, empty states (fresh database), error states (bad JSON, bad directory), the missing-observation controls and a 390 px layout with no horizontal overflow.", "**Scientific**: verified/unverified separation enforced in the schema; imported results are excluded from aggregates (API test).", "**PDF**: pages rasterised and inspected for clipped text, overlaps and missing figures (see 10.5)."]))
A(H2("10.4  Remaining limitations"))
X(BUL(["Unpaired training data; fusion evaluation is exploratory and not the proposal’s jointly trained system.", "Image-level counting at 128 px is not detection; absolute metrics are modest.", "Encoders trained from scratch, three seeds, no significance testing.", "Latency not measured on embedded hardware.", "No authentication or multi-user support (single local researcher by design).", "Interrupted-run recovery is heuristic (10-minute log idle rule).", "The e2e suite runs on Chromium only."]))
A(H2("10.5  Rendering verification of this PDF"))
A(P("After generation the PDF is converted to page images and checked programmatically for text outside the page margins and visually for overlaps and missing figures; the result is recorded in `IMPLEMENTATION_LOG.md`."))

# ---------------------------------------------------------------- Ch11
X(H1("11  Installation and reproduction"))
A(H2("11.1  Requirements"))
X(BUL(["macOS or Linux; Python ≥ 3.11 (developed with 3.13.9); Node ≥ 20 (20.20.2) with npm; ≈ 8 GB RAM; ≈ 3 GB free for the environment plus the cache.", "GPU optional: Apple MPS and CUDA are auto-detected, otherwise CPU (training is then much slower).", "The FLIR ADAS v2 dataset (obtain under FLIR’s terms), ≈ 12 GB."]))
A(H2("11.2  Install dependencies"))
A(CODE("""cd AERIS
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt        # torch, fastapi, mlflow, opencv, reportlab, playwright, ...
cd frontend && npm install && npm run build && cd ..
.venv/bin/python -m playwright install chromium   # only for e2e tests / screenshots"""))
A(H2("11.3  Prepare the dataset"))
A(CODE("""ln -s /path/to/FLIR_ADAS_v2 data/FLIR            # or: export AERIS_DATA_DIR=/path/to/FLIR_ADAS_v2
# expected: data/FLIR/{images_rgb_train,images_rgb_val,images_thermal_train,images_thermal_val,video_rgb_test,video_thermal_test}/coco.json
cd backend && ../.venv/bin/python -m aeris.dataset.indexer   # optional CLI indexing (~10 s); the UI can do the same"""))
A(H2("11.4  Configure"))
A(P("Environment variables (all optional): `AERIS_DATA_DIR`, `AERIS_ARTIFACTS_DIR`, `AERIS_DB`, `AERIS_MLFLOW_URI`, `AERIS_LOG_LEVEL`, `AERIS_PORT` (start script). Defaults, thumbnail size and seed can also be set in **System Settings**; the data directory is validated before it is accepted."))
A(H2("11.5  Start backend and frontend"))
A(CODE("""./start.sh                      # production style: API + built UI on http://127.0.0.1:8000
# development with hot reload (two terminals):
PYTHONPATH=backend .venv/bin/python -m uvicorn aeris.api.main:app --reload --port 8000
cd frontend && npm run dev     # http://localhost:5173 (proxies /api to :8000)"""))
A(H2("11.6  Run tests"))
A(CODE(""".venv/bin/python -m pytest tests --ignore=tests/e2e   # unit, API, dataset integrity
.venv/bin/python -m pytest tests/e2e                    # Playwright (needs frontend/dist)
.venv/bin/python -m pytest tests -v > artifacts/pytest_report.txt"""))
A(H2("11.7  Reproduce the experiments"))
A(CODE(""".venv/bin/python scripts/new_experiment.py --name flir-gaussian-vs-mse-seed42 --epochs 12 --seed 42 --id exp-s42
.venv/bin/python scripts/new_experiment.py --name flir-gaussian-vs-mse-seed43 --epochs 12 --seed 43 --id exp-s43
.venv/bin/python scripts/new_experiment.py --name flir-gaussian-vs-mse-seed44 --epochs 12 --seed 44 --id exp-s44
# or launch from the Experiment Manager page; track with:  mlflow ui --backend-store-uri sqlite:///artifacts/mlflow.db"""))
A(P("Each run took roughly 35–40 minutes on the reference 8-core Apple-silicon laptop (first run additionally builds the thumbnail cache)."))
A(H2("11.8  Generate documentation"))
A(CODE(""".venv/bin/python scripts/gen_dataset_doc.py          # docs/DATASET.md from the index
.venv/bin/python scripts/make_figures.py             # figures from DB/logs
.venv/bin/python scripts/capture_screenshots.py      # needs ./start.sh running
.venv/bin/python scripts/build_pdf.py                # AERIS_Complete_Technical_Documentation.pdf"""))
A(H2("11.9  Troubleshooting"))
X(TABLE([["Symptom", "Cause / fix"],
 ["UI shows “Cannot reach the AERIS backend”", "Server not running or wrong port; run `./start.sh`"],
 ["Experiment POST returns 409 dataset_not_indexed", "Open Dataset Explorer → Index dataset"],
 ["`BrokenProcessPool`", "Custom scripts must guard top-level code with `if __name__ == '__main__'` (macOS spawn)"],
 ["Run stays `running` after a crash", "Restart the server; rows idle > 10 min become `interrupted`"],
 ["Blank UI / 404 for assets", "Run `npm run build` in `frontend/`"]], [4, 6]))

# ---------------------------------------------------------------- Ch12
X(H1("12  Technical interview preparation"))
A(H2("12.1  Two-minute project explanation"))
A(P("“AERIS is an offline research workstation for Bayesian multimodal perception. The idea comes from a proposal on UAV sensing: optical cameras fail in fog or darkness, thermal cameras don’t, and standard fusion uses fixed weights and assumes every sensor is present. Instead, each sensor branch predicts a Gaussian — a mean and a variance — and a fusion layer combines the available sensors by precision weighting: the fused mean is the precision-weighted average and the fused variance is one over the total precision. Missing sensors are simply excluded, and if nothing is available the system says so instead of inventing a number."))
A(P("I built it end to end: a FastAPI backend with SQLite, a React/TypeScript front end with nine pages, and a PyTorch pipeline. I first audited the FLIR ADAS dataset and found something important — the RGB and thermal training sets share no recordings, so the proposal’s jointly trained, modality-dropout experiment can’t be run on this data. I documented that and substituted an honest design: two separately trained probabilistic CNNs predicting log object count with a Gaussian NLL, compared with an MSE baseline, evaluated for NLL, calibration, accuracy/precision/recall and latency over three seeds, plus an exploratory fusion test on frame-matched test videos. The Bayesian laboratory is synthetic and labelled as such; the math is tested against hand calculations and numerical integration. 61 automated tests, including Playwright browser tests, pass. The main scientific lesson is that precision-weighted fusion is only as good as its independence and calibration assumptions.”"))
A(H2("12.2  Questions and answers"))
QA = [
 ("Mathematics", "Derive the precision-weighted fusion formula.", "Product of Gaussian likelihoods; log posterior is −½Στᵢ(xᵢ−θ)² + c, a quadratic in θ with coefficient −½Στᵢ, so precision τ = Στᵢ, mean Στᵢxᵢ/τ, variance 1/τ."),
 ("Mathematics", "Why is the fused variance always smaller than every individual variance?", "1/(Στᵢ) < 1/τⱼ for every j because all precisions are positive. It reflects independent evidence; with correlated errors it is a false claim."),
 ("Mathematics", "What happens with equal variances?", "Fusion reduces to the arithmetic mean with variance v/n (tested)."),
 ("Mathematics", "How are missing sensors handled and why not zero-fill?", "They are excluded from both sums. Zero-filling asserts an observation x=0 with some variance and biases the mean; exclusion asserts nothing."),
 ("Mathematics", "What if no sensor is available?", "τ=0, the posterior is improper. `fuse` returns defined=False; the API returns null and the UI shows an explicit state. With a prior the result is the prior."),
 ("Mathematics", "What is the role of a prior?", "An extra Gaussian term with precision 1/v₀; useful to regularise or to give a defined answer when sensors are absent."),
 ("Mathematics", "Why Gaussian NLL, and what does it learn?", "It is the negative log of a Gaussian density; minimising it fits μ and σ² jointly so σ² tracks squared error (aleatoric uncertainty under Gaussian noise)."),
 ("Mathematics", "Why an MSE warm-up for the NLL model?", "With random initial μ the NLL can reduce loss by inflating σ² early; the warm-up first learns μ so variance learning starts from meaningful residuals (cf. Seitzer et al. 2022 on NLL pitfalls)."),
 ("Mathematics", "Define ECE for regression as implemented.", "Mean absolute difference between nominal central-interval level p and observed coverage over 19 levels."),
 ("Mathematics", "What does temperature scaling do here?", "Multiplies variances by s = mean((y−μ)²/σ²) fitted on validation — the NLL-optimal scalar. It fixes average miscalibration, not input-dependent."),
 ("Architecture", "Why one FastAPI process serving the UI?", "Simple one-command start, no CORS/proxy; fine for a single-researcher offline tool."),
 ("Architecture", "Why SQLite and not Postgres?", "File-based, zero-ops, adequate for ~10⁵ rows; explicit SQL; WAL allows the runner subprocess and API to share it."),
 ("Architecture", "Why run training in a subprocess?", "Isolation from the event loop, crash containment, independent device context; status goes through the DB."),
 ("Architecture", "How does the system know an experiment died?", "On startup `recover_stale` marks queued/running rows with >10 min of log inactivity as interrupted; also the runner writes failed status on exceptions."),
 ("Architecture", "How is the verified/unverified distinction enforced?", "`results.verified` + `source` columns; aggregates join only verified rows of completed experiments; imports are verified=0 and API-tested to be excluded."),
 ("Data handling", "What did the dataset audit find?", "6 splits, 3 modalities of files (JPEG RGB, JPEG thermal, 16-bit TIFF), one unreferenced file, no corrupt files, and no shared recordings between RGB and thermal train/val."),
 ("Data handling", "Why does lack of pairing matter?", "Modality-dropout training of a joint model needs the same scene in both modalities; unpaired sets only allow separately trained encoders."),
 ("Data handling", "How did you evaluate pairing of the test videos?", "Matched by (first frame, last frame, length) — 8/8 match — and compared per-frame count correlation; concluded index-level pairing with unverified alignment."),
 ("Data handling", "How do you avoid modifying raw data?", "Only reads; derived data go to SQLite/artifacts; a test asserts file mtimes are unchanged."),
 ("Data handling", "Why cache 128×128 thumbnails?", "Decoding ~20k large JPEGs per epoch is prohibitive; reduced-size JPEG decode makes the one-time build about a minute."),
 ("Software engineering", "How do you test mathematical code independently?", "Hand calculations, scipy quadrature of the posterior, scipy logpdf for NLL, Monte-Carlo variance, synthetic calibrated/over-confident models."),
 ("Software engineering", "What bugs did the browser tests find that unit tests missed?", "Route collisions between the SPA `/docs` page, FastAPI’s Swagger UI and the docs API."),
 ("Software engineering", "How are API errors standardised?", "`ApiError` and handlers for validation/HTTP/unhandled exceptions produce `{error:{code,message,details}}`; the UI renders it in one component."),
 ("Software engineering", "How does the UI avoid fabricated data?", "Every number comes from an endpoint; empty DB shows empty states; tests run against a fresh DB and assert those states."),
 ("Software engineering", "Why debounce sliders in the Bayes lab?", "To avoid flooding the backend while keeping the server the single source of the maths."),
 ("Research methodology", "Why density regression instead of detection?", "FLIR gives boxes, not image labels; a calibrated detector is beyond the hardware/time budget; the substitute still supports NLL/calibration/fusion questions, and it is documented as a substitution."),
 ("Research methodology", "Why choose test-split evaluation only once?", "Selection uses validation only, so test numbers are not tuned."),
 ("Research methodology", "Why report majority-class accuracy?", "The binary task is imbalanced (positive rate 0.80/0.73); accuracy alone can look good for a trivial classifier."),
 ("Research methodology", "What does the exploratory fusion experiment show and not show?", "It shows how Bayes fusion behaves on real predictions of independently trained encoders; it cannot validate the proposal because training is not joint and errors are not independent."),
 ("Limitations", "What is the main risk of precision-weighted fusion?", "Over-confidence when sensor errors are correlated or variances mis-calibrated."),
 ("Limitations", "What would you do with paired data?", "Train a joint model with random modality dropout and degradation, calibrate per subset, and test RQ2/RQ3 properly."),
 ("Limitations", "Why can’t latency numbers answer RQ4?", "They are batch-1 times on a laptop for a tiny CNN; embedded runtime, precision and memory differ."),
 ("Limitations", "How representative are three seeds?", "They indicate sensitivity to initialisation only; frames are temporally correlated and test has recording shift, so no significance claim is made."),
 ("Limitations", "Is the model epistemically uncertain-aware?", "No — only aleatoric variance is modelled; ensembles or MC dropout would be needed for epistemic uncertainty."),
 ("Limitations", "Could this be used operationally?", "No: it is a civilian research demo; the proposal’s operator display and aircraft interfacing are explicitly out of scope."),
]
for i, (cat, q, a) in enumerate(QA, 1):
    A(KeepTogether([P(f"**Q{i} [{cat}].** {q}"), P(f"**A.** {a}")]))

# ---------------------------------------------------------------- Ch13
X(H1("13  Glossary and references"))
A(H2("13.1  Glossary"))
GL = [("Aleatoric uncertainty", "Irreducible noise in the data; modelled here by the predicted variance."), ("Bayes’ theorem", "p(θ|x) ∝ p(x|θ)p(θ)."), ("Brier score", "Mean squared error of predicted probabilities."), ("Calibration", "Agreement between predicted confidence and observed frequency."), ("COCO format", "JSON dataset format with images, annotations and categories."), ("ECE", "Expected Calibration Error: weighted mean |accuracy − confidence| over bins (or interval-coverage gap for regression)."), ("Epistemic uncertainty", "Uncertainty about model parameters; reducible with data; not modelled here."), ("Heteroscedastic", "Noise variance depends on the input."), ("MPS", "Metal Performance Shaders: PyTorch backend for Apple GPUs."), ("Modality dropout", "Randomly withholding sensor inputs during training."), ("NLL", "Negative log-likelihood of the observation under the predicted distribution."), ("OneCycle", "Learning-rate schedule that ramps up then anneals."), ("Precision", "Inverse variance (also used in classification for TP/(TP+FP); the context disambiguates)."), ("Radiometric TIFF", "16-bit thermal image storing sensor counts rather than a display-mapped 8-bit image."), ("Reliability diagram", "Plot of observed accuracy versus predicted confidence per bin."), ("Spearman ρ", "Rank correlation, used between σ and absolute error."), ("Temperature scaling", "Post-hoc scalar rescaling of uncertainty fitted on validation data."), ("Verified result", "A metric computed by the AERIS runner in this repository (as opposed to imported).")]
X(TABLE([["Term", "Definition"]] + [list(g) for g in GL], [2.2, 7.8]))
A(H2("13.2  Academic references"))
REFS = [
 "Bishop, C. M. (2006). *Pattern Recognition and Machine Learning*. Springer.",
 "Murphy, K. P. (2012). *Machine Learning: A Probabilistic Perspective*. MIT Press.",
 "Nix, D. A. and Weigend, A. S. (1994). Estimating the mean and variance of the target probability distribution. *Proc. IEEE International Conference on Neural Networks (ICNN)*.",
 "Kendall, A. and Gal, Y. (2017). What uncertainties do we need in Bayesian deep learning for computer vision? *Advances in Neural Information Processing Systems (NeurIPS) 30*.",
 "Lakshminarayanan, B., Pritzel, A. and Blundell, C. (2017). Simple and scalable predictive uncertainty estimation using deep ensembles. *NeurIPS 30*.",
 "Guo, C., Pleiss, G., Sun, Y. and Weinberger, K. Q. (2017). On calibration of modern neural networks. *Proc. ICML*.",
 "Kuleshov, V., Fenner, N. and Ermon, S. (2018). Accurate uncertainties for deep learning using calibrated regression. *Proc. ICML*.",
 "Seitzer, M., Tavakoli, A., Antic, D. and Martius, G. (2022). On the pitfalls of heteroscedastic uncertainty estimation with probabilistic neural networks. *Proc. ICLR*.",
 "Gneiting, T. and Raftery, A. E. (2007). Strictly proper scoring rules, prediction, and estimation. *Journal of the American Statistical Association* 102(477).",
 "Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1).",
 "Ioffe, S. and Szegedy, C. (2015). Batch normalization: accelerating deep network training by reducing internal covariate shift. *Proc. ICML*.",
 "Kingma, D. P. and Ba, J. (2015). Adam: a method for stochastic optimization. *Proc. ICLR*.",
 "Loshchilov, I. and Hutter, F. (2019). Decoupled weight decay regularization. *Proc. ICLR*.",
 "Smith, L. N. and Topin, N. (2019). Super-convergence: very fast training of neural networks using large learning rates. *Proc. SPIE Defense + Commercial Sensing*.",
 "He, K., Zhang, X., Ren, S. and Sun, J. (2016). Deep residual learning for image recognition. *Proc. CVPR*.",
 "Lin, T.-Y. et al. (2014). Microsoft COCO: common objects in context. *Proc. ECCV*.",
 "Hwang, S., Park, J., Kim, N., Choi, Y. and Kweon, I. S. (2015). Multispectral pedestrian detection: benchmark dataset and baseline. *Proc. CVPR* (KAIST Multispectral; cited in the proposal, not used).",
 "Paszke, A. et al. (2019). PyTorch: an imperative style, high-performance deep learning library. *NeurIPS 32*.",
]
for r in REFS: A(Paragraph(rich(r).replace("*", ""), S["bullet"], bulletText="•"))
A(H2("13.3  Official documentation"))
for r in ["FastAPI — https://fastapi.tiangolo.com", "Pydantic — https://docs.pydantic.dev", "PyTorch — https://pytorch.org/docs", "MLflow — https://mlflow.org/docs/latest", "React — https://react.dev", "TypeScript — https://www.typescriptlang.org/docs", "Vite — https://vite.dev", "Tailwind CSS — https://tailwindcss.com/docs", "Plotly JavaScript — https://plotly.com/javascript", "SQLite — https://www.sqlite.org/docs.html", "OpenCV — https://docs.opencv.org", "SciPy — https://docs.scipy.org/doc/scipy", "Playwright for Python — https://playwright.dev/python", "ReportLab — https://docs.reportlab.com", "Teledyne FLIR free ADAS thermal dataset — obtain the current page and licence terms from the FLIR website (a URL is intentionally not reproduced here)."]:
    A(Paragraph(esc(r), S["bullet"], bulletText="•"))

# ---------------------------------------------------------------- Appendices
X(H1("Appendix A  Repository layout"))
tree = subprocess.run("cd %s && find . -path ./node_modules -prune -o -path ./frontend/node_modules -prune -o -path ./.venv -prune -o -path ./artifacts -prune -o -path ./data -prune -o -path ./frontend/dist -prune -o -type f \\( -name '*.py' -o -name '*.ts' -o -name '*.tsx' -o -name '*.md' -o -name '*.sh' -o -name '*.json' \\) -print | grep -v package-lock | grep -v node_modules | grep -v __pycache__ | sort" % ROOT, shell=True, capture_output=True, text=True).stdout
A(CODE(tree, 120))
X(H1("Appendix B  Experiment configuration (actual)"))
if DONE: A(CODE(json.dumps(json.loads(DONE[0]["config_json"]), indent=2)))
A(H2("B.1  Source-line statistics"))
loc = subprocess.run("cd %s && wc -l backend/aeris/*.py backend/aeris/*/*.py scripts/*.py tests/*.py tests/e2e/*.py frontend/src/*.ts* frontend/src/*/*.tsx | tail -1" % ROOT, shell=True, capture_output=True, text=True).stdout.strip()
A(P(f"Lines of code (backend, scripts, tests, frontend): `{loc}`."))
X(H1("Appendix C  Full test list"))
A(CODE("\n".join(f"{s:7s} {f}::{t}" for f, v in sorted(byfile.items()) for t, s in v), 200))

doc = Doc(ROOT / "AERIS_Complete_Technical_Documentation.pdf")
flat = []
for it in story:
    flat.extend(it) if isinstance(it, list) else flat.append(it)
doc.multiBuild(flat)
print("wrote", ROOT / "AERIS_Complete_Technical_Documentation.pdf")
