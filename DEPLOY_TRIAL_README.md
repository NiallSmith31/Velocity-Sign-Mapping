# Velocity Sign Mapping Studio — Trial Deployment

This package is prepared for a temporary Streamlit Community Cloud trial using synthetic or anonymised test data only.

## Deploy
1. Create a GitHub repository and upload the contents of this folder (app.py, requirements.txt, README.md, IT_DEPLOYMENT_CHECKLIST.md, .gitignore, and assets/velocity_logo.webp).
2. Open https://share.streamlit.io/ and sign in with GitHub.
3. Choose **Create app**, select the repository and branch, and set **Main file path** to `app.py`.
4. Deploy. Share the resulting `*.streamlit.app` URL with Andy.

## Important trial limitations
- Do not upload live operational, customer, personal, or confidential Velocity data.
- Collection status is currently written to `collection_status.json` on the app host. Streamlit Community Cloud local filesystem storage is not a reliable persistent multi-user database; data can be lost on restart/redeploy and users may share the same status file.
- This trial package does not provide user authentication or per-user permissions by itself. Use Streamlit Cloud's app privacy controls where available and only invite intended testers.
- Keep What3Words API keys out of source code and repository. If required, use Streamlit Secrets and configure the app to read the secret securely.
- This is a technical demo, not an approved production service.

## Local run
`python -m pip install -r requirements.txt`
`python -m streamlit run app.py`
