import asyncio
import sys

from config.database import pool, init_db, close_db
from authentication.tables import create_auth_tables


ROLES = {

    "employee": "Standard company employee",

    "manager": "Department manager",

    "admin": "System administrator"
}


PERMISSIONS = {

    "chat.use": "Use the knowledge copilot",

    "documents.read.general": "Read general documents",

    "documents.read.department": "Read own departmental documents",

    "documents.read.confidential": "Read own department confidential documents",

    "documents.read.all": "Read all documents",

    "users.manage": "Manage employee accounts",

    "roles.manage": "Manage roles and permissions"
}


EMPLOYEE_PERMISSIONS = [

    "chat.use",

    "documents.read.general",

    "documents.read.department"
]


MANAGER_PERMISSIONS = [

    *EMPLOYEE_PERMISSIONS,

    "documents.read.confidential"
]


ROLE_PERMISSIONS = {

    "employee": EMPLOYEE_PERMISSIONS,

    "manager": MANAGER_PERMISSIONS,

    "admin": list(PERMISSIONS.keys())
}



async def seed_auth_data():

    async with pool.connection() as conn:

        async with conn.transaction():

            async with conn.cursor() as cursor:

                for role, description in ROLES.items():

                    await cursor.execute("""
                        INSERT INTO roles (
                            role_name,
                            description
                        )
                        VALUES (%s, %s)
                        ON CONFLICT (role_name)
                        DO NOTHING
                    """, (role, description))

                for permission, description in PERMISSIONS.items():

                    await cursor.execute("""
                        INSERT INTO permissions (
                            permission_name,
                            description
                        )
                        VALUES (%s, %s)
                        ON CONFLICT (permission_name)
                        DO NOTHING
                    """, (permission, description))

                for role, permissions in ROLE_PERMISSIONS.items():

                    for permission in permissions:

                        await cursor.execute("""
                            INSERT INTO role_permissions (
                                role_id,
                                permission_id
                            )

                            SELECT
                                r.role_id,
                                p.permission_id

                            FROM roles r
                            CROSS JOIN permissions p

                            WHERE r.role_name = %s
                            AND p.permission_name = %s

                            ON CONFLICT DO NOTHING
                        """, (role, permission))

    print("Roles and permissions initialized successfully")



async def main():
    await init_db()
    try:
        await create_auth_tables()
        await seed_auth_data()
    finally:
        await close_db()


if __name__ == "__main__":

    if sys.platform == "win32":
        asyncio.set_event_loop_policy(
            asyncio.WindowsSelectorEventLoopPolicy()
        )
    asyncio.run(main())