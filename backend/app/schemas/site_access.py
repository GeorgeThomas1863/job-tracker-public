from app.schemas.common import Schema


class SitePasswordRequest(Schema):
    password: str


class SiteAccess(Schema):
    has_access: bool
