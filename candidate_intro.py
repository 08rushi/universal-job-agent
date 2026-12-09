"""Local deterministic introduction draft; no external AI or personal identifiers."""

def draft_intro(profile,job):
    skills=profile.get("skills")
    required=job.get("required_skills")
    years=profile.get("experience_years")
    if not isinstance(skills,list) or not isinstance(required,list) or not all(isinstance(s,str) for s in skills+required):
        raise ValueError("Verified skill lists required")
    if type(years) not in (int,float) or not 0<=years<=80:
        raise ValueError("Verified experience required")
    matched=sorted(set(s.strip().lower() for s in skills if s.strip()) & set(s.strip().lower() for s in required if s.strip()))
    if not matched:
        raise ValueError("No verified matching skills")
    if any(len(s)>60 or not all(c.isalnum() or c in " .+#-/" for c in s) for s in matched):
        raise ValueError("Invalid skill label")
    text=("Hello, I am interested in this opportunity. I have "
          +str(years)+" years of overall professional experience. My relevant skills include "
          +", ".join(matched[:8])+". I would welcome the opportunity to discuss how my experience aligns with your requirements. Thank you for considering my application.")
    return {"draft":text,"matched_skills":matched,"review_required":True,"submitted":False,"generation":"local_template"}
