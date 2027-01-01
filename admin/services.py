import asyncio
import atexit
import secrets
import threading
from uuid import UUID
from psycopg.rows import dict_row

from bluepeak_mode import claim_mode
claim_mode("maintenance")

from config.database import (
    pool,
    init_db,
    close_db
)

from authentication.users import (
    get_user_by_email,
    get_user_access,
    create_user,
    update_last_login,
    VALID_ROLES,
    VALID_DEPARTMENTS
)

from authentication.password import (
    hash_password,
    verify_password
)

from authentication.jwt_handler import (
    create_access_token,
    verify_access_token
)

from document_management.document_manager import (
    add_document,
    update_document,
    delete_document
)

from document_management.document_registry import (
    get_version_history
)

from jwt import InvalidTokenError


ACCESS_LEVELS = [
    "admin_only",
    "confidential",
    "department",
    "general"
]


loop = asyncio.SelectorEventLoop()
thread = threading.Thread(
    target=loop.run_forever,
    daemon=True
)
thread.start()

def run_async(coroutine):

    future = asyncio.run_coroutine_threadsafe(
        coroutine,
        loop
    )

    return future.result()


def shutdown():
    if thread.is_alive():
        try:
            future = asyncio.run_coroutine_threadsafe(
                close_db(),
                loop
            )
            future.result(timeout=10)
        finally:
            loop.call_soon_threadsafe(loop.stop)


atexit.register(shutdown)
run_async(init_db())

write_lock = asyncio.Lock()
DUMMY_HASH = hash_password(
    secrets.token_urlsafe(32)
)


async def admin_login(email: str, password: str):
    user = await get_user_by_email(email)
    stored_hash = (
        user["password_hash"]
        if user
        else DUMMY_HASH
    )
    valid_password = await asyncio.to_thread(
        verify_password,
        password,
        stored_hash
    )
    if (
        not user
        or not valid_password
        or not user["is_active"]
    ):
        raise ValueError(
            "Invalid email or password."
        )

    account = await get_user_access(
        user["user_id"]
    )

    if (
        not account
        or not account["is_active"]
        or "admin" not in account["roles"]
    ):
        raise PermissionError(
            "Administrator access required."
        )

    await update_last_login(
        user["user_id"]
    )

    return create_access_token(
        user["user_id"]
    )


async def require_admin(token: str):
    try:
        user_id = verify_access_token(token)

    except (InvalidTokenError, ValueError):
        raise PermissionError(
            "Session expired. Please login again."
        ) from None

    user = await get_user_access(user_id)
    if (
        not user
        or not user["is_active"]
        or "admin" not in user["roles"]
    ):
        raise PermissionError(
            "Administrator access required."
        )

    return user


async def require_user_management(token: str):
    user = await require_admin(token)
    required = {
        "users.manage",
        "roles.manage"
    }
    if not required.issubset(user["permissions"]):
        raise PermissionError(
            "User management permission required."
        )

    return user


async def list_documents(token: str):
    await require_admin(token)
    async with pool.connection() as conn:
        async with conn.cursor(
            row_factory=dict_row
        ) as cursor:
            await cursor.execute("""
                SELECT
                    document_id,
                    document_name,
                    department,
                    active_version,
                    access_level,
                    is_active,
                    updated_at
                FROM documents
                ORDER BY document_id
            """)

            return await cursor.fetchall()


async def document_history(
    token: str,
    document_id: str
):
    await require_admin(token)
    return await get_version_history(
        document_id
    )

def validate_file(content: bytes, file_name: str):
    if not content.strip():
        raise ValueError("Document cannot be empty.")
    if not file_name.lower().endswith(".md"):
        raise ValueError("Only Markdown files are supported.")
    if any(char in file_name for char in "/\\:\x00"):
        raise ValueError("Invalid filename.")
    if len(content) > 2 * 1024 * 1024:
        raise ValueError("Maximum file size is 2 MB.")
    try:
        content.decode("utf-8")

    except UnicodeDecodeError:
        raise ValueError(
            "Document must use UTF-8 encoding."
        ) from None


async def admin_add_document(
    token: str,
    content: bytes,
    file_name: str,
    document_name: str,
    department: str,
    document_id: str | None = None
):
    async with write_lock:
        await require_admin(token)
        validate_file(content, file_name)
        if department not in VALID_DEPARTMENTS:
            raise ValueError("Invalid department.")

        return await add_document(
            content=content,
            file_name=file_name,
            document_name=document_name.strip(),
            department=department,
            document_id=document_id
        )


async def admin_update_document(
    token: str,
    document_id: str,
    content: bytes,
    file_name: str
):
    async with write_lock:
        await require_admin(token)
        validate_file(content, file_name)
        return await update_document(
            document_id=document_id,
            content=content,
            file_name=file_name
        )


async def admin_delete_document(
    token: str,
    document_id: str,
    confirmation: str
):
    async with write_lock:
        await require_admin(token)
        if confirmation != document_id:

            raise ValueError(
                "Document ID does not match."
            )

        return await delete_document(
            document_id=document_id
        )


async def change_document_access(
    token: str,
    document_id: str,
    access_level: str
):
    async with write_lock:
        await require_admin(token)
        if access_level not in ACCESS_LEVELS:
            raise ValueError(
                "Invalid access level."
            )

        async with pool.connection() as conn:
            async with conn.cursor() as cursor:
                await cursor.execute("""
                    UPDATE documents

                    SET access_level = %s,
                        updated_at = NOW()

                    WHERE document_id = %s
                    AND is_active = TRUE
                """, (
                    access_level,
                    document_id
                ))

                if cursor.rowcount == 0:

                    raise ValueError(
                        "Active document not found."
                    )

        return {
            "message": "Access level updated successfully."
        }



async def list_users(token: str):
    await require_user_management(token)
    async with pool.connection() as conn:
        async with conn.cursor(
            row_factory=dict_row
        ) as cursor:

            await cursor.execute("""
                SELECT
                    u.user_id,
                    u.employee_id,
                    u.full_name,
                    u.email,
                    u.department,
                    u.is_active,
                    u.last_login,

                    COALESCE(
                        STRING_AGG(
                            r.role_name,
                            ', '
                            ORDER BY r.role_name
                        ),
                        ''
                    ) AS role

                FROM users u

                LEFT JOIN user_roles ur
                    ON u.user_id = ur.user_id

                LEFT JOIN roles r
                    ON ur.role_id = r.role_id

                GROUP BY u.user_id

                ORDER BY u.employee_id
            """)

            return await cursor.fetchall()


async def admin_create_user(
    token: str,
    employee_id: str,
    full_name: str,
    email: str,
    password: str,
    department: str,
    role: str
):
    async with write_lock:
        await require_user_management(token)
        return await create_user(
            employee_id=employee_id,
            full_name=full_name,
            email=email,
            password=password,
            department=department,
            role=role
        )


async def admin_update_user(
    token: str,
    user_id: UUID,
    department: str,
    role: str,
    is_active: bool
):
    async with write_lock:
        admin = await require_user_management(token)
        if admin["user_id"] == user_id:

            raise ValueError(
                "You cannot modify your own account."
            )
        if department not in VALID_DEPARTMENTS:
            raise ValueError("Invalid department.")

        if role not in VALID_ROLES:
            raise ValueError("Invalid role.")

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
                        raise ValueError("Role not found.")

                    role_id = role_record[0]

                    await cursor.execute("""
                        UPDATE users

                        SET department = %s,
                            is_active = %s,
                            updated_at = NOW()

                        WHERE user_id = %s
                    """, (
                        department,
                        is_active,
                        user_id
                    ))

                    if cursor.rowcount == 0:
                        raise ValueError("User not found.")

                    await cursor.execute("""
                        DELETE FROM user_roles
                        WHERE user_id = %s
                    """, (user_id,))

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

        return {
            "message": "Employee updated successfully."
        }