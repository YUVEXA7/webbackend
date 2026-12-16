"""Canonical catalog seed for the six Yuvexa courses.

Content mirrors the existing website catalog (``website/src/data/courses.js``).
Course fees are intentionally absent: seeded courses keep ``price_paise = NULL``
until authoritative pricing is supplied.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SeedCourse:
    slug: str
    sort_order: int
    title: str
    badge: str
    summary: str
    intro: str
    topics_label: str
    topics: tuple[str, ...]
    roles_label: str | None
    roles: tuple[str, ...]
    projects_label: str | None
    projects: tuple[str, ...]
    note: str | None
    card_tags: tuple[str, ...]
    meta: str


SEED_COURSES: tuple[SeedCourse, ...] = (
    SeedCourse(
        slug="generative-ai-llm-engineering",
        sort_order=1,
        title="Generative AI & LLM Engineering",
        badge="AI & LLM",
        summary="Build real applications with large language models, retrieval systems, and APIs.",
        intro=(
            "Students learn to build real applications with large language models, "
            "retrieval systems, and APIs—working with model APIs, vector databases, "
            "and evaluation along the way."
        ),
        topics_label="Topics covered",
        topics=(
            "Large Language Models",
            "RAG",
            "LLM APIs",
            "AI Chatbot Development",
            "Vector Databases",
            "LLM Evaluation",
        ),
        roles_label="Potential roles",
        roles=(
            "GenAI Developer",
            "LLM Application Engineer",
            "AI Software Developer",
        ),
        projects_label=None,
        projects=(),
        note=None,
        card_tags=("LLMs", "RAG", "LLM APIs"),
        meta="6 core topics · 3 role paths",
    ),
    SeedCourse(
        slug="ai-engineering",
        sort_order=2,
        title="AI Engineering",
        badge="AI Engineering",
        summary="Integrate AI models into software applications and deploy usable solutions.",
        intro=(
            "Go beyond simply learning to use AI tools. Students learn to integrate AI "
            "models into software applications, build backend systems, and deploy usable "
            "solutions."
        ),
        topics_label="Topics covered",
        topics=(
            "Python",
            "AI APIs",
            "Model Integration",
            "Backend Development",
            "AI Application Architecture",
            "Deployment",
        ),
        roles_label="Potential roles",
        roles=(
            "AI Engineer",
            "Applied AI Engineer",
            "AI Application Developer",
        ),
        projects_label=None,
        projects=(),
        note=None,
        card_tags=("Python", "AI APIs", "Deployment"),
        meta="6 core topics · 3 role paths",
    ),
    SeedCourse(
        slug="data-analytics-business-intelligence",
        sort_order=3,
        title="Data Analytics & Business Intelligence",
        badge="Data & BI",
        summary="Turn raw data into clear decisions with dashboards, models, and business metrics.",
        intro=(
            "Build an end-to-end analytics foundation—from Excel and SQL to Python, "
            "Power BI, and data modeling—and apply it to real business metrics, case "
            "studies, and portfolio projects."
        ),
        topics_label="Course components",
        topics=(
            "Excel for Business Analytics",
            "SQL",
            "Python for Data Analysis",
            "Power BI",
            "Data Visualization",
            "Data Modeling",
            "Business Metrics & KPI Analysis",
            "Industry Projects",
            "Business Case Studies",
            "Portfolio Development",
        ),
        roles_label=None,
        roles=(),
        projects_label="Practical project examples",
        projects=(
            "Sales performance dashboard",
            "Customer retention analysis",
            "Financial performance analysis",
            "Supply chain analytics",
            "HR analytics",
            "Marketing campaign analysis",
        ),
        note=(
            "Students should finish with projects they can demonstrate in interviews, "
            "not just certificates."
        ),
        card_tags=("SQL", "Power BI", "Data Modeling"),
        meta="10 components · 6 projects",
    ),
    SeedCourse(
        slug="cybersecurity-ethical-hacking",
        sort_order=4,
        title="Cybersecurity & Ethical Hacking",
        badge="Cybersecurity",
        summary="Learn to defend systems, assess vulnerabilities, and respond to security threats.",
        intro=(
            "Start with cybersecurity and network fundamentals, then work into ethical "
            "hacking, vulnerability assessment and penetration testing, web application "
            "security, SOC operations, and incident response."
        ),
        topics_label="Topics covered",
        topics=(
            "Cybersecurity Fundamentals",
            "Network Security",
            "Ethical Hacking Fundamentals",
            "Vulnerability Assessment & Penetration Testing (VAPT)",
            "Web Application Security",
            "Linux & Security Tools",
            "Security Operations Center (SOC)",
            "Threat Detection & Incident Response",
            "Cloud Security Fundamentals",
        ),
        roles_label="Potential roles",
        roles=(
            "Cybersecurity Analyst",
            "SOC Analyst (L1)",
            "Junior Penetration Tester",
            "Vulnerability Assessment Analyst",
            "Information Security Analyst",
            "Security Operations Associate",
            "Junior Security Consultant",
        ),
        projects_label=None,
        projects=(),
        note=None,
        card_tags=("Network Security", "VAPT", "SOC"),
        meta="9 core topics · 7 role paths",
    ),
    SeedCourse(
        slug="ai-powered-digital-marketing-growth",
        sort_order=5,
        title="AI-Powered Digital Marketing & Growth",
        badge="Digital Marketing",
        summary=(
            "Plan, create, and optimize campaigns using AI tools and data-driven growth strategies."
        ),
        intro=(
            "Cover digital marketing fundamentals while applying AI tools to content, SEO "
            "and generative engine optimization, social media, performance marketing, "
            "email and CRM automation, and conversion-focused growth."
        ),
        topics_label="Topics covered",
        topics=(
            "Digital Marketing Fundamentals",
            "AI-Powered Content Creation",
            "SEO & Generative Engine Optimization (GEO)",
            "Social Media Marketing & Automation",
            "Performance Marketing & Paid Advertising",
            "Marketing Analytics & Data-Driven Strategies",
            "Email Marketing & CRM Automation",
            "AI Tools for Marketing",
            "Growth Hacking & Conversion Optimization",
            "Campaign Management & Lead Generation",
        ),
        roles_label="Potential roles",
        roles=(
            "Digital Marketing Analyst",
            "Performance Marketing Associate",
            "SEO Specialist",
            "Growth Marketing Associate",
            "Marketing Automation Specialist",
            "Social Media Strategist",
            "Digital Marketing Executive",
            "Marketing Analytics Associate",
        ),
        projects_label=None,
        projects=(),
        note=None,
        card_tags=("SEO & GEO", "Performance Marketing", "Marketing Analytics"),
        meta="10 core topics · 8 role paths",
    ),
    SeedCourse(
        slug="embedded-systems",
        sort_order=6,
        title="Embedded Systems",
        badge="Embedded Systems",
        summary="Program microcontrollers and bring hardware–software products to life.",
        intro=(
            "Work from embedded C and microcontroller architecture through ARM, Arduino "
            "and ESP32, and RTOS fundamentals to embedded Linux, hardware–software "
            "integration, debugging, and testing."
        ),
        topics_label="Topics covered",
        topics=(
            "Embedded C Programming",
            "Microcontroller Architecture",
            "ARM Fundamentals",
            "Arduino & ESP32",
            "RTOS Fundamentals",
            "Embedded Linux Fundamentals",
            "UART, SPI, I2C, CAN Protocols",
            "Sensor & Actuator Interfacing",
            "Hardware-Software Integration",
            "Debugging & Testing",
            "Embedded Systems Projects",
        ),
        roles_label="Potential roles",
        roles=(
            "Embedded Software Engineer",
            "Firmware Developer",
            "Embedded Systems Engineer",
            "Junior Firmware Engineer",
            "Hardware-Software Integration Engineer",
            "Embedded Testing Engineer",
        ),
        projects_label=None,
        projects=(),
        note=None,
        card_tags=("Embedded C", "ARM & ESP32", "RTOS"),
        meta="11 core topics · 6 role paths",
    ),
)
