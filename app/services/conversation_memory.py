"""
conversation_memory.py - Saves each user's chats, so they survive a restart.
"""

from typing import Dict, List

from sqlalchemy import delete, func, select

from app.db import Message, session


class ConversationMemory:

    def add_exchange(self, user_id: int, session_id: str, question: str, answer: str, sources: List[Dict]):
        """Save a question and its answer together, so a chat never holds half of one."""
        with session() as s:
            s.add(Message(user_id=user_id, session_id=session_id, role="user", content=question, sources=[]))
            s.flush()
            s.add(Message(user_id=user_id, session_id=session_id, role="assistant", content=answer, sources=sources))

    def get_history(self, user_id: int, session_id: str) -> List[Dict]:
        with session() as s:
            query = (
                select(Message)
                .where(Message.user_id == user_id, Message.session_id == session_id)
                .order_by(Message.id)
            )
            return [
                {
                    "role": m.role,
                    "content": m.content,
                    "sources": m.sources,
                    "timestamp": m.created_at.isoformat() + "Z",
                }
                for m in s.scalars(query)
            ]

    def get_context_for_llm(self, user_id: int, session_id: str, last_n: int = 6) -> List[Dict]:
        return self.get_history(user_id, session_id)[-last_n:]

    def clear_session(self, user_id: int, session_id: str):
        with session() as s:
            s.execute(delete(Message).where(Message.user_id == user_id, Message.session_id == session_id))

    def count_questions(self, user_id: int) -> int:
        query = select(func.count()).select_from(Message).where(Message.user_id == user_id, Message.role == "user")
        with session() as s:
            return s.scalar(query)


conversation_memory = ConversationMemory()
