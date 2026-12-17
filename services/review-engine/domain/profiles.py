"""Domain-specific heuristic profiles for fast, accurate, context-rich manuscript review."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from services.review_engine.evidence.models import Finding, extract_snippet


@dataclass(frozen=True)
class DomainCriterion:
    """Single domain-specific methodological or reporting check."""

    id: str
    label: str
    pattern: re.Pattern[str]
    severity: str
    recommendation: str


@dataclass(frozen=True)
class DomainProfile:
    """Definition of a research domain and its domain-specific quality criteria."""

    id: str
    label: str
    description: str
    keyword_pattern: re.Pattern[str]
    criteria: tuple[DomainCriterion, ...]


DOMAIN_PROFILES: dict[str, DomainProfile] = {
    "ai_ml": DomainProfile(
        id="ai_ml",
        label="AI, Machine Learning & NLP",
        description="Evaluates benchmarks, baselines, ablations, seeds/hyperparameters, compute specs, and artifact release.",
        keyword_pattern=re.compile(
            r"\b(neural|transformer|llm|large language model|deep learning|machine learning|"
            r"fine[- ]tun|attention|embedding|gradient|classification|benchmark|token|epoch|inference|"
            r"ablation|hyperparameter|cross-validation|baseline|f1|rouge|bleu)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="benchmarks",
                label="Standard Benchmarks & Data Splits",
                pattern=re.compile(r"\b(dataset|benchmark|train|validation|test split|corpus|glue|mmlu|imagenet)\b", re.IGNORECASE),
                severity="high",
                recommendation="Specify dataset splits (train/val/test), preprocessing, and leakage safeguards.",
            ),
            DomainCriterion(
                id="baselines",
                label="Competitive SOTA Baselines",
                pattern=re.compile(r"\b(baseline|state-of-the-art|sota|outperform|compared against|zero-shot|few-shot)\b", re.IGNORECASE),
                severity="high",
                recommendation="Compare against strong, recent state-of-the-art baselines under identical evaluation budgets.",
            ),
            DomainCriterion(
                id="ablations",
                label="Ablation & Sensitivity Studies",
                pattern=re.compile(r"\b(ablation|sensitivity|component analysis|hyperparameter)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Include ablation studies isolating each architectural or training contribution.",
            ),
            DomainCriterion(
                id="repro_seeds",
                label="Seeds, Hyperparameters & Compute",
                pattern=re.compile(r"\b(random seed|seed\s*=|learning rate|batch size|gpu|tpu|a100|h100|vram)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Report random seeds, learning rate schedules, batch sizes, and GPU/compute budget.",
            ),
            DomainCriterion(
                id="error_analysis",
                label="Error Analysis & Limitations",
                pattern=re.compile(r"\b(error analysis|failure mode|failure case|limitation|bias|hallucination)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Add qualitative error analysis and discuss failure modes or model biases.",
            ),
        ),
    ),
    "biomedical": DomainProfile(
        id="biomedical",
        label="Biomedical, Clinical & Healthcare",
        description="Evaluates IRB/ethics approval, cohort/sample power, statistical significance, reporting standards, and data sharing.",
        keyword_pattern=re.compile(
            r"\b(clinical|patient|cohort|trial|placebo|biomarker|diagnosis|therapy|randomized|"
            r"pathology|epidemiolog|hospital|mortality|irb|consent|biomedical)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="ethics_irb",
                label="Ethics / IRB & Informed Consent",
                pattern=re.compile(r"\b(irb|institutional review board|ethics committee|informed consent|declaration of helsinki)\b", re.IGNORECASE),
                severity="high",
                recommendation="Explicitly state IRB/ethics approval ID and participant informed consent procedures.",
            ),
            DomainCriterion(
                id="cohort_power",
                label="Cohort Criteria & Sample Power",
                pattern=re.compile(r"\b(inclusion criteria|exclusion criteria|sample size|power analysis|cohort|n\s*=\s*\d+)\b", re.IGNORECASE),
                severity="high",
                recommendation="Define cohort inclusion/exclusion criteria and justify sample size via power analysis.",
            ),
            DomainCriterion(
                id="stats_rigor",
                label="Statistical Significance & Effect Size",
                pattern=re.compile(r"\b(p-value|p\s*[<>=]\s*0\.\d+|confidence interval|odds ratio|hazard ratio|kaplan|anova)\b", re.IGNORECASE),
                severity="high",
                recommendation="Report effect sizes, 95% confidence intervals, and exact p-values with multiple-testing correction.",
            ),
            DomainCriterion(
                id="reporting_guideline",
                label="Clinical Reporting Guideline",
                pattern=re.compile(r"\b(consort|prisma|strobe|stard|arrive|clinicaltrials\.gov|nct\d+)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Align reporting with CONSORT/PRISMA/STROBE checklists and include trial registration IDs.",
            ),
            DomainCriterion(
                id="clinical_limitations",
                label="Confounders & Clinical Limitations",
                pattern=re.compile(r"\b(confound|selection bias|generalizability|adverse event|limitation)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Discuss potential confounders, selection bias, and external clinical generalizability.",
            ),
        ),
    ),
    "systems": DomainProfile(
        id="systems",
        label="Systems, Networking & Security",
        description="Evaluates workload traces, tail latency/throughput, threat/fault models, hardware testbeds, and artifacts.",
        keyword_pattern=re.compile(
            r"\b(throughput|latency|p99|tail latency|distributed|kernel|scheduler|consensus|"
            r"fault tolerance|threat model|adversary|encryption|protocol|scalability|microservice|container)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="workload_traces",
                label="Realistic Workloads & Traces",
                pattern=re.compile(r"\b(workload|trace|ycsb|tpc|microbenchmark|synthetic|production trace)\b", re.IGNORECASE),
                severity="high",
                recommendation="Evaluate against realistic production traces or standard systems benchmarks (e.g., YCSB/TPC).",
            ),
            DomainCriterion(
                id="perf_metrics",
                label="Throughput & Tail Latency (p95/p99)",
                pattern=re.compile(r"\b(throughput|latency|p95|p99|bandwidth|iops|cpu utilization|memory overhead)\b", re.IGNORECASE),
                severity="high",
                recommendation="Report both throughput and tail latency (p95/p99) alongside CPU/memory overhead.",
            ),
            DomainCriterion(
                id="threat_fault_model",
                label="Threat / Fault & Failure Model",
                pattern=re.compile(r"\b(threat model|adversary|byzantine|crash|fault injection|attack|security assumption)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Explicitly state the threat model, trust boundaries, or fault/failure assumptions.",
            ),
            DomainCriterion(
                id="testbed_specs",
                label="Hardware & Testbed Specification",
                pattern=re.compile(r"\b(testbed|cluster|cpu|cores|ram|nvme|nic|gbps|ubuntu|linux kernel)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Document exact cluster topology, CPU/RAM/NIC hardware, and OS/kernel versions.",
            ),
            DomainCriterion(
                id="artifact_eval",
                label="Reproducible Artifact / Scripts",
                pattern=re.compile(r"\b(github\.com|gitlab\.com|zenodo|docker|artifact|open[- ]source)\b", re.IGNORECASE),
                severity="low",
                recommendation="Provide Docker/artifact scripts and workload generators for independent verification.",
            ),
        ),
    ),
    "social_hci": DomainProfile(
        id="social_hci",
        label="Social Sciences, Education & HCI",
        description="Evaluates research questions, participant demographics & consent, statistical/coding reliability, and bias.",
        keyword_pattern=re.compile(
            r"\b(participant|survey|interview|qualitative|usability|human-computer|hci|"
            r"likert|thematic analysis|pedagog|student|questionnaire|user study|ethnograph)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="rq_hypotheses",
                label="Explicit Research Questions / Hypotheses",
                pattern=re.compile(r"\b(research question|rq\d+|hypothes[ie]s|h\d+\b)\b", re.IGNORECASE),
                severity="high",
                recommendation="State explicit research questions (RQs) or testable hypotheses in the Introduction.",
            ),
            DomainCriterion(
                id="participants_ethics",
                label="Participant Demographics & Consent",
                pattern=re.compile(r"\b(participant|demographics|irb|consent|recruitment|compensated|n\s*=\s*\d+)\b", re.IGNORECASE),
                severity="high",
                recommendation="Report participant demographics, recruitment method, compensation, and ethics/IRB approval.",
            ),
            DomainCriterion(
                id="reliability_stats",
                label="Statistical / Inter-Rater Reliability",
                pattern=re.compile(r"\b(cronbach|cohen'?s kappa|inter-rater|anova|mann-whitney|wilcoxon|t-test|chi-square)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Include appropriate statistical tests or inter-rater reliability (e.g., Cohen's kappa, Cronbach's alpha).",
            ),
            DomainCriterion(
                id="validity_bias",
                label="Threats to Validity & Researcher Bias",
                pattern=re.compile(r"\b(validity|positionality|reflexivity|self-report bias|hawthorne|limitation)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Address ecological validity, self-report/sampling bias, and mitigation strategies.",
            ),
        ),
    ),
    "finance_econ": DomainProfile(
        id="finance_econ",
        label="Finance & Economics",
        description="Evaluates econometric identification, endogeneity/robustness checks, empirical data periods, and policy implications.",
        keyword_pattern=re.compile(
            r"\b(econometric|gdp|inflation|monetary policy|asset pricing|portfolio|volatility|"
            r"regression|panel data|difference-in-differences|instrumental variable|equilibrium|macroeconomic)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="identification_strategy",
                label="Causal Identification & Endogeneity",
                pattern=re.compile(r"\b(instrumental variable|difference-in-differences|propensity score|fixed effects|endogeneity|causality)\b", re.IGNORECASE),
                severity="high",
                recommendation="Explicitly state the econometric identification strategy and address endogeneity/omitted-variable bias.",
            ),
            DomainCriterion(
                id="robustness_checks",
                label="Robustness & Sensitivity Checks",
                pattern=re.compile(r"\b(robustness|placebo test|heteroskedasticity|clustered standard error|sub-sample)\b", re.IGNORECASE),
                severity="high",
                recommendation="Include robustness checks, placebo tests, and appropriately clustered standard errors.",
            ),
            DomainCriterion(
                id="sample_period_data",
                label="Sample Period & Financial Data Sources",
                pattern=re.compile(r"\b(compustat|crsp|bloomberg|world bank|imf|fred|sample period|quarterly|annual)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Document exact financial data providers, sample time horizon, and survivorship-bias handling.",
            ),
            DomainCriterion(
                id="econ_limitations",
                label="External Validity & Policy Scope",
                pattern=re.compile(r"\b(policy implication|external validity|limitation|structural break)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Discuss external validity across market regimes and concrete policy or managerial implications.",
            ),
        ),
    ),
    "physics_chem": DomainProfile(
        id="physics_chem",
        label="Physics, Chemistry & Materials",
        description="Evaluates experimental apparatus, characterization, uncertainty propagation, conservation/boundary conditions, and spectra/data.",
        keyword_pattern=re.compile(
            r"\b(spectroscopy|diffraction|quantum|hamiltonian|thermodynamic|catalyst|synthesis|"
            r"crystal|bandgap|xrd|nmr|sem|tem|molecular dynamics|density functional|dft)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="apparatus_synthesis",
                label="Synthesis / Experimental Apparatus",
                pattern=re.compile(r"\b(apparatus|synthesis|reagent|purity|calibrat|chamber|temperature|pressure)\b", re.IGNORECASE),
                severity="high",
                recommendation="Specify reagent purities, instrument calibration, and synthesis/apparatus operating parameters.",
            ),
            DomainCriterion(
                id="characterization",
                label="Structural / Spectroscopic Characterization",
                pattern=re.compile(r"\b(xrd|nmr|ftir|raman|sem|tem|xps|uv-vis|mass spectrometry|characterization)\b", re.IGNORECASE),
                severity="high",
                recommendation="Provide complementary structural/spectroscopic characterization with clear peak/scale labels.",
            ),
            DomainCriterion(
                id="uncertainty_error",
                label="Measurement Uncertainty & Error Propagation",
                pattern=re.compile(r"(±|\berror bar|\buncertainty|\bstandard deviation|\bconvergence|\bboundary condition)", re.IGNORECASE),
                severity="medium",
                recommendation="Quantify measurement uncertainty, error bars, or numerical convergence tolerances.",
            ),
        ),
    ),
    "climate_env": DomainProfile(
        id="climate_env",
        label="Climate & Environmental Science",
        description="Evaluates climate/earth-system models, spatial-temporal scales, emission scenarios, uncertainty, and open geospatial data.",
        keyword_pattern=re.compile(
            r"\b(climate|emission|carbon|greenhouse|precipitation|temperature anomaly|cmip6|"
            r"ipcc|watershed|biodiversity|ecosystem|remote sensing|geospatial|aerosol|sea level)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="scenario_baseline",
                label="Climate Scenarios & Historical Baselines",
                pattern=re.compile(r"\b(cmip\d|ssp\d|rcp\d|ipcc|reanalysis|era5|baseline period|pre-industrial)\b", re.IGNORECASE),
                severity="high",
                recommendation="Specify climate/emission scenarios (e.g., SSP/RCP, CMIP6) and historical reference periods.",
            ),
            DomainCriterion(
                id="spatial_temporal",
                label="Spatial & Temporal Resolution",
                pattern=re.compile(r"\b(spatial resolution|temporal resolution|grid|km|catchment|satellite|modis|landsat)\b", re.IGNORECASE),
                severity="high",
                recommendation="Document spatial/temporal resolution, downscaling methods, and sensor/station coverage.",
            ),
            DomainCriterion(
                id="env_uncertainty",
                label="Model Ensemble & Uncertainty Bounds",
                pattern=re.compile(r"\b(ensemble|multi-model|uncertainty|confidence interval|bias correction|sensitivity)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Report multi-model ensemble spread, bias-correction assumptions, and uncertainty bounds.",
            ),
        ),
    ),
    "law_policy": DomainProfile(
        id="law_policy",
        label="Law, Governance & Public Policy",
        description="Evaluates statutory/jurisdictional scope, doctrinal or empirical methodology, primary legal authorities, and normative limits.",
        keyword_pattern=re.compile(
            r"\b(statute|regulation|constitutional|jurisdiction|gdpr|copyright|liability|"
            r"case law|judicial|legislation|governance|compliance|antitrust|policy framework)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="jurisdiction_scope",
                label="Jurisdictional & Regulatory Scope",
                pattern=re.compile(r"\b(jurisdiction|federal|eu|statute|directive|regulation|constitution|court)\b", re.IGNORECASE),
                severity="high",
                recommendation="Clearly bound the jurisdictional, statutory, and temporal scope of the legal/policy analysis.",
            ),
            DomainCriterion(
                id="primary_authorities",
                label="Primary Legal Authorities & Citations",
                pattern=re.compile(r"\b(v\.|section\s+\d+|article\s+\d+|u\.s\.c\.|c\.f\.r\.|case law|precedent)\b", re.IGNORECASE),
                severity="high",
                recommendation="Ground doctrinal claims in primary legal authorities (statutes, regulations, and judicial precedent).",
            ),
            DomainCriterion(
                id="counterarguments",
                label="Counterarguments & Policy Trade-offs",
                pattern=re.compile(r"\b(counterargument|trade-off|enforcement|compliance cost|limitation|comparative)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Address competing legal interpretations, enforcement feasibility, and policy trade-offs.",
            ),
        ),
    ),
    "robotics": DomainProfile(
        id="robotics",
        label="Robotics & Control Systems",
        description="Evaluates kinematics/control stability, sim-to-real transfer, hardware platform specs, real-time latency, and safety bounds.",
        keyword_pattern=re.compile(
            r"\b(robot|manipulator|autonomous|slam|trajectory|kinematics|control loop|"
            r"pid|mpc|ros|lidar|actuator|sim-to-real|navigation|uav|quadrotor)\b",
            re.IGNORECASE,
        ),
        criteria=(
            DomainCriterion(
                id="platform_sensors",
                label="Robot Hardware & Sensor Suite",
                pattern=re.compile(r"\b(lidar|imu|camera|dof|actuator|ros|gazebo|isaac|hardware|payload)\b", re.IGNORECASE),
                severity="high",
                recommendation="Document robot platform kinematics/DOF, sensor suite, and simulator/hardware specifications.",
            ),
            DomainCriterion(
                id="sim_to_real",
                label="Real-World Validation / Sim-to-Real",
                pattern=re.compile(r"\b(sim-to-real|real-world|physical experiment|field test|hardware experiment)\b", re.IGNORECASE),
                severity="high",
                recommendation="Include physical hardware experiments or explicitly analyze the sim-to-real gap.",
            ),
            DomainCriterion(
                id="control_stability",
                label="Stability, Latency & Safety Bounds",
                pattern=re.compile(r"\b(lyapunov|stability|hz|control frequency|collision|safety|success rate|tracking error)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Report control loop frequency (Hz), tracking error, success rate, and safety/stability guarantees.",
            ),
        ),
    ),
    "general": DomainProfile(
        id="general",
        label="General STEM & Interdisciplinary",
        description="Balanced academic rigor checks for theoretical, applied science, and interdisciplinary manuscripts.",
        keyword_pattern=re.compile(r"\b(experiment|analysis|model|theory|method|data|result)\b", re.IGNORECASE),
        criteria=(
            DomainCriterion(
                id="problem_formulation",
                label="Clear Problem & Hypothesis Formulation",
                pattern=re.compile(r"\b(problem statement|objective|hypothesis|research question|we investigate)\b", re.IGNORECASE),
                severity="high",
                recommendation="Articulate a clear problem statement and testable research objective early in the manuscript.",
            ),
            DomainCriterion(
                id="method_rigor",
                label="Methodological Transparency",
                pattern=re.compile(r"\b(methodology|experimental setup|procedure|protocol|parameter|assumption)\b", re.IGNORECASE),
                severity="high",
                recommendation="Document experimental protocols, key assumptions, and parameter choices clearly.",
            ),
            DomainCriterion(
                id="quant_validation",
                label="Quantitative Validation & Uncertainty",
                pattern=re.compile(r"(\bTable\s+\d+|\bFigure\s+\d+|\d+\.\d+\s*%|±\s*\d|confidence interval|p-value)", re.IGNORECASE),
                severity="medium",
                recommendation="Support claims with quantitative tables/figures and uncertainty or variance estimates.",
            ),
            DomainCriterion(
                id="limitations_scope",
                label="Limitations & Scope Discussion",
                pattern=re.compile(r"\b(limitation|threats to validity|future work|scope)\b", re.IGNORECASE),
                severity="medium",
                recommendation="Explicitly discuss study limitations, boundary conditions, and future directions.",
            ),
        ),
    ),
}


def list_domain_profiles() -> list[dict[str, Any]]:
    """Return all available domain profiles for UI selectors."""
    items: list[dict[str, Any]] = [
        {
            "id": "auto",
            "label": "Auto-Detect Domain",
            "description": "Automatically infer the research field from manuscript terminology.",
            "criteria": [],
        }
    ]
    for prof in DOMAIN_PROFILES.values():
        items.append(
            {
                "id": prof.id,
                "label": prof.label,
                "description": prof.description,
                "criteria": [c.label for c in prof.criteria],
            }
        )
    return items


def _resolve_domain(text: str, requested_domain: str) -> tuple[DomainProfile, str, float, list[str]]:
    req = (requested_domain or "auto").strip().lower()
    if req != "auto" and req in DOMAIN_PROFILES:
        prof = DOMAIN_PROFILES[req]
        kw_hits = sorted({m.group(0).lower() for m in prof.keyword_pattern.finditer(text)})
        return prof, "manual", 1.0, kw_hits[:8]

    best_id = "general"
    best_hits: list[str] = []
    best_count = 0
    for pid, prof in DOMAIN_PROFILES.items():
        if pid == "general":
            continue
        hits = sorted({m.group(0).lower() for m in prof.keyword_pattern.finditer(text)})
        if len(hits) > best_count:
            best_count = len(hits)
            best_id = pid
            best_hits = hits

    chosen = DOMAIN_PROFILES[best_id if best_count >= 2 else "general"]
    if chosen.id == "general":
        best_hits = sorted({m.group(0).lower() for m in chosen.keyword_pattern.finditer(text)})
    confidence = round(min(0.96, 0.45 + 0.1 * len(best_hits)), 2) if best_count >= 2 else 0.5
    return chosen, "auto", confidence, best_hits[:8]


def analyze_domain_context(text: str, *, requested_domain: str = "auto") -> dict[str, Any]:
    """
    Evaluate manuscript against a specific (or auto-detected) domain profile
    and extract paper-specific contextual strengths, weaknesses, and recommendations.
    """
    cleaned = text.strip()
    profile, detection_mode, confidence, matched_keywords = _resolve_domain(cleaned, requested_domain)

    words = re.findall(r"\b\w+\b", cleaned)
    sentences = [s for s in re.split(r"[.!?]+", cleaned) if len(s.strip()) > 10]
    citation_hits = re.findall(r"(\[\s*\d+\s*\]|\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?,?\s*(?:19|20)\d{2}\))", cleaned)
    numeric_claims = re.findall(r"\b\d+(?:\.\d+)?\s*(?:%|ms|s|GB|MB|Hz|x)\b", cleaned)

    criteria_met: list[dict[str, str]] = []
    criteria_missing: list[dict[str, str]] = []
    contextual_strengths: list[str] = []
    contextual_weaknesses: list[str] = []
    contextual_recommendations: list[str] = []
    contextual_findings: list[dict[str, Any]] = []

    for crit in profile.criteria:
        match = crit.pattern.search(cleaned)
        if match:
            snippet = extract_snippet(cleaned, max(0, match.start() - 35), 140)
            criteria_met.append(
                {
                    "id": crit.id,
                    "label": crit.label,
                    "matched_term": match.group(0),
                    "evidence": snippet,
                }
            )
            contextual_strengths.append(
                f"[{profile.label}] {crit.label} evidenced via \"{match.group(0)}\": \"{snippet}\""
            )
        else:
            criteria_missing.append(
                {
                    "id": crit.id,
                    "label": crit.label,
                    "severity": crit.severity,
                    "recommendation": crit.recommendation,
                }
            )
            contextual_weaknesses.append(
                f"[{profile.label}] Missing {crit.label.lower()}."
            )
            contextual_recommendations.append(
                f"[{profile.label}] {crit.recommendation}"
            )
            contextual_findings.append(
                Finding(
                    dimension="methodology",
                    severity=crit.severity,
                    location=f"{profile.label} Domain Check",
                    evidence=f"No explicit evidence for '{crit.label}' detected in this {profile.label} manuscript.",
                    recommendation=crit.recommendation,
                    confidence=0.82,
                ).model_dump()
            )

    coverage = round((len(criteria_met) / max(1, len(profile.criteria))) * 100.0, 1)

    return {
        "domain_id": profile.id,
        "domain_label": profile.label,
        "detection_mode": detection_mode,
        "confidence": confidence,
        "coverage_percent": coverage,
        "matched_keywords": matched_keywords,
        "criteria_met": criteria_met,
        "criteria_missing": criteria_missing,
        "manuscript_stats": {
            "word_count": len(words),
            "sentence_count": len(sentences),
            "citation_markers": len(citation_hits),
            "quantitative_values": len(numeric_claims),
        },
        "contextual_strengths": contextual_strengths,
        "contextual_weaknesses": contextual_weaknesses,
        "contextual_recommendations": contextual_recommendations,
        "contextual_findings": contextual_findings,
    }
