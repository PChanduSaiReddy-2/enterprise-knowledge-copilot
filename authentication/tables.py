from config.database import pool


async def create_auth_tables():

    async with pool.connection() as conn:

        async with conn.transaction():

            async with conn.cursor() as cursor:

                await cursor.execute("""
                    CREATE TABLE IF NOT EXISTS users (

                        user_id UUID PRIMARY KEY
                            DEFAULT gen_random_uuid(),

                        employee_id TEXT UNIQUE NOT NULL,

                        full_name TEXT NOT NULL,

                        email TEXT NOT NULL,

                        password_hash TEXT NOT NULL,

                        department TEXT NOT NULL,

                        is_active BOOLEAN NOT NULL DEFAULT TRUE,

                        created_at TIMESTAMPTZ NOT NULL
                            DEFAULT NOW(),

                        updated_at TIMESTAMPTZ NOT NULL
                            DEFAULT NOW(),

                        last_login TIMESTAMPTZ
                    )
                """)

                await cursor.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_users_email_lower
                    ON users (LOWER(email))
                """)

                await cursor.execute("""
                    CREATE TABLE IF NOT EXISTS roles (

                        role_id BIGSERIAL PRIMARY KEY,

                        role_name TEXT UNIQUE NOT NULL,

                        description TEXT,

                        created_at TIMESTAMPTZ NOT NULL
                            DEFAULT NOW()
                    )
                """)


                await cursor.execute("""
                    CREATE TABLE IF NOT EXISTS permissions (

                        permission_id BIGSERIAL PRIMARY KEY,

                        permission_name TEXT UNIQUE NOT NULL,

                        description TEXT,

                        created_at TIMESTAMPTZ NOT NULL
                            DEFAULT NOW()
                    )
                """)


                await cursor.execute("""
                    CREATE TABLE IF NOT EXISTS user_roles (

                        user_id UUID NOT NULL
                            REFERENCES users(user_id)
                            ON DELETE CASCADE,

                        role_id BIGINT NOT NULL
                            REFERENCES roles(role_id)
                            ON DELETE CASCADE,

                        assigned_at TIMESTAMPTZ NOT NULL
                            DEFAULT NOW(),

                        PRIMARY KEY (user_id, role_id)
                    )
                """)


                await cursor.execute("""
                    CREATE TABLE IF NOT EXISTS role_permissions (

                        role_id BIGINT NOT NULL
                            REFERENCES roles(role_id)
                            ON DELETE CASCADE,

                        permission_id BIGINT NOT NULL
                            REFERENCES permissions(permission_id)
                            ON DELETE CASCADE,

                        PRIMARY KEY (role_id, permission_id)
                    )
                """)


                await cursor.execute("""
                    CREATE INDEX IF NOT EXISTS
                    idx_user_roles_role_id
                    ON user_roles(role_id)
                """)

                await cursor.execute("""
                    CREATE INDEX IF NOT EXISTS
                    idx_role_permissions_permission_id
                    ON role_permissions(permission_id)
                """)

    print("Authentication tables initialized successfully")






async def create_conversation_ownership_table():

    async with pool.connection() as conn:

        async with conn.cursor() as cursor:

            await cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversation_owners (

                    thread_id UUID PRIMARY KEY,

                    user_id UUID NOT NULL
                        REFERENCES users(user_id)
                        ON DELETE CASCADE,

                    created_at TIMESTAMPTZ NOT NULL
                        DEFAULT NOW()
                )
            """)

            await cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                idx_conversation_owners_user_id
                ON conversation_owners(user_id)
            """)

    print("Conversation ownership table initialized successfully")