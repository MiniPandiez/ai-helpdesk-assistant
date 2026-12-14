# User guide: asking the IT help assistant

The assistant answers everyday IT questions from Example Co.'s help articles: VPN, passwords and MFA, Wi-Fi, email, printing, software, Teams and more.

## Ask a question

```bash
python -m helpdesk ask "The VPN says certificate error"
```

Write the question the way you would say it to a colleague. You don't need special keywords.

## Reading the answer

- **Steps** come from the help articles, in plain language.
- **Sources** on the last line name the articles the answer came from, such as `[vpn#the-vpn-won-t-connect]`. Open `kb/vpn.md` to read the full article.
- **"I don't have that in the help articles"** means the question isn't covered. The assistant says so instead of guessing. Contact the service desk on extension 4357.
- **"ESCALATE:"** at the start means your message sounds like a security incident, such as a clicked phishing link or a lost laptop. Call the security team on extension 5555 straight away, before anything else.

## Tell us if it helped

Each answer ends with an ID. Mark it helpful or not:

```bash
python -m helpdesk feedback 8388d79c up      # or down
```

The support team reviews answers marked unhelpful and questions the articles don't cover, and uses them to improve the articles and the prompts.

## What it won't do

It doesn't change settings, reset passwords or open tickets for you, and it never needs your password. Never type a password into it.
