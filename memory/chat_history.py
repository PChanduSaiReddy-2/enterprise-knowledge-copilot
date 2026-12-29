from config.database import pool
from langsmith import traceable, get_current_run_tree

async def create_chat_history_table():

    async with pool.connection() as conn:

        async with conn.cursor() as cursor:

            await cursor.execute("""
                CREATE TABLE IF NOT EXISTS chat_history (
                    id BIGSERIAL PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    user_query TEXT NOT NULL,
                    assistant_response TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            await cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_chat_history_thread
                ON chat_history (thread_id, id DESC)
            """)


async def save_conversation(
    thread_id: str,
    user_query: str,
    assistant_response: str
):

    async with pool.connection() as conn:

        async with conn.cursor() as cursor:

            await cursor.execute(
                """
                INSERT INTO chat_history (
                    thread_id,
                    user_query,
                    assistant_response
                )
                VALUES (%s, %s, %s)
                """,
                (
                    thread_id,
                    user_query,
                    assistant_response
                )
            )

@traceable(name="PostgreSQL Memory Retrieval", run_type="chain")
async def get_chat_history(
    thread_id: str,
    limit: int = 5
):

    async with pool.connection() as conn:

        async with conn.cursor() as cursor:

            await cursor.execute(
                """
                SELECT user_query, assistant_response
                FROM chat_history
                WHERE thread_id = %s
                ORDER BY id DESC
                LIMIT %s
                """,
                (thread_id, limit)
            )

            rows = await cursor.fetchall()

    rows.reverse()

    history = []

    for user_query, assistant_response in rows:

        history.append({
            "role": "user",
            "content": user_query
        })

        history.append({
            "role": "assistant",
            "content": assistant_response
        })

    run = get_current_run_tree()
    if run:
        run.add_metadata({
            "database": "PostgreSQL",
            "memory_type": "short_term",
            "history_limit": limit,
            "messages_retrieved": len(history),
            "conversation_pairs": len(rows),
            "memory_available": bool(history)
        })

    return history



async def clear_chat_history(thread_id: str):

    async with pool.connection() as conn:

        async with conn.cursor() as cursor:

            await cursor.execute(
                """
                DELETE FROM chat_history
                WHERE thread_id = %s
                """,
                (thread_id,)
            )

            return cursor.rowcount