# Car-Value-Retention
Machine learning project predicting used car value retention using multi-source listings

Target: retention_ratio = listing_price / original_msrp.
Status: starter repository. No vehicle listings, MSRP table, model results, or scraped data are included. Collect data only using access methods authorized by the source.

Project requirements
- At least 2 independent listing sources, each contributing 500+ listings before integration.
- At least 1,000 unique listings after preprocessing and deduplication.
- 3–5 makes, each with 3–5 models.
- At least 10 original listing attributes (engineered features do not count).
- Historical MSRP matched by make, model, year, and ideally trim.
- At least 2 meaningful description-derived features and an encoding technique for high-cardinality attributes.
- Compare 3+ regressors using at least 2 metrics, analyze feature importance and produce visualizations.
Recommended starting scope
Make	Models
Toyota	Camry, Corolla, RAV4
Honda	Civic, Accord, CR-V
Ford	Escape, Explorer, F-150
Chevrolet	Malibu, Equinox, Silverado 1500


Initial model years: 2017–2024. Record original MSRP and its source URL. Sites to evaluate for authorized access: Carvana, Facebook Marketplace, Craigslist, Cars.com. Do not assume automated scraping is permitted. Ask for permission or use a licensed/exportable dataset when necessary.
VS Code setup
1. Install Python 3.11+, Git, and VS Code.
2. Open this repository folder in VS Code, install recommended Python extensions, then select the .venv interpreter.
3. Create a virtual environment and install dependencies:
   macOS/Linux
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   Windows PowerShell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
4. Verify your environment:
   python -m pytest -q
   python main.py --help
5. Add approved data CSVs into data/raw/. Do not commit proprietary or restricted source data.
Current runnable commands
# Check input schema without writing a new dataset
python main.py validate --input data/raw/example_listings.csv

# Build a cleaned dataset from an authorized export plus an MSRP lookup
python main.py prepare --source-a data/raw/example_listings.csv --source-b data/raw/example_listings_b.csv --msrp data/raw/example_msrp.csv --output data/processed/integrated_cars.csv

# Train three baseline models on prepared data, when sufficient real data exists
python main.py train --input data/processed/integrated_cars.csv --output outputs/metrics.csv
The included example files are synthetic demonstration rows, not real data, and are intentionally insufficient for the assignment's sample-size requirement. The prepare command does not scrape sites; it expects CSV exports. The train command requires enough valid samples and features and reports any insufficiency clearly.
Folder structure
.

├── .github/workflows/tests.yml

├── .vscode/{extensions.json,settings.json}

├── data/

│   ├── raw/                      # authorized source exports and MSRP lookup

│   └── processed/                # standardized integrated data

├── notebooks/                    # exploratory analysis

├── outputs/{figures,models}/     # generated results

├── reports/                      # final report

├── src/

│   ├── collection/               # source-specific import stubs

│   ├── preprocessing/            # common schema, validation and joins

│   ├── features/                 # text and numeric feature generation

│   ├── models/                   # training and evaluation

│   └── visualization/            # plotting

├── tests/

├── main.py                       # CLI entry point

└── requirements.txt

Data contract
Required listing columns: source, listing_id, listing_price, make, model, model_year, trim, mileage, description. Recommended additional columns: vin, body_style, transmission, fuel_type, drivetrain, exterior_color, condition, location, seller_type, listing_url, collection_date.

Required MSRP columns: make, model, model_year, trim, original_msrp, msrp_source_url.

The starter merge uses exact normalized make/model/model_year/trim matches. Unmatched or nonpositive MSRP values are excluded with a warning. Verify source authenticity, trim correctness and duplication before analysis. In real data, clean and audit vehicle model/trim aliases carefully.
Data pipeline design
1. Import authorized source exports; preserve unmodified source files.
2. Validate types, standardize make/model/trim, remove bad prices and mileages.
3. Deduplicate by VIN when available, then by listing identity (including source).
4. Join to a verified MSRP lookup and calculate retention_ratio.
5. Extract seller-claimed text flags (one_owner_mentioned, service_records_mentioned) and age/mileage features.
6. Train Linear Regression, Random Forest and Gradient Boosting with a train-only preprocessing pipeline.
7. Compare MAE, RMSE and R²; export charts and interpretation artifacts in future iterations.
Important: Do not use listing_price, retention_ratio, or depreciation_percentage as predictor features, because they create target leakage. Because listing price is an asking price rather than a realized transaction price, the resulting ratio measures listing-price retention relative to MSRP.
Reproducibility and submission
- Commit source code, README, tests, required permitted datasets, plots and final report.
- Keep .venv/, caches, and large/private data out of Git (see .gitignore).
- Record collection date, source permissions, missing fields, and source URLs; cite MSRP sources.
- Report the number of rows per source before integration, after cleaning, and after deduplication.
- Add results, discussion, and a truthful AI-usage statement to reports/ before submission.
Push to GitHub
Create an empty repository on GitHub named CMPSC445-UsedCar-ML (no pre-created README, license, or .gitignore). From the project folder:
git init
git add .
git commit -m "Initialize CMPSC 445 used-car ML project"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/CMPSC445-UsedCar-ML.git
git push -u origin main
Replace YOUR_USERNAME with your username. Authenticate with GitHub through the browser or Git Credential Manager when prompted.
Academic integrity and AI-use log
Document your independent contributions, tools used to generate or review code, and any assistance with documentation or debugging. You are responsible for verifying all code, results, dataset rights, and report claims.
