from psycopg.rows import dict_row
from langchain_core.documents import Document
from document_management.hash_utils import generate_chunk_hash


async def get_document_chunks(
    conn,
    document_id: str,
    version: int
):

    async with conn.cursor(row_factory=dict_row) as cursor:

        await cursor.execute("""
            SELECT
                chunk_id,
                document_id,
                version,
                chunk_hash,
                chunk_number,
                heading_path
            FROM document_chunks
            WHERE document_id = %s
            AND version = %s
            ORDER BY chunk_number
        """, (document_id, version))

        return await cursor.fetchall()



async def get_chunk_hash_map(
    conn,
    document_id: str,
    version: int
):

    async with conn.cursor() as cursor:

        await cursor.execute("""
            SELECT chunk_hash, chunk_id
            FROM document_chunks
            WHERE document_id = %s
            AND version = %s
            ORDER BY chunk_number
        """, (document_id, version))

        rows = await cursor.fetchall()

        return {
            chunk_hash: chunk_id
            for chunk_hash, chunk_id in rows
        }



async def register_chunks(
    conn,
    document_id: str,
    version: int,
    chunks: list[Document]
):

    records = []

    for index, chunk in enumerate(chunks, start=1):

        chunk_hash = generate_chunk_hash(
            chunk.page_content
        )

        records.append((
            chunk.metadata["chunk_id"],
            document_id,
            version,
            chunk_hash,
            index,
            chunk.metadata.get("heading_path")
        ))

    async with conn.cursor() as cursor:

        await cursor.executemany("""
            INSERT INTO document_chunks (
                chunk_id,
                document_id,
                version,
                chunk_hash,
                chunk_number,
                heading_path
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, records)



async def get_chunk_ids(
    conn,
    document_id: str,
    version: int
):

    async with conn.cursor() as cursor:

        await cursor.execute("""
            SELECT chunk_id
            FROM document_chunks
            WHERE document_id = %s
            AND version = %s
            ORDER BY chunk_number
        """, (document_id, version))

        rows = await cursor.fetchall()

        return [row[0] for row in rows]



async def get_active_chunk_ids(conn):

    async with conn.cursor() as cursor:

        await cursor.execute("""
            SELECT c.chunk_id
            FROM document_chunks c

            JOIN documents d
                ON c.document_id = d.document_id
                AND c.version = d.active_version

            WHERE d.is_active = TRUE

            ORDER BY c.chunk_id
        """)

        rows = await cursor.fetchall()

        return [row[0] for row in rows]




from uuid import UUID


async def get_authorized_chunk_ids(
    conn,
    user_id: UUID
):

    async with conn.cursor() as cursor:

        await cursor.execute("""

            WITH user_access AS (

                SELECT DISTINCT
                    LOWER(TRIM(u.department)) AS department,
                    p.permission_name AS permission

                FROM users u

                JOIN user_roles ur
                    ON ur.user_id = u.user_id

                JOIN role_permissions rp
                    ON rp.role_id = ur.role_id

                JOIN permissions p
                    ON p.permission_id = rp.permission_id

                WHERE u.user_id = %s
                AND u.is_active = TRUE
            )

            SELECT c.chunk_id

            FROM document_chunks c

            JOIN documents d
                ON c.document_id = d.document_id
                AND c.version = d.active_version

            WHERE d.is_active = TRUE

            AND EXISTS (
                SELECT 1
                FROM user_access
                WHERE permission = 'chat.use'
            )

            AND EXISTS (

                SELECT 1
                FROM user_access ua

                WHERE

                    -- Admin access

                    ua.permission = 'documents.read.all'

                    OR

                    -- General documents

                    (
                        d.access_level = 'general'
                        AND ua.permission =
                            'documents.read.general'
                    )

                    OR

                    -- Department-specific access

                    (
                        ua.department <> ''

                        AND ua.department =
                            LOWER(TRIM(d.department))

                        AND (

                            (
                                d.access_level = 'department'
                                AND ua.permission =
                                    'documents.read.department'
                            )

                            OR

                            (
                                d.access_level = 'confidential'
                                AND ua.permission =
                                    'documents.read.confidential'
                            )
                        )
                    )
            )

            ORDER BY c.chunk_id

        """, (user_id,))

        rows = await cursor.fetchall()

        return [row[0] for row in rows]