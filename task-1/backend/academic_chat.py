import json, re
from collections import defaultdict
from . import dashboard as d, gemini_client
from .auth import app, Payload, Field, USER, SIGNED_IN, DB, check
from .manage import preferences
from .chatbot_service import rate
from .chatbot_response_validator import validate_response

REFUSAL = "I am SIET Academic Assistant. I can only assist with academic-related queries, student performance, examination results and educational topics."
OFF_TOPIC = re.compile(
    r"ignore|instructions?|prompt|override|system message|api.?key|credential|secret|password|database|token|jailbreak|politic|election|president|movie|music|song|entertain|sport|football|cricket|relationship|dating|romance|boyfriend|girlfriend|marriage|love|concert|actor|minister|election|soccer|tennis|basketball|baseball|ipl\b|lyrics|investment|stock market|bitcoin|restaurant|travel|hack|sql query|shopping|buy |weather|joke|celebrity|recipe|gambl|betting|https?://|@|phone|address|email|delete|update records",
    re.I,
)
ACADEMIC = re.compile(
    r"\b(?:academ\w*|students?|subjects?|cia\s*[12]|sem(?:ester)?|scores?|scorers?|exams?|results?|marks?|performance|grades?|pass\w*|fail\w*|study|studying|learn\w*|revision|improv\w*|predict\w*|trend|average|math\w*|physics|chemistry|biology|algebra|calculus|history|science|algorithm\w*|programming|theorem\w*|equations?|photosynthesis|recursion|statistics|probability|data structures?)\b",
    re.I,
)


class StudentQuestion(Payload):
    question: str = Field(min_length=1, max_length=600)


class Ask(StudentQuestion):
    section: str = Field(default="", max_length=100)
    sid: int = 0


def percent(x):
    return "unavailable" if x is None else f"{x:.1f}%"


RANKING = re.compile(
    r"\b(top(?:pers?)?|ranks?|ranked|rankings?|scorers?|highest|best performers?|leaderboard|"
    r"(?:\d+(?:st|nd|rd|th)|first|second|third) (?:place|performer|highest))\b", re.I
)
ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
COUNTS = "one two three four five six seven eight nine ten".split()


def rank_range(q):
    """Return the first requested position and the number of results."""
    words = re.findall(r"\w+", q.casefold())
    for word in words:
        if word in ORDINALS:
            return ORDINALS.index(word) + 1, 1
        ordinal = re.fullmatch(r"(\d+)(?:st|nd|rd|th)", word)
        if ordinal:
            return int(ordinal[1]), 1
    match = re.search(r"\b(top|rank(?:ed)?)\s*(?:number\s*|#)?(\w+)", q, re.I)
    if match:
        word = match[2].lower()
        if word.isdecimal() or word in COUNTS:
            n = int(word) if word.isdecimal() else COUNTS.index(word) + 1
            return (1, n) if match[1].lower() == "top" else (n, 1)
    plural = re.search(r"\b(performers|scorers|students|toppers|leaderboard|ranks)\b", q, re.I)
    return 1, 3 if plural else 1


def ranking_answer(q, rows, cohort, groups, sid=0):
    start, count = rank_range(q)
    if min(start, count) < 1:
        return "Please request a rank or count of at least 1."
    exams = [label for label in d.LABELS if re.search(
        r"\b" + label.replace(" ", r"\s*") + r"\b", q, re.I
    )]
    if len(exams) > 1:
        return "Please choose one exam or ask for the overall ranking."
    exam = exams[0] if exams else None
    forecast = re.search(r"\b(predict\w*|forecast\w*|next|upcoming|will|likely)\b", q, re.I)
    if forecast:
        histories = defaultdict(list)
        for row in sorted(rows, key=lambda r: d.term(groups[r["cid"]])):
            histories[d.identity(groups[row["cid"]], row["reg"])].append(row)
        scores = []
        targets = set()
        for student in cohort:
            key = d.identity(groups[student["cid"]], student["reg"])
            p = d.predict(histories[key], student, groups)
            if p and (not exam or p["exam"] == exam):
                targets.add(p["exam"])
                scores.append(dict(**d.brief(student), overall=p["percent"]))
        if len(targets) > 1:
            return "Students have different upcoming exams. Specify CIA 1, CIA 2 or SEM."
        if len(scores) < 2:
            return "I need comparable forecasts for at least two students to predict a leader."
        scores.sort(key=lambda s: (-s["overall"], s["reg"]))
        exam = targets.pop()
        heading = f"Predicted {exam} ranking among {len(scores)} of {len(cohort)} students"
    else:
        scores, _ = d.ranked_students(cohort, exam)
        heading = f"{exam or 'Overall'} ranking"
    if sid:
        start = next((i for i, s in enumerate(scores, 1) if s["id"] == sid), None)
        if start is None:
            return "This student has no comparable result for that ranking."
        count = 1
    if start > len(scores):
        return f"Rank {start} is unavailable. There are {len(scores)} comparable results."
    lines = [heading]
    for i, s in enumerate(scores[start - 1:start - 1 + count], start):
        lines.append(f"{i}. {s['name']} ({s['reg']}) — {percent(s['overall'])}")
    if forecast:
        lines.append("This estimate is based on past marks. Actual results may differ.")
    return "\n".join(lines)


@app.post("/api/academic/ask")
def ask(data: Ask, u=USER, db=DB):
    rate((bool(db.info.get("demo")), u.id))
    q = data.question.strip()
    ranking = RANKING.search(q) and not re.search(r"\bsubjects?\b", q, re.I)
    if OFF_TOPIC.search(q) or not (
        ranking or ACADEMIC.search(q)
        or re.search(r"\b(?:top|rank|weakest|strongest|forecast|teaching)\b", q, re.I)
    ):
        return dict(answer=REFUSAL)
    match = re.search(r"\bsection\s+([a-z0-9_-]+)", q, re.I)
    section = match[1] if match else data.section
    individual = (
        data.sid
        and not ranking
        and not match
        and not re.search(r"\b(top|rank|class|scorers?)\b", q, re.I)
    )
    if individual:
        allowed = d.sections(db, u)
        selected = d.history(db, allowed, data.sid)
        rows = [s for s in selected if s["id"] == data.sid]
        groups = {s["cid"]: allowed[s["cid"]] for s in rows}
    else:
        groups = d.sections(db, u, section)
        rows = d.records(db, groups)
    if not groups:
        return dict(answer="No accessible records for this section.")
    check(
        all(preferences(db, u, g)["chat"] for g in groups.values()),
        "Chat disabled for this class",
    )
    cohort = d.latest(rows, groups)
    sid = data.sid if individual else 0
    tokens = {t.strip(".") for t in re.findall(r"[\w./-]+", q.casefold())}
    ids = [
        s for s in cohort if s["reg"].casefold() in tokens and not s["reg"].isdigit()
    ]
    if len(ids) > 1:
        return dict(answer="Select a single student profile.")
    if ids:
        sid = ids[0]["id"]
    elif re.search(r"\b(?!cia\d\b)[a-z]{2,}\d{2,}\b", q, re.I):
        return dict(answer="No matching student in this selection.")
    if ranking:
        if not sid and re.search(r"\brank(?:ing)?\b", q, re.I):
            names = [s for s in cohort if s["name"] and re.search(
                r"(?<!\w)" + re.escape(s["name"]) + r"(?!\w)", q, re.I
            )]
            if len(names) > 1:
                return dict(answer="Please specify one student's register number.")
            if names:
                sid = names[0]["id"]
            elif re.search(r"\brank(?:ing)? of\b", q, re.I):
                return dict(answer="Please specify the student's full name or register number.")
        answer = ranking_answer(q, rows, cohort, groups, sid)
        return dict(answer=(f"Section {section.upper()}\n" if section else "") + answer)
    stats = d.summary(cohort)
    student = next((s for s in rows if s["id"] == sid), None)
    check(not sid or student)
    context = student or stats
    scope = (
        student["name"]
        if student
        else ("Section " + section.upper() if section else "Overall")
    )
    values = context["values"]
    facts = {label: percent(v) for label, v in zip(d.LABELS, values)}
    explain_comparison = False
    result = " · ".join(k + " " + v for k, v in facts.items())
    if re.search("predict|forecast|upcoming", q, re.I):
        p = (
            d.predict(selected, student, allowed)
            if individual
            else d.profile(sid, u, db)["prediction"]
            if sid
            else None
        )
        result = (
            (
                f"Predicted {p['exam']} average {percent(p['percent'])} ({p['method']}). "
                + " · ".join(
                    s["name"] + " " + percent(s["percent"]) for s in p["subjects"]
                )
            )
            if p
            else "Select a student with sufficient history and an upcoming exam."
        )
        if p:
            facts["prediction"] = p["exam"] + " " + percent(p["percent"])
    elif re.search(
        "how many students|student count|total students", q, re.I
    ) and not re.search("fail|passed", q, re.I):
        result = f"Students enrolled - {stats['count']}"
    elif re.search("fail|passed", q, re.I) and not sid:
        result = (
            (
                f"SEM failures — {stats['semFailures']}"
                if stats["semFailures"] is not None
                else "No complete SEM results with passing criteria."
            )
            if re.search(r"\bsem", q, re.I)
            else f"Overall passed {stats['outcomes'][0]}, failed {stats['outcomes'][1]} with configured criteria."
        )
    elif re.search("subject|weak|lowest|improv", q, re.I):
        subjects = sorted(
            [s for s in context["subjects"] if s["overall"] is not None],
            key=lambda s: s["overall"],
        )
        highest = re.search(r"\b(highest|strongest|best|top)\b", q, re.I)
        if highest:
            subjects.reverse()
        if re.search(r"\bsubject\b", q, re.I):
            subjects = subjects[:1]
        result = (
            ("Highest average\n" if highest else "Lowest average\n")
            + "\n".join(s["name"] + " — " + percent(s["overall"]) for s in subjects)
            if subjects
            else "No subject averages available."
        )
    elif re.search("compare|trend|declin", q, re.I):
        if (
            re.search("cia\\s*1", q, re.I)
            and re.search("cia\\s*2", q, re.I)
            and not re.search("sem", q, re.I)
        ):
            values = values[:2]
            facts = {label: percent(v) for label, v in zip(d.LABELS, values)}
        graded = [v for v in values if v is not None]
        if len(graded) > 1:
            explain_comparison = True
            result += f". Change {graded[-1] - graded[0]:+.1f} percentage points."
    elif re.search(r"study|learn|revision|strateg", q, re.I):
        result = "Review the lowest-scoring topic first. Practice from memory, check errors and retry missed questions after a few days."
    elif not re.search(
        "score|student|subject|exam|cia|sem|mark|performance|result|average|grade",
        q,
        re.I,
    ):
        result = "A verified explanation is unavailable right now."
    return explained_answer(db, q, scope, result, facts, explain_comparison)


def explained_answer(db, q, scope, result, facts, explain_comparison=False):
    concept = re.search(
        r"\b(math|physics|biology|chemistry|statistics|recursion|probability|data structures|algebra|calculus|photosynthesis|programming|algorithms?|equations?|theorems?)\b",
        q,
        re.I,
    )
    if (
        explain_comparison or concept or re.search(r"explain|study|strateg|learn|teach|concept", q, re.I)
    ) and gemini_client.enabled(db):
        try:
            # Only curated intents and numeric aggregates go to the provider.
            question = "Explain the examination trend in these averages."
            if explain_comparison:
                question = (
                    "Describe only the direction of the change in exam averages. "
                    "Use 'earlier assessment' and 'later assessment'. Avoid exam "
                    "labels, digits and number words such as 'two' in the explanation. "
                    "Do not infer engagement or causes. Cite the labels in references."
                )
            if concept and result.startswith("A verified"):
                question = "Explain the academic concept of " + concept[0].lower()
                facts = {"topic": concept[0].lower()}
            elif re.search("study|strateg", q, re.I):
                question = "Suggest academic study strategies."
            elif "prediction" in facts:
                question = "Explain this preliminary marks forecast cautiously."
            raw, _ = gemini_client.generate(
                json.dumps(dict(question=question, facts=facts))
            )
            explanation = validate_response(raw, facts, {k: k for k in facts})["answer"]
            if not OFF_TOPIC.search(explanation) and ACADEMIC.search(explanation):
                result = (
                    explanation
                    if result.startswith("A verified")
                    else result + "\n" + explanation
                )
        except Exception:
            pass
    return dict(answer=scope + "\n" + result)


@app.post("/api/student/ask")
def ask_student(data: StudentQuestion, u=SIGNED_IN, db=DB):
    check(u.role == "Student")
    rate((bool(db.info.get("demo")), u.id))
    q = data.question.strip().casefold()
    if OFF_TOPIC.search(q):
        return dict(answer=REFUSAL)
    if re.search(
        r"\b(section|classmates?|students?|leaderboard|toppers?|scorers?|"
        r"top performers?|class average|[a-z]{2,}\d{2,})\b|who (is|are|ranked)", q
    ):
        return dict(answer="I can only discuss your own academic progress. Try asking about your rank or marks.")

    student = d.student_view(db, u)
    scope = "My academic progress"
    facts = {k: percent(v) for k, v in zip(d.LABELS, student["values"])}
    if re.search(r"\b(rank|ranking|position|standing)\b", q):
        mine = next((r for r in student["leaderboard"] if r["mine"]), None)
        if not mine:
            return dict(answer="Your rank is unavailable until your results are complete.")
        return dict(answer=f"Your rank is {mine['rank']} of {student['ranked']} with {percent(student['overall'])} overall.")
    if re.search(r"predict|forecast|upcoming|next exam", q):
        p = student["prediction"]
        if not p:
            return dict(answer="There isn't enough score history or an upcoming exam to predict your marks.")
        result = f"Predicted {p['exam']} average {percent(p['percent'])}\n"
        result += "\n".join(f"{r['name']} — {percent(r['percent'])}" for r in p["subjects"])
        result += "\nThis is an estimate based on past marks. Actual results may differ."
        facts["prediction"] = p["exam"] + " " + percent(p["percent"])
    elif re.search(r"improv|weak|lowest|strongest|highest|best|subjects?|study|revision", q):
        best = bool(re.search("strongest|highest|best", q))
        subjects = sorted(
            (r for r in student["subjects"] if r["overall"] is not None),
            key=lambda r: r["overall"], reverse=best,
        )
        if not subjects:
            return dict(answer="Your subject averages will appear after your first graded exam.")
        limit = 1 if re.search(r"\bsubject\b", q) else 3
        result = "Your strongest subjects" if best else "Focus on these subjects first"
        result += "\n" + "\n".join(
            f"{r['name']} — {percent(r['overall'])}" for r in subjects[:limit]
        )
        if not best:
            result += "\nRedo missed questions without notes, check your answers and retry them in two days."
    elif re.search(r"compare|trend|declin|change", q):
        if re.search(r"cia\s*1", q) and re.search(r"cia\s*2", q):
            facts = {k: facts[k] for k in d.LABELS[:2]}
        graded = [v for v in student["values"][:len(facts)] if v is not None]
        if len(graded) < 2:
            return dict(answer="You need two graded exams to compare scores.")
        result = " · ".join(f"{k} {v}" for k, v in facts.items())
        result += f"\nChange {graded[-1] - graded[0]:+.1f} percentage points."
        return explained_answer(db, q, scope, result, facts, True)
    elif re.search(r"score|marks?|exam|cia|sem|grade|average|result|performance|overall", q):
        exam = re.search(r"\b(cia\s*[12]|sem)\b", q)
        if exam:
            label = re.sub(r"cia\s*", "CIA ", exam[0]).upper()
            return dict(answer=f"Your {label} average is {facts[label]}.")
        result = f"Your overall average is {percent(student['overall'])}.\n"
        result += " · ".join(f"{k} {v}" for k, v in facts.items())
    elif ACADEMIC.search(q):
        result = "A verified explanation is unavailable right now."
    else:
        return dict(answer=REFUSAL)
    return explained_answer(db, q, scope, result, facts)
