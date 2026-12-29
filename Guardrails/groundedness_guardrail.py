from pydantic import BaseModel, Field
from prompts import GROUNDEDNESS_PROMPT
import json
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.documents import Document
from config.models import models
from langsmith import traceable, get_current_run_tree


class GroundednessResult(BaseModel):
    is_grounded: bool = Field(
        description="Whether all factual claims in the answer "
                    "are supported by the retrieved context"
    )

    unsupported_claims: list[str] = Field(
        description="Claims that are unsupported by or "
                    "contradict the retrieved context"
    )

    feedback: str = Field(
        description="Specific corrective feedback based "
                    "only on the retrieved context"
    )


groundedness_llm = models.llm.with_structured_output(GroundednessResult)

@traceable(
    name="Groundedness Check",
    process_inputs=lambda data: {
        "document_count": len(data["documents"])
    },
    process_outputs=lambda data: {
        "is_grounded": data["is_grounded"],
        "unsupported_claim_count": len(data["unsupported_claims"])
    }
)
async def check_groundedness(user_query :str, documents :list[Document], response: str):
    context=[
        {
             "source": doc.metadata.get("source", "unknown"),
            "chunk_id": doc.metadata.get("chunk_id", "unknown"),
            "content": doc.page_content
        }
        for doc in documents
    ]

    evaluation_data = {
        "user_query": user_query,
        "retrieved_context": context,
        "generated_answer": response
    }

    result = await groundedness_llm.ainvoke([
        SystemMessage(content=GROUNDEDNESS_PROMPT),
        HumanMessage(
            content=json.dumps(
                evaluation_data,
                ensure_ascii=False
            )
        )
    ])
    run = get_current_run_tree()

    if run:
        run.add_metadata({
            "is_grounded": result.is_grounded,
            "unsupported_claim_count": len(result.unsupported_claims),
            "document_count": len(documents)
        })

    return{
        "is_grounded": result.is_grounded,
        "unsupported_claims": result.unsupported_claims,
        "feedback": result.feedback
    }


