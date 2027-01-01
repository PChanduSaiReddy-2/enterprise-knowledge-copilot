import asyncio
import re
from uuid import UUID
from psycopg.errors import UniqueViolation
from config.database import pool
from authentication.password import hash_password



VALID_ROLES = {
    "employee",
    "manager",
    "admin"
}


VALID_DEPARTMENTS = {
    "customer success",
    "engineering",
    "finance",
    "general",
    "hr",
    "it",
    "marketing",
    "operations",
    "product",
    "sales",
    "security",
    "support"
}


async def create_user(
    employee_id: str,
    full_name: str,
    email: str,
    password: str,
    department: str,
    role: str = "employee"
):

    employee_id = employee_id.strip().upper()
    full_name = full_name.strip()
    email = email.strip().lower()
    department = department.strip().lower()
    role = role.strip().lower()

    if not all([
        employee_id,
        full_name,
        email,
        department,
        role
    ]):
        raise ValueError("All fields are required.")

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email
    ):
        raise ValueError("Invalid email address.")

    password_hash = await asyncio.to_thread(
        hash_password,
        password
    )

    try:

        async with pool.connection() as conn:

            async with conn.transaction():

                async with conn.cursor() as cursor:

                    await cursor.execute("""
                        SELECT role_id
                        FROM roles
                        WHERE role_name = %s
                    """, (role,))

                    role_record = await cursor.fetchone()

                    if role_record is None:

                        raise ValueError(
                            f"Role '{role}' does not exist."
                        )

                    role_id = role_record[0]


                    await cursor.execute("""
                        INSERT INTO users (
                            employee_id,
                            full_name,
                            email,
                            password_hash,
                            department
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        RETURNING user_id
                    """, (
                        employee_id,
                        full_name,
                        email,
                        password_hash,
                        department
                    ))

                    user_record = await cursor.fetchone()

                    user_id = user_record[0]


                    await cursor.execute("""
                        INSERT INTO user_roles (
                            user_id,
                            role_id
                        )
                        VALUES (%s, %s)
                    """, (
                        user_id,
                        role_id
                    ))

    except UniqueViolation:

        raise ValueError(
            "Employee ID or email already exists."
        ) from None

    return {
        "success": True,
        "message": "User created successfully.",
        "user_id": str(user_id),
        "employee_id": employee_id,
        "full_name": full_name,
        "email": email,
        "department": department,
        "role": role
    }



async def get_user_by_email(email: str):
    async with pool.connection() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute("""
                SELECT
                    user_id,
                    password_hash,
                    is_active
                FROM users
                WHERE LOWER(email) = LOWER(%s)
            """, (email.strip(),))

            row = await cursor.fetchone()

    if row is None:
        return None

    return {
        "user_id": row[0],
        "password_hash": row[1],
        "is_active": row[2]
    }




async def get_user_access(user_id: UUID):

    async with pool.connection() as conn:

        async with conn.cursor() as cursor:

            await cursor.execute("""
                SELECT
                    u.user_id,
                    u.employee_id,
                    u.full_name,
                    u.email,
                    u.department,
                    u.is_active,

                    COALESCE(
                        ARRAY_AGG(DISTINCT r.role_name)
                        FILTER (
                            WHERE r.role_name IS NOT NULL
                        ),
                        ARRAY[]::TEXT[]
                    ) AS roles,

                    COALESCE(
                        ARRAY_AGG(DISTINCT p.permission_name)
                        FILTER (
                            WHERE p.permission_name IS NOT NULL
                        ),
                        ARRAY[]::TEXT[]
                    ) AS permissions

                FROM users u

                LEFT JOIN user_roles ur
                    ON u.user_id = ur.user_id

                LEFT JOIN roles r
                    ON ur.role_id = r.role_id

                LEFT JOIN role_permissions rp
                    ON r.role_id = rp.role_id

                LEFT JOIN permissions p
                    ON rp.permission_id = p.permission_id

                WHERE u.user_id = %s

                GROUP BY u.user_id
            """, (user_id,))

            row = await cursor.fetchone()

    if row is None:
        return None

    return {
        "user_id": row[0],
        "employee_id": row[1],
        "full_name": row[2],
        "email": row[3],
        "department": row[4],
        "is_active": row[5],
        "roles": row[6],
        "permissions": row[7]
    }



async def update_last_login(user_id: UUID):

    async with pool.connection() as conn:

        async with conn.cursor() as cursor:

            await cursor.execute("""
                UPDATE users
                SET last_login = NOW()
                WHERE user_id = %s
            """, (user_id,))