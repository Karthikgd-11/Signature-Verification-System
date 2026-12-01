import os
from pathlib import Path
from datetime import datetime

import pandas as pd
from PIL import Image
import streamlit as st

from src.db import Database
from src.preprocessing import (
    ensure_directories,
    load_image_from_upload,
    preprocess_image,
    save_image,
)
from src.verifier import verify_signature
from src.config import APP_TITLE, ACCEPT_THRESHOLD
from src.auth import require_admin
from src.prettify import inject_css, confidence_bar, hero
from src.alerts import send_email_alert

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
USERS_DIR = DATA_DIR / "users"
ATTEMPTS_DIR = DATA_DIR / "attempts"
LOGS_DIR = DATA_DIR / "logs"
CAMERA_DIR = DATA_DIR / "camera"
DB_PATH = DATA_DIR / "signature_verification.db"

# Session-level threshold override via sidebar
if "threshold" not in st.session_state:
    st.session_state["threshold"] = ACCEPT_THRESHOLD
if "strict" not in st.session_state:
    st.session_state["strict"] = True


def _init() -> Database:
    ensure_directories([DATA_DIR, USERS_DIR, ATTEMPTS_DIR, LOGS_DIR, CAMERA_DIR])
    db = Database(DB_PATH)
    db.initialize()
    return db


def _render_header():
    st.set_page_config(page_title=APP_TITLE, page_icon="✍️", layout="wide")
    inject_css()
    st.title(APP_TITLE)
    st.caption("Register genuine signatures and verify future attempts with ORB + SSIM + RANSAC.")

    with st.sidebar:
        st.header("Settings")
        st.session_state["strict"] = st.toggle("Strict mode", value=st.session_state.get("strict", True), help="Tighter gating and higher threshold to reduce false accepts.")
        min_thr = 0.80 if st.session_state["strict"] else 0.60
        default_thr = max(st.session_state.get("threshold", ACCEPT_THRESHOLD), min_thr)
        st.session_state["threshold"] = st.slider(
            "Acceptance Threshold",
            min_value=min_thr,
            max_value=0.95,
            value=default_thr,
            step=0.01,
        )
        st.markdown("""
**About**
- Feature-based verification (ORB + KNN ratio + RANSAC)
- SSIM used only when geometry agrees
- All attempts are logged under the Admin tab
""")


def _home_tab(db: Database):
    hero(
        "Reliable Signature Verification System",
        "Withdrawals are approved only after a strict signature match. Blocked attempts trigger instant alerts to the account holder.",
    )
    st.write("")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("""
<div class="card">
  <h4>Secure</h4>
  ORB + RANSAC with strict gating enforces geometric consistency.
</div>
""", unsafe_allow_html=True)
    with c2:
        st.markdown("""
<div class="card">
  <h4>Auditable</h4>
  Every attempt and transaction is logged with timestamps.
</div>
""", unsafe_allow_html=True)
    with c3:
        st.markdown("""
<div class="card">
  <h4>Actionable</h4>
  Instant alerts and a user portal with balances and history.
</div>
""", unsafe_allow_html=True)


def _register_tab(db: Database):
    st.subheader("Register User")
    col1, col2 = st.columns([1, 1])
    with col1:
        user_id = st.text_input("User ID (unique)")
        name = st.text_input("Full Name")
        email = st.text_input("Email")
    with col2:
        upload = st.file_uploader("Upload Genuine Signature", type=["png", "jpg", "jpeg", "bmp"])
        preview_area = st.empty()

    if upload is not None:
        try:
            pil_img = Image.open(upload).convert("RGB")
            preview_area.image(pil_img, caption="Genuine Signature Preview", use_column_width=True)
        except Exception as exc:
            st.error(f"Failed to read image: {exc}")

    if st.button("Save Registration", type="primary"):
        if not user_id:
            st.warning("User ID is required.")
            return
        if upload is None:
            st.warning("Please upload a genuine signature image.")
            return

        if db.get_user(user_id) is not None:
            st.error("User ID already exists. Choose another.")
            return

        try:
            image_np = load_image_from_upload(upload)
            processed = preprocess_image(image_np)
            file_path = USERS_DIR / f"{user_id}_reference.png"
            save_image(processed, file_path)
            db.add_user(user_id=user_id, name=name or user_id, email=email or "", reference_path=str(file_path))
            st.success("User registered successfully.")
            st.image(processed, caption="Stored Reference (processed)")
        except Exception as exc:
            st.error(f"Registration failed: {exc}")


def _verify_tab(db: Database):
    st.subheader("Verify Signature")

    users = db.list_users()
    user_map = {f"{row['user_id']} - {row['name']}": row for row in users}
    selected_label = st.selectbox("Select User", options=list(user_map.keys()) if user_map else [])

    if not selected_label:
        st.info("No users available. Register a user first.")
        return

    user_row = user_map[selected_label]
    ref_path = user_row["reference_path"]
    col1, col2 = st.columns([1, 1])
    with col1:
        st.caption("Upload signature to verify against the registered record")
    with col2:
        attempt_file = st.file_uploader("Upload Attempt Signature", type=["png", "jpg", "jpeg", "bmp"], key="attempt")
        attempt_preview = st.empty()
        if attempt_file is not None:
            try:
                pil_img = Image.open(attempt_file).convert("RGB")
                attempt_preview.image(pil_img, caption="Attempt Preview", use_column_width=True)
            except Exception as exc:
                st.error(f"Failed to read attempt image: {exc}")

    if st.button("Verify", type="primary"):
        if attempt_file is None:
            st.warning("Please upload an attempt image.")
            return

        try:
            attempt_np = load_image_from_upload(attempt_file)
            attempt_processed = preprocess_image(attempt_np)
            thr = st.session_state.get("threshold", ACCEPT_THRESHOLD)
            if st.session_state.get("strict", True):
                gating = dict(min_good=30, min_inlier_ratio=0.35, min_match_ratio=0.05)
                thr = max(thr, 0.85)
            else:
                gating = dict(min_good=20, min_inlier_ratio=0.20, min_match_ratio=0.03)

            is_genuine, confidence, details = verify_signature(
                ref_path,
                attempt_processed,
                threshold=thr,
                **gating,
            )

            ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            attempt_path = ATTEMPTS_DIR / f"{user_row['user_id']}_{ts}.png"
            save_image(attempt_processed, attempt_path)
            db.log_attempt(
                user_id=user_row["user_id"],
                is_genuine=is_genuine,
                confidence=confidence,
                attempt_path=str(attempt_path),
                reason=details,
            )

            confidence_bar(confidence, thr)
            if is_genuine:
                st.markdown('<span class="badge badge-ok">Signature Verified</span>', unsafe_allow_html=True)
            else:
                st.markdown('<span class="badge badge-bad">Forgery Detected</span>', unsafe_allow_html=True)
            st.caption(details)

        except Exception as exc:
            st.error(f"Verification failed: {exc}")


def _user_portal_tab(db: Database):
    st.subheader("User Portal")
    users = db.list_users()
    user_ids = [u["user_id"] for u in users]
    user_id = st.selectbox("Select your User ID", options=user_ids)
    if not user_id:
        return
    account = db.get_account(user_id) or {"balance": 0, "currency": "INR"}
    st.metric("Balance", f"{account['balance']:.2f} {account.get('currency','INR')}")

    st.markdown("### Notifications")
    notes = db.list_notifications(user_id, unread_only=False)
    if notes:
        df = pd.DataFrame(notes)
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No notifications yet.")

    st.markdown("### Transactions")
    tx = db.list_transactions(user_id)
    if tx:
        st.dataframe(pd.DataFrame(tx), use_container_width=True)
    else:
        st.info("No transactions yet.")


def _banking_tab(db: Database):
    st.subheader("Banking — Withdrawal")

    users = db.list_users()
    user_map = {f"{row['user_id']} - {row['name']}": row for row in users}
    selected_label = st.selectbox("Select User", options=list(user_map.keys()) if user_map else [], key="bank_user")
    if not selected_label:
        st.info("No users available. Register a user first.")
        return

    user_row = user_map[selected_label]
    user_id = user_row["user_id"]
    account = db.get_account(user_id) or {"balance": 0, "currency": "INR"}

    colA, colB = st.columns([1, 1])
    with colA:
        st.metric("Current Balance", f"{account['balance']:.2f} {account.get('currency','INR')}")
        amount = st.number_input("Withdrawal Amount", min_value=0.0, step=100.0, format="%.2f")
        enable_cam = st.toggle("Enable camera (optional)", value=False, key="enable_cam")
        camera_img = None
        if enable_cam:
            camera_img = st.camera_input("Capture customer photo")
    with colB:
        attempt_file = st.file_uploader("Upload Signature for Withdrawal", type=["png", "jpg", "jpeg", "bmp"], key="bank_attempt")

    if st.button("Withdraw", type="primary"):
        if amount <= 0:
            st.warning("Enter a valid amount.")
            return
        if attempt_file is None:
            st.warning("Please upload a signature for verification.")
            return

        thr = st.session_state.get("threshold", ACCEPT_THRESHOLD)
        if st.session_state.get("strict", True):
            gating = dict(min_good=30, min_inlier_ratio=0.35, min_match_ratio=0.05)
            thr = max(thr, 0.85)
        else:
            gating = dict(min_good=20, min_inlier_ratio=0.20, min_match_ratio=0.03)

        try:
            attempt_np = load_image_from_upload(attempt_file)
            attempt_processed = preprocess_image(attempt_np)
            ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            attempt_path = ATTEMPTS_DIR / f"{user_id}_withdraw_{ts}.png"
            save_image(attempt_processed, attempt_path)

            is_genuine, confidence, details = verify_signature(
                user_row["reference_path"],
                attempt_processed,
                threshold=thr,
                **gating,
            )

            confidence_bar(confidence, thr)

            # Save camera photo if provided
            camera_path = None
            if camera_img is not None:
                camera_path = CAMERA_DIR / f"{user_id}_photo_{ts}.png"
                img = Image.open(camera_img)
                img.save(camera_path)

            if not is_genuine:
                st.markdown('<span class="badge badge-bad">Verification Failed — Withdrawal Blocked</span>', unsafe_allow_html=True)
                db.add_transaction(user_id, "withdrawal", amount, "blocked", note=details, attempt_path=str(attempt_path))
                # In-app notification
                db.add_notification(
                    user_id,
                    message=f"Blocked withdrawal attempt: {amount:.2f} {account.get('currency','INR')} (confidence {confidence:.2f})",
                    ntype="alert",
                    ref_path=str(attempt_path),
                )
                # Attempt alert email
                to_email = user_row.get("email")
                if to_email:
                    try:
                        body = (
                            f"Alert: A withdrawal attempt was blocked for user {user_id}.\n\n"
                            f"Details: {details}\nAmount: {amount:.2f} {account.get('currency','INR')}\nTimestamp: {ts}Z\n"
                        )
                        send_email_alert(to_email, "Withdrawal attempt blocked", body, attachment_path=str(attempt_path))
                        st.info("Alert email sent to registered address.")
                    except Exception as mail_err:
                        st.warning(f"Could not send email alert: {mail_err}")
                return

            # is genuine — process withdrawal if funds allow
            if account["balance"] < amount:
                st.markdown('<span class="badge badge-bad">Insufficient Funds — Withdrawal Declined</span>', unsafe_allow_html=True)
                db.add_transaction(user_id, "withdrawal", amount, "declined", note="Insufficient funds", attempt_path=str(attempt_path))
                return

            db.update_balance(user_id, -amount)
            db.add_transaction(user_id, "withdrawal", amount, "approved", note=details, attempt_path=str(attempt_path))
            st.markdown('<span class="badge badge-ok">Withdrawal Approved</span>', unsafe_allow_html=True)
            account = db.get_account(user_id) or account
            st.metric("New Balance", f"{account['balance']:.2f} {account.get('currency','INR')}")

        except Exception as exc:
            st.error(f"Withdrawal failed: {exc}")

    st.subheader("Transaction History")
    tx = db.list_transactions(user_id)
    if tx:
        st.dataframe(pd.DataFrame(tx), use_container_width=True)
    else:
        st.info("No transactions yet.")


def _admin_tab(db: Database):
    st.subheader("Admin Dashboard")
    if not require_admin():
        st.info("Admin access required. Enter password above.")
        return

    t1, t2, t3 = st.tabs(["Users", "Logs", "Transactions"])

    with t1:
        rows = db.list_users()
        if rows:
            df = pd.DataFrame(rows)
            st.dataframe(df, use_container_width=True)

            st.markdown("### Edit/Delete User")
            user_ids = [r["user_id"] for r in rows]
            target = st.selectbox("Select user", options=user_ids, key="admin_user_select")
            if target:
                current = db.get_user(target)
                colx, coly = st.columns(2)
                with colx:
                    new_name = st.text_input("Name", value=current.get("name", ""))
                    new_email = st.text_input("Email", value=current.get("email", ""))
                with coly:
                    new_ref = st.file_uploader("Upload new reference signature (optional)", type=["png","jpg","jpeg","bmp"], key="admin_ref_up")
                if st.button("Save Changes", type="primary"):
                    ref_path = None
                    if new_ref is not None:
                        img_np = load_image_from_upload(new_ref)
                        processed = preprocess_image(img_np)
                        ref_path = USERS_DIR / f"{target}_reference.png"
                        save_image(processed, ref_path)
                    db.update_user(target, name=new_name, email=new_email, reference_path=str(ref_path) if ref_path else None)
                    st.success("User updated.")
                if st.button("Delete User", type="secondary"):
                    db.delete_user(target)
                    st.warning("User deleted.")
        else:
            st.info("No users found.")

    with t2:
        logs = db.list_logs()
        if logs:
            df = pd.DataFrame(logs)
            st.dataframe(df, use_container_width=True)
            if df.shape[0] > 0:
                idx = st.number_input("Row to preview", min_value=0, max_value=df.shape[0]-1, step=1)
                row = df.iloc[int(idx)]
                if isinstance(row.get("attempt_path"), str) and os.path.exists(row["attempt_path"]):
                    st.image(row["attempt_path"], caption=f"Attempt {row['id']} ({row['user_id']})", use_column_width=True)
        else:
            st.info("No logs yet.")

    with t3:
        all_tx = db.list_transactions()
        if all_tx:
            st.dataframe(pd.DataFrame(all_tx), use_container_width=True)
        else:
            st.info("No transactions yet.")


def main():
    db = _init()
    _render_header()

    home_tab, register_tab, verify_tab, user_tab, banking_tab, admin_tab = st.tabs(["Home", "Register", "Verify", "User", "Banking", "Admin"])
    with home_tab:
        _home_tab(db)
    with register_tab:
        _register_tab(db)
    with verify_tab:
        _verify_tab(db)
    with user_tab:
        _user_portal_tab(db)
    with banking_tab:
        _banking_tab(db)
    with admin_tab:
        _admin_tab(db)


if __name__ == "__main__":
    main()
