        ## AI-Based Signature Verification and Forgery Detection (Python)

This project provides a complete, Python-based system to register users with a genuine signature and verify future signature attempts using computer vision. It uses Streamlit for a modern UI, OpenCV (ORB + SSIM) for image similarity, and SQLite for persistence.

### Features
- User registration with genuine signature upload
- Signature verification with confidence score
- Image preprocessing (grayscale, denoise, thresholding)
- Feature-based comparison (ORB + BFMatcher) with SSIM blending and RANSAC gating
- Forgery logging with timestamp and saved attempt image
- Banking tab: account balance, signature-verified withdrawals, transaction history
- Email alerts on blocked withdrawal attempts (optional SMTP)
- Admin dashboard to browse users and logs (password-gated)

### Tech Stack
- UI: Streamlit
- CV/Logic: OpenCV, NumPy, scikit-image
- DB: SQLite (via `sqlite3`)

### Project Structure (modules)
```
app.py                 # Streamlit UI
src/
    __init__.py
    config.py          # App constants (title, threshold, defaults)
    auth.py            # Simple admin password gate
    db.py              # SQLite helper for users + logs + accounts + transactions
    preprocessing.py   # Image loading and preprocessing
    verifier.py        # ORB + SSIM + RANSAC verification logic
    prettify.py        # CSS and UI helpers
    alerts.py          # SMTP email alerts
.streamlit/
    config.toml        # Theme
```

### Admin password
- Default password: `admin`
- To override, set environment variable before launching:
```powershell
$env:ADMIN_PASSWORD = "your-strong-password"
python -m streamlit run app.py
```

### SMTP (optional) for alerts
Set these environment variables to enable email alerts when a withdrawal attempt is blocked:
```powershell
$env:SMTP_HOST = "smtp.example.com"
$env:SMTP_PORT = "587"
$env:SMTP_USER = "no-reply@example.com"
$env:SMTP_PASS = "app-password-or-secret"
$env:SMTP_FROM = "no-reply@example.com"
```

### Setup
1. Create and activate a virtual environment (recommended)
```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

2. Install dependencies
```bash
pip install -r requirements.txt
```

3. Run the app
```bash
streamlit run app.py
```

### Usage
- Register tab: Enter User ID (unique), Name, Email, and upload one genuine signature image.
- Verify tab: Select the User ID and upload a new signature attempt. The app displays a confidence score and verdict.
- Banking tab: View balance, attempt a withdrawal with signature verification; blocked attempts trigger email alerts (if SMTP configured).
- Admin tab: Enter the admin password, then review users and verification logs.

### Notes
- For best results, use clear, high-contrast signature images on a plain background.
- Threshold defaults are tuned for common scanned/phone-captured signatures. You can tweak them in `src/config.py` and the UI sidebar (Strict mode recommended).
- The system is modular; a Siamese neural network model can replace/augment the feature-based comparator.

### License
MIT
