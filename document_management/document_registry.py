from config.database import pool
from psycopg.rows import dict_row

async def get_document(document_id: str):

    async with pool.connection() as conn:

        async with conn.cursor(row_factory=dict_row) as cursor:

            await cursor.execute("""
                SELECT
                    d.document_id,
                    d.document_name,
                    d.department,
                    d.active_version,
                    d.is_active,
                    v.file_name,
                    v.document_hash,
                    v.indexing_hash,
                    v.chunk_count
                FROM documents d
                LEFT JOIN document_versions v
                    ON d.document_id = v.document_id
                    AND d.active_version = v.version
                WHERE d.document_id = %s
            """, (document_id,))

            return await cursor.fetchone()


async def get_all_documents():

    async with pool.connection() as conn:

        async with conn.cursor(row_factory=dict_row) as cursor:

            await cursor.execute("""
                SELECT
                    d.document_id,
                    d.document_name,
                    d.department,
                    d.active_version,
                    d.updated_at,
                    v.file_name,
                    v.chunk_count
                FROM documents d
                JOIN document_versions v
                    ON d.document_id = v.document_id
                    AND d.active_version = v.version
                WHERE d.is_active = TRUE
                ORDER BY d.updated_at DESC
            """)

            return await cursor.fetchall()



async def create_document(
    conn,
    document_id: str,
    document_name: str,
    department: str
):

    async with conn.cursor() as cursor:

        await cursor.execute("""
            INSERT INTO documents (
                document_id,
                document_name,
                department,
                is_active
            )
            VALUES (%s, %s, %s, FALSE)
        """, (
            document_id,
            document_name,
            department
        ))



async def get_next_version(conn, document_id: str):

    async with conn.cursor() as cursor:

        await cursor.execute("""
            SELECT document_id
            FROM documents
            WHERE document_id = %s
            FOR UPDATE
        """, (document_id,))

        if not await cursor.fetchone():
            raise ValueError("Document does not exist")

        await cursor.execute("""
            SELECT COALESCE(MAX(version), 0) + 1
            FROM document_versions
            WHERE document_id = %s
        """, (document_id,))

        result = await cursor.fetchone()

        return result[0]




async def create_document_version(
    conn,
    document_id: str,
    version: int,
    file_name: str,
    document_hash: str,
    indexing_hash: str,
    chunk_count: int
):

    async with conn.cursor() as cursor:

        await cursor.execute("""
            INSERT INTO document_versions (
                document_id,
                version,
                file_name,
                document_hash,
                indexing_hash,
                chunk_count
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            document_id,
            version,
            file_name,
            document_hash,
            indexing_hash,
            chunk_count
        ))



async def activate_document_version(
    conn,
    document_id: str,
    version: int
):

    async with conn.cursor() as cursor:

        await cursor.execute("""
            UPDATE documents
            SET active_version = %s,
                is_active = TRUE,
                updated_at = NOW()
            WHERE document_id = %s
        """, (version, document_id))

        if cursor.rowcount == 0:
            raise ValueError("Document does not exist")



async def deactivate_document(
    conn,
    document_id: str
):

    async with conn.cursor() as cursor:

        await cursor.execute("""
            UPDATE documents
            SET is_active = FALSE,
                updated_at = NOW()
            WHERE document_id = %s
            AND is_active = TRUE
        """, (document_id,))

        return cursor.rowcount > 0



async def get_version_history(document_id: str):

    async with pool.connection() as conn:

        async with conn.cursor(row_factory=dict_row) as cursor:

            await cursor.execute("""
                SELECT
                    document_id,
                    version,
                    file_name,
                    document_hash,
                    indexing_hash,
                    chunk_count,
                    created_at
                FROM document_versions
                WHERE document_id = %s
                ORDER BY version DESC
            """, (document_id,))

            return await cursor.fetchall()