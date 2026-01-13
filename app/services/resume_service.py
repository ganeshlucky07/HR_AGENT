import re
from typing import Dict, Iterable, List, Optional, Set


_WORD_RE = re.compile(r"[a-zA-Z0-9\+\#]+")


def _tokenize(text: str) -> List[str]:
    return [m.group(0).lower() for m in _WORD_RE.finditer(text)]


def _extract_skills_text(job_description: str) -> str:
    """Return only the skills/required skills/preferred skills section if present.

    This looks for lines that are section headings ending with ':' and containing
    the word 'skill', such as 'Required Skills:' or 'Preferred skills:'. For each
    such heading, subsequent non-empty lines are included until an empty line or
    a new non-skills heading is encountered. If no such section is found, the
    original description is returned unchanged so scoring still works.
    """

    if not job_description:
        return job_description

    lines = job_description.splitlines()
    selected: List[str] = []
    i = 0
    n = len(lines)

    # Pass 1: Prefer explicit skills sections like 'Required Skills:' followed by bullets.
    while i < n:
        line = lines[i]
        stripped = line.strip()
        lower = stripped.lower()

        # Detect headings like 'Required Skills:' / 'Preferred skills:' / 'Skills:'
        if stripped and stripped.endswith(":") and "skill" in lower:
            selected.append(line)
            i += 1

            # Collect following lines until a blank line or a new non-skills heading.
            while i < n:
                next_line = lines[i]
                next_stripped = next_line.strip()
                next_lower = next_stripped.lower()

                if not next_stripped:
                    break

                # Stop at a new section heading that is not a skills heading.
                if next_stripped.endswith(":") and "skill" not in next_lower:
                    break

                selected.append(next_line)
                i += 1

            continue

        i += 1

    # If we did not find a structured skills section, fall back to any line
    # that mentions 'skill' (e.g., 'Required skills Python, SQL').
    if not selected:
        loose_matches: List[str] = []
        for line in lines:
            if "skill" in line.strip().lower():
                loose_matches.append(line)

        if loose_matches:
            return "\n".join(loose_matches)

        # As a last resort, return the full description so scoring still works.
        return job_description

    return "\n".join(selected)


def _build_keywords(
    job_description: str,
    extra_keywords: Optional[Iterable[str]] = None,
) -> Set[str]:
    # Focus keyword extraction on the skills-related section of the job
    # description (e.g., "Required Skills:", "Preferred Skills:") so that
    # resume matching is primarily based on the listed skills.
    skills_text = _extract_skills_text(job_description or "")
    tokens = set(_tokenize(skills_text))
    if extra_keywords:
        tokens.update(k.lower() for k in extra_keywords if k)

    return {t for t in tokens if len(t) > 2}


def score_resume_against_job(
    resume_text: str,
    job_description: str,
    extra_keywords: Optional[Iterable[str]] = None,
) -> Dict[str, object]:
    """Compute a simple keyword-overlap score between resume and job description."""
    job_keywords = _build_keywords(job_description, extra_keywords)
    resume_tokens = set(_tokenize(resume_text))

    if not job_keywords:
        return {
            "skill_match_percent": 0.0,
            "matched_keywords": [],
            "missing_keywords": [],
            "final_score": 0.0,
        }

    matched = sorted(job_keywords & resume_tokens)
    missing = sorted(job_keywords - resume_tokens)

    match_ratio = len(matched) / len(job_keywords)
    skill_match_percent = round(match_ratio * 100, 2)
    final_score = skill_match_percent

    return {
        "skill_match_percent": skill_match_percent,
        "matched_keywords": matched,
        "missing_keywords": missing,
        "final_score": final_score,
    }
