"""Build document metadata filters and resolve conversational follow-ups."""

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

def search_filters(source_types=None, department=None, effective_date=None, version=None, filename=None, page=None):
    """Build optional metadata filters without applying role-based document access."""
    terms = []
    if filename:
        terms.append({"filename": filename})
    if page is not None:
        terms.append({"page": page})
    if source_types:
        terms.append({"source_type": {"$in": source_types}})
    for field, value in [("department", department), ("effective_date", effective_date), ("version", version)]:
        if value is not None:
            terms.append({field: str(value)})
    if not terms:
        return None
    return terms[0] if len(terms) == 1 else {"$and": terms}


def standalone_question(model, earlier_questions, question):
    if not earlier_questions:
        return question
    prompt = ChatPromptTemplate.from_messages([
        ("system", "Rewrite the latest question for document search. Resolve references using "
         "earlier conversation turns only when needed. Preserve the topic and conditions; do not answer."),
        ("human", "Earlier questions: {history}\nLatest question: {question}"),
    ])
    chain = prompt | model | StrOutputParser()
    return chain.invoke({"history": earlier_questions, "question": question}).strip() or question
