"""
SAFE INDUSTRY ENRICHMENT PIPELINE
--------------------------------
- No guessing
- No hallucinations
- No overwriting original data
- Conservative, rule-based enrichment
- Designed for VS Code / laptop execution

INPUT  : companies_original.csv
OUTPUT : companies_enriched_FINAL.csv
"""

# ===============================
# IMPORTS
# ===============================

import pandas as pd
import requests
from bs4 import BeautifulSoup
import re


# ===============================
# FILE PATHS
# ===============================

INPUT_FILE = "companies_original.csv"
OUTPUT_FILE = "companies_enriched_FINAL.csv"


# ===============================
# CANONICAL INDUSTRY KEYWORDS
# (STRICT – NO GENERIC TERMS)
# ===============================

INDUSTRY_KEYWORDS = {
    "Software": [
        "software company",
        "enterprise software",
        "saas",
        "cloud platform"
    ],
    "Finance": [
        "financial services",
        "investment firm",
        "banking services"
    ],
    "Healthcare": [
        "healthcare provider",
        "medical clinic",
        "hospital"
    ],
    "Manufacturing": [
        "manufacturing facility",
        "manufacturer",
        "factory"
    ]
}


# ===============================
# CONSERVATIVE WEBSITE SCRAPER
# ===============================

def scrape_company_site(url: str) -> dict:
    """
    Scrapes ONLY low-risk structured signals.
    No semantic inference.
    """

    result = {
        "meta_description": None
    }

    try:
        response = requests.get(
            url,
            timeout=6,
            headers={"User-Agent": "Mozilla/5.0"}
        )

        if response.status_code != 200:
            return result

        soup = BeautifulSoup(response.text, "html.parser")

        meta = soup.find("meta", attrs={"name": "description"})
        if meta and meta.get("content"):
            result["meta_description"] = meta["content"].strip()

    except Exception:
        # Fail silently – enrichment must not crash pipeline
        pass

    return result


# ===============================
# SAFE INDUSTRY ENRICHMENT LOGIC
# ===============================

def enrich_industry(row: pd.Series):
    """
    Returns:
        (industry_clean, confidence, source)
    OR:
        (None, None, None) if evidence is weak
    """

    # Never overwrite existing industry
    if pd.notna(row.get("industry")):
        return None, None, None

    # Cannot enrich without website
    if pd.isna(row.get("website")):
        return None, None, None

    scraped = scrape_company_site(row["website"])
    description = scraped.get("meta_description")

    if not description:
        return None, None, None

    description = description.lower()
    matches = []

    for industry, keywords in INDUSTRY_KEYWORDS.items():
        if any(keyword in description for keyword in keywords):
            matches.append(industry)

    # Accept ONLY unambiguous single match
    if len(matches) == 1:
        return matches[0], 0.65, "meta_description_rule"

    return None, None, None


# ===============================
# MAIN EXECUTION
# ===============================

def main():

    print("Loading dataset...")
    df = pd.read_csv(INPUT_FILE)

    # Create enrichment columns
    df["industry_clean"] = pd.NA
    df["industry_confidence"] = pd.NA
    df["industry_source"] = pd.NA

    print("Running safe enrichment...")

    for idx, row in df.iterrows():
        industry, confidence, source = enrich_industry(row)

        if industry:
            df.at[idx, "industry_clean"] = industry
            df.at[idx, "industry_confidence"] = confidence
            df.at[idx, "industry_source"] = source

    # ===============================
    # VERIFICATION (MANDATORY)
    # ===============================

    # No enrichment without confidence
    assert df[
        df["industry_clean"].notna() &
        df["industry_confidence"].isna()
    ].empty, "ERROR: Enrichment without confidence detected"

    # No enrichment without website
    assert df[
        df["industry_clean"].notna() &
        df["website"].isna()
    ].empty, "ERROR: Enrichment without website detected"

    missing = df["industry"].isna().sum()
    enriched = df["industry_clean"].notna().sum()

    print(f"Missing industry: {missing} | Enriched: {enriched}")

    print("Saving enriched dataset...")
    df.to_csv(OUTPUT_FILE, index=False)

    print("Safe enrichment completed successfully.")


# ===============================
# ENTRY POINT
# ===============================

if __name__ == "__main__":
    main()
