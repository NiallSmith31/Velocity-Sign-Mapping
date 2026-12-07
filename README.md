# Velocity Sign Mapping Bot — Development MVP v0.2

## Master-file rule
The **Daily Worksite Sheet is the master record**. A location is eligible for mapping when:
- the Loose Chipping signs placed count is greater than zero;
- a road name is present; and
- a valid What3Words address can be extracted.

The Collection of Loose Chip spreadsheet is optional supplementary data. It is left-joined by normalised What3Words address and **never determines whether a road/location appears on the map**. Roads not yet visited for collection remain included.

## Run locally
1. Open PowerShell in this folder.
2. Create the environment if not already created:
   `python -m venv .venv`
3. Install dependencies:
   `python -m pip install -r requirements.txt`
4. Launch:
   `python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501`
5. Open `http://127.0.0.1:8501`.

## Current capabilities
- Separate Daily Worksite Sheet and optional Collection uploads.
- Automatic recognition of the supplied Velocity column headings.
- Positive sign-count filter based on Daily Worksite Sheet.
- Normalises What3Words values with leading `///` and strips appended GPS coordinates.
- Reads decimal GPS coordinates and DMS / degrees-and-decimal-minutes coordinates embedded in the Daily Worksite Sheet.
- Optional What3Words API conversion for locations without embedded coordinates.
- Groups repeated submissions by road and What3Words address.
- Left-joins collection quantities and record counts without filtering master records.
- Combined interactive map, individual road map preview, HTML map exports, Excel, CSV, KML and PDF register exports.
- ZIP export of individual road HTML maps and PDF registers.

## Important limitations
This remains a local development prototype, not a company-approved multi-user service. It does not include Microsoft Entra authentication, Azure hosting, persistent database, audit logging, secure retention/deletion controls, background processing or production security review.

PDF exports are printable coordinate registers, not map-image PDFs. Interactive maps are exported as HTML. Google My Maps KML compatibility should be tested with an approved account and its current import limits.

Use synthetic or anonymised test data until Velocity IT approves the data handling and hosting design. Do not store API keys in source code or commit them to version control. Production API keys should be stored in an approved secrets manager such as Azure Key Vault.
