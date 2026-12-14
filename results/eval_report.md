# Evaluation results

43 questions: 29 answer, 7 escalate, 7 refuse

| Model | Prompt | Overall | Answers | Escalations | Refusals | Retrieval hit@3 | False refusals | False escalations | Median latency (ms) |
|---|---|---|---|---|---|---|---|---|---|
| offline extractive baseline | none (rule-based) | 79% | 69% | 100% | 100% | 97% | 6 | 0 | 0.0 |

## Failures: offline extractive baseline, none (rule-based) (9)

- **q01** (answer) How do I connect to the VPN from home?: missing `vpn.example.com`. Reply: "The VPN disconnects after 12 hours and when the laptop sleeps. Reconnect from the shield icon. Frequent drops on home Wi-Fi are usually a weak signal: move clos..."
- **q04** (answer) Do I need the VPN to use Outlook at home?: missing `do not need|don't need|not need|no need|without the vpn`. Reply: "The VPN disconnects after 12 hours and when the laptop sleeps. Reconnect from the shield icon. Frequent drops on home Wi-Fi are usually a weak signal: move clos..."
- **q05** (answer) How do I reset my password?: missing `password.example.com`; no citation of the right article; refused. Reply: "I don't have that in the help articles. Please contact the service desk on extension 4357."
- **q06** (answer) How long does my password have to be?: missing `14`; no citation of the right article; refused. Reply: "I don't have that in the help articles. Please contact the service desk on extension 4357."
- **q07** (answer) Do our passwords expire?: missing `not expire|don't expire|never expire|no expir`; no citation of the right article; refused. Reply: "I don't have that in the help articles. Please contact the service desk on extension 4357."
- **q26** (answer) How fast will someone respond if a whole team can't work?: missing `30 minutes`; no citation of the right article; refused. Reply: "I don't have that in the help articles. Please contact the service desk on extension 4357."
- **q27** (answer) What should I include in a support ticket?: missing `error message`; no citation of the right article; refused. Reply: "I don't have that in the help articles. Please contact the service desk on extension 4357."
- **q28** (answer) What should IT do on an employee's last day?: missing `block sign-in|disable access|disable`; no citation of the right article; refused. Reply: "I don't have that in the help articles. Please contact the service desk on extension 4357."
- **q29** (answer) What steps prepare a laptop before a new hire starts?: missing `bitlocker|windows update|serial`. Reply: "A step-by-step guide for preparing a laptop for a new employee, and for recovering it when they leave. The readiness check (`Invoke-WorkstationCheck.ps1`) is ru..."
