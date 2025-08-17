
import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

DOAC_WORDS = ["apixaban","rivaroxaban","edoxaban","dabigatran"]
ANTIPLATELETS = ["clopidogrel","prasugrel","ticagrelor"]
ANTICOAGS = DOAC_WORDS + ["warfarin","heparin","enoxaparin"]
ANTIEPILEPTICS = ["levetiracetam","phenytoin","lamotrigine","sodium valproate","carbamazepine","valproate","lacosamide"]
STEROIDS = ["dexamethasone","prednisolone","hydrocortisone"]
CHEMO_RT_WORDS = ["chemotherapy","radiotherapy","chemo","RT"]

RED_KEYWORDS = [
    # cranial emergencies
    "haemorrhage","hemorrhage","intracerebral haemorrhage","ich","subdural","epidural",
    "sah","subarachnoid","aneurysm","acute hydrocephalus","hydrocephalus","gcs 12","gcs 11","gcs 10","gcs 9",
    "midline shift","mass effect",
    # spine emergencies
    "cauda equina","ces","cord compression","mscc","unstable fracture"
]
YELLOW_KEYWORDS = [
    "tumour","tumor","meningioma","glioma","metastasis","metastases","avm","cavernoma",
    "disc prolapse","disc herniation","radiculopathy","myelopathy","cervical myelopathy"
]
INFECTION_KEYWORDS = ["infection","abscess","discitis","osteomyelitis","wound infection","cellulitis","sepsis"]
BENIGN_IMAGING_WORDS = ["benign","no acute","stable","degenerative","normal","no mass","no surgical lesion"]

@dataclass
class Fields:
    age: str
    presenting: str
    pmh: str
    mh: str
    sh: str
    oe: str
    imaging: str
    flags: Dict[str, bool]
    labs: Dict[str, str]

def _text_has_any(s: str, words: List[str]) -> bool:
    s_l = s.lower()
    return any(w in s_l for w in words)

def _on_doac(mh: str) -> bool:
    return _text_has_any(mh, DOAC_WORDS)

def detect_infection(fields: Fields) -> bool:
    if fields.flags.get("infection_suspected", False):
        return True
    text = " ".join([fields.presenting, fields.imaging])
    return _text_has_any(text, INFECTION_KEYWORDS)

def detect_operative_considered(fields: Fields) -> bool:
    if fields.flags.get("op_considered", False):
        return True
    text = " ".join([fields.presenting, fields.imaging, fields.oe])
    # heuristic triggers
    op_words = RED_KEYWORDS + ["decompression","evacuation","craniotomy","fixation"]
    return _text_has_any(text, op_words)

def compute_missing_info(fields: Fields) -> List[str]:
    missing = []
    if not fields.presenting.strip():
        missing.append("Presenting complaint + duration")
    if not fields.oe.strip():
        missing.append("O/e (GCS + relevant neuro findings)")
    if not fields.imaging.strip():
        missing.append("Imaging summary")

    # Conditional bundles
    if detect_infection(fields):
        if not fields.labs.get("CRP"):
            missing.append("CRP")
        if not fields.labs.get("WCC"):
            missing.append("WCC")
        if not fields.labs.get("Temperature"):
            missing.append("Temperature")
        if fields.labs.get("Blood cultures", "").lower() not in ["yes","taken","done"]:
            missing.append("Blood cultures")

    if detect_operative_considered(fields):
        for k in ["FBC","Coag","U&E","Group & Save"]:
            if not fields.labs.get(k):
                missing.append(k)
        if _on_doac(fields.mh):
            if not fields.labs.get("DOAC last dose/time"):
                missing.append("DOAC last dose/time")

    return missing

def _format_header_section(label: str, value: str) -> str:
    return f"{label}: {value if value.strip() else 'Not provided'}"

def _benign_imaging(imaging: str) -> bool:
    text = imaging.lower()
    return (_text_has_any(text, BENIGN_IMAGING_WORDS) 
            and not _text_has_any(text, ["haemorrhage","hemorrhage","bleed","mass effect","midline shift","abscess","discitis","mscc","cord compression"]))

def _classify_triage(fields: Fields) -> Tuple[str, str]:
    text = " ".join([fields.presenting, fields.imaging, fields.oe]).lower()
    if _text_has_any(text, RED_KEYWORDS):
        return "🔴", "Requires urgent transfer to CUH for assessment +/- management."
    if _text_has_any(text, YELLOW_KEYWORDS):
        return "🟠", "Refer for specialist input via appropriate clinic/MDT as per CUH pathways."
    return "🟢", "Conservative management locally; provide safety-netting and follow-up as appropriate."

def generate_summary(fields: Fields, include_triage_and_plan: bool) -> str:
    lines = []
    lines.append(_format_header_section("Age", fields.age if fields.age else "Not provided"))
    lines.append(_format_header_section("Presenting complaint + duration", fields.presenting))
    lines.append(_format_header_section("PMH", fields.pmh))
    lines.append(_format_header_section("MH (anticoagulants/antiplatelets, antiepileptics, steroids, chemo/RT)", fields.mh))
    lines.append(_format_header_section("SH (functional baseline)", fields.sh))
    lines.append(_format_header_section("O/e", fields.oe))
    lines.append(_format_header_section("Imaging summary", fields.imaging))

    if include_triage_and_plan:
        icon, plan_core = _classify_triage(fields)
        lines.append(f"Triage Status – {icon}")
        plan_lines = [plan_core]
        # Infection-specific neutral template step
        if detect_infection(fields):
            plan_lines.append("Initiate empirical CNS-cover IV antibiotics after cultures, in liaison with microbiology.")
        # Operative path + DOAC handling (neutral phrasing)
        if detect_operative_considered(fields) and _on_doac(fields.mh):
            plan_lines.append("Hold DOAC and document in notes as appropriate in liaison with haematology.")
        # VTE line rule: only if green and benign imaging and no transfer/intervention phrases in plan
        if icon == "🟢" and _benign_imaging(fields.imaging):
            plan_lines.append("Consider VTE prophylaxis if appropriate — defer to parent team based on overall risk/benefit.")

        lines.append("Plan")
        for pl in plan_lines:
            lines.append(f"- {pl}")
    else:
        # missing info only
        missing = compute_missing_info(fields)
        if missing:
            lines.append("Missing Information Required")
            for m in missing:
                lines.append(f"- {m}")

    return "\n".join(lines)

def generate_outputs(fields: Fields) -> Dict[str, str]:
    # Returns both modes: summary_only (with missing info if any) and final (triage+plan) if no missing.
    missing = compute_missing_info(fields)
    summary_only = generate_summary(fields, include_triage_and_plan=False)
    final = ""
    if not missing:
        final = generate_summary(fields, include_triage_and_plan=True)
    return {"summary_only": summary_only, "final": final, "missing": "\n".join(missing)}
