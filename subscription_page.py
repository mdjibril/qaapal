import streamlit as st
import datetime
from datetime import timedelta
import database as db
from auth_utils import get_secret
from app_state import ensure_session_defaults

def main():
    ensure_session_defaults(
        {
            "subscription_progress_hint": "",
        }
    )

    st.markdown(
        """
        <div class="qa-form-header">
            <h1>My Subscription</h1>
            <p>Review your plan, credits, and available upgrades.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    user_role = st.session_state.get('user_role', 'assessor')
    assessor_name = st.session_state.get('assessor_full_name', 'Jibril Dauda Muhammad')
    org_id = st.session_state.get('org_id')
    current_tier = st.session_state.get('subscription_tier', 'free')
    credits_balance = st.session_state.get('credits_balance', 0)
    free_credits = st.session_state.get('free_credits_remaining', 0)
    purchased_credits = st.session_state.get('purchased_credits_remaining', 0)
    free_credits_reset_at = st.session_state.get('free_credits_reset_at')
    subscription_start_date_str = st.session_state.get('subscription_start_date')
    
    selar_base = get_secret(["payments", "selar_link"], "payments__selar_link") or "https://selar.com/nsqassessment-platformpass"
    selar_lifetime_base = get_secret(["payments", "selar_lifetime_link"], "payments__selar_lifetime_link") or "https://selar.com/nsqassessment-lifetime"
    credit_20 = get_secret(["payments", "selar_credit_20"], "payments__selar_credit_20")
    credit_150 = get_secret(["payments", "selar_credit_150"], "payments__selar_credit_150")
    credit_400 = get_secret(["payments", "selar_credit_400"], "payments__selar_credit_400")
    user_email = st.session_state.user_session.email
    upgrade_link = f"{selar_base}?email={user_email}"
    lifetime_upgrade_link = f"{selar_lifetime_base}?email={user_email}"
    credit_20_link = f"{credit_20}?email={user_email}" if credit_20 else None
    credit_150_link = f"{credit_150}?email={user_email}" if credit_150 else None
    credit_400_link = f"{credit_400}?email={user_email}" if credit_400 else None
    
    st.markdown("### Account Summary")
    st.caption(assessor_name)

    col_a, col_b = st.columns(2)
    with col_a:
        st.metric("Current Plan", "Superadmin" if user_role == "admin" else current_tier.replace('_', ' ').title())

    if user_role == "admin":
        credits_display = "Unlimited"
    elif current_tier == "free":
        credits_display = f"{credits_balance} reports"
    else:
        policy = st.session_state.get('_ai_policy', {})
        quota = policy.get('platform_quota')
        if quota == 0:
            credits_display = "BYOK only"
        elif quota is None:
            credits_display = "Unlimited platform fallback"
        else:
            used = st.session_state.get('ai_quota_used', 0) or 0
            credits_display = f"{used} of {quota} monthly"

    with col_b:
        st.metric(
            "Available AI Reports" if current_tier == "free" and user_role != "admin" else "AI Platform Quota",
            credits_display,
        )

    if user_role != "admin" and current_tier != "platform_pass":
        st.markdown("### Buy AI Credit Packs")
        st.caption("Prepaid reports. Purchase once and your credits are applied to your account.")
        col_c1, col_c2, col_c3 = st.columns(3)
        with col_c1:
            if credit_20_link:
                st.link_button("₦1,000 — 20 Reports", credit_20_link, width='stretch')
        with col_c2:
            if credit_150_link:
                st.link_button("₦5,000 — 150 Reports", credit_150_link, width='stretch')
        with col_c3:
            if credit_400_link:
                st.link_button("₦10,000 — 400 Reports", credit_400_link, width='stretch')

    if user_role != "admin":
        st.markdown("### Quick Support")
        st.link_button("WhatsApp Support", "https://wa.me/2348184018469", width="stretch")
        st.link_button("Email Support", "mailto:muhammadjibrildauda@gmail.com", width="stretch")

    if user_role == 'admin':
        st.success("You are a **Superadmin**! You have unlimited access to all features.")
        st.info("Your plan is not subject to standard subscription tiers or credit limits.")
        return # Superadmins don't need further subscription details.

    if current_tier == 'platform_pass':
        st.markdown("### Subscription Status")
        
        if subscription_start_date_str:
            try:
                # Use the same parsing logic as in main.py's check_platform_pass_expiry
                start_date = datetime.datetime.fromisoformat(subscription_start_date_str.replace('Z', '+00:00'))
                expiry_date = start_date + timedelta(days=30) # Assuming 30 days for a month
                now_in_tz = datetime.datetime.now(start_date.tzinfo)
                total_seconds = (expiry_date - start_date).total_seconds() or 1
                elapsed_seconds = max(0, min(total_seconds, (now_in_tz - start_date).total_seconds()))
                progress = max(0.0, min(1.0, elapsed_seconds / total_seconds))

                st.write(f"**Subscription Start Date:** {start_date.strftime('%B %d, %Y')}")
                st.write(f"**Estimated Renewal Date:** {expiry_date.strftime('%B %d, %Y')}")
                st.progress(progress, text=f"{max(0, (expiry_date - now_in_tz).days)} days remaining")

                is_expired = db.check_platform_pass_expiry()
                if is_expired:
                    st.error("Your Platform Pass has expired! Please renew to continue enjoying unlimited generations.")
                    col_r1, col_r2 = st.columns(2)
                    with col_r1:
                        st.link_button("Renew Platform Pass Now", upgrade_link, type="primary", width="stretch")
                    with col_r2:
                        st.link_button("Upgrade to Lifetime", lifetime_upgrade_link, type="secondary", width="stretch")
                else:
                    st.success("Your Platform Pass is active!")
                    st.info("Platform Pass gives you app access with your own AI key. Add your key in the sidebar to generate reports.")
                    days_left = (expiry_date - now_in_tz).days
                    if days_left > 0:
                        st.info(f"You have approximately {days_left} days left on your current subscription.")
                    else:
                        st.info("Your subscription is due to expire very soon!")

                # --- Upgrade / Downgrade options always visible for platform_pass users ---
                st.markdown("### Change Plan")
                col_a1, col_a2 = st.columns(2)
                with col_a1:
                    st.link_button("Upgrade to Lifetime (₦10,000 One-time)", lifetime_upgrade_link, type="primary", width="stretch")
                with col_a2:
                    if st.session_state.get("confirm_downgrade_active"):
                        st.warning("Downgrading to Free removes Platform Pass access. Continue?")
                        c1, c2 = st.columns(2)
                        if c1.button("Yes, Downgrade", type="primary"):
                            success, err = db.upgrade_org_tier(org_id, 'free')
                            if success:
                                st.session_state['subscription_tier'] = 'free'
                                balance_loaded, credit_snapshot = db.refresh_ai_credit_balance(org_id)
                                if balance_loaded:
                                    st.session_state['free_credits_remaining'] = credit_snapshot['free_credits_remaining']
                                    st.session_state['purchased_credits_remaining'] = credit_snapshot['purchased_credits_remaining']
                                    st.session_state['credits_balance'] = credit_snapshot['credits_balance']
                                    st.session_state['free_credits_reset_at'] = credit_snapshot['free_credits_reset_at']
                                    st.session_state.confirm_downgrade_active = False
                                    st.toast("Downgraded to Free plan.")
                                    st.rerun()
                                else:
                                    st.session_state.confirm_downgrade_active = False
                                    st.error("Plan downgraded, but the credit balance could not be refreshed. Please try again.")
                            else:
                                st.session_state.confirm_downgrade_active = False
                                st.error("Could not downgrade your plan. Please try again.")
                        if c2.button("Cancel"):
                            st.session_state.confirm_downgrade_active = False
                            st.rerun()
                    else:
                        if st.button("Downgrade to Free", type="secondary", width="stretch"):
                            st.session_state.confirm_downgrade_active = True
                            st.rerun()

            except ValueError:
                st.warning("Could not parse subscription start date. Please contact support.")
        else:
            st.warning("Subscription start date not found. Please contact support.")

    elif current_tier == 'lifetime':
        st.markdown("### Subscription Status")
        st.success("You are on the **Lifetime Tier**! You have permanent access to all features.")
        st.info("Your access never expires. Use your own AI key for unlimited generations, or rely on unlimited platform AI fallback. Thank you for your one-time purchase!")

    elif current_tier == 'free':
        st.markdown("### Upgrade Your Plan")
        reset_date = str(free_credits_reset_at)[:10] if free_credits_reset_at else "not scheduled"
        st.info(
            f"Free reports: {free_credits}/5 (next refill {reset_date}). "
            f"Purchased reports: {purchased_credits} (carry over)."
        )
        
        if credits_balance <= 0:
            st.error("You have no AI reports available. You can wait for your next free refill, buy a credit pack, or upgrade.")
        st.caption(f"Total available AI reports: {credits_balance}.")
            
        st.write("Upgrade to **Platform Pass** (BYOK access) or our **Lifetime Tier** (unlimited platform fallback + BYOK), or buy an **AI credit pack** for low-cost pay-as-you-go generation!")
        
        col_up1, col_up2 = st.columns(2)
        with col_up1:
            st.link_button("Upgrade to Platform Pass (₦3,500/mo)", upgrade_link, type="primary", width="stretch")
        with col_up2:
            st.link_button("Get Lifetime Tier (₦10,000 One-time)", lifetime_upgrade_link, type="secondary", width="stretch")
            
    st.caption("Need help choosing a plan? Contact support.")
