"""A little bit about the author, embedded from https://aitanzil.me (works offline)."""

WEBSITE = "https://aitanzil.me"

PROFILE = {
    "name": "Ashraful Islam Tanzil",
    "headline": "AI/ML pipelines and full-stack software.",
    "short": "CS engineer (AI & Data Science) who runs model experiments on Kaggle and ships tools people actually use.",
    "summary": (
        "I explore machine learning problems, run model experiments on Kaggle, and build web applications "
        "around them. Mostly working in Python, PyTorch, TypeScript, and SQL - going from data prep and "
        "training scripts to APIs and clean interfaces."
    ),
    "location": "Dhaka, Bangladesh - working worldwide",
    "availability": "Open to AI/ML Engineer, Research Engineer, and Full-Stack roles, plus applied research collaborations.",
    "email": "ahmedtanzil174@gmail.com",
    "website": WEBSITE,
    "cv": WEBSITE + "/cv.pdf",
    "links": {
        "Website": WEBSITE,
        "GitHub": "https://github.com/ai-tanzil811",
        "Kaggle": "https://www.kaggle.com/ashrafulislamtanzil",
        "PyPI": "https://pypi.org/user/aitanzil/",
        "LinkedIn": "https://www.linkedin.com/in/ai-tanzil/",
        "Hugging Face": "https://huggingface.co/ai-tanzil",
        "Figma": "https://www.figma.com/@aitanzil",
    },
    "highlights": [
        ("~6.06M", "cells harmonized (COHERE, across 7 cohorts)"),
        ("2 -> 3", "PyPI packages: green-peft, tanzil ... and now gpu-mama"),
        ("AI + Web", "end-to-end systems: models, APIs, interfaces"),
        ("3.60 / 4.00", "CGPA - 4x UIU merit scholarship"),
    ],
    "skills": {
        "Languages": "Python, TypeScript, JavaScript, SQL, C/C++, Java, Bash",
        "ML & Research": "PyTorch, Hugging Face, PEFT, scikit-learn, Vision Transformers, Knowledge Distillation, Scanpy/AnnData, Pareto modeling",
        "Systems & Web": "Next.js, React, Node.js/Express, REST APIs, MySQL, Firebase, ESP32 + TinyML, Wazuh SIEM",
        "Tools": "Git & GitHub Actions, Kaggle/Colab, Vercel, PyPI packaging, Figma, LaTeX/TikZ",
    },
    "projects": [
        ("TinyML Fall-Detection Wearable", "Edge ML, IoT health monitoring",
         "Wrist-worn prototype that detects falls on-device and streams heart rate and SpO2 to a caregiver dashboard.",
         "ESP32-S3, Edge Impulse, TinyML, MPU6050"),
        ("Nirapod", "HCI research & UX prototyping",
         "Adaptive emergency-alert concept for stressful, low-connectivity situations.",
         "HCI, Figma, UX research"),
        ("SecureVoice", "Civic reporting platform",
         "Geotagged incident reporting with a Bangladesh incident map, status tracking and an admin dashboard.",
         "Node.js, Express, MySQL, Leaflet"),
        ("MediVault", "Pharmacy inventory & ordering",
         "Stock and expiry tracking, reservations and a normalized relational schema.",
         "MySQL, JavaScript"),
        ("tanzil: Terminal Portfolio", "Creator - CLI on PyPI",
         "Interactive command-line portfolio with mini-games; zero third-party runtime dependencies.",
         "Python, CLI, PyPI"),
        ("EarnNLearn", "Campus micro-job marketplace",
         "Student micro-job platform explored through system workflows, database planning and interface prototypes.",
         "System design, Figma, Database modeling"),
    ],
    "research": [
        ("GreenPEFT", "Green AI, LLM fine-tuning",
         "Decision-support framework for choosing a fine-tuning strategy under real constraints on quality, memory, runtime, energy, carbon and cost.",
         "Python, PyTorch, Transformers, PEFT"),
        ("COHERE", "Spatial proteomics, final-year design project",
         "Cross-cohort harmonization and representation transfer for cell-type annotation on cohorts a model has never seen.",
         "Python, PyTorch, Set Transformers, Representation Learning"),
        ("Frequency-Aware VLM Reliability", "Multimodal LLM reliability, UIU CSE research",
         "Training-free method for localizing where a vision-language model may hallucinate objects, using frequency-domain signals.",
         "Python, PyTorch, LLaVA-1.5, DCT"),
        ("Incident Replication Lab", "Applied security, university coursework",
         "Closed-environment retail data-leakage simulation for studying attack paths and the controls that detect them.",
         "React, Node.js, Python, Kali Linux"),
    ],
    "education": [
        ("United International University", "B.Sc. in Computer Science and Engineering - AI & Data Science track, CGPA 3.60/4.00, graduated 2026"),
        ("Government Science College, Dhaka", "Higher Secondary Certificate, GPA 5.00/5.00 (2020)"),
        ("Badda Alatunnessa Higher Secondary School", "Secondary School Certificate, GPA 5.00/5.00 (2018)"),
    ],
    "recognition": [
        "4x UIU Merit Scholarship - top 3% merit-based tuition waivers (25% and 50%)",
        "1st Place, Project Mechanical - Smart Fire Safety System using Arduino and GSM alerts, 2019",
        "JSC General Scholarship - Education Board scholarship for academic distinction, 2015",
        "Open-source artifacts - PyPI packages (green-peft, tanzil), a Kaggle dataset, and Hugging Face surrogate models",
    ],
    "ethos": [
        "Measure before optimizing.",
        "State limitations clearly.",
        "Ship the useful artifact.",
    ],
}


def author_line():
    return "%s - %s" % (PROFILE["name"], PROFILE["headline"])


def short_bio():
    return "%s is a %s" % (PROFILE["name"], PROFILE["short"][0].lower() + PROFILE["short"][1:])


def about_text():
    p = PROFILE
    lines = [
        "%s" % p["name"],
        "%s" % p["headline"],
        "%s" % p["location"],
        "",
        p["summary"],
        "",
        "Highlights",
    ]
    lines += ["  - %s  %s" % (a, b) for a, b in p["highlights"]]
    lines += ["", "Links"]
    lines += ["  %-13s %s" % (k + ":", v) for k, v in p["links"].items()]
    lines += ["  %-13s %s" % ("Email:", p["email"])]
    lines += ["", "Availability: " + p["availability"]]
    lines += ["", "From %s" % p["website"]]
    return "\n".join(lines)


def about_markdown(compact=False):
    p = PROFILE
    md = []
    md.append("# %s" % p["name"])
    md.append("**%s**  " % p["headline"])
    md.append("%s" % p["location"])
    md.append("")
    md.append(p["summary"])
    md.append("")
    md.append("## What I bring")
    for a, b in p["highlights"]:
        md.append("- **%s** - %s" % (a, b))
    if not compact:
        md.append("")
        md.append("## What I work with")
        for group, items in p["skills"].items():
            md.append("- **%s:** %s" % (group, items))
        md.append("")
        md.append("## Selected projects & research")
        for name, role, desc, tech in p["projects"][:4]:
            md.append("- **%s** (%s) - %s *(%s)*" % (name, role, desc, tech))
        for name, role, desc, tech in p["research"]:
            md.append("- **%s** (%s) - %s *(%s)*" % (name, role, desc, tech))
        md.append("")
        md.append("## Education")
        for school, detail in p["education"]:
            md.append("- **%s** - %s" % (school, detail))
        md.append("")
        md.append("## Recognition")
        for item in p["recognition"]:
            md.append("- %s" % item)
    md.append("")
    md.append("## Links")
    md.append("  ".join("[%s](%s)" % (k, v) for k, v in p["links"].items()))
    md.append("")
    md.append("*%s*" % " ".join(p["ethos"]))
    md.append("")
    md.append("Email: [%s](mailto:%s) - %s" % (p["email"], p["email"], p["availability"]))
    return "\n".join(md)
