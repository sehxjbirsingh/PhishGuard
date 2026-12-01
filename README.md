# 🛡️ PhishGuard — Live Gmail Top-50 Phishing Protection

PhishGuard connects to your Gmail once via IMAP and automatically screens your **50 most recent emails** using a Supervised Machine Learning model (**Scikit-Learn TF-IDF + Logistic Regression**) trained on the **PhishTank** threat intelligence dataset.

---

## ✨ Features

- **One-Time Gmail Sign-In:** Connect once with your Gmail address and 16-character Google App Password and stay signed in.
- **Top 50 Mails Sync & Auto-Sync:** Fetches and screens your 50 most recent emails non-destructively (`BODY.PEEK[]`) with background auto-sync.
- **Supervised ML + PhishTank Detection:** Classifies emails into `Quarantined`, `Needs Review`, or `Delivered Safe`, with verified authentic platform protection (Snapchat, Google, Netflix, Amazon, etc.) to prevent false positives.
- **Clean White & Green Interface:** Simple two-tab view (**Top 50 Mails** and **Model Accuracy**).

---

## 🚀 Deploy & Run with Streamlit

### Run Locally
```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

### Deploy on Streamlit Community Cloud
1. Push this repository to GitHub (`https://github.com/sehxjbirsingh/PhishGuard`).
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **New app**.
3. Select repository `sehxjbirsingh/PhishGuard`, branch `main`, and main file path `streamlit_app.py`.
4. Click **Deploy**.
   *(Optional)* Add `[gmail]` credentials under **App Settings → Secrets** to auto-connect on cloud startup:
   ```toml
   [gmail]
   address = "yourname@gmail.com"
   app_password = "your16charapppassword"
   ```

---

## 🧪 Run Automated Tests
```bash
python test_app.py
```
