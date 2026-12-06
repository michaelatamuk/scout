"""Small, explainable skill lexicon.

This is not an ontology. It covers common engineering/product/data skills plus
profile-derived aliases. Unknown skills still work when the profile names them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from ..text import fold

SKILL_ALIASES: dict[str, list[str]] = {
    "python": ["python", "python3", "py"],
    "javascript": ["javascript", "js", "ecmascript"],
    "typescript": ["typescript", "ts"],
    "java": ["java"],
    "go": ["golang", "go lang", "go"],
    "rust": ["rust"],
    "c++": ["c++", "cpp"],
    "c#": ["c#", "csharp", ".net"],
    "ruby": ["ruby", "rails"],
    "php": ["php"],
    "kotlin": ["kotlin"],
    "swift": ["swift"],
    "scala": ["scala"],
    "sql": ["sql"],
    "postgresql": ["postgresql", "postgres", "psql"],
    "mysql": ["mysql"],
    "mongodb": ["mongodb", "mongo"],
    "redis": ["redis"],
    "kafka": ["kafka"],
    "rabbitmq": ["rabbitmq"],
    "elasticsearch": ["elasticsearch", "opensearch"],
    "spark": ["spark", "pyspark"],
    "airflow": ["airflow"],
    "dbt": ["dbt"],
    "snowflake": ["snowflake"],
    "bigquery": ["bigquery"],
    "databricks": ["databricks"],
    "aws": ["aws", "amazon web services"],
    "gcp": ["gcp", "google cloud"],
    "azure": ["azure"],
    "docker": ["docker", "containers"],
    "kubernetes": ["kubernetes", "k8s", "eks", "gke", "aks"],
    "terraform": ["terraform", "iac", "infrastructure as code"],
    "ansible": ["ansible"],
    "linux": ["linux", "unix"],
    "git": ["git"],
    "ci/cd": ["ci/cd", "cicd", "continuous integration", "continuous delivery"],
    "github actions": ["github actions"],
    "jenkins": ["jenkins"],
    "react": ["react", "react.js", "reactjs"],
    "next.js": ["next.js", "nextjs"],
    "vue": ["vue", "vue.js", "vuejs"],
    "angular": ["angular"],
    "node.js": ["node.js", "nodejs", "node"],
    "fastapi": ["fastapi"],
    "django": ["django"],
    "flask": ["flask"],
    "spring": ["spring", "spring boot"],
    "graphql": ["graphql"],
    "rest": ["rest", "restful"],
    "grpc": ["grpc"],
    "microservices": ["microservices", "micro-services"],
    "distributed systems": ["distributed systems", "event-driven", "event driven", "streaming"],
    "system design": ["system design", "architecture"],
    "machine learning": ["machine learning", "ml", "deep learning"],
    "llm": ["llm", "large language model", "generative ai", "genai"],
    "pytorch": ["pytorch"],
    "huggingface": ["huggingface", "hugging face", "transformers"],
    "vllm": ["vllm"],
    "ray": ["ray"],
    "openai": ["openai"],
    "rag": ["rag", "retrieval augmented generation"],
    "vector search": ["vector search", "vector database", "vector-based"],
    "distributed training": ["distributed training"],
    "quantization": ["quantization", "quantized"],
    "pruning": ["pruning", "pruned"],
    "distillation": ["distillation"],
    "computer vision": ["computer vision"],
    "mlops": ["mlops"],
    "data science": ["data science"],
    "full-stack": ["full-stack", "full stack"],
    "tensorflow": ["tensorflow"],
    "pandas": ["pandas"],
    "numpy": ["numpy"],
    "data engineering": ["data engineering", "data pipeline", "etl"],
    "analytics": ["analytics", "data analysis"],
    "product management": ["product management", "product manager"],
    "project management": ["project management", "project manager"],
    "agile": ["agile", "scrum", "kanban"],
    "figma": ["figma"],
    "ux": ["ux", "user experience"],
    "ui": ["ui", "user interface"],
    "accessibility": ["accessibility", "a11y", "wcag"],
    "security": ["security", "appsec", "cybersecurity"],
    "observability": ["observability", "monitoring", "prometheus", "grafana"],
    "testing": ["testing", "unit tests", "pytest", "jest", "playwright"],
    "hebrew": ["hebrew", "עברית"],
    "english": ["english", "אנגלית"],
    "spanish": ["spanish", "español"],
    "french": ["french", "français"],
    "german": ["german", "deutsch"],
    "arabic": ["arabic", "ערבית", "العربية"],
    "russian": ["russian", "русский"],
}


def _alias_pattern(alias: str) -> re.Pattern[str]:
    escaped = re.escape(fold(alias))
    return re.compile(rf"(?<![\w]){escaped}(?![\w])", re.UNICODE)


def profile_aliases(profile_skills: Iterable[str]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for name in profile_skills:
        key = fold(name).strip()
        if key:
            result.setdefault(key, [key])
    return result


def find_skills(text: str, profile_skills: Iterable[str] = ()) -> list[tuple[str, str]]:
    """Return (canonical_key, matched_alias) pairs, longest alias first."""

    folded = fold(text or "")
    combined = {**SKILL_ALIASES, **profile_aliases(profile_skills)}
    candidates: list[tuple[str, str]] = []
    for key, aliases in combined.items():
        for alias in aliases:
            if not alias:
                continue
            if _alias_pattern(alias).search(folded):
                candidates.append((key, alias))
    # Prefer the longest matching alias to avoid "go" swallowing "golang".
    candidates.sort(key=lambda item: len(item[1]), reverse=True)
    seen: set[str] = set()
    result: list[tuple[str, str]] = []
    for key, alias in candidates:
        if key in seen:
            continue
        seen.add(key)
        result.append((key, alias))
    return result


def skill_label(key: str) -> str:
    labels = {
        "ci/cd": "CI/CD",
        "go": "Go",
        "python": "Python",
        "postgresql": "PostgreSQL",
        "kubernetes": "Kubernetes",
        "typescript": "TypeScript",
        "javascript": "JavaScript",
        "aws": "AWS",
        "gcp": "GCP",
        "llm": "LLM",
        "ux": "UX",
        "ui": "UI",
        "hebrew": "Hebrew",
        "english": "English",
    }
    return labels.get(key, key.replace("-", " ").title())
