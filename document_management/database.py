from config.database import pool


async def create_document_tables():

    async with pool.connection() as conn:

        async with conn.cursor() as cursor:

            await cursor.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    document_id VARCHAR(100) PRIMARY KEY,
                    document_name TEXT NOT NULL,
                    department VARCHAR(100) NOT NULL,
                    active_version INTEGER,
                    is_active BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW(),

                    CHECK (
                        NOT is_active OR active_version IS NOT NULL
                    ),
                    access_level TEXT NOT NULL DEFAULT 'admin_only'
                    CHECK (
                        access_level IN (
                            'general',
                            'department',
                            'confidential',
                            'admin_only'
                        )
                    )
                )
            """)

            await cursor.execute("""
                CREATE TABLE IF NOT EXISTS document_versions (
                    document_id VARCHAR(100) NOT NULL,
                    version INTEGER NOT NULL,
                    file_name TEXT NOT NULL,
                    document_hash VARCHAR(64) NOT NULL,
                    indexing_hash VARCHAR(64) NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW(),

                    PRIMARY KEY (document_id, version),

                    FOREIGN KEY (document_id)
                        REFERENCES documents(document_id),

                    CHECK (version > 0),
                    CHECK (chunk_count >= 0)
                )
            """)

            await cursor.execute("""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    document_id VARCHAR(100) NOT NULL,
                    version INTEGER NOT NULL,
                    chunk_hash VARCHAR(64) NOT NULL,
                    chunk_number INTEGER NOT NULL,
                    heading_path TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW(),

                    FOREIGN KEY (document_id, version)
                        REFERENCES document_versions(
                            document_id, version
                        ),

                    UNIQUE (
                        document_id, version, chunk_number
                    ),

                    CHECK (chunk_number > 0)
                )
            """)

            await cursor.execute("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM pg_constraint
                        WHERE conname = 'fk_document_active_version'
                        AND conrelid = 'documents'::regclass
                    ) THEN
                        ALTER TABLE documents
                        ADD CONSTRAINT fk_document_active_version
                        FOREIGN KEY (document_id, active_version)
                        REFERENCES document_versions(
                            document_id, version
                        );
                    END IF;
                END $$;
            """)

            await cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_chunk_hash
                ON document_chunks (
                    document_id, version, chunk_hash
                )
            """)

            await cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_document_department
                ON documents (department, is_active)
            """)

    print("Document management tables initialized successfully")