import io
import csv
import html as html_lib
import datetime
import pandas as pd
import streamlit as st

from detector import analyze, get_model_metrics
from gmail_sync import (
    get_connection,
    verify_gmail_credentials,
    fetch_live_gmail,
    replace_inbox_with_top_50,
    get_inbox_stats_and_rows,
    save_account_standalone,
    get_saved_account_standalone,
    clear_account_standalone,
)

st.set_page_config(
    page_title="PhishGuard - Gmail Top 50 Protection",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Clean White & Green Styling
st.markdown(
    """
    <style>
      .stApp {
        background-color: #f4f8f5;
      }
      .block-container {
        padding-top: 2.8rem;
        padding-bottom: 2rem;
        max-width: 1280px;
      }
      .pg-banner {
        background: linear-gradient(135deg, #ffffff 0%, #ecfdf5 100%);
        border: 1px solid #a7f3d0;
        border-radius: 16px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1.1rem;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 1rem;
        box-shadow: 0 2px 12px rgba(5, 150, 105, 0.06);
      }
      .pg-title {
        font-size: 1.35rem;
        font-weight: 800;
        color: #064e3b;
        margin: 0;
      }
      .pg-sub {
        font-size: 0.88rem;
        color: #475569;
        margin: 0.2rem 0 0 0;
      }
      .pg-pill-green {
        display: inline-block;
        background: #ecfdf5;
        color: #047857;
        border: 1px solid #a7f3d0;
        padding: 2px 10px;
        border-radius: 9999px;
        font-size: 0.74rem;
        font-weight: 700;
      }
      .pg-pill-red {
        display: inline-block;
        background: #fef2f2;
        color: #dc2626;
        border: 1px solid #fecaca;
        padding: 2px 10px;
        border-radius: 9999px;
        font-size: 0.74rem;
        font-weight: 700;
      }
      .pg-pill-amber {
        display: inline-block;
        background: #fffbeb;
        color: #d97706;
        border: 1px solid #fde68a;
        padding: 2px 10px;
        border-radius: 9999px;
        font-size: 0.74rem;
        font-weight: 700;
      }
      .pg-stat-card {
        background: #ffffff;
        border: 1px solid #cde5d5;
        border-radius: 14px;
        padding: 1rem 1.2rem;
        box-shadow: 0 2px 8px rgba(5, 150, 105, 0.04);
      }
      .pg-stat-label {
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        color: #64748b;
        letter-spacing: 0.04em;
      }
      .pg-stat-value {
        font-size: 1.9rem;
        font-weight: 800;
        margin: 0.15rem 0;
        color: #064e3b;
      }
      .pg-stat-sub {
        font-size: 0.76rem;
        color: #64748b;
      }
      .pg-login-card {
        background: #ffffff;
        border: 1px solid #cde5d5;
        border-radius: 18px;
        padding: 2rem;
        box-shadow: 0 10px 30px rgba(5, 150, 105, 0.08);
      }
      .pg-cm-card {
        border-radius: 12px;
        padding: 1rem;
        text-align: center;
      }
      .stButton > button[kind="primary"] {
        background-color: #059669;
        border-color: #059669;
        color: #ffffff;
        font-weight: 700;
      }
      .stButton > button[kind="primary"]:hover {
        background-color: #047857;
        border-color: #047857;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def restore_gmail_session():
    """Restore one-time Gmail session from local DB or Streamlit secrets."""
    if st.session_state.get("gmail") and st.session_state.get("gmail_password"):
        return True

    saved = get_saved_account_standalone()
    if saved:
        st.session_state["gmail"] = saved["email"]
        st.session_state["gmail_password"] = saved["app_password"]
        return True

    try:
        if "gmail" in st.secrets:
            sec_email = st.secrets["gmail"].get("address", "")
            sec_pass = st.secrets["gmail"].get("app_password", "")
            if sec_email and sec_pass:
                st.session_state["gmail"] = sec_email
                st.session_state["gmail_password"] = sec_pass.replace(" ", "")
                return True
    except Exception:
        pass

    return False


def perform_top_50_sync(email_addr, app_pass):
    live_messages = fetch_live_gmail(email_addr, app_pass, max_emails=50)
    with get_connection() as conn:
        count, threats = replace_inbox_with_top_50(conn, live_messages)
    st.session_state["last_sync_time"] = datetime.datetime.now().strftime("%I:%M:%S %p")
    return count, threats


def render_login_screen():
    col_left, col_center, col_right = st.columns([1, 1.4, 1])
    with col_center:
        st.markdown(
            """
            <div class="pg-login-card" style="text-align:center; margin-bottom: 1rem;">
              <div style="display:inline-flex; align-items:center; justify-content:center; width:52px; height:52px; border-radius:14px; background:linear-gradient(135deg,#059669,#10b981); color:#fff; font-size:1.5rem; margin-bottom:0.6rem;">🛡️</div>
              <div><span class="pg-pill-green">ONE-TIME GMAIL SIGN-IN</span></div>
              <h1 style="color:#064e3b; font-weight:800; font-size:1.7rem; margin:0.45rem 0 0.3rem 0;">PhishGuard</h1>
              <p style="color:#475569; font-size:0.9rem; margin:0;">
                Sign in once with your Gmail to automatically sync and screen your 50 most recent emails.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.form("gmail_login_form", clear_on_submit=False):
            gmail_addr = st.text_input("Gmail Address *", placeholder="yourname@gmail.com")
            app_pass = st.text_input("Google 16-Character App Password *", type="password", placeholder="•••• •••• •••• ••••")
            submitted = st.form_submit_button("Connect Gmail & Sync Top 50 Mails →", type="primary", width='stretch')

            if submitted:
                if not gmail_addr.strip() or not app_pass.strip():
                    st.error("Both Gmail address and 16-character Google App Password are required.")
                else:
                    with st.spinner("Connecting to Gmail & syncing your top 50 emails..."):
                        try:
                            clean_pass = verify_gmail_credentials(gmail_addr.strip(), app_pass.strip())
                            save_account_standalone(gmail_addr.strip(), clean_pass)
                            st.session_state["gmail"] = gmail_addr.strip()
                            st.session_state["gmail_password"] = clean_pass
                            count, threats = perform_top_50_sync(gmail_addr.strip(), clean_pass)
                            st.success(f"Connected to {gmail_addr.strip()}! Synced top {count} mails ({threats} quarantined).")
                            st.rerun()
                        except Exception as exc:
                            err_msg = str(exc)
                            if "AUTHENTICATIONFAILED" in err_msg or "Invalid credentials" in err_msg:
                                st.error("Gmail authentication failed. Please use a valid 16-character Google App Password from myaccount.google.com/apppasswords.")
                            else:
                                st.error(f"Connection failed: {err_msg}")

        st.info(
            "**How to get a Google App Password:**\n"
            "1. Open [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)\n"
            "2. Type **PhishGuard** and click **Create**\n"
            "3. Paste the 16-character code above (requires 2-Step Verification)."
        )


def background_auto_sync_check():
    gmail_addr = st.session_state.get("gmail")
    app_pass = st.session_state.get("gmail_password")
    if not gmail_addr or not app_pass:
        return

    try:
        live_messages = fetch_live_gmail(gmail_addr, app_pass, max_emails=50)
        new_count = 0
        with get_connection() as conn:
            for item in live_messages[-50:]:
                existing = conn.execute(
                    "SELECT id FROM messages WHERE label IS NULL AND sender = ? AND subject = ?",
                    (item["sender"], item["subject"]),
                ).fetchone()
                if existing:
                    continue
                a = analyze(item["sender"], item["subject"], item["body"])
                status = "quarantined" if a["verdict"] == "phishing" else ("review" if a["score"] >= 0.35 else "delivered")
                conn.execute(
                    "INSERT INTO messages (sender, subject, body, score, verdict, reason, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (item["sender"], item["subject"], item["body"], a["score"], a["verdict"], a["reason"], status),
                )
                new_count += 1

            if new_count > 0:
                conn.execute(
                    "DELETE FROM messages WHERE label IS NULL AND id NOT IN (SELECT id FROM messages WHERE label IS NULL ORDER BY id DESC LIMIT 50)"
                )
                conn.commit()
        st.session_state["last_sync_time"] = datetime.datetime.now().strftime("%I:%M:%S %p")
        if new_count > 0:
            st.toast(f"Auto-Sync screened {new_count} new email(s)!", icon="🛡️")
            st.rerun()
    except Exception:
        pass


@st.fragment(run_every="30s")
def auto_sync_watcher():
    if st.session_state.get("auto_sync_enabled", True):
        background_auto_sync_check()


def render_top_50_tab(gmail_addr, app_pass):
    # Ensure initial sync runs if DB is currently empty
    with get_connection() as conn:
        data = get_inbox_stats_and_rows(conn)

    if data["stats"]["total"] == 0:
        with st.spinner("Syncing your top 50 recent Gmail messages..."):
            try:
                perform_top_50_sync(gmail_addr, app_pass)
                with get_connection() as conn:
                    data = get_inbox_stats_and_rows(conn)
            except Exception as exc:
                st.warning(f"Could not pull live emails automatically: {exc}")

    rows = data["rows"]
    stats = data["stats"]
    sync_time = st.session_state.get("last_sync_time", "Active")

    # Banner + Action Buttons
    b_col1, b_col2, b_col3 = st.columns([3.5, 1.2, 0.9])
    with b_col1:
        st.markdown(
            f"""
            <div class="pg-banner" style="margin-bottom:0;">
              <div>
                <div style="display:flex; align-items:center; gap:0.5rem; flex-wrap:wrap;">
                  <span class="pg-title">🛡️ PhishGuard — {html_lib.escape(gmail_addr)}</span>
                  <span class="pg-pill-green">AUTO-SYNC ACTIVE ({html_lib.escape(sync_time)})</span>
                </div>
                <p class="pg-sub">Showing your top {stats['total']} most recent Gmail messages screened by the supervised ML engine.</p>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with b_col2:
        st.write("")
        if st.button("🔄 Sync Top 50 Mails", type="primary", width='stretch'):
            with st.spinner("Syncing latest 50 mails from Gmail..."):
                try:
                    count, threats = perform_top_50_sync(gmail_addr, app_pass)
                    st.toast(f"Synced top {count} mails ({threats} quarantined)", icon="✅")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Sync failed: {exc}")
    with b_col3:
        st.write("")
        if st.button("Logout", width='stretch'):
            clear_account_standalone()
            st.session_state.pop("gmail", None)
            st.session_state.pop("gmail_password", None)
            st.rerun()

    st.write("")

    # 4 Core Stat Cards
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(
        f'<div class="pg-stat-card" style="border-left:4px solid #10b981;"><div class="pg-stat-label">Synced Mails</div><div class="pg-stat-value">{stats["total"]}</div><div class="pg-stat-sub">Top 50 recent emails</div></div>',
        unsafe_allow_html=True,
    )
    c2.markdown(
        f'<div class="pg-stat-card" style="border-left:4px solid #dc2626;"><div class="pg-stat-label">Quarantined</div><div class="pg-stat-value" style="color:#dc2626;">{stats["quarantined"]}</div><div class="pg-stat-sub">Phishing blocked</div></div>',
        unsafe_allow_html=True,
    )
    c3.markdown(
        f'<div class="pg-stat-card" style="border-left:4px solid #d97706;"><div class="pg-stat-label">Needs Review</div><div class="pg-stat-value" style="color:#d97706;">{stats["review"]}</div><div class="pg-stat-sub">Borderline suspicious</div></div>',
        unsafe_allow_html=True,
    )
    c4.markdown(
        f'<div class="pg-stat-card" style="border-left:4px solid #059669;"><div class="pg-stat-label">Delivered Safe</div><div class="pg-stat-value" style="color:#059669;">{stats["delivered"]}</div><div class="pg-stat-sub">Verified clean emails</div></div>',
        unsafe_allow_html=True,
    )

    st.write("")

    # Search & Filter Toolbar
    f1, f2 = st.columns([2.2, 2])
    with f1:
        query = st.text_input("Search emails", placeholder="Search sender, subject, or reason...", label_visibility="collapsed")
    with f2:
        status_choice = st.radio(
            "Filter by status",
            options=["All", "Quarantined", "Needs Review", "Delivered"],
            horizontal=True,
            label_visibility="collapsed",
        )

    status_map = {
        "All": None,
        "Quarantined": "quarantined",
        "Needs Review": "review",
        "Delivered": "delivered",
    }
    target_status = status_map[status_choice]
    q_lower = (query or "").strip().lower()

    filtered = [
        r for r in rows
        if (target_status is None or r["status"] == target_status)
        and (
            not q_lower
            or q_lower in r["sender"].lower()
            or q_lower in r["subject"].lower()
            or q_lower in r["reason"].lower()
        )
    ]

    if not filtered:
        st.info("No emails match the current search or filter.")
        return

    # Summary Table
    table_data = []
    for r in filtered:
        raw_subj = r["subject"]
        if r["status"] == "quarantined":
            badge_txt = "🚨 Quarantined"
            subj_txt = raw_subj if raw_subj.lstrip().startswith(("🚨", "⛔")) else f"🚨 {raw_subj}"
        elif r["status"] == "review":
            badge_txt = "⚠️ Needs Review"
            subj_txt = raw_subj if raw_subj.lstrip().startswith("⚠️") else f"⚠️ {raw_subj}"
        else:
            badge_txt = "✅ Delivered"
            subj_txt = raw_subj

        table_data.append({
            "ID": r["id"],
            "Status": badge_txt,
            "Risk": f"{int(round(r['score'] * 100))}%",
            "Sender": r["sender"],
            "Subject": subj_txt,
            "Reason": r["reason"],
        })

    st.dataframe(
        pd.DataFrame(table_data),
        width='stretch',
        hide_index=True,
    )

    # Inspect & Override Selected Email
    st.markdown("### Inspect & Override Email")

    def _format_option(r):
        if r["status"] == "quarantined":
            icon = "🚨"
        elif r["status"] == "review":
            icon = "⚠️"
        else:
            icon = "✅"
        clean_subj = r["subject"].lstrip("🚨⚠️ ").strip() or r["subject"]
        return f"{icon} #{r['id']} | [{r['status'].upper()}] {clean_subj[:60]} — {r['sender'][:35]}"

    options = {_format_option(r): r for r in filtered}
    selected_label = st.selectbox("Select an email to inspect full content or change status:", list(options.keys()))
    if selected_label:
        msg = options[selected_label]
        score_pct = int(round(msg["score"] * 100))
        pill_cls = "pg-pill-red" if msg["status"] == "quarantined" else ("pg-pill-amber" if msg["status"] == "review" else "pg-pill-green")

        with st.container(border=True):
            st.markdown(
                f"**From:** `{msg['sender']}` &nbsp; | &nbsp; **Risk Score:** `{score_pct}%` &nbsp; | &nbsp; "
                f"<span class='{pill_cls}'>{msg['status'].upper()}</span>",
                unsafe_allow_html=True,
            )
            st.markdown(f"**Subject:** {msg['subject']}")
            st.markdown(f"**Detection Reason:** `{msg['reason']}`")
            st.text_area("Email Content", value=msg["body"], height=160, disabled=True, key=f"body_{msg['id']}")

            a1, a2, a3 = st.columns(3)
            with a1:
                if st.button("Quarantine (Phishing)", key=f"q_{msg['id']}", width='stretch'):
                    with get_connection() as conn:
                        conn.execute("UPDATE messages SET reviewed_verdict='phishing', status='quarantined' WHERE id=?", (msg["id"],))
                        conn.commit()
                    st.rerun()
            with a2:
                if st.button("Mark as Safe", type="primary", key=f"s_{msg['id']}", width='stretch'):
                    with get_connection() as conn:
                        conn.execute("UPDATE messages SET reviewed_verdict='legitimate', status='delivered' WHERE id=?", (msg["id"],))
                        conn.commit()
                    st.rerun()
            with a3:
                if st.button("Delete", key=f"d_{msg['id']}", width='stretch'):
                    with get_connection() as conn:
                        conn.execute("DELETE FROM messages WHERE id=?", (msg["id"],))
                        conn.commit()
                    st.rerun()

    # Background auto-sync fragment
    auto_sync_watcher()


def render_model_accuracy_tab():
    metrics = get_model_metrics()
    with get_connection() as conn:
        labeled_rows = [dict(r) for r in conn.execute("SELECT * FROM messages WHERE label IS NOT NULL ORDER BY id DESC").fetchall()]

    if labeled_rows:
        eval_source = f"Evaluating {len(labeled_rows)} uploaded custom CSV record(s)"
        tp = sum(1 for r in labeled_rows if r["label"] == 1 and r["verdict"] == "phishing")
        tn = sum(1 for r in labeled_rows if r["label"] == 0 and r["verdict"] == "legitimate")
        fp = sum(1 for r in labeled_rows if r["label"] == 0 and r["verdict"] == "phishing")
        fn = sum(1 for r in labeled_rows if r["label"] == 1 and r["verdict"] == "legitimate")
        total = len(labeled_rows)
        accuracy = round((tp + tn) / total * 100, 1) if total else 0.0
        precision = round(tp / (tp + fp) * 100, 1) if (tp + fp) else 0.0
        recall = round(tp / (tp + fn) * 100, 1) if (tp + fn) else 0.0
        f1 = round(2 * (precision * recall) / (precision + recall), 1) if (precision + recall) else 0.0
    else:
        eval_source = f"Holdout Test Evaluation ({metrics.get('test_samples', 79)} of {metrics.get('total_samples', 315)} samples)"
        tp = metrics.get("tp", 43)
        tn = metrics.get("tn", 34)
        fp = metrics.get("fp", 2)
        fn = metrics.get("fn", 0)
        total = metrics.get("test_samples", 79)
        accuracy = metrics.get("accuracy", 97.5)
        precision = metrics.get("precision", 95.6)
        recall = metrics.get("recall", 100.0)
        f1 = metrics.get("f1", 97.7)

    email_n = metrics.get("email_corpus_samples", 290)
    pt_n = metrics.get("phishtank_samples", 25)
    phish_n = metrics.get("phishing_samples", 170)
    legit_n = metrics.get("legitimate_samples", 145)

    st.markdown(
        f"""
        <div class="pg-banner">
          <div>
            <span class="pg-pill-green">SUPERVISED LEARNING</span>
            <span class="pg-pill-green">PHISHTANK DATASET</span>
            <h2 class="pg-title" style="margin-top:0.45rem;">{metrics.get('algorithm', 'TF-IDF Vectorizer + Logistic Regression')}</h2>
            <p class="pg-sub">
              Trained on <strong>{metrics.get('total_samples', 315)} labeled samples</strong>
              ({email_n} from <code>training_emails.csv</code> + {pt_n} from <code>phishtank_dataset.csv</code> &bull;
              {phish_n} Phishing / {legit_n} Legitimate).
              Split: <strong>{metrics.get('train_samples', 236)} train</strong> / <strong>{metrics.get('test_samples', 79)} holdout test</strong>.
            </p>
            <p class="pg-sub" style="color:#047857; font-weight:700; margin-top:0.25rem;">Showing: {eval_source}</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if labeled_rows:
        if st.button("Reset to Holdout Test Benchmark (79 samples)", type="secondary"):
            with get_connection() as conn:
                conn.execute("DELETE FROM messages WHERE label IS NOT NULL")
                conn.commit()
            st.rerun()

    m1, m2, m3, m4 = st.columns(4)
    m1.markdown(f'<div class="pg-stat-card" style="border-left:4px solid #059669;"><div class="pg-stat-label">Model Accuracy</div><div class="pg-stat-value" style="color:#059669;">{accuracy}%</div><div class="pg-stat-sub">{tp+tn}/{total} correct</div></div>', unsafe_allow_html=True)
    m2.markdown(f'<div class="pg-stat-card" style="border-left:4px solid #10b981;"><div class="pg-stat-label">Precision</div><div class="pg-stat-value" style="color:#059669;">{precision}%</div><div class="pg-stat-sub">{tp}/({tp}+{fp}) true threats</div></div>', unsafe_allow_html=True)
    m3.markdown(f'<div class="pg-stat-card" style="border-left:4px solid #059669;"><div class="pg-stat-label">Recall</div><div class="pg-stat-value" style="color:#059669;">{recall}%</div><div class="pg-stat-sub">{tp}/({tp}+{fn}) threats caught</div></div>', unsafe_allow_html=True)
    m4.markdown(f'<div class="pg-stat-card" style="border-left:4px solid #10b981;"><div class="pg-stat-label">F1-Score</div><div class="pg-stat-value" style="color:#059669;">{f1}%</div><div class="pg-stat-sub">Precision &amp; recall harmonic mean</div></div>', unsafe_allow_html=True)

    st.write("")
    left, right = st.columns(2)

    with left:
        with st.container(border=True):
            st.markdown("#### Confusion Matrix Grid")
            h0, h1, h2 = st.columns([0.9, 1.3, 1.3])
            h0.markdown("<div style='font-size:0.74rem;font-weight:700;color:#64748b;padding-top:6px;'>PREDICTED \\ ACTUAL</div>", unsafe_allow_html=True)
            h1.markdown("<div style='text-align:center;font-size:0.78rem;font-weight:700;color:#064e3b;background:#ecfdf5;border-radius:6px;padding:4px;'>Actual Phishing (1)</div>", unsafe_allow_html=True)
            h2.markdown("<div style='text-align:center;font-size:0.78rem;font-weight:700;color:#064e3b;background:#ecfdf5;border-radius:6px;padding:4px;'>Actual Legitimate (0)</div>", unsafe_allow_html=True)
            st.write("")

            r1_lbl, cm_r1c1, cm_r1c2 = st.columns([0.9, 1.3, 1.3])
            r1_lbl.markdown("<div style='font-size:0.8rem;font-weight:700;color:#475569;padding-top:34px;'>Predicted Phishing</div>", unsafe_allow_html=True)
            cm_r1c1.markdown(f'<div class="pg-cm-card" style="background:#ecfdf5; border:1px solid #a7f3d0;"><div class="pg-stat-label">True Positive (TP)</div><div class="pg-stat-value" style="color:#059669;">{tp}</div><div class="pg-stat-sub">Phishing Blocked</div></div>', unsafe_allow_html=True)
            cm_r1c2.markdown(f'<div class="pg-cm-card" style="background:#fffbeb; border:1px solid #fde68a;"><div class="pg-stat-label">False Positive (FP)</div><div class="pg-stat-value" style="color:#d97706;">{fp}</div><div class="pg-stat-sub">Safe Flagged</div></div>', unsafe_allow_html=True)
            st.write("")
            r2_lbl, cm_r2c1, cm_r2c2 = st.columns([0.9, 1.3, 1.3])
            r2_lbl.markdown("<div style='font-size:0.8rem;font-weight:700;color:#475569;padding-top:34px;'>Predicted Legitimate</div>", unsafe_allow_html=True)
            cm_r2c1.markdown(f'<div class="pg-cm-card" style="background:#fef2f2; border:1px solid #fecaca;"><div class="pg-stat-label">False Negative (FN)</div><div class="pg-stat-value" style="color:#dc2626;">{fn}</div><div class="pg-stat-sub">Phishing Missed</div></div>', unsafe_allow_html=True)
            cm_r2c2.markdown(f'<div class="pg-cm-card" style="background:#ecfdf5; border:1px solid #a7f3d0;"><div class="pg-stat-label">True Negative (TN)</div><div class="pg-stat-value" style="color:#059669;">{tn}</div><div class="pg-stat-sub">Safe Delivered</div></div>', unsafe_allow_html=True)

    with right:
        with st.container(border=True):
            st.markdown("#### Test Custom CSV Dataset")
            uploaded = st.file_uploader("Upload CSV (`sender, subject, body, label`)", type=["csv"])
            if uploaded is not None and st.button("Benchmark Uploaded CSV", type="primary"):
                content = uploaded.getvalue().decode("utf-8-sig")
                reader = csv.DictReader(io.StringIO(content))
                count = 0
                with get_connection() as conn:
                    for row in reader:
                        sender = (row.get("sender") or "dataset@example.com").strip()
                        subject = (row.get("subject") or "Imported Email/URL").strip()
                        body = (row.get("body") or row.get("url") or "").strip()
                        raw_label = row.get("label") or row.get("phish_id") or row.get("phishing") or "0"
                        label = 1 if str(raw_label).strip().lower() in ("1", "true", "yes", "phish", "phishing") else 0
                        if not body:
                            continue
                        a = analyze(sender, subject, body)
                        status = "quarantined" if a["verdict"] == "phishing" else "delivered"
                        conn.execute(
                            "INSERT INTO messages (sender, subject, body, score, verdict, reason, status, label) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (sender, subject, body, a["score"], a["verdict"], a["reason"], status, label),
                        )
                        count += 1
                    conn.commit()
                st.success(f"Evaluated {count} labeled records.")
                st.rerun()

            if metrics and metrics.get("top_features"):
                st.markdown("**Top Phishing Keywords Learned:**")
                pills = " ".join(
                    f'<span class="pg-pill-green">{html_lib.escape(str(w))} (+{wt})</span>'
                    for w, wt in metrics["top_features"][:10]
                )
                st.markdown(pills, unsafe_allow_html=True)


def main():
    if not restore_gmail_session():
        render_login_screen()
        return

    gmail_addr = st.session_state["gmail"]
    app_pass = st.session_state["gmail_password"]

    tab_inbox, tab_eval = st.tabs(["📬 Top 50 Mails", "📊 Model Accuracy"])
    with tab_inbox:
        render_top_50_tab(gmail_addr, app_pass)
    with tab_eval:
        render_model_accuracy_tab()


if __name__ == "__main__":
    main()
