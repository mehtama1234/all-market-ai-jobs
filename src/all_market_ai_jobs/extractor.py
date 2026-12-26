"""Deterministic extraction of job families, seniority, stacks, verticals, geography, and salaries."""
from __future__ import annotations

import html
import re
from typing import Any

AI_TITLE_RE = re.compile(
    r"\b("
    r"artificial intelligence|gen\s?ai|generative ai|llm|large language model|"
    r"machine learning|ml\s+engineer|ml\s+scientist|ml\s+platform|mlops|ai\s+engineer|"
    r"ai\s+architect|ai\s+scientist|ai\s+research|ai\s+product|ai\s+governance|"
    r"ai\s+safety|ai\s+security|ai\s+platform|ai\s+infrastructure|ai\s+solutions|"
    r"ai\s+automation|ai\s+developer|ai\s+specialist|ai\s+ops|ai\s+lead|ai\s+director|"
    r"deep learning|computer vision|nlp|natural language|speech\s+scientist|"
    r"data\s+scientist|applied\s+scientist|research\s+scientist|agentic|"
    r"robotics|autonomy|autonomous|perception\s+engineer|cuda|triton|"
    r"gpu\s+kernel|compiler\s+engineer|inference\s+engineer|rag\s+engineer|"
    r"model\s+risk|prompt\s+engineer|forward\s+deployed|voice\s+ai|multimodal"
    r")\b",
    re.IGNORECASE,
)

JOB_FAMILY_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("JF09 · Security, Safety & Model Risk", re.compile(r"\b(ai\s+security|red\s?team|model\s+risk|mrm|ai\s+safety|trust\s*&?\s*safety|guardrail|adversarial|cybersecurity.*ai|ai.*security)\b", re.IGNORECASE)),
    ("JF10 · Clinical, Bio & Regulated AI", re.compile(r"\b(clinical\s+ai|biostat|bioinformatics|computational\s+biolog|genomics|drug\s+discovery|radiology|fhir|hipaa|21\s*cfr|medical\s+imaging)\b", re.IGNORECASE)),
    ("JF08 · Robotics & Physical AI", re.compile(r"\b(robotics|autonomous\s+vehicle|autonomy|slam|manipulation|sim-to-real|embodied|perception|lidar|adas|drone|physical\s+ai)\b", re.IGNORECASE)),
    ("JF07 · AI Hardware & Custom Silicon", re.compile(r"\b(asic|silicon|rtl|verilog|fpga|chiplet|photonics|soc\s+architect|hardware\s+architect|accelerator\s+architect)\b", re.IGNORECASE)),
    ("JF06 · GPU Kernels, Compilers & Training Infra", re.compile(r"\b(cuda|triton|mlir|llvm|kernel\s+engineer|gpu\s+performance|distributed\s+training|nccl|cutlass|compiler)\b", re.IGNORECASE)),
    ("JF05 · Inference, Serving & AI Platform", re.compile(r"\b(inference|serving|vllm|sglang|tensorrt|ai\s+platform|ml\s+platform|mlops|llmops|ai\s+infrastructure|model\s+deployment)\b", re.IGNORECASE)),
    ("JF04 · Agents & Autonomous Coding", re.compile(r"\b(agentic|multi-agent|ai\s+agent|coding\s+agent|copilot|mcp|tool\s+use|workflow\s+automation|ai\s+automation|n8n|zapier)\b", re.IGNORECASE)),
    ("JF02 · Post-Training, RL & Alignment", re.compile(r"\b(post-training|rlhf|dpo|grpo|fine-tun|alignment|reinforcement\s+learning|synthetic\s+data|evaluation|evals)\b", re.IGNORECASE)),
    ("JF01 · Frontier Research & Pre-Training", re.compile(r"\b(research\s+scientist|applied\s+scientist|foundation\s+model|pre-training|world\s+model|interpretability|multimodal\s+research)\b", re.IGNORECASE)),
    ("JF11 · Forward-Deployed & AI Solutions/GTM", re.compile(r"\b(forward\s+deployed|solutions\s+architect|field\s+cto|sales\s+engineer|customer\s+engineer|ai\s+consultant|implementation\s+engineer|solutions\s+engineer)\b", re.IGNORECASE)),
    ("JF12 · AI Product, Design & Governance Ops", re.compile(r"\b(product\s+manager|program\s+manager|ai\s+governance|ai\s+policy|responsible\s+ai|ai\s+ethics|ai\s+strategy|ai\s+director|vp.*ai|head\s+of\s+ai|product\s+designer)\b", re.IGNORECASE)),
    ("JF03 · Applied AI, RAG & Data Science", re.compile(r"\b(data\s+scientist|machine\s+learning|rag|retrieval|nlp|computer\s+vision|gen\s?ai|generative\s+ai|llm|ai\s+engineer|deep\s+learning|voice\s+ai)\b", re.IGNORECASE)),
]

SENIORITY_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("Exec / VP / Director", re.compile(r"\b(vp|vice\s+president|svp|evp|director|head\s+of|chief\s+ai|cto|distinguished|fellow|founding)\b", re.IGNORECASE)),
    ("Staff / Principal / Lead", re.compile(r"\b(staff|principal|lead|architect|manager|sr\.?\s+manager)\b", re.IGNORECASE)),
    ("Senior", re.compile(r"\b(senior|sr\.?|iii|level\s*3|l5|l6)\b", re.IGNORECASE)),
    ("Intern / Entry", re.compile(r"\b(intern|co-op|new\s+grad|entry|junior|associate|apprentice)\b", re.IGNORECASE)),
]

VERTICAL_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("Healthcare & Biotech", re.compile(r"\b(healthcare|clinical|patient|hospital|pharma|biotech|genomics|medical|ehr|hipaa|therapeutics|diagnostics)\b", re.IGNORECASE)),
    ("Fintech, Banking & Insurance", re.compile(r"\b(fintech|banking|payments|underwriting|insurance|trading|quant|credit|fraud|lending|wealth|crypto|defi)\b", re.IGNORECASE)),
    ("Cybersecurity & Trust", re.compile(r"\b(cybersecurity|soc\b|threat\s+intel|siem|vulnerability|penetration|zero\s+trust|fraud\s+detection|identity)\b", re.IGNORECASE)),
    ("DevTools, Cloud & AI Infra", re.compile(r"\b(developer\s+tools|devtools|ci/cd|kubernetes|observability|cloud\s+infrastructure|gpu\s+cloud|inference\s+engine|api\s+platform|sdk)\b", re.IGNORECASE)),
    ("Robotics, Mobility & Hardware", re.compile(r"\b(robotics|autonomous\s+vehicle|drone|manufacturing|warehouse|supply\s+chain|semiconductor|hardware|embedded|lidar)\b", re.IGNORECASE)),
    ("Commerce, Retail & Media", re.compile(r"\b(e-commerce|ecommerce|retail|marketplace|advertising|adtech|media|gaming|streaming|creator|content)\b", re.IGNORECASE)),
    ("Legal, Gov & Defense", re.compile(r"\b(legaltech|contract\s+review|law\s+firm|defense|government|public\s+sector|fedramp|clearance|compliance\s+platform)\b", re.IGNORECASE)),
    ("Sales, Marketing & RevOps", re.compile(r"\b(crm|sales\s+enablement|revops|marketing\s+automation|customer\s+support|contact\s+center|helpdesk|growth)\b", re.IGNORECASE)),
    ("Enterprise SaaS & B2B", re.compile(r"\b(b2b|saas|enterprise|workflow|erp|analytics|data\s+platform|productivity)\b", re.IGNORECASE)),
]

CLOUD_AI_PATTERNS: dict[str, re.Pattern[str]] = {
    "Python": re.compile(r"\b(python)\b", re.IGNORECASE),
    "AWS / Bedrock": re.compile(r"\b(aws|amazon\s+web\s+services|bedrock|sagemaker)\b", re.IGNORECASE),
    "Azure / Azure OpenAI": re.compile(r"\b(azure|azure\s+openai|copilot\s+studio)\b", re.IGNORECASE),
    "GCP / Vertex AI": re.compile(r"\b(gcp|google\s+cloud|vertex\s+ai|bigquery|gemini)\b", re.IGNORECASE),
    "OpenAI / GPT": re.compile(r"\b(openai|gpt-4|gpt-5|chatgpt)\b", re.IGNORECASE),
    "Anthropic / Claude": re.compile(r"\b(anthropic|claude|claude\s+code)\b", re.IGNORECASE),
    "PyTorch": re.compile(r"\b(pytorch)\b", re.IGNORECASE),
    "TensorFlow / JAX": re.compile(r"\b(tensorflow|keras|jax)\b", re.IGNORECASE),
    "RAG / Vector Search": re.compile(r"\b(\brag\b|retrieval[- ]augmented|vector\s+database|pinecone|weaviate|qdrant|pgvector|faiss|elasticsearch|opensearch)\b", re.IGNORECASE),
    "LangChain / LangGraph / MCP": re.compile(r"\b(langchain|langgraph|llamaindex|crewai|autogen|model\s+context\s+protocol|\bmcp\b)\b", re.IGNORECASE),
    "Kubernetes / Docker": re.compile(r"\b(kubernetes|\bk8s\b|docker|helm|ray\b)\b", re.IGNORECASE),
    "Hugging Face": re.compile(r"\b(hugging\s?face|transformers)\b", re.IGNORECASE),
    "Fine-Tuning / LoRA / RLHF": re.compile(r"\b(fine-tun|lora|qlora|rlhf|dpo|grpo|peft|post-training)\b", re.IGNORECASE),
    "vLLM / SGLang / TensorRT": re.compile(r"\b(vllm|sglang|tensorrt|triton\s+inference|onnx\s+runtime)\b", re.IGNORECASE),
    "CUDA / Triton Kernels": re.compile(r"\b(cuda|cutlass|triton|nccl|rocm)\b", re.IGNORECASE),
    "Databricks": re.compile(r"\b(databricks|mlflow|delta\s+lake)\b", re.IGNORECASE),
    "Snowflake": re.compile(r"\b(snowflake|cortex\s+ai)\b", re.IGNORECASE),
    "TypeScript / Next.js / React": re.compile(r"\b(typescript|next\.?js|react|node\.?js)\b", re.IGNORECASE),
    "AI Coding & Workflow Tools (Cursor / n8n / Zapier)": re.compile(r"\b(cursor|n8n|zapier|make\.com|windsurf|github\s+copilot)\b", re.IGNORECASE),
    "Voice / Realtime Audio (LiveKit / Whisper)": re.compile(r"\b(livekit|whisper|elevenlabs|deepgram|webrtc|voice\s+agent|tts\b|stt\b)\b", re.IGNORECASE),
}

LEGACY_ENTERPRISE_PATTERNS: dict[str, re.Pattern[str]] = {
    "Kafka / Spark / Airflow / dbt": re.compile(r"\b(kafka|pyspark|apache\s+spark|airflow|\bdbt\b)\b", re.IGNORECASE),
    "Salesforce / HubSpot CRM": re.compile(r"\b(salesforce|agentforce|hubspot)\b", re.IGNORECASE),
    "SAP / S4HANA": re.compile(r"\b(\bsap\b|s/4hana|s4hana)\b", re.IGNORECASE),
    "ServiceNow": re.compile(r"\b(servicenow)\b", re.IGNORECASE),
    "SharePoint / M365": re.compile(r"\b(sharepoint|microsoft\s+365|power\s+bi|dynamics\s+365)\b", re.IGNORECASE),
    "Epic / HL7 / FHIR": re.compile(r"\b(\bepic\b|cerner|\bfhir\b|\bhl7\b|\behr\b)\b", re.IGNORECASE),
    "Oracle ERP / DB": re.compile(r"\b(oracle\s+erp|oracle\s+cloud|netsuite|pl/sql)\b", re.IGNORECASE),
}

COMPLIANCE_PATTERNS: dict[str, re.Pattern[str]] = {
    "GDPR / CCPA / Privacy": re.compile(r"\b(gdpr|ccpa|\bpii\b|data\s+privacy)\b", re.IGNORECASE),
    "SOC 2 / ISO 27001 / ISO 42001": re.compile(r"\b(soc\s?2|iso\s?27001|iso\s?42001)\b", re.IGNORECASE),
    "HIPAA / PHI": re.compile(r"\b(hipaa|\bphi\b|hitrust)\b", re.IGNORECASE),
    "FedRAMP / Clearance / CMMC": re.compile(r"\b(fedramp|cmmc|secret\s+clearance|top\s+secret|itar)\b", re.IGNORECASE),
    "EU AI Act / NIST AI RMF": re.compile(r"\b(eu\s+ai\s+act|nist|ai\s+rmf)\b", re.IGNORECASE),
    "FDA / 21 CFR / GxP": re.compile(r"\b(21\s*cfr|\bfda\b|\bgxp\b|samd)\b", re.IGNORECASE),
    "SR 11-7 / PCI-DSS / SOX": re.compile(r"\b(sr\s?11-7|model\s+risk|pci[- ]dss|\bsox\b|finra)\b", re.IGNORECASE),
}

SALARY_FULL_RE = re.compile(
    r"\$\s*([0-9]{2,3}(?:,[0-9]{3})+)\s*(?:[-–—to]+)\s*\$?\s*([0-9]{2,3}(?:,[0-9]{3})+)",
    re.IGNORECASE,
)
SALARY_K_RE = re.compile(
    r"\$\s*([0-9]{2,3})\s*[kK]\s*(?:[-–—to]+)\s*\$?\s*([0-9]{2,3})\s*[kK]",
)


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def is_ai_posting(title: str, description: str = "", tags: list[str] | None = None) -> bool:
    if AI_TITLE_RE.search(title or ""):
        return True
    tag_text = " ".join(tags or [])
    if re.search(r"\b(ai|artificial intelligence|machine learning|llm|mlops|data science|nlp|deep learning|genai)\b", tag_text, re.IGNORECASE):
        if re.search(r"\b(engineer|scientist|architect|developer|researcher|analyst|manager|lead|director|specialist)\b", title or "", re.IGNORECASE):
            return True
    tech_title = re.search(
        r"\b(engineer|scientist|architect|researcher|developer|analyst|product\s+manager|director|vp|lead|specialist)\b",
        title or "",
        re.IGNORECASE,
    )
    if tech_title and description:
        hits = len(
            re.findall(
                r"\b(large language model|\bllm\b|generative ai|gen\s?ai|pytorch|\brag\b|fine-tun|machine learning|deep learning|vllm|langgraph|agentic|bedrock|azure openai)\b",
                description[:3500],
                re.IGNORECASE,
            )
        )
        return hits >= 2
    return False


def classify_job_family(title: str, description: str = "") -> str:
    t = title or ""
    for family, pat in JOB_FAMILY_RULES:
        if pat.search(t):
            return family
    combined = f"{t} {description[:1500]}"
    for family, pat in JOB_FAMILY_RULES:
        if pat.search(combined):
            return family
    return "JF03 · Applied AI, RAG & Data Science"


def classify_seniority(title: str) -> str:
    t = title or ""
    for level, pat in SENIORITY_RULES:
        if pat.search(t):
            return level
    return "Mid / IC"


def classify_work_mode(location: str, description: str = "", is_remote_hint: bool | None = None) -> str:
    loc = f"{location} {description[:500]}".lower()
    if "hybrid" in loc:
        return "Hybrid"
    if "remote" in loc or "worldwide" in loc or "anywhere" in loc or is_remote_hint is True:
        return "Remote"
    if "on-site" in loc or "onsite" in loc or "in-office" in loc or is_remote_hint is False:
        return "Onsite"
    return "Unspecified"


def classify_region(location: str) -> str:
    loc = (location or "").lower()
    if not loc or "worldwide" in loc or "anywhere" in loc or "global" in loc:
        return "Global / Worldwide"
    if re.search(r"\b(usa|united states|u\.s\.|us only|san francisco|new york|seattle|austin|boston|chicago|los angeles|california|texas|nyc|sf\b|bay area)\b", loc):
        return "United States"
    if re.search(r"\b(germany|berlin|munich|uk|united kingdom|london|france|paris|europe|eu\b|emea|netherlands|amsterdam|spain|poland|switzerland|ireland|sweden)\b", loc):
        return "Europe / UK"
    if re.search(r"\b(canada|toronto|vancouver|montreal|north america)\b", loc):
        return "Canada / North America"
    if re.search(r"\b(india|singapore|japan|australia|apac|sydney|tokyo|bengaluru|bangalore)\b", loc):
        return "APAC"
    if re.search(r"\b(latam|brazil|mexico|argentina|colombia|latin america)\b", loc):
        return "Latin America"
    return "Other / Regional"


def classify_vertical(company: str, title: str, description: str) -> str:
    text = f"{company} {title} {description[:2000]}"
    for vert, pat in VERTICAL_RULES:
        if pat.search(text):
            return vert
    return "General / Unspecified"


def extract_salary_range(text: str) -> tuple[int | None, int | None, str]:
    if not text:
        return None, None, ""
    for m in SALARY_FULL_RE.finditer(text):
        lo = int(m.group(1).replace(",", ""))
        hi = int(m.group(2).replace(",", ""))
        if 40_000 <= lo <= hi <= 900_000:
            return lo, hi, "USD"
    for m in SALARY_K_RE.finditer(text):
        lo = int(m.group(1)) * 1000
        hi = int(m.group(2)) * 1000
        if 40_000 <= lo <= hi <= 900_000:
            return lo, hi, "USD"
    return None, None, ""


def extract_tags(text: str, catalog: dict[str, re.Pattern[str]]) -> list[str]:
    if not text:
        return []
    return [name for name, pat in catalog.items() if pat.search(text)]


def analyze_posting(
    company: str,
    title: str,
    location: str,
    description: str,
    *,
    is_remote_hint: bool | None = None,
    api_salary_min: int | None = None,
    api_salary_max: int | None = None,
    api_currency: str = "",
) -> dict[str, Any]:
    clean_desc = strip_html(description)
    combined = f"{title}\n{clean_desc}"
    sal_lo, sal_hi, curr = api_salary_min, api_salary_max, (api_currency or "").upper()
    if sal_lo and sal_hi and (sal_lo < 25_000 or sal_hi > 950_000 or sal_lo > sal_hi):
        sal_lo, sal_hi, curr = None, None, ""
    if not sal_lo:
        sal_lo, sal_hi, curr = extract_salary_range(clean_desc)
    return {
        "job_family": classify_job_family(title, clean_desc),
        "seniority": classify_seniority(title),
        "work_mode": classify_work_mode(location, clean_desc, is_remote_hint=is_remote_hint),
        "region": classify_region(location),
        "vertical": classify_vertical(company, title, clean_desc),
        "salary_min": sal_lo,
        "salary_max": sal_hi,
        "salary_currency": curr,
        "cloud_ai_tags": extract_tags(combined, CLOUD_AI_PATTERNS),
        "legacy_tags": extract_tags(combined, LEGACY_ENTERPRISE_PATTERNS),
        "compliance_tags": extract_tags(combined, COMPLIANCE_PATTERNS),
    }
