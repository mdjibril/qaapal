import re
import streamlit as st


def _natural_sort_key(s):
    """Split string into alphanumeric chunks with integers converted to int for natural sorting."""
    return [int(text) if text.isdigit() else text.casefold() for text in re.split(r'(\d+)', str(s))]


@st.fragment
def render_nos_selection(nos_data, prefix, persistent_set_key, result_list_key, select_key_prefix):
    """
    Consolidated standard criteria selection fragment.
    Enables checkbox filtering per-unit in a tab-like selectbox experience,
    avoiding thread-blocking component count overhead.
    """
    if persistent_set_key not in st.session_state:
        st.session_state[persistent_set_key] = set()

    types_dict_key = f"{persistent_set_key}_types"
    if types_dict_key not in st.session_state:
        st.session_state[types_dict_key] = {}

    def pc_callback(pc_val):
        # Toggle PC state in the persistent set
        if st.session_state[f"{prefix}chk_{pc_val}"]:
            st.session_state[persistent_set_key].add(pc_val)
            if pc_val not in st.session_state[types_dict_key]:
                st.session_state[types_dict_key][pc_val] = "practical"
        else:
            st.session_state[persistent_set_key].discard(pc_val)
            st.session_state[types_dict_key].pop(pc_val, None)

    def pc_type_callback(pc_val):
        is_knowledge = st.session_state.get(f"{prefix}type_{pc_val}", False)
        st.session_state[types_dict_key][pc_val] = "knowledge" if is_knowledge else "practical"

    def sync_unit_pcs(u_key, u_data, unit_code):
        master_val = st.session_state[f"{prefix}unit_all_{u_key}"]
        for lo_key, pcs in u_data.items():
            lo_id = lo_key.split(':')[0].replace("LO", "").strip()
            for pc in pcs:
                pc_val = f"{unit_code} - {lo_id} - {pc}"
                st.session_state[f"{prefix}chk_{pc_val}"] = master_val
                if master_val:
                    st.session_state[persistent_set_key].add(pc_val)
                    if pc_val not in st.session_state[types_dict_key]:
                        st.session_state[types_dict_key][pc_val] = "practical"
                else:
                    st.session_state[persistent_set_key].discard(pc_val)
                    st.session_state[types_dict_key].pop(pc_val, None)

    def clear_all_pcs_callback():
        st.session_state[persistent_set_key].clear()
        st.session_state[types_dict_key].clear()
        # Reset all checkbox and toggle states dynamically
        for key in list(st.session_state.keys()):
            if key.startswith(f"{prefix}chk_") or key.startswith(f"{prefix}unit_all_") or key.startswith(f"{prefix}type_"):
                st.session_state[key] = False

    unit_titles = sorted(list(nos_data.keys()), key=_natural_sort_key)
    
    col1, col2 = st.columns([3, 1])
    with col1:
        selected_unit_key = st.selectbox(
            "Select a Unit to view criteria", 
            unit_titles, 
            key=f"{select_key_prefix}_unit_selectbox"
        )
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        st.button(
            "Clear All Selections", 
            on_click=clear_all_pcs_callback, 
            key=f"{select_key_prefix}_clear_pcs_btn"
        )

    if selected_unit_key:
        unit_code = selected_unit_key.split(':')[0]
        total_pcs = sum(len(pcs) for pcs in nos_data[selected_unit_key].values())
        selected_for_unit = [
            pc for pc in st.session_state[persistent_set_key]
            if pc.startswith(f"{unit_code} - ")
        ]
        selected_count = len(selected_for_unit)
        progress_ratio = (selected_count / total_pcs) if total_pcs else 0.0
        st.progress(
            progress_ratio,
            text=f"{selected_count}/{total_pcs} PCs selected for {unit_code}"
        )
        
        st.checkbox(
            f"Select All Performance Criteria for {unit_code}", 
            key=f"{prefix}unit_all_{selected_unit_key}",
            on_change=sync_unit_pcs,
            args=(selected_unit_key, nos_data[selected_unit_key], unit_code)
        )
        
        filter_query = st.text_input(
            "Filter criteria",
            placeholder="Search PCs by keyword",
            key=f"{prefix}pc_filter",
        )

        for lo_key, pcs in nos_data[selected_unit_key].items():
            lo_id = lo_key.split(':')[0].replace("LO", "").strip()
            if filter_query:
                pcs = [pc for pc in pcs if filter_query.strip().lower() in str(pc).lower()]
            if not pcs:
                continue
            with st.expander(lo_key, expanded=True):
                for pc in pcs:
                    pc_val = f"{unit_code} - {lo_id} - {pc}"
                    chk_key = f"{prefix}chk_{pc_val}"
                    if chk_key not in st.session_state:
                        st.session_state[chk_key] = pc_val in st.session_state[persistent_set_key]

                    is_checked = st.session_state[chk_key]
                    if is_checked:
                        col_chk, col_toggle = st.columns([4, 1.2])
                        with col_chk:
                            st.checkbox(
                                pc, 
                                key=chk_key,
                                on_change=pc_callback,
                                args=(pc_val,)
                            )
                        with col_toggle:
                            type_key = f"{prefix}type_{pc_val}"
                            if type_key not in st.session_state:
                                st.session_state[type_key] = (st.session_state[types_dict_key].get(pc_val) == "knowledge")
                            st.toggle(
                                "📚 Oral Q&A",
                                key=type_key,
                                on_change=pc_type_callback,
                                args=(pc_val,),
                                help="Toggle ON if this criterion is knowledge-based and assessed via Oral Q&A (ARF04A)."
                            )
                    else:
                        st.checkbox(
                            pc, 
                            key=chk_key,
                            on_change=pc_callback,
                            args=(pc_val,)
                        )
    
    st.session_state[result_list_key] = list(st.session_state[persistent_set_key])
    st.session_state[f"{result_list_key}_types"] = dict(st.session_state[types_dict_key])
