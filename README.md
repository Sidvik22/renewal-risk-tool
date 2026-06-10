# Renewal Risk Intelligence Tool

## Overview
An AI-powered analytics tool that predicts customer renewal risk by synthesizing 5 disparate data sources: usage metrics, support tickets, NPS responses, unstructured CSM notes, and product changelogs.

## Key Features
- **Multi-source reconciliation** - Handles inconsistent naming and missing data
- **Weighted risk scoring** - Combines 10+ signals (usage decline, support issues, NPS detraction, etc.)
- **LLM-powered analysis** - Extracts insights from messy CSM notes using Google Gemini AI
- **Changelog awareness** - Flags accounts affected by deprecations and breaking changes
- **Actionable outputs** - Risk tiers with plain-English explanations + CSV export + Streamlit dashboard

## Results on Provided Dataset
- **4 High-Risk Accounts** (BrightPath Solutions, Quantum Commerce, Meridian Health, Crescent Labs)
- **5 Medium-Risk Accounts**  
- **18 Low-Risk Accounts**

### High-Risk Accounts Details:
| Account | Risk Score | Key Signals |
|---------|------------|--------------|
| BrightPath Solutions | 110/100 | 38% API decline, 33% user drop, 10 P1 tickets, outdated SDK |
| Quantum Commerce | 90/100 | Old SDK, NPS Detractor (6), pricing complaints |
| Meridian Health | 80/100 | 37% API decline, 7 open tickets, outdated SDK |
| Crescent Labs | 75/100 | NPS Detractor (5), watching competitors, affected by deprecations |

## Non-Obvious Insight Discovered
> "Accounts using SDK v4.0.0 (affected by locale fallback bug fixed in v4.2.3) show normal usage metrics but high churn risk when they have >3 locale-related tickets. This pattern is invisible to simple rules engines checking only 'usage decline' or 'support ticket count'."

## Technology Stack
- **Python 3.9+** - Core logic and data processing
- **Pandas** - Data manipulation and analysis
- **Google Gemini AI** - Unstructured text analysis (free tier)
- **Streamlit** - Interactive dashboard
- **Plotly** - Data visualization

## Installation & Setup

### Prerequisites
- Python 3.9 or higher
- Google Gemini API key (free at https://aistudio.google.com)

### Steps

1. **Clone the repository**
```bash
git clone https://github.com/YOUR_USERNAME/renewal-risk-tool.git
cd renewal-risk-tool