import json
from pathlib import Path
from src.config import get_settings

SEED_DOCUMENTS = [
    {
        "doc_id": "fda_metformin_label",
        "title": "FDA Drug Label: Metformin Hydrochloride Tablets",
        "source_type": "FDA",
        "url": "https://dailymed.nlm.nih.gov/dailymed/",
        "text": (
            "INDICATIONS AND USAGE: Metformin hydrochloride is a biguanide indicated as an adjunct to diet and exercise "
            "to improve glycemic control in adults and pediatric patients 10 years of age and older with type 2 diabetes mellitus. "
            "RENAL IMPAIRMENT: Assess renal function (eGFR) prior to initiation and at least annually thereafter. Metformin is contraindicated "
            "in patients with an eGFR below 30 mL/min/1.73 m2. Initiation is not recommended in patients with eGFR between 30 and 45 mL/min/1.73 m2. "
            "BOXED WARNING - LACTIC ACIDOSIS: Risk factors include renal impairment, concomitant carbonic anhydrase inhibitors (topiramate), "
            "age 65 years or older, iodinated contrast studies, surgery, hypoxic states, excessive alcohol intake, and hepatic impairment."
        ),
    },
    {
        "doc_id": "fda_apixaban_warfarin",
        "title": "FDA Drug Label: Apixaban (Eliquis) & Anticoagulant Bleeding Profile",
        "source_type": "FDA",
        "url": "https://dailymed.nlm.nih.gov/dailymed/",
        "text": (
            "BLEEDING RISK AND COMPARISON WITH WARFARIN: In clinical trials (ARISTOTLE), apixaban demonstrated lower rates of major bleeding and "
            "intracranial hemorrhage compared with dose-adjusted warfarin (target INR 2.0-3.0). Both agents carry serious bleeding risks, elevated "
            "by concomitant antiplatelets (aspirin, clopidogrel), NSAIDs, SSRIs, or SNRIs. "
            "REVERSAL AGENTS: Life-threatening bleeding on apixaban is reversed with coagulation factor Xa (recombinant), inactivated-zhzo "
            "(andexanet alfa), or 4-factor prothrombin complex concentrate (4F-PCC). Warfarin is reversed with intravenous vitamin K plus 4F-PCC."
        ),
    },
    {
        "doc_id": "fda_lisinopril_label",
        "title": "FDA Drug Label: Lisinopril Tablets (ACE Inhibitor)",
        "source_type": "FDA",
        "url": "https://dailymed.nlm.nih.gov/dailymed/",
        "text": (
            "BOXED WARNING - FETAL TOXICITY: Discontinue lisinopril as soon as pregnancy is detected. "
            "ADVERSE REACTIONS AND INTERACTIONS: Common adverse effects include dry cough, dizziness, headache, and hyperkalemia. "
            "Potassium supplements, potassium-sparing diuretics (spironolactone), and salt substitutes increase hyperkalemia risk. "
            "NSAIDs may diminish antihypertensive effect and worsen renal function in volume-depleted patients."
        ),
    },
    {
        "doc_id": "medlineplus_headache_guide",
        "title": "MedlinePlus Clinical Guide: Tension Headaches vs. Migraine Evaluation",
        "source_type": "MedlinePlus",
        "url": "https://medlineplus.gov/headache.html",
        "text": (
            "TENSION-TYPE HEADACHE: Bilateral, pressing or tightening mild-to-moderate pain lasting 30 minutes to several days, not aggravated by routine "
            "physical activity and without nausea or vomiting. "
            "MIGRAINE: Moderate-to-severe unilateral throbbing pain lasting 4 to 72 hours if untreated, aggravated by routine physical activity, accompanied "
            "by nausea, vomiting, photophobia, and phonophobia. About 25-30% experience reversible visual or sensory aura. "
            "RED FLAG SYMPTOMS: Sudden severe thunderclap headache, fever, stiff neck, confusion, seizures, double vision, focal weakness, numbness, "
            "slurred speech, new headache after age 50, or headache following head trauma require urgent medical evaluation."
        ),
    },
    {
        "doc_id": "medlineplus_hypertension_lifestyle",
        "title": "MedlinePlus Guide: High Blood Pressure Monitoring & Complications",
        "source_type": "MedlinePlus",
        "url": "https://medlineplus.gov/highbloodpressure.html",
        "text": (
            "BLOOD PRESSURE CATEGORIES: Normal is below 120/80 mm Hg. Stage 1 hypertension is 130-139 or 80-89 mm Hg. Stage 2 is >= 140 or >= 90 mm Hg. "
            "HYPERTENSIVE CRISIS: Readings exceeding 180/120 mm Hg require immediate medical assessment, especially with chest pain, shortness of breath, "
            "back pain, numbness, vision changes, or difficulty speaking."
        ),
    },
    {
        "doc_id": "pubmed_polypharmacy_elderly",
        "title": "PubMed Clinical Review: High-Risk Drug Interactions in Older Adults",
        "source_type": "PubMed",
        "url": "https://pubmed.ncbi.nlm.nih.gov/",
        "text": (
            "COMMON HIGH-RISK COMBINATIONS: (1) Triple Whammy: Concurrent ACE inhibitor or ARB, diuretic, and NSAID markedly increases acute kidney "
            "injury risk. (2) Anticoagulant plus Antiplatelet/NSAID elevates upper GI and intracranial bleeding. (3) Opioids plus benzodiazepines "
            "or gabapentinoids increase respiratory depression and fall risk."
        ),
    },
]


def ensure_seed_files() -> Path:
    cfg = get_settings()
    cfg.raw_data_dir.mkdir(parents=True, exist_ok=True)
    seed_path = cfg.raw_data_dir / "seed_corpus.json"
    if not seed_path.exists():
        seed_path.write_text(json.dumps(SEED_DOCUMENTS, indent=2), encoding="utf-8")
    return seed_path
