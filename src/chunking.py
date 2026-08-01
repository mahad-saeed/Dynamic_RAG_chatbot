# src/chunking.py

def build_chunk_text(row: dict) -> str:
    manager_line = (
        f"Reports to {row['manager_first_name']} {row['manager_last_name']}."
        if row['manager_first_name'] else "Has no manager (senior leadership)."
    )
    return (
        f"{row['first_name']} {row['last_name']} works as a {row['role_title']} "
        f"({row['role_level']} level) in the {row['department_name']} department "
        f"based in {row['location']}. {manager_line} "
        f"Hired on {row['hire_date']}. {row['bio']}"
    )