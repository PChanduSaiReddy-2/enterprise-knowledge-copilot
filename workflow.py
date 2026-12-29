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
from prompts import QUERY_ANALYSIS_PROMPT, CONVERSATION_PROMPT, FINAL_LLM_PROMPT
from Guardrails.output_guardrail import check_output
from Guardrails.groundedness_guardrail import check_groundedness
from config.database import init_db, close_db
from memory.chat_history import(
    create_chat_history_table,
    save_conversation,
    get_chat_history,
    clear_chat_history
)
import logging
from uuid import uuid4

logger = logging.getLogger(__name__)

llm = models.llm

class QueryAnalysis(BaseModel):
    category : Literal["business","conversation","restricted"] = Field(description="Topic classification of the user query")
    queries : list[str] = Field(max_length=4,description=("Retrieval queries for business questions,Empty list for other categories."))


class ChatState(TypedDict):
    thread_id : str
    chat_history : list[dict[str,str]]
    memory_saved : NotRequired[bool]
    user_query : str
    final_response : str
    category : Literal["business","conversation","restricted"] 
    queries : list[str]
    final_documents : list[Document]
    is_grounded: NotRequired[bool]
    groundedness_feedback: NotRequired[str]
    unsupported_claims: NotRequired[list[str]]
    retry_count: NotRequired[int]
    output_valid: NotRequired[bool]

    

router = llm.with_structured_output(QueryAnalysis)
async def basic_LLM(state : ChatState):
    user_query = state['user_query']
    history = format_history(
        state.get("chat_history",[])
    )

    result = await router.ainvoke([
        SystemMessage(content=QUERY_ANALYSIS_PROMPT),
        *history[-4:],
        HumanMessage(content=user_query)
    ])

    queries = []
    if result.category == "business":
        queries = [
            query.strip()
            for query in result.queries
            if query.strip()
        ]

        if not queries:
            queries=[state["user_query"]]

    
    return {
        "category":result.category,
        "queries":queries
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
    if state['category']=="business":
        return "rag"
    elif state['category'] == "conversation":
        return "generate_answer"
    return "restricted"


def restricted_response(state : ChatState):
    return{
        "final_response":(
            "I am BluePeak Solutions' Enterprise Knowledge "
            "Copilot. I can assist you with company-related "
            "information, policies and procedures. "
            "Please ask a question within this scope."
        )
    }


async def parallel_rag(state : ChatState):
    tasks = [
        rag_subgraph.ainvoke({"query":query})
        for query in state['queries']
    ]

    results = await asyncio.gather(*tasks)

    documents = []

    for result in results:
        documents.extend(result["documents"])

    return {"final_documents":documents}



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
    if state["category"] == "conversation":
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

graph.add_edge(START,"load_memory")
graph.add_edge("load_memory","basic_LLM")
graph.add_conditional_edges("basic_LLM",route_query,{"rag":"rag","generate_answer":"generate_answer","restricted":"restricted"})
graph.add_edge("rag","generate_answer")
graph.add_edge("generate_answer","output_guardrail")
graph.add_conditional_edges("output_guardrail",route_after_output,{"end":END,"groundedness":"groundedness","save_memory":"save_memory"})
graph.add_conditional_edges("groundedness",route_after_groundedness,{"save_memory":"save_memory","end":END, "retry":"prepare_regeneration", "fallback":"grounded_fallback"})
graph.add_edge("prepare_regeneration", "generate_answer")
graph.add_edge("grounded_fallback",END)
graph.add_edge("save_memory",END)
graph.add_edge("restricted",END)

graph_builder = graph.compile()