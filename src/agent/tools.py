from datetime import datetime, timezone

POLICY = "For this demo organization, open the login page, choose Forgot password, and follow the reset link emailed to your work address."
# Only generic password-help language can enter the shared cache.
PUBLIC_WORDS = set("""
how can could do does i one a an the my your our to for of is are what which
steps process procedure please tell me go about changing change resetting reset
recover recovering forgotten forgot lost password passwords login account work
help with need way instructions get back access again where find you explain
""".split())


def public_reset_question(question):
    import re
    text = question.lower().strip().rstrip("?!.")
    words = set(text.split())
    actions = {"change", "changing", "reset", "resetting", "recover", "recovering",
               "forgot", "forgotten", "lost"}
    return bool(re.fullmatch(r"[a-z ]+", text) and words <= PUBLIC_WORDS
                and words & {"password", "passwords"} and words & actions)


def dispatch(question):
    if public_reset_question(question):
        return "password_runbook", POLICY
    if "time" in question.lower():
        return "utc_clock", datetime.now(timezone.utc).isoformat()
    return "general_help", "Answer briefly. Do not claim access to company or user records."
