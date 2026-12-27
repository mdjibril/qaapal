def group_selected_criteria(selected_pcs, selected_pc_types):
    grouped = {}

    for pc_value in selected_pcs:
        unit_code, separator, details = pc_value.partition(" - ")
        if not separator:
            unit_code = "Other"
            details = pc_value
        else:
            lo_num, lo_separator, criterion = details.partition(" - ")
            if lo_separator:
                details = f"LO {lo_num}: {criterion}"

        type_label = (
            "Oral Q&A"
            if selected_pc_types.get(pc_value) == "knowledge"
            else "Practical"
        )
        unit_group = grouped.setdefault(
            unit_code,
            {"Practical": [], "Oral Q&A": []}
        )
        unit_group[type_label].append(details)

    return grouped
