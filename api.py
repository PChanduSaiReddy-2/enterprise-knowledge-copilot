from fastapi import FastAPI
from contextlib import asynccontextmanager
from config.database import init_db, close_db
from authentication.tables import create_auth_tables
from bluepeak_mode import claim_mode
from memory.chat_history import create_chat_history_table
from uuid import uuid4
from Guardrails.schemas import ConversationResponse
from fastapi import HTTPException
from Guardrails.schemas import ChatRequest, ChatResponse
from Guardrails.input_guardrail import check_input
from workflow import graph_builder
import logging
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from langsmith import trace, tracing_context
from document_management.database import create_document_tables
from fastapi import Depends
from config.database import pool
from authentication.routes import router as auth_router
from authentication.dependencies import (
    require_chat_permission
)
from authentication.tables import (
    create_conversation_ownership_table
)

claim_mode("chat")

logger = logging.getLogger(__name__)

@asynccontextmanager   # initializing connection with PostgreSQL once per server process, rather than everytime a user sends a request
async def lifespan(app: FastAPI):

    try:        # before yield, server started   ( my note )
        await init_db()
        await create_auth_tables()
        await create_conversation_ownership_table()
        await create_chat_history_table()
        await create_document_tables()

        print("Database initialized successfully")

        yield   # after yield, control is given to FastAPI   ( my note )

    finally:    # after yeild, server shutdown    (my note )
        await close_db()

        print("Database connection pool closed")



app = FastAPI(
    title="Enterprise Knowledge Copilot",
    description="Enterprise knowledge assistant for BluePeak Solutions",
    lifespan=lifespan
)

app.include_router(auth_router)

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException
):

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail
        },
        headers=exc.headers
    )



@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
):

    return JSONResponse(
        status_code=422,
        content={
            "error": "Invalid request data.",
            "details": [
                {
                    "field": ".".join(
                        str(loc) for loc in error["loc"]
                    ),
                    "message": error["msg"]
                }
                for error in exc.errors()
            ]
        }
    )



@app.exception_handler(TimeoutError)
async def timeout_exception_handler(
    request: Request,
    exc: TimeoutError
):

    logger.warning(
        "Backend operation timed out: %s",
        request.url.path
    )

    return JSONResponse(
        status_code=504,
        content={
            "error": "The request took too long to process. Please try again."
        }
    )



@app.exception_handler(Exception)
async def global_exception_handler(
    request: Request,
    exc: Exception
):

    logger.error(
        "Unexpected backend error",
        exc_info=exc
    )

    return JSONResponse(
        status_code=500,
        content={
            "error": "An internal server error occurred. Please try again."
        }
    )



@app.post("/conversations", response_model=ConversationResponse)
async def create_conversation(user : dict = Depends(require_chat_permission)):
    thread_id = uuid4()
    async with pool.connection() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute("""
                INSERT INTO conversation_owners (
                    thread_id,
                    user_id
                )
                VALUES (%s, %s)
            """, (
                thread_id,
                user["user_id"]
            ))

    return ConversationResponse(
        thread_id=thread_id
    )



@app.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    user: dict = Depends(require_chat_permission)
):

    thread_id = str(request.thread_id)
    user_query = request.query
    async with pool.connection() as conn:
        async with conn.cursor() as cursor:
            await cursor.execute("""
                SELECT 1
                FROM conversation_owners
                WHERE thread_id = %s
                 AND user_id = %s
            """, (
                request.thread_id,
                user["user_id"]
            ))

            owner = await cursor.fetchone()

    if owner is None:

        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )
          
    metadata={
        "thread_id" : thread_id,
        "environment" : "development"
    }

    with tracing_context(metadata=metadata):
        with trace("BluePeak Chat", run_type="chain", inputs={"query":user_query}) as root:
            with trace("Input Guardrails") as guard_run:
                guardrail_result = await check_input(user_query)

                guard_run.end(outputs={
                    "is_valid" : guardrail_result["is_valid"]
                })



            if not guardrail_result["is_valid"]:
                raise HTTPException(
                    status_code=400,
                    detail=guardrail_result["message"]
                )

            initial_state = {
                "thread_id": thread_id,
                "user_query": guardrail_result["sanitized_query"],
                "retry_count": 0,
                "user_id" : user["user_id"]
            }

            result = await graph_builder.ainvoke(
                initial_state,
                config={
                    "run_name" : "RAG Workflow",
                    "metadata" : metadata
                }
            )

            root.end(outputs={
                "response": result["final_response"]
            })

            return ChatResponse(
                thread_id = result["thread_id"],
                response = result["final_response"],
                memory_saved = result.get("memory_saved")
            )

# client(requests) ->(sends json data to fastAPI)
# fastAPI ->(sends json data to client) 