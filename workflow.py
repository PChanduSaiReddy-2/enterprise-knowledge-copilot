from langgraph.graph import StateGraph, START,END
from typing import TypedDict
from RAG_system.rag_subGraph import rag_subgraph
import asyncio
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.documents import Document
from config.models import models
from Guardrails.input_guardrail import check_input
from typing import Literal, NotRequired
from prompts import QUERY_ANALYSIS_PROMPT, CONVERSATION_PROMPT, FINAL_LLM_PROMPT, MEMORY_PROMPT, RETRIEVAL_EVALUATION_PROMPT
from Guardrails.output_guardrail import check_output
from Guardrails.groundedness_guardrail import check_groundedness
from config.database import init_db, close_db
from memory.chat_history import(
    create_chat_history_table,
    save_conversation,
    get_chat_history,
    clear_chat_history
)
from uuid import UUID
import re
import json
import logging
from uuid import uuid4

logger = logging.getLogger(__name__)

llm = models.llm

class QueryAnalysis(BaseModel):
    category : Literal["business","conversation","restricted","clarification","memory"] = Field(description="Topic classification of the user query")
    queries : list[str] = Field(max_length=4,description=("Retrieval queries for business questions,Empty list for other categories."))
    clarification_question: str | None = Field(
        default=None,
        description=(
            "A short clarification question when essential "
            "information is missing."
        )
    )
    complexity : Literal["simple","moderate","complex"] = Field(default="moderate",description="Amount of information required to answrer the query")


class Review(BaseModel):
    query_id: str = Field(
        description="Identifier of the original subquery."
    )
    sufficient: bool = Field(description="Whether sufficient evidence is available.")
    useful_ids: list[int] = Field(description="Numerical IDs of relevant chunks")
    rewrite: str = Field(
        description=(
            "Improved search query when evidence"
            "is insufficient. Otherwise empty."
        )
    )
    value: str = Field(
        description=("Exact short factual value required by dependent queries. Otherwise empty")
    )

class BatchReview(BaseModel):
    reviews: list[Review]


class ChatState(TypedDict):
    thread_id : str
    chat_history : list[dict[str,str]]
    memory_saved : NotRequired[bool]
    complexity : Literal["simple","moderate","complex"]
    top_k : int
    user_query : str
    final_response : str
    category : Literal["business","conversation","restricted","clarification","memory"] 
    queries : list[str]
    clarification_question : NotRequired[str | None]
    final_documents : list[Document]
    is_grounded: NotRequired[bool]
    groundedness_feedback: NotRequired[str]
    unsupported_claims: NotRequired[list[str]]
    retry_count: NotRequired[int]
    output_valid: NotRequired[bool]
    unresolved_queries: NotRequired[list[str]]
    evaluation_failed: NotRequired[bool]
    user_id : UUID

    

router = llm.with_structured_output(QueryAnalysis)
evaluator = llm.with_structured_output(BatchReview)

async def basic_LLM(state : ChatState):
    user_query = state['user_query']
    history = format_history(
        state.get("chat_history",[])
    )

    result = await router.ainvoke([
        SystemMessage(content=QUERY_ANALYSIS_PROMPT),
        *history,
        HumanMessage(content=user_query)
    ])

    queries = []
    clarification_question = None
    top_k = 0
    if result.category == "business":
        queries = [
            query.strip()
            for query in result.queries
        ]


        if not queries:
            queries=["user_query"]

        top_k_mapping = {
            "simple" : 2,
            "moderate" : 4,
            "complex" : 6
        }
        top_k = top_k_mapping[result.complexity]

    
    elif result.category == "clarification":
        clarification_question = (
            (result.clarification_question or "").strip()
            or "Could you please clarify what you are referring to?"
        )

    return {
        "category": result.category,
        "queries": queries,
        "clarification_question": clarification_question,
        "final_documents": [],
        "complexity": result.complexity,
        "top_k" : top_k
    }



async def load_memory(state : ChatState):
    history = await get_chat_history(
        thread_id=state["thread_id"],
        limit=5
    )

    return {
        "chat_history": history
    }


async def save_memory(state : ChatState):
    try:
        await save_conversation(
            thread_id=state["thread_id"],
            user_query=state["user_query"],
            assistant_response=state["final_response"]
        )
        return {"memory_saved": True}
    except Exception:
        logger.exception("Failed to save conversation memory")

        return {"memory_saved": False}




def format_history(history: list[dict[str, str]]):
    messages = []
    for message in history:
        if message["role"] == "user":
            messages.append(
                HumanMessage(content=message["content"])
            )

        elif message["role"] == "assistant":
            messages.append(
                AIMessage(content=message["content"])
            )

    return messages


def route_query(state : ChatState):
    category = state["category"]
    if category=="business":
        return "rag"
    if category == "conversation":
        return "generate_answer"
    if category == "memory":
        return "memory_answer"
    if category == "clarification":
        return "clarification"
    return "restricted"


def clarification_node(state: ChatState):
    return {
        "final_response": (
            state.get("clarification_question")
            or "Could you please clarify your question?"
        )
    }



async def memory_answer_node(state: ChatState):

    history = format_history(
        state.get("chat_history", [])
    )

    if not history:
        return {
            "final_response": (
                "I couldn't find any previous messages "
                "in this conversation."
            )
        }

    response = await llm.ainvoke([
        SystemMessage(content=MEMORY_PROMPT),
        *history,
        HumanMessage(content=state["user_query"])
    ])

    return {
        "final_response": str(response.text)
    }


def restricted_response(state : ChatState):
    return{
        "final_response":(
            "I am BluePeak Solutions' Enterprise Knowledge "
            "Copilot. I can assist you with company-related "
            "information, policies and procedures. "
            "Please ask a question within this scope."
        )
    }


TOKEN = re.compile(r"\{(Q[1-4])\}")

def build_plan(queries):

    plan = {}
    deps = {}

    for i, text in enumerate(queries, start=1):

        key = f"Q{i}"

        parents = set(TOKEN.findall(text))

        remaining_text = TOKEN.sub("", text)

        if (
            not text.strip()
            or "{" in remaining_text
            or "}" in remaining_text
            or not parents <= plan.keys()
        ):
            raise ValueError(
                "Invalid dependency plan"
            )

        plan[key] = text
        deps[key] = parents

    return plan, deps




async def parallel_rag(state: ChatState):
    try:
        plan, deps = build_plan(
            state["queries"]
        )

    except ValueError:
        logger.warning(
            "Invalid plan, using original question"
        )
        plan = {
            "Q1": state["user_query"]
        }
        deps = {
            "Q1": set()
        }

    parents = set().union(*deps.values())
    waiting = set(plan)
    facts = {}
    kept = {}
    resolved = {}
    done = set()
    retry = {}
    failed = False
    while True:
        retried = set(retry)
        searches = retry
        retry = {}
        for query_id, template in plan.items():
            if (
                query_id in waiting
                and deps[query_id] <= facts.keys()
            ):
                search_query = TOKEN.sub(
                    lambda match: facts[match[1]],
                    template
                )
                resolved[query_id] = search_query
                searches[query_id] = search_query
                waiting.remove(query_id)
        if not searches:
            break

        logger.info(
            "Executing queries: %s",
            list(searches)
        )

        tasks = [
            rag_subgraph.ainvoke({
                "query": query,
                "top_k": state["top_k"],
                "user_id" : state["user_id"]
            })
            for query in searches.values()
        ]

        results = await asyncio.gather(*tasks)
        pool = kept.copy()
        sources = {}
        for query_id, result in zip(searches, results):
            sources[query_id] = []
            for doc in result["documents"]:
                chunk_id = doc.metadata["chunk_id"]
                pool.setdefault(chunk_id, doc)
                sources[query_id].append(chunk_id)
        
        numbers = {
            chunk_id: i
            for i, chunk_id in enumerate(pool, start=1)
        }
        keys = {
            number: chunk_id
            for chunk_id, number in numbers.items()
        }
        
        payload = {
            "questions": [
                {
                    "query_id": query_id,
                    "original": resolved[query_id],
                    "search": query,
                    "needs_value": query_id in parents,
                    "retry_allowed": query_id not in retried,
                    "retrieved_ids": [
                        numbers[chunk_id]
                        for chunk_id in sources[query_id]
                    ]
                }
                for query_id, query in searches.items()
            ],
            "chunks": [
                {
                    "id": numbers[chunk_id],
                    "text": doc.page_content
                }
                for chunk_id, doc in pool.items()
            ]
        }

        try:
            batch = await evaluator.ainvoke([
                SystemMessage(
                    content=RETRIEVAL_EVALUATION_PROMPT
                ),
                HumanMessage(
                    content=json.dumps(
                        payload,
                        ensure_ascii=False
                    )
                )
            ])

            returned_ids = [
                review.query_id
                for review in batch.reviews
            ]

            if sorted(returned_ids) != sorted(searches):
                raise ValueError(
                    "Invalid query IDs"
                )
            if any(
                number not in keys
                for review in batch.reviews
                for number in review.useful_ids
            ):
                raise ValueError(
                    "Invalid chunk IDs"
                )

        except Exception:
            logger.exception(
                "Retrieval evaluation failed"
            )
            failed = True
            break
        for review in batch.reviews:
            query_id = review.query_id
            docs = [
                pool[keys[number]]
                for number in review.useful_ids
            ]
            for number in review.useful_ids:
                chunk_id = keys[number]
                kept[chunk_id] = pool[chunk_id]
            if review.sufficient and docs:
                if query_id not in parents:
                    done.add(query_id)
                    continue
                value = review.value.strip()
                if value and any(
                    value in doc.page_content
                    for doc in docs
                ):
                    facts[query_id] = value
                    done.add(query_id)
                    continue

            rewrite = review.rewrite.strip()
            if (
                query_id not in retried
                and rewrite
                and rewrite.casefold()
                != resolved[query_id].casefold()
            ):
                retry[query_id] = rewrite

        logger.info(
            "Completed: %s | Waiting: %s | Retrying: %s",
            sorted(done),
            sorted(waiting),
            sorted(retry)
        )
    return {
        "queries": [
            f"{query_id}: {resolved[query_id]}"
            for query_id in plan
            if query_id in resolved
        ],
        "final_documents": list(kept.values()),
        "unresolved_queries": [
            resolved.get(query_id, plan[query_id])
            for query_id in plan
            if query_id not in done
        ],
        "evaluation_failed": failed
    }





async def Final_LLM_call(state : ChatState):
    history = format_history(
        state.get("chat_history",[])
    )

    if state["category"] == "conversation":
        response = await llm.ainvoke([
            SystemMessage(content=CONVERSATION_PROMPT),
            *history,
            HumanMessage(content=state["user_query"])
        ])
        return {"final_response": str(response.text)}


    if not state.get("final_documents"):
        if state.get("evaluation_failed", False):

            return {
                "final_response": (
                    "I couldn't verify the retrieved information "
                    "due to a temporary processing issue. "
                    "Please try again."
                )
            }

        return {
            "final_response": (
                "I couldn't find sufficient relevant information "
                "in the available company documents "
                "to answer your question."
            )
        }
        

    context = "\n\n".join(
        f"""
        Document {i}
        Source: {doc.metadata.get("source","Unknown")}
        Chunk ID: {doc.metadata.get("chunk_id", "Unknown")}
        Document ID: {doc.metadata.get("document_id", "Unknown")}
        Content: {doc.page_content}
        """
        for i,doc in enumerate(
            state["final_documents"],
            start=1
        )
    )

    unresolved_queries = "\n".join(state.get("unresolved_queries", []))
    subqueries = "\n".join(state["queries"])

    message = [
        SystemMessage(FINAL_LLM_PROMPT),
        *history,
        HumanMessage(content=f"""
            Original query:
            {state["user_query"]}

            Subqueries:
            {subqueries}

            Retrieved context:
            {context}

            Questions with insufficient verified evidence:
            {unresolved_queries or "None"}

            Retrieval evaluation failed:
            {state.get("evaluation_failed", False)}
        """)
    ]

    if state.get("retry_count",0) >0:
        message.append(
            HumanMessage(content=f"""
                The previous answer failed groundedness
                verification.

                Previous answer:
                {state["final_response"]}

                Unsupported claims:
                {state["unsupported_claims"]}

                Groundedness feedback:
                {state["groundedness_feedback"]}

                Regenerate the answer using only the
                original retrieved context.

                Preserve the required citation format.
                Include all source citations in a dedicated Sources
                section at the end of the answer.
                Remove invalid or unsupported source identifiers.
                Correct or remove unsupported claims.
                If information is unavailable,
                acknowledge it.
            """)
        )

    result = await llm.ainvoke(message)

    return {"final_response":str(result.text)}



def groundedness_fallback(state: ChatState):
    return{
        "final_response": (
            "I couldn't generate a reliable answer "
            "based on the available company documents."
        ),
        "output_valid": False
    }



def output_guardrail_node(state : ChatState):
    try:
        result = check_output(state["final_response"])

        if not result["is_valid"]:
            return{
                "output_valid": False,
                "final_response": result["message"]
            }
        
        return{
            "output_valid": True,
            "final_response": result["sanitized_response"]
        }

    except Exception:
        return{
            "output_valid": False,
            "final_response": "Unable to safely process the response."
        }


def route_after_output(state: ChatState):
    if not state["output_valid"]:
        return "end"
    if state["category"] in {"conversation","memory","clarification"}:
        return "save_memory"
    if not state.get("final_documents"):
        return "save_memory"

    return "groundedness"


async def groundedness_node(state : ChatState):
    try:
        result = await check_groundedness(
            user_query=state["user_query"],
            documents=state["final_documents"],
            response=state["final_response"]
        )

        return{
            "is_grounded": result["is_grounded"],
            "unsupported_claims": result["unsupported_claims"],
            "groundedness_feedback": result["feedback"]
        }

    except Exception:
        return{
            "is_grounded": False,
            "unsupported_claims": [],
            "groundedness_feedback": "",
            "output_valid": False
        }

MAX_RETRIES = 1
def route_after_groundedness(state : ChatState):
    if not state["output_valid"]:
        return "fallback"
    if state["is_grounded"]:
        return "save_memory"
    if (not state["is_grounded"]) and state.get("retry_count",0) < MAX_RETRIES:
        return "retry"
    return "fallback"


def prepare_regeneration(state: ChatState):

    return {
        "retry_count": state.get("retry_count", 0) + 1
    }




graph = StateGraph(ChatState)

graph.add_node("basic_LLM",basic_LLM)
graph.add_node("rag",parallel_rag)
graph.add_node("generate_answer",Final_LLM_call)
graph.add_node("restricted",restricted_response)
graph.add_node("output_guardrail",output_guardrail_node)
graph.add_node("groundedness", groundedness_node)
graph.add_node("prepare_regeneration", prepare_regeneration)
graph.add_node("grounded_fallback", groundedness_fallback)
graph.add_node("load_memory",load_memory)
graph.add_node("save_memory",save_memory)
graph.add_node("clarification",clarification_node)
graph.add_node("memory_answer",memory_answer_node)

graph.add_edge(START,"load_memory")
graph.add_edge("load_memory","basic_LLM")
graph.add_conditional_edges("basic_LLM",route_query,{"rag":"rag","generate_answer":"generate_answer","memory_answer":"memory_answer","clarification":"clarification","restricted":"restricted"})
graph.add_edge("rag","generate_answer")
graph.add_edge("generate_answer","output_guardrail")
graph.add_conditional_edges("output_guardrail",route_after_output,{"end":END,"groundedness":"groundedness","save_memory":"save_memory"})
graph.add_conditional_edges("groundedness",route_after_groundedness,{"save_memory":"save_memory","end":END, "retry":"prepare_regeneration", "fallback":"grounded_fallback"})
graph.add_edge("clarification","output_guardrail")
graph.add_edge("memory_answer","output_guardrail")
graph.add_edge("prepare_regeneration", "generate_answer")
graph.add_edge("grounded_fallback",END)
graph.add_edge("save_memory",END)
graph.add_edge("restricted",END)

graph_builder = graph.compile()