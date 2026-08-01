# seed_data.py
import mysql.connector
from faker import Faker
from dotenv import load_dotenv
import os
import random

load_dotenv()
fake = Faker()

conn = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)
cursor = conn.cursor()

# 1. Departments
departments = [
    ("Engineering", "Lahore"),
    ("Sales", "Karachi"),
    ("Human Resources", "Islamabad"),
    ("Finance", "Islamabad"),
    ("Marketing", "Lahore"),
]
dept_ids = []
for name, location in departments:
    cursor.execute(
        "INSERT INTO departments (department_name, location) VALUES (%s, %s)",
        (name, location)
    )
    dept_ids.append(cursor.lastrowid)

# 2. Roles
roles = [
    ("Software Engineer", "Mid"),
    ("Senior Software Engineer", "Senior"),
    ("Sales Executive", "Mid"),
    ("HR Manager", "Senior"),
    ("Financial Analyst", "Junior"),
    ("Marketing Specialist", "Mid"),
]
role_ids = []
for title, level in roles:
    cursor.execute(
        "INSERT INTO roles (title, level) VALUES (%s, %s)",
        (title, level)
    )
    role_ids.append(cursor.lastrowid)

conn.commit()  # commit departments/roles before employees reference them

# 3. Employees
employee_ids = []
NUM_EMPLOYEES = 35

for i in range(NUM_EMPLOYEES):
    first_name = fake.first_name()
    last_name = fake.last_name()
    email = f"{first_name.lower()}.{last_name.lower()}{i}@company.com"
    hire_date = fake.date_between(start_date="-5y", end_date="today")
    department_id = random.choice(dept_ids)
    role_id = random.choice(role_ids)

    # First few employees have no manager (they ARE the managers)
    if i < 5:
        manager_id = None
    else:
        manager_id = random.choice(employee_ids[:5])

    bio = (
        f"{first_name} joined the company on {hire_date}. "
        f"{fake.sentence(nb_words=12)} "
        f"{fake.sentence(nb_words=10)}"
    )

    cursor.execute(
        """INSERT INTO employees
           (first_name, last_name, email, hire_date, department_id, role_id, manager_id, bio)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (first_name, last_name, email, hire_date, department_id, role_id, manager_id, bio)
    )
    employee_ids.append(cursor.lastrowid)

conn.commit()
cursor.close()
conn.close()

print(f"Seeded {len(dept_ids)} departments, {len(role_ids)} roles, {len(employee_ids)} employees.")