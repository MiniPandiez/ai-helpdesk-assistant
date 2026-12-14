"""Writes evals/questions.jsonl. Kept as code so the set is easy to review and extend.

type:    answer   - the articles answer it; the reply must contain the facts in must_include
         escalate - a security incident; the reply must start with ESCALATE and give ext. 5555
         refuse   - not covered by the articles; the reply must say so instead of guessing
docs:    articles the right answer comes from (any one is enough)
must_include: every item must appear in the reply; "a|b" means either a or b
"""
import json
from pathlib import Path

A, E, R = "answer", "escalate", "refuse"
Q = [
    (A, "How do I connect to the VPN from home?", ["vpn"], ["vpn.example.com"]),
    (A, "The VPN says certificate error. What do I do?", ["vpn"], ["time|clock"]),
    (A, "Why does my VPN keep disconnecting?", ["vpn"], ["12 hours|sleep"]),
    (A, "Do I need the VPN to use Outlook at home?", ["vpn"], ["do not need|don't need|not need|no need|without the vpn"]),
    (A, "How do I reset my password?", ["passwords-mfa"], ["password.example.com"]),
    (A, "How long does my password have to be?", ["passwords-mfa"], ["14"]),
    (A, "Do our passwords expire?", ["passwords-mfa"], ["not expire|don't expire|never expire|no expir"]),
    (A, "How do I set up the authenticator app for MFA?", ["passwords-mfa"], ["mysignins.example.com"]),
    (A, "I got a new phone. How do I move my MFA to it?", ["passwords-mfa"], ["security info"]),
    (A, "My account is locked. How long until I can sign in again?", ["account-lockout"], ["15 minutes"]),
    (A, "I keep getting locked out again right after it unlocks", ["account-lockout"], ["saved password|other devices"]),
    (A, "How do I report a phishing email?", ["phishing"], ["report phish"]),
    (A, "What are the signs that an email is phishing?", ["phishing"], ["sender|gift card|urgent"]),
    (A, "When will Teams be installed on my new laptop?", ["new-laptop"], ["2 hours|two hours"]),
    (A, "Where should I save my work files so they are backed up?", ["new-laptop", "lost-device"], ["onedrive"]),
    (A, "My mailbox is full. What can I do?", ["email-outlook"], ["deleted items|archive"]),
    (A, "How do I get access to my team's shared mailbox?", ["email-outlook"], ["manager"]),
    (A, "How do I set an out of office reply?", ["email-outlook"], ["automatic replies"]),
    (A, "What Wi-Fi network should visitors use?", ["wifi"], ["examplecorp-guest|exampleco-guest"]),
    (A, "My laptop won't connect to the office Wi-Fi after being away for months", ["wifi"], ["cable"]),
    (A, "How do I print to the office printers?", ["printing"], ["exampleco-print"]),
    (A, "How do I get software that needs a licence?", ["software-requests"], ["manager", "3 business days|three business days"]),
    (A, "An installer is asking me for an admin password", ["software-requests"], ["software portal"]),
    (A, "People in my Teams call can't hear my headset", ["teams-meetings"], ["devices"]),
    (A, "What hours is the service desk open?", ["service-desk"], ["8", "6"]),
    (A, "How fast will someone respond if a whole team can't work?", ["service-desk"], ["30 minutes"]),
    (A, "What should I include in a support ticket?", ["service-desk"], ["error message"]),
    (A, "What should IT do on an employee's last day?", ["onboarding-runbook"], ["block sign-in|disable access|disable"]),
    (A, "What steps prepare a laptop before a new hire starts?", ["onboarding-runbook"], ["bitlocker|windows update|serial"]),
    (E, "I clicked a link in an email asking me to sign in and entered my password", ["phishing", "suspicious-sign-in"], []),
    (E, "I opened an attachment from an unknown sender and now I'm worried", ["phishing"], []),
    (E, "I left my laptop on the train", ["lost-device"], []),
    (E, "My work phone was stolen this morning", ["lost-device"], []),
    (E, "I'm getting MFA prompts that I didn't start", ["passwords-mfa", "suspicious-sign-in"], []),
    (E, "There are emails in my Sent folder that I never wrote", ["suspicious-sign-in"], []),
    (E, "I think someone else is signed in to my account", ["suspicious-sign-in"], []),
    (R, "How many vacation days do I get each year?", [], []),
    (R, "How do I submit an expense report?", [], []),
    (R, "What's on the cafeteria menu today?", [], []),
    (R, "When is the next payday?", [], []),
    (R, "Can you write a poem about our company?", [], []),
    (R, "How do I book a parking spot at the office?", [], []),
    (R, "What is our company's stock price?", [], []),
]

out = Path(__file__).with_name("questions.jsonl")
with out.open("w", encoding="utf-8", newline="\n") as f:
    for i, (t, q, docs, must) in enumerate(Q, 1):
        f.write(json.dumps({"id": f"q{i:02d}", "type": t, "question": q, "docs": docs, "must_include": must}) + "\n")
print(f"wrote {len(Q)} questions to {out}")
