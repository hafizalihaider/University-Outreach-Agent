@'
# University Outreach Agent

A local-first desktop application for managing university exchange outreach, organizing institutional information, preparing personalized email drafts, and connecting to Gmail through Google OAuth.

## Current Features

- **Dashboard:** Overview of university outreach and application activity.
- **Universities:** Manage university records and institutional contact information.
- **Email Templates:** Create and manage reusable outreach templates.
- **Bulk Email:** Generate separate, university-specific outreach drafts using local AI.
- **Gmail Connection:** Connect a Google account using OAuth 2.0.
- **Local Database:** Store university records, templates, campaigns, generated drafts, and synchronization metadata in SQLite.
- **Local AI:** Optional integration with Ollama for email generation.

## Technology Stack

- Python
- PySide6
- SQLite
- Google Gmail API
- Google OAuth 2.0
- keyring for secure local credential storage
- Ollama for optional local AI generation

## Requirements

- Python
- A Google account for Gmail integration
- Ollama installed locally if using AI-powered draft generation

## Installation

Clone the repository:

```powershell
git clone https://github.com/hafizalihaider/University-Outreach-Agent.git
cd University-Outreach-Agent