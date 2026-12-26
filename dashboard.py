import streamlit as st
import datetime
import time
from file_utils import (
    export_to_word,
    export_oral_qa_to_word,
    normalize_inline_mapping_lo_prefix,
    normalize_pc_mappings,
    categorize_selected_pcs,
    parse_evidence_mapping,
    format_pc_summary,
    split_report_sections
)
from ai_utils import validate_and_generate
from auth_utils import get_secret
from security_utils import sanitize_text_input, sanitize_notes_input
import database as db
import components
from prompt_builders import build_dashboard_prompt, build_evidence_mapping_prompt
from app_state import ensure_session_defaults

# Criteria selection is now handled by components.render_nos_selection

def main():
    ensure_session_defaults(
        {
            "last_request_time": 0,
            "dash_atmosphere": lambda: st.session_state.get("default_env_text", ""),
        }
    )

    # --- UI DESIGN ---
    st.title("📝 NSQ Report Generator")
    
    trade_id = st.session_state.get('selected_trade_id')
    trade_level_id = st.session_state.get('selected_trade_level_id')
    provider = st.session_state.get('ai_provider')
    keys = st.session_state.get('target_keys', []) # Now expects a list of keys
    target_model = st.session_state.get('target_model')
    assessor_name = st.session_state.get('assessor_name', 'Jibril Dauda Muhammad')
    # assessor_id = st.session_state.get('assessor_id', 'QAA/XXXX/ICT')
    dev_mode = st.session_state.get('dev_mode', False)
    credential_source = "your BYOK" if st.session_state.get('using_byok', False) else "the internal platform key"

    user_id = st.session_state.user_session.id
    role = st.session_state.user_role
    tier = st.session_state.get('subscription_tier', 'free')
    credits = st.session_state.get('credits_balance', 0)
    using_byok = st.session_state.get('using_byok', False)

    # Free tier blocks at zero weekly credits. Paid tiers only block when
    # the monthly platform quota is exhausted AND no BYOK key is present.
    if role == 'admin':
        is_out_of_credits = False
    elif tier == 'free':
        is_out_of_credits = credits <= 0
    else:
        policy = st.session_state.get('_ai_policy', {})
        quota = policy.get('platform_quota')
        if using_byok:
            is_out_of_credits = False
        elif quota == 0:
            is_out_of_credits = True
        elif quota is None:
            is_out_of_credits = False
        else:
            used = st.session_state.get('ai_quota_used', 0) or 0
            is_out_of_credits = used >= quota
    
    # st.write(f"Logged in as: {st.session_state.user_session.email}")
    # st.write(f"User ID: {user_id}")
    # st.write(f"User Role: {role}")
    # # st.write(f"Raw Data found: {len(reports)} records")

    if not trade_id:
        st.warning("Please select a trade in the sidebar.")
        return

    # 3. UI Section
    st.markdown("#### Step 1: Student & Session Info")
    with st.expander("Step 1: Details", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            raw_student_name = st.text_input("Candidate Name", key="dash_candidate_name")
            student_name = sanitize_text_input(raw_student_name, 100)
            assessment_date = st.date_input("Assessment Date", datetime.date.today(), key="dash_assessment_date")
        with col2:
            raw_time_frame = st.text_input("Timeline", placeholder="e.g. 9:00AM – 12:00PM", key="dash_timeline")
            time_frame = sanitize_text_input(raw_time_frame, 100)
            raw_atmosphere = st.text_area("Atmospheric Details", key="dash_atmosphere")
            atmosphere = sanitize_notes_input(raw_atmosphere, 500)

    
    st.markdown("#### Step 2: Select Performance Criteria")

    trade_id = st.session_state.get('selected_trade_id')
    trade_level_id = st.session_state.get('selected_trade_level_id')
    NOS_DATA = db.fetch_nested_nos(trade_level_id=trade_level_id, trade_id=trade_id) 

    if not NOS_DATA:
        st.warning(f"No units found for trade ID {trade_id}.")
    else:
        # --- ADMIN-ONLY: Assessment Templates ---
        if role == 'admin':
            st.markdown("##### 📋 Assessment Templates (Admin Only)")
            templates = db.fetch_assessment_templates(trade_id=trade_id, trade_level_id=trade_level_id)
            if templates:
                template_names = {t['id']: t['name'] for t in templates}
                selected_template_id = st.selectbox(
                    "Load a template to pre-fill PC selections",
                    options=list(template_names.keys()),
                    format_func=lambda x: template_names[x],
                    key="admin_template_select"
                )
                if st.button("Load Template", key="load_template_btn"):
                    template = next((t for t in templates if t['id'] == selected_template_id), None)
                    if template:
                        pc_ids = template.get('pc_ids', [])
                        # Pre-check these PCs in the persistent set
                        st.session_state.persistent_selected_pcs = set(pc_ids)
                        st.rerun()
            else:
                st.caption("No templates saved yet for this trade/level.")

        # Call the fragment
        components.render_nos_selection(
            nos_data=NOS_DATA,
            prefix="",
            persistent_set_key="persistent_selected_pcs",
            result_list_key="current_selected_pcs",
            select_key_prefix="dash"
        )

        # --- ADMIN-ONLY: Save Current Selection as Template ---
        if role == 'admin':
            current_selected = st.session_state.get('current_selected_pcs', [])
            if current_selected:
                with st.expander("💾 Save Current Selection as Template"):
                    template_name = st.text_input("Template Name", key="save_template_name")
                    if st.button("Save Template", key="save_template_btn"):
                        if template_name.strip():
                            result, err = db.save_assessment_template(
                                name=template_name.strip(),
                                trade_id=trade_id,
                                trade_level_id=trade_level_id,
                                pc_ids=current_selected,
                                user_id=user_id
                            )
                            if result:
                                st.toast("Template saved.")
                                st.rerun()
                            else:
                                st.error(f"Failed to save template: {err}")
                        else:
                            st.error("Template name is required.")

    st.markdown("#### Step 3: Observation Notes")

    with st.expander("📋 Writing Effective Observation Notes — click to expand", expanded=False):
        st.markdown("""
**The Golden Rule:** Write *what the candidate physically did*, not *what they said or explained*.

The AI maps observation notes to Performance Criteria using **physical evidence only**. Notes written as verbal explanations will produce fewer supported criteria.

---

**✅ USE — Physical action verbs:**

| Formula | Example |
|---------|---------|
| `[Name] + [action verb] + [tool/component] + [outcome]` | *"Salmanu ran `show vlan brief` on SW1 and confirmed VLANs 10, 20 and 30 were active."* |
| `[Name] + [CLI command] + [device] + [result]` | *"He typed `copy run start` on the router to save the running configuration."* |
| `[Name] + [physical interaction] + [hardware] + [observation]` | *"She crimped the RJ45 connector and tested continuity with the cable tester — all 8 pins passed."* |

**Good action verbs:** *executed, configured, ran, typed, connected, verified, adjusted, captured, inspected, measured, documented, deployed, installed, pinged, uploaded, downloaded, backed up, assigned, enabled, disabled, tested*

---

**❌ AVOID — These will NOT be counted as evidence:**

| Phrase type | Example (avoid this) |
|-------------|----------------------|
| Explanations | *"He explained that VLANs are used for segmentation..."* |
| Mentions | *"She mentioned that WPA2 is more secure than WEP..."* |
| Verbal statements | *"He said following the OSI model is a good approach..."* |
| Discussions | *"They discussed the importance of automated backups..."* |
| Passive knowledge | *"He talked about how DHCP pools work..."* |

**Simple test:** Can you *see* the candidate doing this action? If yes → write it. If it was only spoken → skip it or reframe as a physical demo (e.g., *"He demonstrated DHCP troubleshooting steps on the CLI by..."*).
        """)

    st.info("""
**💡 Quick Formula:** `[Name]` + **[action verb]** + `[specific tool/CLI/component]` + `[specific result]`
*Example: "He ran `show ip interface brief` on R1 and verified all interfaces were up/up."*
    """)

    # --- ADMIN-ONLY: Evidence Matrix Auto-Mapper ---
    if role == 'admin':
        if st.button("✨ Suggest PCs from Notes", key="suggest_pcs_btn"):
            current_notes = st.session_state.get('observation_notes_input', '')
            if not current_notes.strip():
                st.warning("Please enter observation notes first (Step 3).")
            else:
                with st.spinner("Analyzing notes and suggesting PCs..."):
                    pc_list = []
                    for unit_key, los in NOS_DATA.items():
                        unit_code = unit_key.split(':')[0]
                        for lo_key, pcs in los.items():
                            lo_id = lo_key.split(':')[0].replace("LO", "").strip()
                            for pc in pcs:
                                pc_list.append(f"{unit_code} - {lo_id} - {pc}")

                    suggestion_prompt = f"""
Analyze the following observation notes against the available Performance Criteria:

<observation_notes>
{current_notes}
</observation_notes>

<available_performance_criteria>
{chr(10).join(pc_list)}
</available_performance_criteria>

STRICT NSQ EVIDENCE MATCHING RULES:
1. Return a JSON array containing ONLY the exact PC strings from the list above that are demonstrably evidenced by physical actions or specific technical interactions performed in the notes.
2. Every matched PC MUST have a corresponding physical action, tool manipulation, or direct outcome documented in the notes.
3. Do NOT match criteria based on assumptions, inferences, or unobserved theoretical knowledge.
4. Return ONLY the valid JSON array of matching strings, nothing else.
"""
                    suggestion = validate_and_generate(
                        provider=provider,
                        model_name=target_model,
                        api_keys=keys,
                        prompt=suggestion_prompt,
                        system_prompt="You are an NSQ Evidence Auditor. Return only a valid JSON array of verbatim PC strings supported by documented physical actions."
                    )
                    if isinstance(suggestion, str) and "API_ERROR" not in suggestion:
                        import json
                        try:
                            suggested_pcs = json.loads(suggestion)
                            st.session_state.persistent_selected_pcs = set(suggested_pcs)
                            st.toast(f"Suggested {len(suggested_pcs)} PCs.")
                            st.rerun()
                        except Exception:
                            st.error(f"Failed to parse AI suggestion: {suggestion}")
                    else:
                        st.error(f"PC suggestion failed: {suggestion}")

    raw_learning_moment = st.text_area(
        "Observation Notes",
        placeholder=(
            "Describe physical actions only. Examples:\n"
            "• 'He ran show vlan brief on SW1 and verified VLANs 10, 20, 30 were active.'\n"
            "• 'She configured SSID LabNet with WPA2 on the wireless access point.'\n"
            "• 'He executed copy run start on R1 to save the configuration.'\n\n"
            "AVOID: 'He explained...', 'She mentioned...', 'He said...'"
        ),
        height=175,
        help=(
            "Write what the candidate physically did — CLI commands run, hardware touched, "
            "tools used, configurations made, tests performed. "
            "Avoid 'explained', 'mentioned', 'said' — verbal statements are not counted as evidence. "
            "Formula: [Name] + [action verb] + [specific tool/CLI/component] + [measurable outcome]."
        ),
        key="observation_notes_input"
    )
    learning_moment = sanitize_notes_input(raw_learning_moment, 30000)

    # 3. Synchronize selected PCs and their types from the fragment state
    selected_pcs = st.session_state.get('current_selected_pcs', [])
    selected_pc_types = st.session_state.get('current_selected_pcs_types', {})
    knowledge_pcs_count = sum(1 for pc in selected_pcs if selected_pc_types.get(pc) == "knowledge")
    practical_pcs_count = len(selected_pcs) - knowledge_pcs_count

    if knowledge_pcs_count > 0:
        st.info(f"Selected: {len(selected_pcs)} Performance Criteria ({practical_pcs_count} Practical 🔧, {knowledge_pcs_count} Oral Q&A 📚)")
    else:
        st.info(f"Selected: {len(selected_pcs)} Performance Criteria")

    st.markdown("#### Step 4: Report Mode")
    report_mode = st.radio(
        "Select Generation Mode",
        options=["Criteria guidance (Default)", "Evidence-only"],
        index=0,
        help="Criteria guidance: Preserves criteria guidance and narrative mapping.\nEvidence-only: Maps only criteria directly supported by your observation notes. Unsupported criteria are listed separately by code.",
        horizontal=True,
        key="dash_report_mode"
    )
    mode_param = "evidence_only" if "Evidence-only" in report_mode else "criteria_guidance"

    # --- GENERATION LOGIC ---
    if is_out_of_credits:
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

        platform_quota = st.session_state.get('_ai_policy', {}).get('platform_quota')
        if tier != 'free' and platform_quota == 0:
            st.warning("🔑 Your plan requires your own AI key. Add a key in the sidebar to generate reports.")
        else:
            st.warning("⚠️ You have 0 AI credits remaining. Buy a credit pack or upgrade to continue.")

            st.markdown("**⚡ Quick AI Credit Packs**")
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

            st.markdown("**Or Upgrade Your Plan**")
            col_up1, col_up2 = st.columns(2)
            with col_up1:
                st.link_button("🚀 Upgrade to Platform Pass", upgrade_link, width='stretch')
            with col_up2:
                st.link_button("💎 Get Lifetime Tier", lifetime_upgrade_link, width='stretch')

    if st.button("Generate & Finalize Report", disabled=is_out_of_credits):
        current_time = time.time()
        time_passed = current_time - st.session_state.last_request_time
 
        if not dev_mode and time_passed < 10:
            st.warning(f"🕒 Rate Limit Protection: Wait {int(10 - time_passed)}s.")
        elif not student_name.strip():
            st.error("⚠️ **Candidate Name** is required. Please fill in Step 1 before generating.")
        elif not time_frame.strip():
            st.error("⚠️ **Timeline** is required. Please fill in Step 1 before generating (e.g. 9:00AM – 12:00PM).")
        elif not atmosphere.strip():
            st.error("⚠️ **Atmospheric Details** is required. Please describe the session environment in Step 1.")
        elif not learning_moment.strip():
            st.error("⚠️ **Observation Notes** (Step 3) cannot be empty. Describe what the candidate did during the session.")
        elif not selected_pcs:
            st.warning("Please select at least one Performance Criterion above.")
        elif not dev_mode and not keys: # Check if keys list is empty
            st.warning(f"Please enter the {provider} API key(s) in the sidebar.")
        else:
            for key in (
                "current_assessment_report",
                "fb_submitted_dashboard",
                "fb_comment_input_dashboard",
            ):
                st.session_state.pop(key, None)
            st.session_state.last_request_time = current_time
            with st.status(f"Using {provider} ({target_model}) to synthesize...", expanded=True) as status:
                st.write(f"🔑 Using {credential_source}.")
                st.write("🔍 Preparing assessment context and mapping criteria...")
                
                unique_units = list(set([pc.split(' - ')[0] for pc in selected_pcs]))
                unit_header_info = "\n".join(unique_units)
                formatted_date = assessment_date.strftime("%B %d, %Y")
                candidate_first_name = student_name.strip().split()[0]

                # Partition criteria by type (Practical vs Knowledge / Oral Q&A)
                knowledge_pcs = [pc for pc in selected_pcs if selected_pc_types.get(pc) == "knowledge"]
                practical_pcs = [pc for pc in selected_pcs if selected_pc_types.get(pc) != "knowledge"]

                # Keep knowledge criteria out of the observation narrative prompt.
                pcs_for_prompt = practical_pcs

                trade_context = st.session_state.get("selected_trade_level_name") or st.session_state.get("selected_trade_name") or "the specific trade"
                prompt_bundle = build_dashboard_prompt(
                    student_name=student_name,
                    assessment_date=assessment_date,
                    time_frame=time_frame,
                    atmosphere=atmosphere,
                    trade_context=trade_context,
                    learning_moment=learning_moment,
                    selected_pcs=pcs_for_prompt,
                    mode=mode_param,
                    knowledge_pcs=knowledge_pcs,
                )

                system_prompt = prompt_bundle["system_prompt"]
                user_prompt = prompt_bundle["user_prompt"]

                if dev_mode:
                    ai_narrative = "DEV MODE: AI was skipped. Database and Word functions work."
                elif mode_param == "evidence_only":
                    if pcs_for_prompt:
                        # Two-pass: classify PCs first, then write — reliable for both flash and flash-lite.
                        st.write("🔍 Mapping evidence to criteria (pass 1 of 2)...")
                        mapping_bundle = build_evidence_mapping_prompt(trade_context, learning_moment, pcs_for_prompt)
                        mapping_raw = validate_and_generate(
                            provider=provider,
                            model_name=target_model,
                            api_keys=keys,
                            prompt=mapping_bundle["user_prompt"],
                            system_prompt=mapping_bundle["system_prompt"],
                        )
                        supported_for_narrative, _ = parse_evidence_mapping(mapping_raw, pcs_for_prompt)

                        narrative_bundle = build_dashboard_prompt(
                            student_name=student_name,
                            assessment_date=assessment_date,
                            time_frame=time_frame,
                            atmosphere=atmosphere,
                            trade_context=trade_context,
                            learning_moment=learning_moment,
                            selected_pcs=supported_for_narrative,
                            mode=mode_param,
                            knowledge_pcs=knowledge_pcs,
                        )
                        narrative_system_prompt = narrative_bundle["system_prompt"]
                        narrative_user_prompt = narrative_bundle["user_prompt"]
                        st.write("✍️ Writing narrative from evidenced criteria (pass 2 of 2)...")
                    else:
                        # With only knowledge PCs selected, generate the report from notes without mapping criteria.
                        narrative_system_prompt = system_prompt
                        narrative_user_prompt = user_prompt
                        st.write("✍️ Writing the observation narrative from the notes...")

                    ai_narrative = validate_and_generate(
                        provider=provider,
                        model_name=target_model,
                        api_keys=keys,
                        prompt=narrative_user_prompt,
                        system_prompt=narrative_system_prompt,
                    )
                else:
                    st.write(f"🤖 Transmitting to {provider} for synthesis...")
                    ai_narrative = validate_and_generate(
                        provider=provider, 
                        model_name=target_model, 
                        api_keys=keys, # Pass the list of keys
                        prompt=user_prompt, 
                        system_prompt=system_prompt
                    )

                if isinstance(ai_narrative, str) and "API_ERROR" in ai_narrative:
                    st.error(ai_narrative)
                else:
                    ai_narrative = normalize_pc_mappings(ai_narrative, practical_pcs)
                    st.write("📊 Categorizing criteria and generating summary block...")
                    sections = split_report_sections(ai_narrative)
                    narrative_body = sections["narrative"]

                    # Only practical criteria are evaluated for physical evidence in narrative
                    supported_practical_pcs, unsupported_pcs = categorize_selected_pcs(practical_pcs, narrative_body)

                    if mode_param == "evidence_only":
                        unsupported_block = "\n\n----- UNSUPPORTED SELECTED CRITERIA -----\n\n"
                        if unsupported_pcs:
                            unsupported_block += "The following selected criteria were not supported by documented evidence in this session:\n"
                            for pc_item in unsupported_pcs:
                                parts = pc_item.split(' - ')
                                if len(parts) >= 3:
                                    u_code = parts[0].strip()
                                    lo_num = parts[1].strip().replace("LO", "").strip()
                                    pc_code = parts[2].split(':')[0].replace("PC", "").strip()
                                    unsupported_block += f"- {u_code} - LO{lo_num}:PC {pc_code}\n"
                                else:
                                    unsupported_block += f"- {pc_item}\n"
                        else:
                            unsupported_block += "None. All selected practical criteria were directly supported by documented evidence.\n"

                        summary_block = "\n\n----- SUMMARY OF PERFORMANCE CRITERIA -----\n\n"
                        if supported_practical_pcs:
                            summary_block += "Supported Criteria (Performance Evidence):\n"
                            summary_block += format_pc_summary(supported_practical_pcs) + "\n"
                        if knowledge_pcs:
                            summary_block += "\nKnowledge-Based Criteria (Evidenced via Oral Q&A - Ref: ARF04A):\n"
                            summary_block += format_pc_summary(knowledge_pcs) + "\n"
                        if unsupported_pcs:
                            summary_block += "\nUnsupported Criteria (Not Evidenced in Session):\n"
                            summary_block += format_pc_summary(unsupported_pcs) + "\n"

                        full_report_text = narrative_body + unsupported_block + summary_block
                        # Both physically supported and Oral Q&A evidenced PCs count for export and portfolio tracking
                        pcs_for_export_and_tracking = supported_practical_pcs + knowledge_pcs
                    else:
                        summary_block = "\n\n----- SUMMARY OF PERFORMANCE CRITERIA -----\n\n"
                        if practical_pcs:
                            summary_block += "Practical Criteria (Observation Narrative):\n"
                            summary_block += format_pc_summary(practical_pcs) + "\n"
                        if knowledge_pcs:
                            summary_block += "\nKnowledge-Based Criteria (Oral Q&A - Ref: ARF04A):\n"
                            summary_block += format_pc_summary(knowledge_pcs) + "\n"
                        full_report_text = narrative_body + summary_block
                        pcs_for_export_and_tracking = selected_pcs

                    # Consume platform credit/quota (BYOK is zero-cost).
                    if role != 'admin':
                        allowed, reason = db.consume_ai_credit(
                            st.session_state.org_id, tier, using_byok
                        )
                        if not allowed:
                            st.error(f"Could not consume an AI report: {reason}")
                            return
                        if reason == "platform_quota":
                            st.session_state.ai_quota_used = st.session_state.get("ai_quota_used", 0) + 1
                    st.session_state['current_assessment_report'] = full_report_text

                    # Attempt Database Save
                    st.write("💾 Finalizing report and saving to Database...")
                    active_units = list(dict.fromkeys([
                        pc.split(' - ')[0].strip()
                        for pc in (pcs_for_export_and_tracking or selected_pcs)
                    ]))
                    unit_codes_str = ", ".join(active_units)

                    success, result = db.insert_report(
                        student_name, 
                        trade_id, 
                        unit_codes_str,  
                        full_report_text, 
                        assessment_date,
                        user_id,
                        knowledge_pcs="\n".join(knowledge_pcs)
                    )
                    
                    if success:
                        st.success("✅ SUCCESS: Report saved to Database!")
                        
                        # --- AUTO-TRACK PORTFOLIO PROGRESS (admin-only) ---
                        if role == 'admin':
                            report_id = result.get('id') if isinstance(result, dict) else None
                            if report_id and pcs_for_export_and_tracking:
                                st.write("🔄 Auto-tracking PC progress for student portfolio...")
                                found, tracked_count, track_err = db.auto_track_portfolio_progress(
                                    student_name=student_name,
                                    trade_id=trade_id,
                                    trade_level_id=trade_level_id,
                                    selected_pcs=pcs_for_export_and_tracking,
                                    evidence_report_id=report_id,
                                    assessed_by=user_id
                                )
                                if found:
                                    st.toast(f"Tracked {tracked_count} PCs for {student_name}.")
                                else:
                                    st.warning(f"No matching portfolio found for {student_name} in this trade. Progress was NOT tracked.")
                                    if track_err:
                                        st.error(track_err)
                            elif not pcs_for_export_and_tracking:
                                st.info("ℹ️ No supported PCs to track for student portfolio.")
                    else:
                        st.error(f"❌ DATABASE ERROR: {result}")
                        st.warning("Verify that the 'assessment_reports' table contains a 'created_by' column.")

                    st.markdown("### Preview")
                    st.info(full_report_text)
                    doc_bytes = export_to_word(
                        student_name, 
                        assessment_date, 
                        full_report_text, 
                        assessor_name,
                        timeline=time_frame,
                        atmosphere=atmosphere,
                        selected_pcs=pcs_for_export_and_tracking
                    )
                    
                    if knowledge_pcs:
                        c1, c2, c3 = st.columns(3)
                        with c1: st.download_button("📥 Word (.docx)", data=doc_bytes, file_name=f"NSQ_{student_name}.docx")
                        with c2: st.download_button("Download Text (.txt)", full_report_text, file_name=f"{student_name}.txt")
                        with c3:
                            oral_qa_bytes = export_oral_qa_to_word(
                                candidate_name=student_name,
                                assessor_name=assessor_name,
                                date_str=formatted_date,
                                knowledge_pcs=knowledge_pcs,
                                units_str=unit_codes_str
                            )
                            st.download_button("📋 Oral Q&A (.docx)", data=oral_qa_bytes, file_name=f"ARF04A_Oral_QA_{student_name}.docx")
                    else:
                        c1, c2 = st.columns(2)
                        with c1: st.download_button("📥 Word (.docx)", data=doc_bytes, file_name=f"NSQ_{student_name}.docx")
                        with c2: st.download_button("Download Text (.txt)", full_report_text, file_name=f"{student_name}.txt")

    st.caption("⚠️ **Disclaimer:** AI can make mistakes. Please verify that the generated report accurately reflects your field observation notes.")
    if st.session_state.get('current_assessment_report'):
        db.render_feedback_widget("dashboard")

# --- IMPORTANT: ADD THIS AT THE BOTTOM ---
if __name__ == "__main__":
    main()
