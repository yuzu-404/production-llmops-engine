from datetime import datetime, timezone

POLICY = "For this demo organization, open the login page, choose Forgot password, and follow the reset link emailed to your work address."
FAQ = {
    "how do i reset my password?", "how do i reset my login password?",
    "how can i reset my password?", "what are the steps to change my login password?"
}


def dispatch(question):
    if question.strip().lower() in FAQ:
        return "password_runbook", POLICY
    if "time" in question.lower():
        return "utc_clock", datetime.now(timezone.utc).isoformat()
    return "general_help", "Answer briefly. Do not claim access to company or user records."
