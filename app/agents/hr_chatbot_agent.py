from fastapi import APIRouter

from app.models.schemas import HRAnswerResponse, HRQuestionRequest
from app.services.hr_rag_service import get_hr_rag_service


router = APIRouter(
    prefix="/hr-chatbot",
    tags=["HR Chatbot"],
)

_hr_rag_service = get_hr_rag_service()


@router.post(
    "/ask",
    response_model=HRAnswerResponse,
    summary="Ask an HR policy question",
    description=(
        "Retrieves relevant HR policy snippets using a local FAISS index and "
        "returns a concise, retrieval-based answer."
    ),
)
def ask_hr_question(request: HRQuestionRequest) -> HRAnswerResponse:
    result = _hr_rag_service.answer_question(request.question)
    return HRAnswerResponse(answer=result["answer"], sources=result["sources"])
