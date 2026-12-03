"""Hiring tables (HGV2-19/20/21, vlq #170–#172). Module name `hiring` (not jobs). One application id per person per job,
whichever platform (Hush private distribution / Glow public listing) they applied from."""
from sqlalchemy import String, Integer, BigInteger, JSON, ForeignKey, Text, Boolean, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import now_ms, nid


class Job(Base):
    __tablename__ = "hiring_jobs"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("job"))
    poster_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    org_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)   # advertisers.id of the workspace, if posted for one
    title: Mapped[str] = mapped_column(String(120)); category: Mapped[str] = mapped_column(String(40), index=True)
    description: Mapped[str] = mapped_column(Text); skills: Mapped[list] = mapped_column(JSON, default=list)
    salary_min: Mapped[int | None] = mapped_column(BigInteger, nullable=True); salary_max: Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # paise per month
    exp_min: Mapped[int] = mapped_column(Integer, default=0); exp_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vacancies: Mapped[int] = mapped_column(Integer, default=1); work_mode: Mapped[str] = mapped_column(String(10))   # onsite|remote|hybrid
    job_type: Mapped[str] = mapped_column(String(12), default="full_time", index=True)   # full_time|part_time|contract|internship|freelance (EM-15-007)
    duration_months: Mapped[int | None] = mapped_column(Integer, nullable=True)   # internships / contracts
    location: Mapped[str] = mapped_column(String(120), default=""); state: Mapped[str] = mapped_column(String(40), default="", index=True)
    deadline_at: Mapped[int] = mapped_column(BigInteger)
    screening: Mapped[list] = mapped_column(JSON, default=list)       # [{q, required}]
    platform: Mapped[str] = mapped_column(String(5), default="both")  # hush|glow|both
    status: Mapped[str] = mapped_column(String(16), default="pending_review", index=True)  # pending_review|open|paused|closed|rejected|removed
    review_note: Mapped[str] = mapped_column(String(300), default=""); reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reports: Mapped[list] = mapped_column(JSON, default=list)          # [{by, reason, at}]
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    closed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class Application(Base):
    __tablename__ = "hiring_applications"
    __table_args__ = (UniqueConstraint("job_id", "applicant_id", name="uq_hiring_app_job_person"), Index("ix_hiring_app_job_status", "job_id", "status"))
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("app"))
    job_id: Mapped[str] = mapped_column(ForeignKey("hiring_jobs.id", ondelete="CASCADE"), index=True)
    applicant_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(12), default="applied")   # applied|shortlisted|interview|offer|hired|rejected|withdrawn
    answers: Mapped[list] = mapped_column(JSON, default=list); cover_note: Mapped[str] = mapped_column(String(2000), default="")
    resume_url: Mapped[str | None] = mapped_column(String(200), nullable=True); source: Mapped[str] = mapped_column(String(8), default="glow")
    consent_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)   # candidate agreed to share profile + resume with this employer
    history: Mapped[list] = mapped_column(JSON, default=list)
    pruned: Mapped[bool] = mapped_column(Boolean, default=False)          # resume/answers removed by retention (180 d after the job closed)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms, index=True); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class Meeting(Base):
    """Official meeting / interview (HGV2-21). Times are epoch ms (UTC); apps show IST."""
    __tablename__ = "meetings"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("mtg"))
    code: Mapped[str] = mapped_column(String(16), unique=True)            # official meeting ID shown to people, e.g. VLM-7K3Q-9XWD
    host_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    org_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(12))                          # interview|business|it|office|recruitment
    title: Mapped[str] = mapped_column(String(120)); agenda: Mapped[str] = mapped_column(Text, default="")
    starts_at: Mapped[int] = mapped_column(BigInteger, index=True); duration_min: Mapped[int] = mapped_column(Integer, default=30)
    mode: Mapped[str] = mapped_column(String(10))                          # video|in_person|phone
    place: Mapped[str] = mapped_column(String(300), default="")             # address or link
    application_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(12), default="scheduled", index=True)   # scheduled|confirmed|cancelled|completed
    recording: Mapped[bool] = mapped_column(Boolean, default=False)         # host asked to record; allowed only with everyone's consent
    minutes: Mapped[str] = mapped_column(Text, default=""); action_items: Mapped[list] = mapped_column(JSON, default=list)
    reminded: Mapped[bool] = mapped_column(Boolean, default=False); pruned: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[int] = mapped_column(BigInteger, default=now_ms); updated_at: Mapped[int] = mapped_column(BigInteger, default=now_ms)


class MeetingParticipant(Base):
    __tablename__ = "meeting_participants"
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True, index=True)
    role: Mapped[str] = mapped_column(String(10), default="guest")        # host|guest|candidate
    response: Mapped[str] = mapped_column(String(10), default="pending")  # pending|accepted|declined|proposed
    proposed_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    recording_consent: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    attended: Mapped[bool | None] = mapped_column(Boolean, nullable=True); joined_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    feedback: Mapped[dict | None] = mapped_column(JSON, nullable=True)    # interviewer feedback about a candidate — host side only
