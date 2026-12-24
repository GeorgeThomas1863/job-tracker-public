from enum import StrEnum


class Platform(StrEnum):
    workday = "workday"
    greenhouse = "greenhouse"
    ashby = "ashby"
    oracle = "oracle"
    successfactors = "successfactors"
    lever = "lever"
    icims = "icims"
    comeet = "comeet"


class JobStatus(StrEnum):
    applied = "applied"
    phone_screen = "phone_screen"
    early_interviews = "early_interviews"
    final_interviews = "final_interviews"
    offer = "offer"
    rejected_after_interview = "rejected_after_interview"
    rejected_ignored = "rejected_ignored"
    not_interested = "not_interested"


ACTIVE_STATUSES = (
    JobStatus.applied,
    JobStatus.phone_screen,
    JobStatus.early_interviews,
    JobStatus.final_interviews,
    JobStatus.offer,
)


class SeniorityLevel(StrEnum):
    entry = "entry"
    mid = "mid"
    senior = "senior"
    lead = "lead"
    manager = "manager"
    director = "director"
    executive = "executive"


class RunStatus(StrEnum):
    queued = "queued"
    running = "running"
    stopping = "stopping"
    stopped = "stopped"
    finished = "finished"
    failed = "failed"


ACTIVE_RUN_STATUSES = (RunStatus.queued, RunStatus.running, RunStatus.stopping)


class BoardStatus(StrEnum):
    succeeded = "succeeded"
    incomplete = "incomplete"
    failed = "failed"


class MatchState(StrEnum):
    queued = "queued"
    rejected = "rejected"
    graded = "graded"
    failed = "failed"


class DescriptionState(StrEnum):
    pending = "pending"
    fetched = "fetched"


class AiPurpose(StrEnum):
    profile_draft = "profile_draft"
    quick_check = "quick_check"
    grade = "grade"


class RunTrigger(StrEnum):
    schedule = "schedule"
    manual = "manual"


class EmailTokenPurpose(StrEnum):
    verify = "verify"
    reset = "reset"
