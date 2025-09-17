# app/services/llm_simple.py
from typing import List
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain.schema import HumanMessage, AIMessage, SystemMessage

def _to_lc_messages(history_items: List):
    """
    history_items: lista de objetos con .role ('user'|'assistant'|'system') y .content (str)
    Devuelve: List[BaseMessage] para LangChain.
    """
    msgs = []
    for h in history_items or []:
        role = getattr(h, "role", "")
        content = getattr(h, "content", "")
        if role == "user":
            msgs.append(HumanMessage(content=content))
        elif role == "assistant":
            msgs.append(AIMessage(content=content))
        else:
            msgs.append(SystemMessage(content=content))
    return msgs

def llm_answer(context_str: str, history_items: List, question: str) -> str:
    SYSTEM = (
        "Eres un asistente útil. Prioriza el CONTEXTO proporcionado. "
        "Usa el HISTORIAL para mantener coherencia y continuidad. "
        "Si algo no está en el contexto, dilo claramente.\n\n"
        "Contexto:\n{context}"
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM),
        MessagesPlaceholder("history"),
        ("human", "{question}"),
    ])

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    chain = prompt | llm | StrOutputParser()

    lc_history = _to_lc_messages(history_items)
    return chain.invoke({"context": context_str, "history": lc_history, "question": question})
