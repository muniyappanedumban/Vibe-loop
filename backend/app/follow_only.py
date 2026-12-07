"""A private account's own posts in Glow's add-ons (outfit photos, pets, doodles, recipes ...) are for the people who follow it, as its Drops are. leaving.py's questions, and this one.
Not for boards where somebody asks everybody (mentors, meetups, deals, questions, volunteering), nor for what its owner set to public themselves."""
from sqlalchemy import and_, select
from sqlalchemy.orm import Session
from . import models as M
from .leaving import Away, away_sql, blocked_between
from .private_account import is_private, private_rows

def _not_followed(uid: str): return M.User.id.not_in(select(M.Edge.target).where(M.Edge.user_id == uid, M.Edge.kind == "follow"))

def personal_sql(col, uid: str):
    """away_sql, and not a private account that uid doesn't follow."""
    return and_(away_sql(col, uid), ~select(M.User.id).where(M.User.id == col, M.User.id != uid, private_rows(), _not_followed(uid)).correlate_except(M.User, M.Edge).exists())

def personal_hidden(db: Session, me: str, other: str) -> bool:
    if blocked_between(db, me, other): return True
    return me != other and is_private(db.get(M.User, other)) and db.get(M.Edge, (me, "follow", other)) is None

class Personal(Away):
    """personal_sql asked about the people in hand."""
    def load(self, ids):
        new = {i for i in ids if isinstance(i, str) and i and i not in self.known}; super().load(new)
        left = [i for i in new if i != self.uid and not self.known.get(i)]
        if left:
            for i in self.db.scalars(select(M.User.id).where(M.User.id.in_(left), private_rows(), _not_followed(self.uid))): self.known[i] = True
        return self
