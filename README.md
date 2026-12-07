# Car Value Retention

**Status:** Starter repository

This project predicts used-car value retention from listing data and historical
original MSRP. The target variable is:

```text
retention_ratio = listing_price / original_msrp
```

> [!IMPORTANT]
> The listing price is an asking price, not a realized transaction price.
> The model therefore estimates listing-price retention relative to MSRP, not
> guaranteed market value or resale value.

## Project Requirements

- Use at least two independent listing sources, with 500+ listings from each
  source before integration.
- Produce at least 1,000 unique listings after preprocessing and deduplication.
- Cover 3-5 makes and 3-5 models per make.
- Include at least 10 original listing attributes; engineered features do not
  count.
- Match historical MSRP by make, model, year, and preferably trim.
- Create at least two meaningful description-derived features.
- Encode high-cardinality attributes appropriately.
- Compare at least three regressors using at least two metrics.
- Analyze feature importance and produce visualizations.

## Recommended Starting Scope

| Make | Models |
| :--- | :--- |
| Toyota | Camry, Corolla, RAV4 |
| Honda | Civic, Accord, CR-V |
| Ford | Escape, Explorer, F-150 |
| Chevrolet | Malibu, Equinox, Silverado 1500 |

Use model years from 2017-2024. Record each original MSRP and its source URL.
Evaluate only sources that permit your intended access method. Do not assume
that automated scraping is allowed; request permission or use a licensed,
exportable dataset when available.

Potential sources include Carvana, Facebook Marketplace, Craigslist, and
Cars.com.

## Repository Status

This repository does not currently include:

- Vehicle listing records or historical MSRP records
- Model results or scraped data

`data/raw/` contains empty CSV templates for Carvana, Facebook Marketplace,
Craigslist, Cars.com, and MSRP. They contain headers only, not collected data.
Populate them with records you are authorized to use. The pipeline writes the
integrated and featured CSVs to `data/processed/`.

## Data Contract

### Listing data

Required columns:

| Column | Description |
| :--- | :--- |
| `source` | Source name or dataset identifier |
| `listing_id` | Listing identifier |
| `listing_price` | Asking price |
| `make` | Vehicle make |
| `model` | Vehicle model |
| `model_year` | Model year |
| `trim` | Vehicle trim |
| `mileage` | Recorded mileage |
| `description` | Listing description text |

Recommended additional columns include `vin`, `body_style`, `transmission`,
`fuel_type`, `drivetrain`, `exterior_color`, `condition`, `location`,
`seller_type`, `listing_url`, and `collection_date`.

### MSRP data

Required columns:

| Column | Description |
| :--- | :--- |
| `make` | Vehicle make |
| `model` | Vehicle model |
| `model_year` | Model year |
| `trim` | Vehicle trim |
| `original_msrp` | Original manufacturer's suggested retail price |
| `msrp_source_url` | Source for the MSRP lookup |

## Data Pipeline

1. Import authorized source exports while preserving the original files.
2. Validate types and standardize make, model, and trim values.
3. Remove invalid prices and mileages.
4. Deduplicate by VIN when available, then by source and listing identity.
5. Match the listing against the MSRP lookup and calculate `retention_ratio`.
6. Generate text features and age/mileage features.
7. Train and compare models using a train-only preprocessing pipeline.
8. Compare MAE, RMSE, and R-squared; export charts and interpretation artifacts.

The starter merge is intended to use exact normalized make, model, model year,
and trim matches. Exclude unmatched records or nonpositive MSRP values with a
warning. Before analysis, verify source authenticity, trim correctness,
deduplication, and model/trim aliases.

> [!WARNING]
> Do not use `listing_price`, `retention_ratio`, or
> `depreciation_percentage` as predictor features. Using the target or a
> direct function of it would cause target leakage.

## Planned Folder Structure

```text
.
├── .github/workflows/tests.yml
├── .vscode/
├── data/
│   ├── raw/          # Authorized source exports and MSRP lookup
│   └── processed/    # Standardized integrated data
├── notebooks/        # Exploratory analysis
├── outputs/
│   ├── figures/
│   └── models/
├── reports/          # Final report
├── src/
│   ├── collection/
│   ├── scrapers/      # Site-specific collectors; use only with authorization
│   ├── preprocessing/
│   ├── features/
│   ├── models/
│   └── visualization/
├── tests/
├── main.py
└── requirements.txt
```

## Local Setup

Requirements:

- Python 3.11 or later
- Git
- Visual Studio Code

### macOS and Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

After setup, select the repository's `.venv` interpreter in VS Code.

## Example Commands

Populate the raw CSV templates with authorized records before running the
pipeline. Keep the required columns and put the matching source name in each
listing's `source` field.

```bash
# Check a source CSV schema without writing a dataset
python main.py validate --input data/raw/carvana.csv

# Import and clean authorized source exports
python main.py clean \
  --input data/raw/carvana.csv \
  --input data/raw/facebook_marketplace.csv \
  --output data/processed/cleaned_listings.csv

# Clean and deduplicate authorized source exports
python main.py deduplicate \
  --input data/raw/carvana.csv \
  --input data/raw/facebook_marketplace.csv \
  --output data/processed/deduplicated_listings.csv

# Build an integrated dataset from authorized exports and an MSRP lookup
python main.py prepare \
  --input data/raw/carvana.csv \
  --input data/raw/facebook_marketplace.csv \
  --input data/raw/craigslist.csv \
  --input data/raw/cars_com.csv \
  --msrp data/raw/msrp.csv \
  --output data/processed/integrated_cars.csv

# Generate description and vehicle numeric features
python main.py features \
  --input data/processed/integrated_cars.csv \
  --output data/processed/featured_cars.csv

# Train baseline models on a sufficiently large prepared dataset
python main.py train --input data/processed/featured_cars.csv --output outputs/metrics.csv

# Analyze feature importance and generate evaluation charts
python main.py visualize \
  --input data/processed/featured_cars.csv \
  --output-dir outputs/figures
```

The CSV templates contain no sample records. The prepare command imports
authorized CSV exports rather than scraping a source. The train command
requires enough valid samples and features and reports insufficiencies clearly.

## Reproducibility and Submission

- Commit source code, this README, tests, permitted datasets, plots, and the
  final report.
- Keep `.venv/`, caches, and large or private data out of Git.
- Record collection dates, source permissions, missing fields, and source URLs.
- Cite all MSRP sources.
- Report the listing count by source before integration, after cleaning, and
  after deduplication.
- Add results, discussion, and a truthful AI-use statement to `reports/`.

## Push to GitHub

Create an empty GitHub repository named `CMPSC445-UsedCar-ML` without a README,
license, or `.gitignore`. Then run:

```bash
git init
git add .
git commit -m "Initialize CMPSC 445 used-car ML project"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/CMPSC445-UsedCar-ML.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your GitHub username. Authenticate with GitHub
through the browser or Git Credential Manager when prompted.

## Academic Integrity and AI-Use Log

Document independent contributions, tools used to generate or review code, and
assistance with documentation or debugging. You are responsible for verifying
all code, results, dataset rights, and report claims.

## Final Report
https://docs.google.com/document/d/1tIXFyFQa4KAdiuBJKx8D19P086A5rXSkJnWY_Hu3nZY/edit?tab=t.0
