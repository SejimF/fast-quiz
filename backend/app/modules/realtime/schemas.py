from pydantic import BaseModel


class RealtimeToken(BaseModel):
    token: str
