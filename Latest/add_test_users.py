#!/usr/bin/env python3
"""
Script to add sample students/members to the database for testing
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "visitors.db")

def add_test_users():
    """Add sample students/members for testing"""
    test_users = [
        {
            'name': 'Alice Johnson',
            'email': 'alice@institution.edu',
            'phone': '555-0001',
            'role': 'student',
            'department': 'Computer Science',
            'year_level': '2nd Year'
        },
        {
            'name': 'Bob Smith',
            'email': 'bob@institution.edu',
            'phone': '555-0002',
            'role': 'staff',
            'department': 'Administration',
            'year_level': None
        },
        {
            'name': 'Carol Davis',
            'email': 'carol@institution.edu',
            'phone': '555-0003',
            'role': 'faculty',
            'department': 'Engineering',
            'year_level': None
        },
        {
            'name': 'David Wilson',
            'email': 'david@institution.edu',
            'phone': '555-0004',
            'role': 'student',
            'department': 'Business',
            'year_level': '3rd Year'
        },
        {
            'name': 'Emily Brown',
            'email': 'emily@institution.edu',
            'phone': '555-0005',
            'role': 'student',
            'department': 'Arts',
            'year_level': '1st Year'
        },
        {
            'name': 'Frank Miller',
            'email': 'frank@institution.edu',
            'phone': '555-0006',
            'role': 'faculty',
            'department': 'Physics',
            'year_level': None
        },
        {
            'name': 'Grace Lee',
            'email': 'grace@institution.edu',
            'phone': '555-0007',
            'role': 'staff',
            'department': 'IT Support',
            'year_level': None
        },
        {
            'name': 'Henry Martinez',
            'email': 'henry@institution.edu',
            'phone': '555-0008',
            'role': 'student',
            'department': 'Chemistry',
            'year_level': '4th Year'
        }
    ]
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    added = 0
    skipped = 0
    
    for user in test_users:
        try:
            c.execute('''INSERT INTO users 
                         (name, email, phone, role, department, year_level)
                         VALUES (?, ?, ?, ?, ?, ?)''',
                      (user['name'], user['email'], user['phone'], 
                       user['role'], user['department'], user['year_level']))
            added += 1
            print(f"✓ Added: {user['name']} ({user['role']} - {user['department']})")
        except sqlite3.IntegrityError:
            skipped += 1
            print(f"- Already exists: {user['name']}")
    
    conn.commit()
    conn.close()
    
    print(f"\n✓ Setup complete! Added: {added}, Skipped: {skipped}")

if __name__ == '__main__':
    add_test_users()
